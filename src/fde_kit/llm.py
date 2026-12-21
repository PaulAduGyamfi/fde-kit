from __future__ import annotations

import asyncio
import logging
import random
import time
import warnings
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import anthropic
import httpx2
import openai

from fde_kit.logging import log_call
from fde_kit.providers import ADAPTERS, LLMResult
from fde_kit.settings import Settings, get_settings

log = logging.getLogger(__name__)

RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 529})

# USD per 1M tokens: (input_price, output_price)
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-6": (5.0, 25.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-haiku-4-5-20251001": (1.0, 5.0),
    "claude-sonnet-4-5": (3.0, 15.0),
    "claude-sonnet-4-5-20250929": (3.0, 15.0),
    "gpt-5": (1.25, 10.0),
    "gpt-5-mini": (0.25, 2.0),
    "gpt-4.1": (2.0, 8.0),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4o": (2.50, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
    "o3": (2.0, 8.0),
    "o4-mini": (1.10, 4.40),
}


def compute_cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    rates = PRICES.get(model)
    if rates is None:
        warnings.warn(f"Unknown model {model!r} in PRICES; cost_usd=None", stacklevel=2)
        return None
    price_in, price_out = rates
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (anthropic.APIStatusError, openai.APIStatusError)):
        return exc.status_code in RETRYABLE_STATUS
    return isinstance(
        exc,
        (
            anthropic.APIConnectionError,
            openai.APIConnectionError,
            httpx2.TransportError,
        ),
    )


async def _sleep(attempt: int) -> None:
    delay = 0.5 * 2**attempt
    delay += random.uniform(0, delay * 0.25)
    await asyncio.sleep(delay)


async def _call_with_retry[T](
    fn: Callable[[], Awaitable[T]],
    *,
    max_attempts: int,
    provider: str,
    model: str,
) -> tuple[T, int]:
    for attempt in range(max_attempts):
        started = time.perf_counter()
        try:
            result = await fn()
        except Exception as exc:
            ctx = {
                "provider": provider,
                "model": model,
                "attempt": attempt + 1,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                "error": type(exc).__name__,
            }
            log.warning("llm attempt failed", extra={"ctx": ctx})
            if attempt + 1 >= max_attempts or not _is_retryable(exc):
                exc._fde_kit_attempts = attempt + 1  # type: ignore[attr-defined]
                raise
            await _sleep(attempt)
        else:
            ctx = {
                "provider": provider,
                "model": model,
                "attempt": attempt + 1,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            log.info("llm attempt succeeded", extra={"ctx": ctx})
            return result, attempt + 1
    raise AssertionError("unreachable")  # pragma: no cover


def _record(
    *,
    provider: str,
    model: str,
    latency_ms: float,
    attempts: int,
    result: LLMResult | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "provider": provider,
        "model": result.model if result else model,
        "request_id": result.request_id if result else None,
        "stop_reason": result.stop_reason if result else None,
        "input_tokens": result.input_tokens if result else 0,
        "output_tokens": result.output_tokens if result else 0,
        "latency_ms": latency_ms,
        "cost_usd": result.cost_usd if result else None,
        "attempts": attempts,
        "error": error,
    }


async def complete(
    messages: list[dict[str, Any]],
    *,
    model: str,
    system: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.0,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: Any = None,
    provider: str | None = None,
    settings: Settings | None = None,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> LLMResult:
    cfg = settings or get_settings()
    resolved = (provider or cfg.llm_provider or "anthropic").strip().lower()
    adapter_cls = ADAPTERS.get(resolved)
    if adapter_cls is None:
        raise ValueError(f"Unsupported provider {resolved!r}")

    adapter = adapter_cls(cfg, transport=transport)
    log_path = cfg.fde_kit_log or "./llm_calls.jsonl"
    t0 = time.perf_counter()

    try:
        raw_result, attempts = await _call_with_retry(
            lambda: adapter.complete(
                messages,
                model=model,
                system=system,
                max_tokens=max_tokens,
                temperature=temperature,
                tools=tools,
                tool_choice=tool_choice,
            ),
            max_attempts=cfg.max_attempts,
            provider=resolved,
            model=model,
        )
    except Exception as exc:
        log_call(
            _record(
                provider=resolved,
                model=model,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                attempts=getattr(exc, "_fde_kit_attempts", 1),
                error=f"{type(exc).__name__}: {exc}",
            ),
            log_path,
        )
        raise

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    cost_usd = compute_cost(model, raw_result.input_tokens, raw_result.output_tokens)
    result = raw_result.model_copy(
        update={"latency_ms": latency_ms, "cost_usd": cost_usd}
    )
    log_call(
        _record(
            provider=resolved,
            model=model,
            latency_ms=latency_ms,
            attempts=attempts,
            result=result,
        ),
        log_path,
    )
    return result

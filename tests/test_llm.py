import asyncio
import json
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import openai
import pytest

from fde_kit import complete
from fde_kit.llm import _is_retryable, compute_cost
from fde_kit.settings import Settings


def _anth_ok(
    text: str = "ok",
    *,
    model: str = "claude-sonnet-4-6",
    in_tok: int = 1_000,
    out_tok: int = 500,
    req_id: str = "req_abc",
) -> httpx2.Response:
    return httpx2.Response(
        200,
        headers={"request-id": req_id},
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": model,
            "content": [{"type": "text", "text": text}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": in_tok, "output_tokens": out_tok},
        },
    )


def _oa_ok(text: str = "ok", *, model: str = "gpt-4o") -> httpx2.Response:
    return httpx2.Response(
        200,
        headers={"x-request-id": "req_oa"},
        json={
            "id": "chatcmpl_1",
            "object": "chat.completion",
            "created": 0,
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": text},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
            },
        },
    )


def test_retries_429_then_succeeds(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    def handler(req: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx2.Response(
                429,
                json={"error": {"type": "rate_limit_error", "message": "slow down"}},
            )
        return _anth_ok("recovered")

    monkeypatch.setattr("fde_kit.llm.asyncio.sleep", fake_sleep)
    res = asyncio.run(
        complete(
            [{"role": "user", "content": "hi"}],
            model="claude-sonnet-4-6",
            settings=settings,
            transport=httpx2.MockTransport(handler),
        )
    )

    assert res.text == "recovered"
    assert calls["n"] == 2
    assert len(sleeps) == 1
    assert 0.5 <= sleeps[0] <= 0.625


def test_does_not_retry_400(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    def handler(req: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        return httpx2.Response(
            400, json={"error": {"type": "invalid_request_error", "message": "bad"}}
        )

    monkeypatch.setattr("fde_kit.llm.asyncio.sleep", fake_sleep)
    with pytest.raises(anthropic.BadRequestError):
        asyncio.run(
            complete(
                [{"role": "user", "content": "hi"}],
                model="claude-sonnet-4-6",
                settings=settings,
                transport=httpx2.MockTransport(handler),
            )
        )

    assert calls["n"] == 1
    assert sleeps == []
    entry = json.loads(Path(settings.fde_kit_log).read_text().splitlines()[0])
    assert entry["attempts"] == 1
    assert entry["error"].startswith("BadRequestError:")


def test_retries_exhaust_after_4_attempts_with_backoff(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    outcomes: list[Any] = [500, 502, 529, httpx2.ConnectTimeout("simulated")]
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    def handler(req: httpx2.Request) -> httpx2.Response:
        nxt = outcomes.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return httpx2.Response(
            nxt, json={"error": {"type": "api_error", "message": "boom"}}
        )

    monkeypatch.setattr("fde_kit.llm.asyncio.sleep", fake_sleep)
    with pytest.raises(anthropic.APITimeoutError):
        asyncio.run(
            complete(
                [{"role": "user", "content": "hi"}],
                model="claude-sonnet-4-6",
                settings=settings,
                transport=httpx2.MockTransport(handler),
            )
        )

    assert len(sleeps) == 3
    assert 0.5 <= sleeps[0] <= 0.625
    assert 1.0 <= sleeps[1] <= 1.25
    assert 2.0 <= sleeps[2] <= 2.5


def test_is_retryable_classification() -> None:
    req = httpx2.Request("POST", "https://example.test")
    for status in (429, 500, 502, 503, 529):
        resp = httpx2.Response(status, request=req)
        assert _is_retryable(openai.APIStatusError("err", response=resp, body=None))
    for status in (400, 401, 403, 404, 422):
        resp = httpx2.Response(status, request=req)
        assert not _is_retryable(openai.APIStatusError("err", response=resp, body=None))
    assert _is_retryable(httpx2.ConnectError("down", request=req))
    assert not _is_retryable(ValueError("nope"))


def test_compute_cost_known_and_unknown() -> None:
    assert compute_cost("claude-sonnet-4-6", 1_000_000, 500_000) == pytest.approx(10.5)
    assert compute_cost("gpt-4o", 200_000, 100_000) == pytest.approx(1.5)
    with pytest.warns(UserWarning, match="Unknown model"):
        assert compute_cost("unknown-model", 10, 10) is None


def test_telemetry_logs_one_line_with_all_fields(settings: Settings) -> None:
    res = asyncio.run(
        complete(
            [{"role": "user", "content": "hi"}],
            model="claude-sonnet-4-6",
            settings=settings,
            transport=httpx2.MockTransport(lambda req: _anth_ok()),
        )
    )

    lines = Path(settings.fde_kit_log).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert set(entry) == {
        "timestamp",
        "provider",
        "model",
        "request_id",
        "stop_reason",
        "input_tokens",
        "output_tokens",
        "latency_ms",
        "cost_usd",
        "attempts",
        "error",
    }
    assert entry["provider"] == "anthropic"
    assert entry["request_id"] == "req_abc"
    assert entry["cost_usd"] == pytest.approx(0.0105)
    assert entry["latency_ms"] == res.latency_ms
    assert entry["attempts"] == 1
    assert entry["error"] is None


def test_provider_switching_default_env_and_override(
    settings: Settings, tmp_path: Path
) -> None:
    r1 = asyncio.run(
        complete(
            [{"role": "user", "content": "hi"}],
            model="claude-sonnet-4-6",
            settings=settings,
            transport=httpx2.MockTransport(lambda req: _anth_ok("from anth")),
        )
    )
    assert r1.text == "from anth"

    oa_settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        llm_provider="openai",
        fde_kit_log=str(tmp_path / "oa.jsonl"),
        openai_api_key="test-oa-key",
        anthropic_api_key="test-anth-key",
    )
    r2 = asyncio.run(
        complete(
            [{"role": "user", "content": "hi"}],
            model="gpt-4o",
            settings=oa_settings,
            transport=httpx2.MockTransport(lambda req: _oa_ok("from oa")),
        )
    )
    assert r2.text == "from oa"

    with pytest.raises(ValueError, match="Unsupported provider"):
        asyncio.run(
            complete(
                [{"role": "user", "content": "hi"}],
                model="gpt-4o",
                provider="unknown",
                settings=settings,
            )
        )

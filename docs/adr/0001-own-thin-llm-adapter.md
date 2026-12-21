# 1. Own a Thin LLM Adapter

Date: 2026-12-21

## Status

Accepted

## Context

Projects built on `fde-kit` call Anthropic and OpenAI models and need consistent retries, timeouts, token/cost tracking, and JSONL call telemetry while keeping application logic decoupled from vendor SDKs.

## Options Considered

1. **Direct SDK calls everywhere** — Lowest indirection and full SDK access, but duplicates retry, timeout, pricing, and logging logic across every project and couples core logic to one provider's API.
2. **LiteLLM** — Broad provider coverage out of the box, but brings a large dependency footprint, version churn, and extra translation/retry behavior we do not control for just two providers.
3. **LangChain** — Rich ecosystem, but heavy abstractions and indirection obscure prompts, raw payloads, and failure modes while adding frequent breaking changes.
4. **Own thin adapter (`fde_kit.llm`)** — A small, explicit wrapper (~400 LOC) over the official `anthropic` and `openai` SDKs exposing one `complete(...) -> LLMResult` entrypoint, shared retry/backoff, a local pricing table, JSONL telemetry, and a `raw` response escape hatch.

## Decision

Build and own a thin LLM adapter in `fde_kit` (`fde_kit.llm.complete` backed by per-provider adapters in `fde_kit.providers`). All model calls across projects go through `complete`; streaming and caching remain out of scope until needed.

## Consequences

### Positive

* **Full control and transparency:** Retry policy, timeouts, cost calculation, and telemetry live in one small, readable module with no hidden magic.
* **Minimal dependencies:** Relies only on the official `anthropic` and `openai` SDKs, `httpx`, and `pydantic`.
* **Clean boundaries and offline tests:** Business logic never imports vendor SDKs, and adapters accept an injectable HTTP transport for deterministic no-network tests.
* **Escape hatch:** `LLMResult.raw` preserves the provider's original response for unmapped fields.

### Negative / Trade-offs

* **Self-maintained surface:** Adding providers, new SDK features (e.g., streaming, prompt caching), or tool-schema mappings requires writing and testing the code ourselves.
* **Manual pricing updates:** The `PRICES` table must be updated as model pricing changes (unknown models warn and log `cost_usd=None`).

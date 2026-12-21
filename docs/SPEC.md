# fde-kit.llm SPEC
## Goal
One function to call any supported model, with retries and telemetry, used by all my projects.
## Interface
async def complete(messages, *, model, system=None, max_tokens=1024, temperature=0.0,
                   tools=None, tool_choice=None, provider="anthropic") -> LLMResult
LLMResult: text, tool_calls, stop_reason, model, input_tokens, output_tokens,
           latency_ms, cost_usd, request_id, raw
ToolCall:  id, name, input (dict)      ← tool_calls is a list of these; P4's agent loop relies on it
raw:       the provider's original response object, for anything not mapped
## Behavior
- Providers: anthropic, openai. Adapter class per provider; same LLMResult shape.
- provider defaults to the LLM_PROVIDER environment variable, else "anthropic".
- messages are passed through unchanged, so callers can include image blocks or tool results.
- Timeout 60 s per attempt. Retry on 429, 500, 502, 503, 529 and network errors only.
- Backoff: 0.5 s, 1 s, 2 s (+ up to 25% random jitter), max 4 attempts. Never retry other 4xx.
- Cost from a PRICES dict per model; unknown model → cost None plus a warning.
- Telemetry: append one JSON line per call to $FDE_KIT_LOG (default ./llm_calls.jsonl).
## Acceptance tests (no network)
- retries a 429 then succeeds; does not retry a 400
- cost math correct for a known model
- one log line per call with all fields
- both adapters return the same LLMResult shape for equivalent fake responses
## Out of scope
streaming, caching
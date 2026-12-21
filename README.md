# fde-kit

[![ci](https://github.com/PaulAduGyamfi/fde-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/PaulAduGyamfi/fde-kit/actions/workflows/ci.yml)

Thin async LLM adapter over Anthropic and OpenAI with retries, cost tracking, and JSONL call telemetry.

## Usage

```python
import asyncio
from fde_kit import complete

async def main() -> None:
    res = await complete(
        [{"role": "user", "content": "Explain exponential backoff in one sentence."}],
        model="claude-haiku-4-5",
        system="Be concise.",
    )
    print(f"{res.text}\n({res.input_tokens} in / {res.output_tokens} out · ${res.cost_usd:.6f})")

asyncio.run(main())
```

## Docs

- [LABS.md](labs/LABS.md) — prompt, variance, streaming, and structured-output lab notes
- [ADR: Own a Thin LLM Adapter](docs/adr/0001-own-thin-llm-adapter.md) — why `fde-kit` owns a thin adapter over the official SDKs
- [ADR: Repository Strategy](docs/adr/0001-repo-strategy.md) — shared library vs. monorepo strategy

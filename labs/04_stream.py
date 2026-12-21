import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
model = os.environ["MODEL_FAST"]


def measure(label: str, prompt: str) -> None:
    t0 = time.perf_counter()
    first = None
    with client.responses.stream(
        model=model,
        max_output_tokens=800,
        reasoning={"effort": "none"},
        input=[{"role": "user", "content": prompt}],
    ) as stream:
        for event in stream:
            if event.type != "response.output_text.delta":
                continue
            if first is None:
                first = time.perf_counter() - t0  # time to first token
            print(event.delta, end="", flush=True)
        final = stream.get_final_response()
    total = time.perf_counter() - t0
    u = final.usage
    print(
        f"\n\n[{label}] input {u.input_tokens} tok · TTFT {first:.2f}s · total {total:.2f}s · "
        f"{u.output_tokens / (total - first):.1f} output tok/s\n"
    )


client.responses.create(
    model=model, max_output_tokens=16, reasoning={"effort": "none"}, input="hi"
)  # warm-up, not measured

question = "Explain DNS to a new engineer in 400 words."
measure("short prompt", question)

long_doc = (
    Path("labs/sample.txt").read_text() * 8
)  # roughly 4–6k tokens; repeat more if your sample is short
measure(
    "long prompt",
    f"<document>\n{long_doc}\n</document>\n\nIgnore the document. {question}",
)

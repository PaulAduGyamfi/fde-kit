import json
import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
model = os.environ["MODEL_FAST"]
with open("labs/sample.txt", encoding="utf-8") as f:
    doc = f.read()

msgs = [{"role": "user", "content": f"Summarize in 3 bullets:\n\n{doc}"}]
print(
    "token count:",
    client.responses.input_tokens.count(model=model, input=msgs).input_tokens,
)

t0 = time.perf_counter()
resp = client.responses.create(model=model, max_output_tokens=400, input=msgs)
print("latency s:", round(time.perf_counter() - t0, 2))
print(json.dumps(resp.model_dump(), indent=2)[:2000])

PRICE_IN, PRICE_OUT = 0.1, 0.5
u = resp.usage
print("input tokens:", u.input_tokens)
print("output tokens:", u.output_tokens)
print("total tokens:", u.total_tokens)
cost = u.input_tokens / 1e6 * PRICE_IN + u.output_tokens / 1e6 * PRICE_OUT
print(f"${cost:.5f} per call · ${cost * 1000 * 30:.2f} per month at 1k/day")

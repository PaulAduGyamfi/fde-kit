import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
model = os.environ["MODEL_FAST"]

data = [
    json.loads(line)
    for line in Path("labs/support.jsonl").read_text().splitlines()
    if line.strip()
]
versions = ["a", "b", "c", "d"]


def parse(text: str) -> str:
    """Pull 'category|urgency' out of the reply, whatever else the model wrote."""
    m = re.search(
        r"<answer>(.*?)</answer>", text, re.DOTALL
    )  # version D wraps it in tags
    text = m.group(1) if m else text
    m = re.search(r"(billing|technical|account|other)\s*\|\s*(low|high)", text.lower())
    return f"{m.group(1)}|{m.group(2)}" if m else "UNPARSEABLE"


results = []
for v in versions:
    template = Path(f"labs/prompts/{v}.txt").read_text()
    for row in data:
        prompt = template.replace("{msg}", row["msg"])
        t0 = time.perf_counter()
        r = client.responses.create(
            model=model,
            max_output_tokens=600,
            input=[{"role": "user", "content": prompt}],
            reasoning={"effort": "low"},
        )
        latency = time.perf_counter() - t0
        reply = r.output_text
        got = parse(reply)
        results.append(
            {
                "version": v,
                "id": row["id"],
                "tricky": row.get("tricky", False),
                "expected": row["label"],
                "got": got,
                "correct": got == row["label"],
                "output_tokens": r.usage.output_tokens,
                "latency_s": round(latency, 2),
                "reply": reply,
            }
        )

Path("labs/results").mkdir(exist_ok=True)
Path("labs/results/lab2.json").write_text(json.dumps(results, indent=2))

print(
    f"{'version':<8}{'accuracy':>10}{'tricky':>8}{'avg out tok':>13}{'avg latency':>13}"
)
for v in versions:
    rs = [r for r in results if r["version"] == v]
    tricky = [r for r in rs if r["tricky"]]
    acc = sum(r["correct"] for r in rs) / len(rs)
    tacc = sum(r["correct"] for r in tricky) / max(len(tricky), 1)
    tok = sum(r["output_tokens"] for r in rs) / len(rs)
    lat = sum(r["latency_s"] for r in rs) / len(rs)
    print(f"{v:<8}{acc:>10.0%}{tacc:>8.0%}{tok:>13.0f}{lat:>12.2f}s")

print("\nMisses:")
for r in results:
    if not r["correct"]:
        print(f"  {r['version']}  #{r['id']}  expected {r['expected']}  got {r['got']}")

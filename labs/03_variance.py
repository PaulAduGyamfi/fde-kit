import json
import os
import re
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
model = os.environ["MODEL_FAST"]
template = Path("labs/prompts/c.txt").read_text()
tricky = [
    json.loads(l)
    for l in Path("labs/support.jsonl").read_text().splitlines()
    if l.strip() and json.loads(l).get("tricky")
]


def parse(text):
    m = re.search(r"(billing|technical|account|other)\s*\|\s*(low|high)", text.lower())
    return f"{m.group(1)}|{m.group(2)}" if m else "UNPARSEABLE"


for row in tricky:
    for temperature in (0.0, 1.0):
        answers = Counter()
        for _ in range(10):
            r = client.responses.create(
                model=model,
                max_output_tokens=50,
                reasoning={"effort": "none"},
                temperature=temperature,
                input=[
                    {"role": "user", "content": template.replace("{msg}", row["msg"])}
                ],
            )
            answers[parse(r.output_text)] += 1
        print(
            f"#{row['id']} temp={temperature}: {dict(answers)}  (expected {row['label']})"
        )

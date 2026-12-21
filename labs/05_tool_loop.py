import os

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()
model = os.environ["ANTHROPIC_MODEL_FAST"]
with open("labs/sample.txt", encoding="utf-8") as f:
    doc = f.read()


def get_weather(city: str) -> dict:
    return {"city": city, "temp_c": 21, "sky": "clear"}  # fake


tools = [
    {
        "name": "get_weather",
        "description": "Current weather for a city.",
        "input_schema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    }
]

messages = [
    {"role": "user", "content": "Should I bring a jacket in Boston and in Oslo today?"}
]
for step in range(5):  # always cap the loop
    r = client.messages.create(
        model=model, max_tokens=500, tools=tools, messages=messages
    )
    messages.append({"role": "assistant", "content": r.content})
    if r.stop_reason != "tool_use":
        print(next(b.text for b in r.content if b.type == "text"))
        break
    results = []
    for block in r.content:
        if block.type == "tool_use":
            out = get_weather(**block.input)  # YOUR code runs the tool
            results.append(
                {"type": "tool_result", "tool_use_id": block.id, "content": str(out)}
            )
    messages.append({"role": "user", "content": results})

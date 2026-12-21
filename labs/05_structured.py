import os
from datetime import date

from anthropic import Anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

load_dotenv()
client = Anthropic()
model = os.environ["ANTHROPIC_MODEL_FAST"]


class Payment(BaseModel):
    payer: str
    paid_on: date  # must be a real calendar date, or validation fails
    amount_usd: float = Field(gt=0)  # must be positive


tool = {
    "name": "record_payment",
    "description": "Record the payment details found in the text.",
    "input_schema": Payment.model_json_schema(),
}


def extract(text: str, attempts: int = 3) -> Payment:
    messages = [
        {"role": "user", "content": f"Extract the payment.\n<text>{text}</text>"}
    ]
    for _ in range(attempts):
        r = client.messages.create(
            model=model,
            max_tokens=300,
            tools=[tool],
            tool_choice={"type": "tool", "name": "record_payment"},
            messages=messages,
        )
        call = next(b for b in r.content if b.type == "tool_use")
        try:
            return Payment.model_validate(call.input)
        except ValidationError as e:
            # feed the error back so the model can fix its own output on the next attempt
            messages.append({"role": "assistant", "content": r.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": call.id,
                            "is_error": True,
                            "content": f"That input failed validation:\n{e}\nCall record_payment again with corrected values.",
                        }
                    ],
                }
            )
    raise ValueError("could not extract a valid payment")


SNIPPETS = [
    "Jo paid twelve hundred bucks on the 3rd of March 2026.",
    "Received 45.50 from ACME Corp, dated 2026-02-30.",  # impossible date: watch the repair
    "Payment from Lee: $0 (refund reversal), Jan 5 2026",  # zero amount breaks the rule
    "Sam sent €300 last Tuesday",  # relative date, other currency
    "Invoice 77 settled by Northwind for USD 1,234.56 on 12/04/2026",
]
for text in SNIPPETS:
    try:
        print(text, "→", extract(text))
    except ValueError as e:
        print(text, "→ FAILED:", e)

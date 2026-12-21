## Lab 1: First Calls, Tokens, and Cost

* **Date:** December 3, 2026
* **Model (`MODEL_FAST`):** `gpt-6-luna`
* **Pricing Used:** `$0.10` per 1M input tokens · `$0.50` per 1M output tokens

### Token Counts & Response Fields
* **Pre-call count (`count_tokens`):** `2302` input tokens
* **`usage.input_tokens`:** `2302` (actual billable input tokens sent to the model)
* **`usage.output_tokens`:** `123` (tokens generated in the response)
* **Total tokens:** `2425` (`2302` input + `123` output)
* **`stop_reason`:** `completed`

### Cost & Monthly Projection
* **Input cost per call:** `$0.0002302` (`2302 / 1,000,000 × $0.10`)
* **Output cost per call:** `$0.0000615` (`123 / 1,000,000 × $0.50`)
* **Cost per call:** `$0.00029` (`$0.0002917` exact)
* **Monthly projection (1,000 calls/day × 30 days):** `$8.75` (`$0.0002917 × 30,000 = $8.751`)
## Lab 2: Prompt Versions A–D

* **Date:** December 21, 2026
* **Model (`MODEL_FAST`):** `gpt-6-luna`
* **Data:** 10 support messages (5 tricky), one run per version, `reasoning.effort` set to `low`, no `temperature` (the model rejects it)

### Results

| version | accuracy | tricky | avg out tok | avg latency |
|---|---|---|---|---|
| a | 0% | 0% | 62 | 1.49s |
| b | 80% | 60% | 30 | 1.00s |
| c | 80% | 60% | 38 | 1.00s |
| d | 80% | 60% | 67 | 1.58s |

Misses for B, C and D are the same two messages, with the same wrong answers:

| id | expected | B | C | D |
|---|---|---|---|---|
| #8 (password reset broken, trial converts at midnight) | `billing\|high` | `account\|low` | `account\|low` | `account\|low` |
| #9 (status page blank since noon) | `technical\|high` | `technical\|low` | `technical\|low` | `technical\|low` |

### Which version won overall and on the tricky messages?
Nobody won on accuracy: B, C and D tied at 80% overall (8/10) and 60% on the tricky messages (3/5), and gave identical answers on all 10 messages. A scored 0% on both. B wins only on cost, with the fewest output tokens of the three.

### What did each step fix?
* **B (role, category definitions, output format):** fixed everything that got fixed. A's replies were free-form prose (e.g. #4 came back as "Negative — sarcastic and frustrated about an internet outage."), so all 10 were unparseable. With B, 8 of 10 were correct, including tricky #3, #4 and #10.
* **C (examples and tags):** fixed no message and changed no answer.
* **D (think step by step, answer tags):** fixed no message and changed no answer.

The two remaining misses are both urgency calls where no money has been taken yet (#8) or it is unclear whether a blank status page counts as "service is down" (#9). That points at the urgency rule in the prompt, which examples and step-by-step thinking did not address.

In the earlier run, without `reasoning.effort` set, B answered #8 as `billing|low`; this time it answered `account|low`. A single answer moving between runs is another sign that one run of 10 messages cannot separate these versions.

### Was D's accuracy worth its extra output tokens and latency?
No. D had the same accuracy and the same answers as C with roughly 1.8× the output tokens (67 vs 38) and about 0.58s more latency per call (1.58s vs 1.00s). Its replies also contained only the `<answer>` tag and no visible `<thinking>` text, so the extra tokens bought nothing that can be read or debugged.

### Which version would I ship for 100,000 messages a day?
B. It matches the best accuracy with the shortest prompt of the three, so it has the lowest input cost, and it also has the lowest output cost: about 3M output tokens a day (~$1.50 at Lab 1's $0.50 per 1M) against about 3.8M (~$1.90) for C and about 6.7M (~$3.35) for D. Input tokens were not recorded in this run, so the full per-call cost is not measured. Before shipping, I would rewrite the urgency rule to cover #8 and #9 and re-test on a larger set: with 10 messages and one run, each message is worth 10 points.
## Lab 3: Variance

* **Date:** December 21, 2026
* **Model (`MODEL_FAST`):** `gpt-6-luna`
* **Setup:** prompt C on the 5 tricky messages, 10 runs each at `temperature` 0.0 and 1.0, `reasoning.effort` set to `none` (with that setting the model accepted `temperature`)

### Output

```
#3 temp=0.0: {'billing|high': 10}  (expected billing|high)
#3 temp=1.0: {'billing|high': 10}  (expected billing|high)
#4 temp=0.0: {'technical|high': 10}  (expected technical|high)
#4 temp=1.0: {'technical|high': 10}  (expected technical|high)
#8 temp=0.0: {'account|low': 10}  (expected billing|high)
#8 temp=1.0: {'account|low': 10}  (expected billing|high)
#9 temp=0.0: {'technical|low': 10}  (expected technical|high)
#9 temp=1.0: {'technical|low': 10}  (expected technical|high)
#10 temp=0.0: {'billing|low': 10}  (expected billing|low)
#10 temp=1.0: {'billing|low': 10}  (expected billing|low)
```

### What I saw
Temperature 0 never varied, and neither did 1.0: all 100 calls gave the same answer for a given message, 10/10 at both settings, so the score was 3/5 every time. The two misses (#8 and #9) are the same wrong answers as in Lab 2, repeated 20 times each, which makes them consistent errors in how the prompt defines urgency and not sampling noise. For testing AI features this means repeated runs are still the only way to know whether an answer is stable (Lab 2 saw #8 change between runs when a setting changed), but stable is not the same as correct: re-running or lowering temperature will not fix #8 and #9, only changing the prompt and re-measuring against labelled examples will.
## Lab 4: Streaming

* **Date:** December 21, 2026
* **Model (`MODEL_FAST`):** `gpt-6-luna`
* **Setup:** one streamed call per prompt, long prompt is `sample.txt` repeated 8 times, `max_output_tokens` 800, `reasoning.effort` set to `none`, one unmeasured warm-up call first (without it the first call of the script was 1–2s slower to first token, whichever prompt it was)

### Output

```
[short prompt] input 17 tok · TTFT 0.54s · total 4.64s · 124.3 output tok/s
[long prompt] input 18338 tok · TTFT 0.64s · total 4.43s · 137.9 output tok/s
```

### What I saw
The long input raised TTFT by 0.10s (0.64s vs 0.54s) for 18,321 more input tokens, which is within run-to-run noise: across three runs the difference ranged from 0.12s faster to 0.10s slower. Tokens per second did not drop, 124.3 for the short prompt and 137.9 for the long one, about 11% higher (5–11% higher across the three runs).
## Lab 5: Structured Output and Repair

* **Date:** December 21, 2026
* **Model (`ANTHROPIC_MODEL_FAST`):** `claude-haiku-5-5`
* **Setup:** forced `record_payment` tool call validated by a Pydantic `Payment` model, up to 3 attempts with the validation error fed back as a `tool_result`, 3 runs

### Output

```
Jo paid twelve hundred bucks on the 3rd of March 2026. → payer='Jo' paid_on=datetime.date(2026, 3, 3) amount_usd=1200.0
Received 45.50 from ACME Corp, dated 2026-02-30. → payer='ACME Corp' paid_on=datetime.date(2026, 2, 28) amount_usd=45.5
Payment from Lee: $0 (refund reversal), Jan 5 2026 → payer='Lee' paid_on=datetime.date(2026, 1, 5) amount_usd=0.01
Sam sent €300 last Tuesday → payer='Sam' paid_on=datetime.date(2024, 1, 1) amount_usd=300.0
Invoice 77 settled by Northwind for USD 1,234.56 on 12/04/2026 → payer='Northwind' paid_on=datetime.date(2026, 12, 4) amount_usd=1234.56
```

Attempts are from the two runs where each rejected attempt was printed:

| snippet | attempts | result |
|---|---|---|
| Jo, 3rd of March 2026 | 1 | valid first time |
| ACME, dated 2026-02-30 | 3 | repaired: `2026-02-30`, then `<UNKNOWN>`, then `2026-02-28` |
| Lee, $0 | 2 | repaired: `0`, then `0.01` |
| Sam, €300 last Tuesday | 2–3 | repaired: `<UNKNOWN>` once or twice, then `2024-01-01` or `1970-01-01` |
| Northwind, 12/04/2026 | 1 | valid first time |

### What was repaired
Three snippets needed a repair, and all three ended up passing validation in every run. For ACME the model first copied the impossible `2026-02-30`, then tried `<UNKNOWN>`, then settled on `2026-02-28`. For Lee it changed `amount_usd` from `0` to `0.01`. For Sam it first sent `<UNKNOWN>` as the date and, once that was rejected, sent a placeholder date.

### What still failed and why
Nothing raised an error, but none of the three repairs is correct: each one replaced a value the validator rejected with a made-up value it accepts.
* **ACME, `2026-02-30`:** the 28th is a guess; the text does not say which real date was meant.
* **Lee, `$0`:** the payment was $0, so no positive amount exists. `0.01` satisfies `gt=0` and records a cent that was never paid.
* **Sam, `€300 last Tuesday`:** "last Tuesday" has no year or reference date. The model said so (`<UNKNOWN>`), the schema refused that answer, and it then invented a date, a different one between runs (`2024-01-01`, `1970-01-01`). €300 is not USD, but it was recorded as `amount_usd=300.0` with no conversion, and validation never saw anything to reject.
* **Northwind, `12/04/2026`:** passed as 4 December, but the text could equally mean 12 April; the schema cannot tell.

### When the input truly lacks the information
The code should let the model say so, with optional fields or an explicit "unknown" value plus the original currency, and route those records to a person, because here the model tried to answer `<UNKNOWN>` and the retry loop pushed it into inventing a value that passes validation.

### Tool loop: message sequence
`labs/05_tool_loop.py` with `claude-haiku-5-5`, question "Should I bring a jacket in Boston and in Oslo today?". Two API calls, four messages:

```
[0] user       "Should I bring a jacket in Boston and in Oslo today?"
[1] assistant  tool_use get_weather(city="Boston")   id …5YTc     ← one message, two tool_use blocks
               tool_use get_weather(city="Oslo")     id …KuzT       (stop_reason: tool_use)
[2] user       tool_result for …5YTc  {'city': 'Boston', 'temp_c': 21, 'sky': 'clear'}   ← one message, both results,
               tool_result for …KuzT  {'city': 'Oslo', 'temp_c': 21, 'sky': 'clear'}       matched to the calls by id
[3] assistant  thinking + text: "Both cities are 21°C and clear, so you probably don't need a jacket…"
```

The model asked for both cities in a single turn, my code ran `get_weather` twice, and both results went back in the next user message before the model wrote its answer.

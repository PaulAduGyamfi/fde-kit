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
* **Data:** 10 support messages (5 tricky), one run per version, no `temperature` (the model rejects it)

### Results

| version | accuracy | tricky | avg out tok | avg latency |
|---|---|---|---|---|
| a | 0% | 0% | 90 | 1.66s |
| b | 80% | 60% | 40 | 0.99s |
| c | 80% | 60% | 37 | 0.95s |
| d | 80% | 60% | 70 | 1.19s |

Misses for B, C and D are the same two messages:

| id | expected | B | C | D |
|---|---|---|---|---|
| #8 (password reset broken, trial converts at midnight) | `billing\|high` | `billing\|low` | `account\|low` | `account\|low` |
| #9 (status page blank since noon) | `technical\|high` | `technical\|low` | `technical\|low` | `technical\|low` |

### Which version won overall and on the tricky messages?
Nobody won outright: B, C and D tied at 80% overall (8/10) and 60% on the tricky messages (3/5). A scored 0% on both. B is marginally the best of the three, because on #8 it got the category right (`billing|low`) while C and D got both parts wrong (`account|low`).

### What did each step fix?
* **B (role, category definitions, output format):** fixed everything that got fixed. A's replies were free-form prose (e.g. #4 came back as "Negative sentiment, expressed sarcastically."), so all 10 were unparseable. With B, 8 of 10 were correct, including tricky #3, #4 and #10.
* **C (examples and tags):** fixed no message. It changed one answer, #8, from `billing|low` to `account|low`, which is further from the label.
* **D (think step by step, answer tags):** fixed no message. Its answers were identical to C's on all 10.

The two remaining misses are both urgency calls where no money has been taken yet (#8) or it is unclear whether a blank status page counts as "service is down" (#9). That points at the urgency rule in the prompt, which examples and step-by-step thinking did not address.

### Was D's accuracy worth its extra output tokens and latency?
No. D had the same accuracy as C with roughly 1.9× the output tokens (70 vs 37) and about 0.24s more latency per call (1.19s vs 0.95s). Its replies also contained only the `<answer>` tag and no visible `<thinking>` text, so the extra tokens bought nothing that can be read or debugged.

### Which version would I ship for 100,000 messages a day?
B. It matches the best accuracy with the shortest prompt of the three, so it has the lowest input cost, and its output cost is close to C's and well below D's: about 4M output tokens a day (~$2 at Lab 1's $0.50 per 1M) against about 7M (~$3.50) for D. Input tokens were not recorded in this run, so the full per-call cost is not measured. Before shipping, I would rewrite the urgency rule to cover #8 and #9 and re-test on a larger set: with 10 messages and one run, each message is worth 10 points and the B/C/D differences are within noise.

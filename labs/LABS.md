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
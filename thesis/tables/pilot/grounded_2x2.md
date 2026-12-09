**Correct (single rule, v3, ≥ 0.5) × supported by the passages**

| Judge | Model | Correct, supported | Correct, not supp. | Wrong, supported | Wrong, not supp. |
|---|---|---|---|---|---|
| Astra v3 | Qwen3.5-9B | 5 | 23 | 14 | 127 |
| Astra v3 | Gemma 4 12B | 31 | 25 | 55 | 56 |
| Astra v3 | EuroLLM-9B | 5 | 22 | 5 | 137 |
| Astra v3 | All | 41 | 70 | 74 | 320 |
| Sol v3 | Qwen3.5-9B | 5 | 37 | 14 | 113 |
| Sol v3 | Gemma 4 12B | 36 | 32 | 50 | 49 |
| Sol v3 | EuroLLM-9B | 5 | 24 | 5 | 135 |
| Sol v3 | All | 46 | 93 | 69 | 297 |

Cells sum to 505 of 508 answers with a valid groundedness output; the 3 missing answers have no correctness label (no key fact with corpus support).

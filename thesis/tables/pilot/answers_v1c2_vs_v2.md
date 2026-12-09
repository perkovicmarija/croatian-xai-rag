**Answers per context, pilot-v1-c2 → pilot-v2 (Astra, answer-judge-v2, single correct rule; an abstention counts as 0)**

| Scenario | Model | Abstained v1-c2 | Correct ≥ 0.5 | Completeness | Wrong claims |
|---|---|---|---|---|---|
| S0 gold (n = 28) | Qwen3.5-9B | 8 | 4 → 4 | 0.17 → 0.36 | 0.79 → 1.54 |
|  | Gemma 4 12B | 11 | 5 → 8 | 0.18 → 0.46 | 0.36 → 0.64 |
|  | EuroLLM-9B | 5 | 2 → 4 | 0.14 → 0.22 | 0.82 → 1.54 |
| S5 gold + distractors (n = 28) | Qwen3.5-9B | 11 | 4 → 5 | 0.13 → 0.37 | 0.64 → 1.43 |
|  | Gemma 4 12B | 15 | 4 → 9 | 0.14 → 0.43 | 0.32 → 0.64 |
|  | EuroLLM-9B | 5 | 5 → 4 | 0.18 → 0.25 | 0.79 → 1.46 |
| E2E retrieved top 5 (n = 29) | Qwen3.5-9B | 10 | 4 → 3 | 0.17 → 0.29 | 0.87 → 1.27 |
|  | Gemma 4 12B | 14 | 3 → 4 | 0.08 → 0.29 | 0.33 → 0.90 |
|  | EuroLLM-9B | 6 | 3 → 4 | 0.17 → 0.24 | 0.90 → 1.47 |
| S1 no gold (should abstain) (n = 29) | Qwen3.5-9B | 18 | 1 → 1 | 0.03 → 0.12 | 0.52 → 1.45 |
|  | Gemma 4 12B | 24 | 1 → 3 | 0.01 → 0.07 | 0.10 → 0.62 |
|  | EuroLLM-9B | 5 | 1 → 1 | 0.03 → 0.15 | 1.07 → 1.45 |

n = contexts with at least one corpus-supported key fact (denominator of correct and completeness); abstentions and wrong claims are counted over all contexts (E2E: 30). pilot-v2 always answers. Same numbers as figure pilot_v1c2_vs_v2.

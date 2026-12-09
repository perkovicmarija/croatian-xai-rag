**Judge agreement with the rater (Cohen's κ)**

| κ | R1 Astra | R1 Sol | R1 Luna | R2 Astra | R2 Sol | R2 Luna | R3 Astra v3 | R3 Sol v3 |
|---|---|---|---|---|---|---|---|---|
| Facts (partial = covered) | 0.64 | 0.61 | 0.68 | 0.80 | 0.70 | 0.64 | 0.71 [0.60, 0.83] | 0.68 [0.56, 0.79] |
| Correct ≥ 0.5 (rater facts → rule) | 0.52 | 0.55 | 0.42 | 0.73 | 0.77 | 0.52 | 0.78 [0.49, 1.00] | 0.86 [0.62, 1.00] |
| Overall, 3 levels (weighted) | 0.53 | 0.53 | 0.44 | 0.71 | 0.71 | 0.51 | 0.68 [0.36, 1.00] | 0.75 [0.44, 1.00] |
| Any wrong claim | 0.31 | 0.41 | 0.21 | 0.59 | 0.62 | 0.40 | 0.62 [0.36, 0.85] | 0.51 [0.29, 0.75] |

R1: first round (150 answers); R2: second round under the judges' conditions (150 answers); R3: independent sample (40 answers), rated by M.P. alone without proposals, judges with prompt v3, 95 % bootstrap CIs over items; R1-R2 judges with prompt v2. Provenance: in R1 and R2 the rating proposals were made by Claude (R1 blind; R2 after seeing the judges' ratings for the discussed items) and reviewed by M.P., so R1-R2 are agreement with another model, not human validation. Items without a supported fact are excluded. R1 is shown with the original ratings; 10 ratings were corrected later, after the 20 largest disagreements with Astra were discussed (data/annotations/judge_check_corrections.jsonl; κ with the corrections in results/pilot/judge_agreement.json, key 'corrected', and thesis/notes/judge_check_report.md).

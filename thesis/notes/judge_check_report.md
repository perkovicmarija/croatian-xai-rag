# Judge check (December 2026)

How well do the LLM answer judges agree with ratings of the same answers? The answers come from
pilot-v1-c2 and pilot-v2.

## Provenance of the ratings (read first)

> **The rating proposals in both rounds were made by Claude.** In the first round it worked
> blind. In the second round it had first seen, for 20 items, the judges' ratings and rationales,
> and had aligned some rules with them (SMEs, prior opinion). **The result is therefore agreement
> with another model, not human validation, and the subset of 129 items is not fully
> independent.** M.P. changed one rating.

What this means in numbers:
- **Round 1**: 147 of 150 items have ratings taken over unchanged from the proposals; the other
  3 were rated before the proposals existed. 10 ratings were corrected afterwards, after the 20
  largest disagreements with Astra were discussed (`data/annotations/judge_check_corrections.jsonl`;
  the originals are kept).
- **Round 2**: all 150 ratings come from the proposals, with one overall score changed by M.P.

None of the numbers below may be reported as human validation of the judge. That needs the
independent sample of 40 answers (section 5).

## 1. Design

- **Sample**: `data/annotations/judge_check_sample.jsonl`, 150 answers that gpt-6.2-astra scored
  (`scripts/pilot/judge_check_sample.py`).
  - 25 per model and run (pilot-v1-c2, pilot-v2).
  - Scenarios round-robin, with Astra's verdicts mixed.
  - Always includes 5.153.
  - Seed 42, random order.
- **Blind**: no model, run, scenario or verdict is shown.
- **Rated**: the facts with corpus support, the number of wrong claims, and an overall score.
- **Judges** (prompt `answer-judge-v2`): gpt-6.2-astra, gpt-6.2-sol and gpt-6-luna.
- **`correct`**: one rule for judges and ratings (`correct_from_facts`). Any wrong claim or any
  contradicted supported fact gives 0; all supported facts covered gives 1; some gives 0.5; none
  gives 0.
- **Exclusions**: the 2 items of question 1.4 have no supported fact and are excluded from every
  κ.
- **Round 1 conditions**: four fact levels; Marija's clarifications on top of the judge's rules;
  gold passages available on demand.
- **Round 2 conditions**: the judges' conditions. The judge's rules verbatim, three fact levels,
  the judge's overall scale, no passages, supported facts only.

## 2. Results (`scripts/pilot/judge_agreement.py`, `results/pilot/judge_agreement.md`)

Agreement / Cohen's κ; 148 items (round 2: also the 129 items not among the 20 discussed).

| | Astra | Sol | Luna |
| --- | --- | --- | --- |
| Round 1, facts (partial = missing) | 85 % / 0.71 | 84 % / 0.68 | 81 % / 0.65 |
| Round 1, correct ≥ 0.5 | 74 % / 0.52 | 76 % / 0.55 | 69 % / 0.42 |
| Round 1 corrected, facts | 88 % / 0.77 | 85 % / 0.71 | 80 % / 0.64 |
| Round 1 corrected, correct ≥ 0.5 | 78 % / 0.58 | 80 % / 0.62 | 73 % / 0.49 |
| **Round 2, facts** | **89 % / 0.80** | 84 % / 0.70 | 79 % / 0.64 |
| **Round 2, correct ≥ 0.5** (from the rated facts) | 86 % / 0.73 | **89 % / 0.77** | 76 % / 0.52 |
| Round 2, any wrong claim | 80 % / 0.59 | 83 % / 0.62 | 68 % / 0.40 |
| Round 2, 129 not discussed: facts | 89 % / 0.80 | 85 % / 0.71 | 81 % / 0.67 |
| Round 2, 129 not discussed: correct ≥ 0.5 | 88 % / 0.75 | 90 % / 0.80 | 74 % / 0.49 |

- **Under the same conditions agreement rises.** Astra and Sol reach κ 0.73–0.80.
- **Luna is clearly weakest** and is no longer used.
- **Astra and Sol are close.** Astra is ahead on facts and Sol on the overall label and wrong
  claims; the differences are small.
- **Caveat**: given the provenance above, these figures measure agreement between the judges
  and Claude's proposals.

## 3. Findings that changed the method

- **A bug in `corpus_scores`**: wrong claims were ignored for questions with unsupported facts.
  This is fixed, and `correct` is now one function for every question (decision 9 Dec 2026).
- **Extra details**: a correct detail that the official answer does not mention (5.153: "u 11:00
  sati", "until the funds are exhausted") was counted as a contradiction or a wrong claim. This
  led to judge prompt v3 (decision 9 Dec 2026).

## 4. Done since (9 Dec 2026)

- pilot-v2 re-judged with prompt v3 by Astra and Sol (599 answers each); pilot-v1-c2 only for
  the 16 items of the independent sample. pilot-v1-c2 otherwise keeps the v2 judgement.
- The label of record is fixed in advance: the single `correct` function on v3 verdicts,
  whatever the XES results. The facts-only `correct` is reported as a sensitivity analysis.

## 5. Independent sample (round 3): the human judge-agreement figure

40 further answers, not among the 150 (`data/annotations/judge_check3_sample.jsonl`; 14 / 13 / 13
per model, 16 from pilot-v1-c2 and 24 from pilot-v2, all scenarios, 26 questions), rated by M.P.
alone (`judge_check_ratings_v3.jsonl`): no proposals, the v3 rules, the round-2 display. Judges:
Astra and Sol with prompt v3. No item lacked a supported fact.

| κ [95 % CI] | Astra v3 | Sol v3 |
| --- | --- | --- |
| Facts (113), 3 levels | 0.71 [0.60, 0.83] | 0.68 [0.56, 0.79] |
| Correct ≥ 0.5 (rater's facts → single rule) | 0.78 [0.49, 1.00] | 0.86 [0.62, 1.00] |
| Overall, 3 levels (weighted, rater's facts → single rule) | 0.68 [0.36, 1.00] | 0.75 [0.44, 1.00] |
| Overall, 3 levels (weighted, rater's own overall score) | 0.72 [0.40, 1.00] | 0.80 [0.52, 1.00] |
| Wrong claims 0 / 1 / 2+ (weighted) | 0.61 [0.39, 0.80] | 0.48 [0.27, 0.70] |
| Any wrong claim | 0.62 [0.36, 0.85] | 0.51 [0.29, 0.75] |

- CIs: percentile bootstrap over items, 2,000 resamples, seed 42; a resampled item keeps all its
  facts.
- Agreement on correct ≥ 0.5: 92 % (Astra), 95 % (Sol). All disagreements go one way: the rater
  gave ≥ 0.5 where the judge gave 0 (Astra 3, Sol 2).
- The overall-label CIs are wide because only 7–10 of the 40 answers are correct.

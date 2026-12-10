# 2026-12-09/10: Evidence draft, Luna vs Astra (pilot, 30 questions)

Marija's request (9 Dec): before annotating the full set, compare Luna and Astra as the draft
model against her reviewed gold annotations. **No decision here**: the criterion was fixed in
`docs/decisions.md` before the results were seen (commit 193d912); Marija enters the decision
after the supervisor meeting (~15 Dec).

## Setup
- Script: `scripts/pilot/draft_compare.py` (steps candidates, draft, match, report, checkfile).
- Same prompts as the original Luna draft: `evidence-draft-v1` (key facts, support) and
  `key-facts-amended-v1` for the 3 amended answers; support judged against the valid answer.
- Candidate pool (new, both models): union of question BM25 top-20, question BGE-M3 top-20 (as
  in the original draft, current corpus) and **BM25 top-20 on the valid official answer text**:
  1,352 candidates (45 per question); each candidate records `found_by`. The original Luna pool
  (1,000) contained 62 of the 87 gold passages, the new pool 84.
- Luna (`gpt-6-luna` 2026-09-22): reasoning none, temperature 0, seed 42 (as the original
  draft). Astra (`gpt-6.2-astra` 2026-11-17): reasoning medium, seed 42, no temperature (cannot
  be turned off), so not fully repeatable.
- Drafts: `data/annotations/pilot_evidence_draft_luna_pool2.jsonl`,
  `data/annotations/pilot_evidence_draft_astra.jsonl`; original Luna draft untouched.
- Fact matching: `gpt-6.2-sol`, reasoning medium, prompt `fact-match-v1`
  (`results/draft_compare/fact_match_*.jsonl`). Marija's check file:
  `data/annotations/draft_compare_fact_match_check.md` (20 random matchings + 7 questions where
  Luna and Astra differ). Not yet checked.
- Summary: `results/draft_compare/summary.json`.

## Table

| Measure | Luna | Astra |
| --- | --- | --- |
| Facts: gold facts hit (all 30 questions) | 95/98 | 80/98 (2 questions without facts: malformed JSON) |
| Facts: gold facts hit (28 questions where both have facts) | 88/91 | 80/91 |
| Facts: extra (no gold match, not from the old answer; 28 questions) | 5 | 8 |
| Facts: proposed in total (28 questions) | 93 | 90 |
| Facts from the old (amended) answer (3 amended questions: 1.4, 4.2, 5.28) | 0 | 0 |
| Evidence: recall upper bound (gold among candidates) | 84/87 (0.966) | 84/87 (0.966) |
| Evidence: proposed (full + partial) | 389 | 286 |
| Evidence: precision (full + partial) | 0.216 | 0.290 |
| Evidence: recall (full + partial) | 0.966 (84/87) | 0.954 (83/87) |
| Evidence: proposed as full support | 3 | 10 |
| Evidence: precision / recall (full only) | 0.667 / 0.023 | 0.800 / 0.092 |
| Gold passages proposed that only the answer-text search found | 21 | 21 |
| Cost per question: facts (USD) | 0.00014 | 0.0125 |
| Cost per question: candidate rating (USD, ~45 candidates) | 0.0051 | 0.408 |
| Time per question: sum of call durations (s) | 76 | 121 |
| Time per question: wall clock, 2 parallel calls (s) | – (939/1,382 from cache) | 61 |
| Full set (1,348 questions): facts (USD) | 0.19 | 16.92 |
| Full set: candidate rating (USD) | 6.82 | 549.87 |
| Full set: total (USD) | 7.01 | 566.79 |

**Combination** (Astra extracts facts, Luna rates candidates), full set: facts 16.92 +
candidates 6.82 = **23.73 USD**.

Definitions: a gold fact is "hit" if at least one draft fact is matched to it by Sol. Evidence
proposed = candidate rated full or partial support. Precision is against Marija's gold passages,
which are capped and do not include every passage that partly supports an answer, so it is a
lower bound for both models. Recall is out of all 87 gold passages; the upper bound is 84/87
because 3 gold passages are in no search's top 20 (they were found by free search).

## Caveats (read before comparing)
- **Luna has an advantage on facts**: 93 of 98 gold facts originate from Luna's draft, and 62 of
  87 gold passages were found among Luna's original candidates. Luna's facts in the new run are
  the same cached calls as the original draft (identical facts).
- **Astra returned malformed JSON for 2 of 30 fact calls** (4.21, 5.108: a missing opening
  quote), so it has no facts there. This is reported as is (no repair); the 28-question rows
  compare both models on the same questions.
- Matching is done by Sol, from the same model family as Astra; check the matchings before using
  the fact numbers.
- Old-answer facts: only 3 pilot answers were amended; 0 facts from the superseded answer for both
  models (the amended prompt tells the model to drop them), so the pilot cannot separate the
  models on this point.
- Prices are provisional (`configs/azure.yaml`: Luna 0.10/0.50, Astra 8/40 USD per 1M tokens,
  to check in Azure Cost Management). Full-set estimates scale the pilot mean per question
  (45 candidates) to 1,348 questions; the Tranzicija calls may have a different number of
  candidates per question.
- Time: Luna's wall time is not comparable (939 of 1,382 calls were cache hits from November);
  call seconds are the durations of the original calls.
- The original Luna draft (old pool, 1,000 candidates) for reference: evidence recall 0.713
  (62/87 were in its pool), precision 0.222.

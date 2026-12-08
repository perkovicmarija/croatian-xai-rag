# Pilot: reviewed annotations, retrieval against gold, pilot run (8 Dec 2026)

## 1. Reviewed annotations

- **Review**: M.P. reviewed all 30 pilot questions in the review app (`docs/review_app.md`). The
  decisions are in `data/annotations/pilot_review_decisions.jsonl`.
- **Final annotations**: `data/annotations/pilot_evidence.jsonl` (`reviewed-evidence-v2`), built
  by `scripts/pilot/finalize_review.py`. Statistics come from `scripts/pilot/review_stats.py`
  (`results/pilot/review_stats.json`).

| | Count |
| --- | --- |
| Draft key facts (Luna) | 102 |
| kept as correct / fixed / dropped | 93 / 2 / 7 |
| added by the annotator | 3 (one multi-line field split into 2 facts, 2.36) |
| Final key facts | 98 |
| by corpus support: supported / unsupported / contradicted | 77 / 20 / 1 (after the note rule, 8 Dec; first list: 83 / 14 / 1) |
| Gold passages | 87 (median 2.5 per question; max 8, 2.36) |
| Questions without any evidence | 1 (1.4: the answer states a rule that is not in the documents) |
| Gold passages that the draft rated full / partial support | 2 / 60 |
| Gold passages that were **not** among the draft candidates | 25 (21 from the answer-text suggestions, 4 from search) |

- **The draft judge was too strict**: Luna rated only 2 of the final gold passages as full
  support.
- **Question-based candidate retrieval missed many gold passages**: 25 of 87 gold passages
  (29 %) were not among the top-20 BM25 and top-20 BGE-M3 candidates. Most of them were found
  through BM25 with the official answer as the query.
- **One passage is gold for many questions**: `npoo_ki_uzp_amend2#0200`, the authority's
  standard sentence that it cannot give a prior opinion, is gold for 8 questions.

**Rules added (decisions 8 Dec 2026)**:
- Each key fact has `corpus_support`. Completeness is scored only on supported facts, and the
  others are tracked as knowledge outside the corpus.
- 5.138 is a natural document-error case. Its S0 and S5 are reported apart from the pooled
  metrics.
- S1 removes the gold passages and their near-duplicates.

The natural cases are listed in `docs/natural_cases.md`.

Agreement between M.P.'s list of unsupported facts and her review notes (the notes mention more
than the list):

| Question | Note says | In the list |
| --- | --- | --- |
| 4.2 | the ISO part is not in the documents (fact 2) | no |
| 4.17 | the application-form fields are not in the corpus (facts 1–2) | no |
| 5.99 | natural persons and the 50 % threshold come from GBER / de minimis (facts 2, 4) | no |
| 3.77 | transport costs are ineligible only by omission (fact 2) | no |

These are open for M.P.

## 2. Retrieval against the reviewed gold

> **Superseded numbers.** This table is from the corpus **before** the 8 Dec rebuild (P1 + P3).
> The numbers of record (rebuilt corpus, plus the reranker and HyDE) are in
> `thesis/notes/pilot_report.md` §3. Changes: R@5 for BM25 lemma 0.387 → 0.404 and BM25 surface
> 0.369 → 0.376; RRF R@5 is unchanged at 0.429.

`scripts/pilot/retrieval_eval.py` gives `results/retrieval/pilot_recall.json`.
- 29 questions; 1.4 has no gold.
- Search is restricted to `valid_doc_ids`.

| Method | R@1 | R@3 | R@5 | R@10 | R@20 | hit@5 | MRR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BM25, surface tokens | 0.156 | 0.309 | 0.369 | 0.428 | 0.525 | 0.586 | 0.508 |
| BM25, CLASSLA lemmas | 0.161 | 0.332 | 0.387 | 0.468 | 0.523 | 0.621 | 0.551 |
| BGE-M3 | 0.109 | 0.319 | 0.339 | 0.497 | 0.592 | 0.586 | 0.470 |
| **RRF (lemma BM25 + BGE-M3), main** | **0.172** | **0.358** | **0.429** | 0.493 | **0.604** | **0.690** | **0.594** |
| RRF (surface BM25 + BGE-M3) | 0.170 | 0.362 | 0.413 | 0.493 | 0.601 | 0.690 | 0.578 |
| RRF + bge-reranker-v2-m3 (top-20) | 0.118 | 0.307 | 0.336 | 0.473 | 0.604 | 0.621 | 0.476 |

- **The draft numbers were optimistic.** Against the reviewed gold, recall@5 drops sharply
  (draft-based capped recall@5 of RRF was 0.737; reviewed: 0.432). For 9 of 29 questions no gold
  passage is in the top 5.
- **Main method and reranker**: RRF stays the main method. The reranker hurts and stays off.
- **Lemmatisation helps BM25** (R@5 0.369 → 0.387, MRR 0.508 → 0.551). This is the morphology
  ablation proposed in `docs/decisions.md` P2.
- **Paper limitation**: question-based retrieval often misses the passage that the official
  answer paraphrases (5.102). The gap between the question's wording and the documents' wording
  is a real failure mode.

## 3. Pilot run

See `thesis/notes/pilot_report.md` (run `pilot-v1-c2`). `pilot-v1` (before the rebuild) was the
chain check: `results/pilot/pilot-v1/RUN_NOTE.md`.

(Added after the run.)

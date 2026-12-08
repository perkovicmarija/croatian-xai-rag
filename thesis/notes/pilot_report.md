# Pilot report (KI, 30 questions), December 2026

**Status**: results of record are from run `pilot-v1-c2`, on the corpus rebuilt on 8 Dec 2026.
Run `pilot-v1`, on the corpus of 18 Nov 2026, served only as a check that the whole chain runs.
Numbers come from the scripts named in each section. Nothing here touches the validation or test
splits: all pilot questions are from train.

## 1. Data

### Corpus and evaluation set

Three NPOO calls. The corpus contains all documentation versions with validity dates. The
evaluation set contains every official question with its official answer.

| | KI (pilot) | Tranzicija 2022 | Tranzicija 2024 | Total |
| --- | --- | --- | --- | --- |
| Documents (all versions) | 32 | 33 | 67 | 132 |
| Passages | 2,299 | 2,393 | 4,284 | 8,976 |
| Official questions | 320 | 622 | 406 | 1,348 |
| Answers amended later | 5 | 9 | 13 | 27 |
| Answers citing only external acts | 6 | 62 | 36 | 104 |
| Split train / validation / test | 193 / 64 / 63 | 371 / 123 / 128 | 243 / 82 / 81 | |

- **Documents by type**: 50 forms, 46 annexes, 25 notices, 8 guidelines (UzP) and 3 call pages.
- **Passages**: the median passage has 48 words.
- **Withdrawn answers**: 3 (Tranzicija 2024), kept and flagged.
- **Splits**: by topic, frozen on 18 Nov 2026 (`data/splits/splits.json`).
- **Version of the documentation**: every question is answered against the documents valid on
  the date of its valid answer (`valid_doc_ids`). For an amended answer, that is the date of the
  latest amendment.
- **Reconstructed KI documents**: the KI documents valid before 11 May 2022 are no longer
  published. They are reconstructed from the 2nd amendment's strike/highlight markup
  (`amend1_reconstructed`).

Corpus rebuild of 8 Dec 2026 (`docs/decisions.md`):
- The call pages lost their dynamic fields. They were saved after closure, so the status
  "ZATVOREN", the Q&A count and the current file names leaked into earlier dates (P1).
- 326 Glossary passages had the first Glossary row glued on as a header; this is fixed (P3).
- Pilot gold passage ids were mapped to the new ids: all 87 map (78 unchanged, 9 by text
  similarity, all checked).
- `eval.jsonl` is byte-identical and the split is unchanged.

### Pilot questions

- **Selection**: 30 KI train questions, frozen 18 Nov 2026 (`data/splits/pilot.json`).
  - 5 natural cases chosen on purpose: 1.4, 4.2 and 5.28 (answers amended later), 5.87
    (outdated citation) and 5.153 (call suspended).
  - 25 random (seed 42), one per topic, proportional to the categories.
- **Natural cases found during the review**: listed in `docs/natural_cases.md`.

## 2. Annotation

1. **Draft**: `gpt-6-luna` (reasoning off, temperature 0, seed 42) extracted key facts from the
   official answer. It also rated 1,000 candidate passages (top 20 BM25 + top 20 BGE-M3 per
   question, from the valid documents) as full, partial or no support.
2. **Review**: M.P. reviewed every question in the review app (`docs/review_app.md`).
   - She confirmed, fixed, dropped or added facts.
   - She ticked gold passages among the candidates, among BM25 suggestions that use the answer
     text as the query, or through a free BM25 search.
   - She labelled each fact's support in the corpus.
3. **Output**: `data/annotations/pilot_evidence.jsonl`, statistics from
   `scripts/pilot/review_stats.py`.

| | Count |
| --- | --- |
| Draft key facts | 102 |
| kept / fixed / dropped / added | 93 / 2 / 7 / 3 |
| Final key facts | 98 |
| supported / unsupported / contradicted by the corpus | 77 / 20 / 1 |
| Gold passages | 87 (median 2.5 per question, max 8) |
| Questions with no evidence in the corpus | 1 (1.4) |
| Gold passages rated by the draft as full / partial support | 2 / 60 |
| Gold passages **not among the 1,000 candidates** | 25 (21 found via the answer text, 4 by search) |

What the annotation shows:
- **The LLM draft is not ground truth.**
  - It rated only 2 gold passages as full support.
  - Its key facts included pointers ("see Annex 6"); 7 facts were dropped.
  - For amended answers it extracted facts from the superseded answer, and this was fixed.
- **Question wording does not find the answer.** 29 % of the gold passages were outside the top
  20 of both retrievers for the question, but were found with the answer text.
- **About a fifth of the facts are not in the corpus** (20 unsupported, 1 contradicted). They come
  from:
  - the eNPOO application form and user guide;
  - EU regulations (GBER, de minimis);
  - Excel cell validation in the forms;
  - rules inferred from omission (3.77, tagged `derived_from_omission`).

  Scoring therefore uses only the supported facts. Knowledge outside the corpus is reported apart
  (decision 8 Dec 2026).
- **5.138 is a natural document error.** Annex 3 says AOP 125; the official answer corrects it to
  AOP 127. Its S0/S5 are reported apart.

## 3. Retrieval against the reviewed gold

- **Method**: `scripts/pilot/retrieval_eval.py` (`results/retrieval/pilot_recall.json`) on the
  rebuilt corpus. 29 questions (1.4 has no gold); search only in `valid_doc_ids`.
- **Methods**:
  - RRF (k = 60) fuses CLASSLA-lemma BM25 and BGE-M3;
  - the reranker is `bge-reranker-v2-m3` on the RRF top 20.

| Method | R@1 | R@3 | R@5 | R@10 | R@20 | hit@5 | MRR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BM25, surface tokens | 0.156 | 0.309 | 0.376 | 0.428 | 0.534 | 0.621 | 0.509 |
| BM25, CLASSLA lemmas | 0.161 | 0.332 | 0.404 | 0.475 | 0.532 | 0.655 | 0.551 |
| BGE-M3 | 0.126 | 0.319 | 0.345 | 0.497 | 0.592 | 0.586 | 0.487 |
| **RRF (lemma BM25 + BGE-M3)** | **0.172** | 0.358 | **0.429** | **0.512** | 0.604 | **0.690** | **0.594** |
| RRF (surface BM25 + BGE-M3) | 0.170 | 0.369 | 0.420 | 0.493 | 0.610 | 0.690 | 0.584 |
| RRF + reranker | RERANK_ROW |

- **Hybrid**: RRF is the best single choice. Fusion helps at every k, and the dense model alone
  is weakest at small k.
- **Lemmatisation** helps BM25 (R@5 0.376 → 0.404, MRR 0.509 → 0.551), because Croatian
  inflection breaks surface matching. For example, "izmjena Poziva" does not match "izmjenu" or
  "izmjene" (5.102).
- **The ceiling is low.** For 9 of 29 questions, no gold passage is in the top 5. Even at k = 20,
  recall is 0.60.
- **Draft vs reviewed gold**: against the LLM draft gold, capped recall@5 of RRF was 0.737;
  against the reviewed gold it is 0.432. Evaluating retrieval with LLM-judged relevance would have
  overstated it.

## 4. Pilot run

PILOT_SECTION

## 5. Examples

EXAMPLES_SECTION

## 6. Limitations

LIMITATIONS_SECTION

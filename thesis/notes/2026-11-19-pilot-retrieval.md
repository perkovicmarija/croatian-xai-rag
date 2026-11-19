# 2026-11-19: Pilot retrieval (lemmatised BM25 + BGE-M3 + RRF, reranker)

## Setup
- Lemmas: CLASSLA 1.1.0, Croatian standard model (hr500k), tokenize + POS + lemma, all 9,006
  passages and 1,348 questions; CPU job 1883501 (16 CPUs, 1,021 s); `results/lemmas/classla-hr/`.
  BM25 (k1 1.5, b 0.75) over lemmas of content words (function words by UPOS dropped, numbers kept),
  IDF over the question's valid passages (`valid_doc_ids`).
- Dense: BGE-M3 (revision 5617a9f), cosine. Fusion: RRF k = 60. Reranker: bge-reranker-v2-m3 over
  the RRF top-20 (CPU job 1883502, 600 pairs, 487 s).
- Code: `croer.retrieval.{lemmatize,hybrid,rerank}`; evaluation `scripts/pilot/retrieval_eval.py`;
  result `results/retrieval/pilot_recall_draft.json`.

## Results (PROVISIONAL: gold = Luna draft, full or partial support; 28 of 30 questions have any)

| Method | recall@5 | recall@5 capped | hit@5 | MRR | unjudged in top-5 |
| --- | --- | --- | --- | --- | --- |
| BM25 raw | 0.352 | 0.602 | 0.964 | 0.828 | 0 |
| BM25 lemmas | 0.387 | 0.635 | 1.000 | 0.861 | 23 |
| BGE-M3 | 0.384 | 0.640 | 1.000 | 0.867 | 0 |
| **RRF (lemmas + BGE-M3)** | **0.450** | **0.737** | 1.000 | **0.929** | 4 |
| RRF (raw + BGE-M3) | 0.412 | 0.670 | 1.000 | 0.917 | 1 |
| RRF + reranker | 0.433 | 0.683 | 1.000 | 0.839 | 9 |

recall@5 capped = hits / min(5, |gold|). The judged pool is the union of raw BM25 and BGE-M3 top-20,
so methods that find other passages (lemma BM25, reranker) are penalised by unjudged passages;
the ranking must be rechecked on the reviewed gold.

## Decisions
- Main retrieval: RRF over lemmatised BM25 and BGE-M3, top-5 within valid documents.
- Reranker off for now (no gain on the draft gold); recheck after review.
- Lemmatisation helps BM25 (capped 0.602 → 0.635) and, more clearly, the fusion (0.670 → 0.737),
  consistent with Dokić et al. (2026) on the importance of Croatian-aware retrieval.

# topic2026soil: Topić, Bagić Babac, Mornar (2026)

Information 17(9), 859, 2026 (supervisor's group). PDF in
`docs/literature/Topic_BagicBabac_Mornar_2026_Information_17_859.pdf`. Template for paper
structure and statistics.

## What they do
Systematic comparison of RAG pipeline choices (chunking, retrieval, reranking, generator) on
domain documents.

## Data
326 QA pairs in three groups (140 / 101 / 85); 75 (23%) checked by one reviewer.

## Method
Unstructured (hi_res), ChromaDB; text-embedding-3-small/large, all-MiniLM-L6-v2; dense, BM25,
hybrid RRF, MMR, cross-encoder reranker; GPT-4o-mini, Llama 3.1 8B, Qwen 2.5 7B, Gemma 3n E4B,
Kimi-K2.6 (temperature 0, 5 chunks). Metrics: Recall@k, MRR, NDCG@5, ROUGE, token F1, BERTScore,
NLI faithfulness (DeBERTa-MNLI), answer relevance; rule-based error breakdown. Statistics:
Kruskal–Wallis, paired Wilcoxon with rank-biserial effect size, bootstrap 95% CI, Pareto
(quality vs cost/latency).

## Main results (from the PDF)
- Semantic chunking best: recall@5 0.852 (3-small).
- Hybrid RRF recall@5 0.957 / 0.960 / 0.647 by group.
- Reranker worse (MRR 0.707 on the general corpus).
- Llama 3.1 8B best balance of quality, speed, cost and openness.
- Abstention is prompted but not measured separately.

## How we differ
We measure abstention and reliability under controlled bad evidence; Croatian official data with
versions; XAI features and attribution.

## What we can adopt
Paper structure, the statistics toolkit (Wilcoxon + rank-biserial, bootstrap CI, Kruskal–Wallis),
the rule-based error breakdown, and Pareto plots of quality against cost.

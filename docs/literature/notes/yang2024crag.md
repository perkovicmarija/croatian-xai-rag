# yang2024crag: CRAG: Comprehensive RAG Benchmark

Yang et al., NeurIPS 37 Datasets and Benchmarks (2024), DOI 10.52202/079017-0335, pp. 10470–10490.
PDF read.

## What they do
Large factual QA benchmark for RAG with web pages and mock KG APIs, including fast-changing facts.

## Data
4,409 QA pairs, 5 domains, 8 question categories; static to real-time facts.

## Method
Scoring: perfect 1, acceptable 0.5, missing (abstain) 0, incorrect (hallucinated) −1;
"truthfulness" = mean score. Automatic evaluation with LLM judges validated against humans.

## Main results (from the PDF)
- LLM-only accuracy at most 34%; straightforward RAG 44%; industry RAG systems answer 63% of
  questions without hallucination.
- GPT-4 Turbo LLM-only: accuracy 33.5, hallucination 13.5, missing 53.0, truthfulness 20.0.
- Accuracy on static facts 54% vs real-time facts 10%.
- Automatic evaluation F1: 94.7% (ChatGPT), 98.9% (Llama 3).

## How we differ
English, synthetic temporal dynamics; no explanation analysis; we evaluate abstention decisions
over dated official documents.

## What we can adopt
- The truthfulness score (1 / 0 / −1) as our headline answer/abstain metric, which rewards
  abstaining over hallucinating.
- Validate our LLM judge against human labels and report F1, as CRAG does.

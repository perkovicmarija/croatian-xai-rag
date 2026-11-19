# kirichenko2025abstentionbench: AbstentionBench: Reasoning LLMs Fail on Unanswerable Questions

Kirichenko, Ibrahim et al., NeurIPS 38 Datasets and Benchmarks (2025), pp. 190800–190850,
DOI 10.52202/085713-5729; arXiv 2506.09038. PDF read.

## What they do
Holistic abstention benchmark: unknown answers, underspecification, false premises, subjective
questions, stale (outdated) data.

## Data
20 datasets, more than 35k unanswerable questions; new variants GSM8K-Abstain, GPQA-Abstain,
MMLU-Abstain (underspecified context).

## Method
20 frontier LLMs (open/closed, instruction-tuned vs reasoning). Abstention judged by Llama 3.1 8B
Instruct with a custom system prompt (yes/no); judge accuracy 88% on a hand-annotated sample of
GPT-4o and Llama 3.1 70B responses. Main metric: abstention recall.

## Main results (from the PDF)
- Abstention is unsolved; model scale has almost no effect.
- Reasoning fine-tuning degrades abstention by 24% on average, even in math and science.
- A carefully written system prompt helps, but reliable abstention needs reasoning about evidence.

## How we differ
They test parametric (no-retrieval) abstention; we test abstention driven by retrieved evidence
quality, with official ground truth on when abstention is correct.

## What we can adopt
- Abstention recall/precision as metrics; validate the abstention judge on a hand-labelled sample
  and report its accuracy.
- Argument for explicit evidence features instead of relying on model self-abstention; test
  Qwen3.5 thinking off vs on only if time allows.

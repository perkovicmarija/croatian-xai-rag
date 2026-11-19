# ouyang2025hoh: HoH: A Dynamic Benchmark for Evaluating the Impact of Outdated Information on RAG

Ouyang et al., ACL 2025 (Long Papers). PDF read.

## What they do
Measure how outdated documents in the retrieved context hurt RAG, using a benchmark built
automatically from Wikipedia revision history.

## Data
96,124 QA pairs and 219,463 documents.

## Method
Pairs of current vs outdated evidence; scoring: perfect 1, missing 0, harmful (follows outdated
info) −1; vary the number of outdated passages and distractors.

## Main results (from the PDF)
- Outdated information lowers performance by at least 20%.
- One outdated passage (Llama-70B): perfect answers drop by more than 10%, harmful answers rise
  by up to 11%, overall score drops by more than 24%.
- Six ordinary distractors change results by less than 1%: outdated passages, not noise, cause the
  damage.

## How we differ
Wikipedia revisions in English vs official amendments with legal validity dates in Croatian;
we add an explicit temporal-validity feature (`t`) and test explanations on outdated evidence.

## What we can adopt
- Separate "harmful" answers (following the outdated version) from plain errors: our S3 metric.
- Compare outdated passages vs distractors with the same count (S3 vs S5) to show the effect is
  temporal, not noise.

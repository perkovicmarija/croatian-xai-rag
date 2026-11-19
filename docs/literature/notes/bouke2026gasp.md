# bouke2026gasp: Sentence-Level Context Sensitivity as a Training-Free Detector of Unsupported Content (GASP)

Bouke, arXiv 2607.04223 (v1 titled GASP; v2 of 5 Oct 2026 is a major revision and retitle).
Numbers below are from the v2 PDF. Preprint, not peer reviewed.

## What they do
Detect unsupported sentences in RAG output without training: a sentence that is grounded should
become much less likely when its context is removed.

## Data
RAGTruth, TofuEval, RAGBench.

## Method
Per-sentence likelihood under three conditions: full context, no context, and leave-one-chunk-out;
the differences are context-sensitivity scores. Small scorer model (1.5B). Compared with trained
verifiers and LLM judges.

## Main results (from the PDF)
- Per-sentence scoring improves AUC by 0.033–0.071 over response-level scoring.
- RAGTruth AUC 0.717–0.745 for the training-free score; a trained classifier reaches 0.773.
- About 1/47 of the compute of an LLM judge.
- Weak on short QA answers (little text to score).

## How we differ
We use document-level attribution as one feature of an answer/abstain decision and test whether
it adds anything beyond sufficiency, NLI and temporal checks; GASP is a detector of unsupported
content, not an abstention policy, and is English-only.

## What we can adopt
- The full / no-context / leave-one-out likelihood triple is cheap and maps directly onto our
  LOO attribution (`a`) and parametric-reliance signal; compute it once per question with vLLM
  log-probs.
- Report AUC per sentence and per answer; note the short-answer weakness (many NPOO answers are
  short: check).

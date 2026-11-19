# goswami2025haltrag: HALT-RAG

Goswami, arXiv 2509.07475 (2025). Preprint. PDF read.

## What they do
Hallucination detection for RAG outputs with a calibrated ensemble of NLI models and lexical
features, plus an abstention option for low-confidence cases; task-adaptable.

## Data
HaluEval (summarisation, QA, dialogue).

## Method
Two frozen NLI models + lexical features → calibrated meta-classifier; 5-fold out-of-fold
training/calibration; abstain when the calibrated probability is uncertain.

## Main results (from the PDF)
F1 on HaluEval: summarisation 0.7756, QA 0.9786, dialogue 0.7391.

## How we differ
They detect hallucinated outputs; we decide before/after generation whether to answer, from
explicit evidence features (including temporal validity and attribution), and evaluate under
controlled evidence scenarios in Croatian.

## What we can adopt
- Frozen NLI + calibrated meta-classifier with out-of-fold calibration: the template for our
  XES-RAG combiner (features z → calibrated probability → threshold on validation).
- Report calibration (ECE / reliability plots) alongside F1.

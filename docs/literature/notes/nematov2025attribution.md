# nematov2025attribution: Source Attribution in Retrieval-Augmented Generation

Nematov et al., CCIS (2026), pp. 317–332, DOI 10.1007/978-3-032-19099-4_23; arXiv 2507.04480.
PDF read.

## What they do
Compare approximations of Shapley-value document attribution in RAG against exact Shapley.

## Data / models
Natural Questions and BioASQ; Qwen 3B, Mistral 7B, Llama 8B; small numbers of retrieved
documents so that exact Shapley is computable.

## Method
Exact Shapley vs TMC-Shapley, Beta-Shapley, Kernel SHAP, ContextCite and leave-one-out; sample
budgets 32, 64, 100; agreement measured with Pearson, Kendall τ and Precision@k against exact
Shapley.

## Main results (from the PDF)
Kernel SHAP approximates exact Shapley well at small budgets; LOO is cheap but less aligned.
Exact table values: [CITATION NEEDED: copy from the table if cited; the extracted table text is
ambiguous].

## How we differ
They evaluate attribution fidelity on English QA; we ask whether attribution helps the
answer/abstain decision and how stable it is under contradictory/outdated evidence.

## What we can adopt
- Their protocol: exact Shapley as reference when k ≤ ~8 passages, Kernel SHAP / ContextCite with
  32–64 samples as approximations, agreement via Kendall τ and Precision@k.

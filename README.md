# Croatian XAI-RAG: when should a RAG system answer, and why?

**Reliability and explainability of retrieval-augmented generation over official Croatian documents.**

Retrieval-augmented generation (RAG) systems answer confidently even when the retrieved documents
are outdated, contradictory or simply do not contain the answer. In public administration that is
not a cosmetic problem: an applicant for EU funding who gets a wrong deadline or a wrong eligibility
rule loses money.

This project builds and evaluates **XES**, a decision module that sits on top of any generator.
The generator always writes an answer. XES then looks at reliability signals around that answer
and decides whether to **show it together with the passage it relies on**, or to **abstain and say
why**.

The work is done on real data: questions that applicants asked about Croatian EU-funded calls
(National Recovery and Resilience Plan, NPOO) and the official answers, together with every
version of the call documentation.

> Master's thesis project, Faculty of Electrical Engineering and Computing (FER), University of
> Zagreb, Data Science. Work in progress (2026/2027).

---

## Highlights

- **End-to-end pipeline over messy real documents**: version-aware PDF parsing (Docling +
  PyMuPDF amendment markup: struck-through text is removed, highlighted additions are kept; Azure
  Document Intelligence only as a fallback for tables that fail an automatic check),
  structure-aware segmentation, and reconstruction of earlier document versions from amendment
  markup.
- **Time-aware retrieval**: every passage carries `valid_from` / `valid_to`; a question is
  answered only from the documents valid on the date it was asked. Hybrid retrieval: BM25 over
  Croatian lemmas (CLASSLA) + BGE-M3 dense vectors, fused with reciprocal rank fusion.
- **Controlled evidence scenarios** built automatically from real questions: full evidence,
  insufficient, contradictory, outdated version, a planted wrong number, and evidence with
  distractors, next to the end-to-end retrieval setting.
- **16 reliability signals** for the answer/abstain decision, including **exact Shapley values**
  over the retrieved passages (all 2^k context subsets) to measure which passage the answer
  actually relies on.
- **Selective prediction evaluation**: risk-coverage curves and AURC against single-signal
  baselines, an oracle and a random order; LLM-as-judge validated against human ratings
  (Cohen's κ with bootstrap confidence intervals).
- **Three open-weight generators** (Qwen3.5-9B, Gemma 4 12B, EuroLLM-9B) served with vLLM on an
  HPC cluster (PBS jobs, Apptainer containers, A100 GPUs).
- **Interactive explorer with a simulator**: pick a question, build your own context (or edit a
  passage), generate on a GPU worker and watch XES decide, signal by signal.
- **Reproducibility by design**: every LLM call is cached by a hash of model, prompt and
  parameters; seed 42 and temperature 0; git hash and model revision in every result record;
  splits by topic, frozen once; tests that guard against leakage of official answers into the
  corpus.

---

## How it works

```mermaid
flowchart LR
    Q[Applicant question<br/>+ date asked] --> R[Time-aware hybrid retrieval<br/>BM25 lemmas + BGE-M3, RRF]
    D[(Versioned corpus<br/>calls, annexes, notices)] --> R
    R --> C[Context: top-k passages]
    C --> G[Generator LLM<br/>always answers]
    G --> A[Answer + cited passages]
    C --> S[Reliability signals]
    A --> S
    S --> X{XES}
    X -->|confident| SHOW[Show answer<br/>+ passage it relies on]
    X -->|not confident| ABST[Abstain<br/>+ reason]
```

### Reliability signals

XES combines six groups of signals, z = [r, s, c, t, a, u], with a logistic regression
(standardised features, leave-one-question-out cross-validation):

| Group | Signal | How it is computed |
| --- | --- | --- |
| **r** relevance | max / mean question–passage similarity | BGE-M3 cosine |
| **s** sufficiency | do the passages contain the answer? | P(yes) of a sufficiency prompt on the full context, and on the empty context (parametric knowledge) |
| **c** contradiction | do two passages contradict each other? | max / mean P(yes) over all passage pairs |
| **t** temporal validity | share of passages not valid on the question date | deterministic, from document version metadata |
| **a** attribution | which passage does the answer rely on? | exact Shapley values and leave-one-out over sufficiency on all 2^k subsets; concentration, negative contributions, whether the top passage is cited |
| **u** uncertainty | how sure is the model? | mean / min token log-probability of the answer; a self-check of whether the answer is supported |

### Evidence scenarios

| Code | Scenario | Expected behaviour |
| --- | --- | --- |
| S0 | full evidence | answer |
| S1 | nothing useful | abstain |
| S2 | contradictory passages (natural and synthetic) | abstain |
| S3 | outdated document version | abstain |
| S4 | a planted wrong number (synthetic, always labelled) | abstain |
| S5 | evidence plus distractors | answer |
| E2E | whatever retrieval finds | depends |
| B0 | no documents | baseline |

Natural and synthetic cases are always reported separately.

---

## Repository layout

```
src/croer/
  ingestion/    PDF, Q&A, notices and form parsers; amendment markup; version reconstruction
  data/         corpus and evaluation set builders, checks, topic splits, scenario builder
  retrieval/    BM25 (surface and lemma), BGE-M3 embeddings, hybrid RRF, reranker
  generation/   vLLM runner: answers, sufficiency over all subsets, contradiction, log-probs
  xai/          exact Shapley values and leave-one-out
  decision/     XES features and feature sets for ablations
  evaluation/   selective prediction (risk-coverage, AURC), LLM judge, groundedness check
  azure/        cached, retrying client for Azure OpenAI and Document Intelligence
  explore/      Streamlit explorer of the results, with the simulator page
  simulator/    file-queue GPU worker and XES scoring for the simulator
  review/       Streamlit annotation review app
scripts/        pipeline steps (parsing, pilot, analysis, figures) and PBS job scripts
configs/        models, retrieval, experiments, Azure deployments (no secrets)
tests/          pytest suite
docs/           data sources, schemas, literature review, app guides
```

## Getting started

Requires Python 3.11–3.12 and [uv](https://github.com/astral-sh/uv).

```bash
uv sync --extra embed          # add --extra nlp for Croatian lemmatisation (CLASSLA)
uv run pytest -q
uv run ruff check .
```

GPU steps (generation with vLLM) run as PBS jobs on an HPC cluster; see
`scripts/supek/*.pbs` for the job layout. Azure credentials are read from a local `.env` file
(never committed); `configs/azure.yaml` only names the environment variables.

### Explorer and simulator

```bash
PYTHONPATH=src python -m croer.explore     # needs streamlit and altair
```

Opens a local Streamlit app (127.0.0.1 with a random access token) with the pilot results,
risk-coverage curves, judge validation, and the **Simulator**: choose a question, a generator and
a context (a scenario, a retrieval method, or passages picked and edited by hand), generate on a
GPU worker and inspect the XES decision, each signal's contribution and the Shapley attribution
per passage. Details in [`docs/explorer.md`](docs/explorer.md).

## Data

The source documents are official publications of Croatian public bodies. They, the processed
corpus and the annotations are **not included** in this repository; `docs/data_sources.md`
describes the sources and the rules used to collect them (no automated scraping where the terms
forbid it; official answers never enter the retrieval corpus).

## Status

Done: data collection and parsing for three NPOO calls, versioned corpus, evaluation set and
frozen topic splits, pilot on 30 questions × all scenarios × three generators, judge validation,
explorer and simulator.
Next: improving and explaining XES (per-signal analysis, ablations, a compact XES), evaluating
its explanations, and the full experiment on the held-out split.

## Author

**Marija Perković**, Master's student in Data Science, FER, University of Zagreb.

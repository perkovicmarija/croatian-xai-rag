# hitl2026embedding: Hitl, Bagić Babac, Mornar (2026)

Data Technologies and Applications 60(3–4), 578–596, 2026 (supervisor's group).
**Paywalled; only the abstract was read. Ask the supervisor for the PDF.**

## What they do (abstract)
Compare combinations of embedding models and generators in a RAG pipeline; compare "grounded" and
"abstention" prompts.

## Data / method (abstract)
SQuAD and HotpotQA; Llama-3-8B-Instruct, Mistral-7B-Instruct-v0.3, Gemma-2-9B-It.

## Main results (abstract)
- Retrieval quality is the main driver of end-to-end quality; best setting all-mpnet-base-v2,
  chunk 256/64 tokens, top-1 (Recall@1 0.938).
- Mistral answers correctly less often but abstains more; abstention is described as a separate
  operating point.
Further numbers: [CITATION NEEDED: full text].

## How we differ
English benchmark QA vs Croatian official Q&A; abstention there is a prompt choice, for us it is a
decision from explicit evidence features evaluated under S0–S5.

## What we can adopt
Framing abstention as an operating point (coverage vs accuracy); continuity with the supervisor's
line of work in the introduction.

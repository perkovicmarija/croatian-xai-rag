# joren2025sufficient: Sufficient Context: A New Lens on Retrieval Augmented Generation Systems

Joren et al., ICLR 2025. PDF read in full.

## What they do
Separate RAG errors caused by *insufficient context* from errors made *despite sufficient
context*. Define "sufficient context" (the context contains enough information to give a definite
answer), build an automatic rater for it, analyse model behaviour per class, and use the label
for selective generation (answer or abstain).

## Data
Existing QA sets: FreshQA, Musique, HotpotQA (main analysis); the autorater is validated on 115
hand-labelled instances drawn from PopQA, FreshQA, Natural Questions and EntityQuestions.

## Method
- Sufficient-context autorater: Gemini 1.5 Pro with one example (1-shot); compared with FLAMe and
  an NLI model (TRUE-NLI).
- Selective generation: logistic regression over the sufficient-context label plus a
  self-rated confidence (P(True) / P(Correct); 20 samples, 5 queries), threshold traded against
  coverage.

## Main results (from the PDF)
- Autorater: Gemini 1.5 Pro 1-shot F1 0.935, accuracy 0.930; FLAMe F1 0.892; TRUE-NLI F1 0.818.
- Even with insufficient context, state-of-the-art LLMs answer correctly 35–62% of the time
  (parametric knowledge, partial clues); they hallucinate more than they abstain.
- Musique: 55.4% of instances have insufficient context.
- Adding the sufficiency signal to confidence improves the share of correct answers among answered
  ones by 2–10% (Gemini, GPT, Gemma); more than 10% for Gemma 27B on HotpotQA in the high-accuracy
  region; more than 5% for Gemini 1.5 Pro near 70% coverage.

## How we differ
- Croatian official Q&A, not English open-domain QA; real document versions with dates.
- Their decision uses sufficiency + confidence; our z adds contradiction, temporal validity and
  attribution (C2), and we ask whether attribution adds anything beyond sufficiency (C3).
- Their insufficiency is natural only; we also build controlled scenarios S0–S5.

## What we can adopt
- The sufficiency definition and autorater prompt shape (our feature `s`), validated on a
  hand-labelled sample, reported with F1 against human labels.
- Selective-generation evaluation: accuracy among answered vs coverage curves; logistic regression
  as the simplest combiner (our baseline for XES-RAG).
- Analysis split "correct / hallucinated / abstained" by sufficient vs insufficient context.

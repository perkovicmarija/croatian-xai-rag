# chen2024rgb: Benchmarking Large Language Models in Retrieval-Augmented Generation (RGB)

Chen et al., AAAI 38(16), 17754–17762 (2024), DOI 10.1609/aaai.v38i16.29728. PDF read.

## What they do
Test four abilities needed for RAG: noise robustness, negative rejection, information
integration, counterfactual robustness.

## Data
English and Chinese news questions: 600 base questions, plus 200 for information integration and
200 for counterfactual robustness; 6 LLMs.

## Method
Vary the share of noisy documents (0–0.8); negative rejection = only noisy documents given;
counterfactual = documents with factual errors, models warned about possible errors.
Counterfactual metrics: accuracy, Acc_doc, error detection rate (ED, ED*), error correction rate
(CR).

## Main results (from the PDF)
- Noise: ChatGPT (EN) accuracy 96.33 at noise 0 → 76.00 at noise 0.8; large drop above 80%.
- Negative rejection: at most 45% (EN) and 43.33% (ZH).
- Information integration: at most 60% (EN) / 67% (ZH), dropping to 43% / 55% with noise.
- Counterfactual (Table 7): ChatGPT-zh Acc 91, Acc_doc 17, ED 1, ED* 3, CR 33.33; ChatGPT-en Acc 89,
  Acc_doc 9, ED 8, ED* 7, CR 57.14; models rarely detect errors in documents.

## How we differ
Synthetic/news setting, no document versions or temporal validity, no explanation analysis; we
use official answers and real amendments.

## What we can adopt
The four-ability framing maps onto our scenarios (S5 distractors ≈ noise, S1 ≈ negative
rejection, S4 misleading ≈ counterfactual); report rejection rate and error detection rate
separately.

# dokic2026croatian: Croatian accounting RAG benchmark

Dokić, Martinović, Zupan, Radman-Funarić, Applied Sciences 16(21), 10901, 2026. PDF read in full.
Data on Hugging Face (mariozupan/rrif), code on GitHub (kristian1971/RRIF_multiLLM).

## What they do
Measure whether RAG makes LLMs reliable on Croatian accounting knowledge (chart of accounts).

## Data
1,060 template questions from RRiF's chart of accounts for entrepreneurs (2025), 522 accounts:
530 "name → account number" and 530 "number → description". Corpus A (English) and corpus B
(Croatian, 2,462 entries).

## Method
22 open models (0.8B–122B; Qwen3.5, Llama 3.x, Gemma 3, Phi-4, distilled DeepSeek-R1) via Ollama
(Q4_K_M), temperature 0; ChromaDB, top-5; 116,600 queries. Outcomes: correct / wrong but existing
/ fabricated / abstention / invalid. Statistics: exact McNemar, TOST equivalence (2-point margin),
bootstrap, Holm correction.

## Main results (from the PDF)
- Without RAG accuracy 0–0.8%; with RAG (corpus A) 18 of 22 models reach 94.9–96.2%.
- Croatian corpus B: nomic embedding 11.9–40.6%, multilingual qwen3-embedding 0.6B 27.5–87.5%;
  for Croatian the embedding matters more than the LLM.
- Fabrication drops from 33.6% (no RAG) to below 0.3%.
- Abstention with weak retrieval: 17.7% of answers.
- Simple non-LLM baselines beat all models on corpus A and 10 of 22 on corpus B.

## How we differ
- **Closest Croatian work.** One fixed document version (no outdated rules), template questions,
  no deliberately unanswerable questions, no source attribution, no human evaluation; we have
  official questions, dated versions, outdated/contradictory/insufficient cases, attribution and
  a human-checked sample.

## What we can adopt
- Outcome categories (especially "wrong but existing" vs "fabricated") for our error analysis.
- Statistics: exact McNemar for paired model comparisons, TOST for equivalence claims, Holm.
- Evidence that the embedding choice dominates in Croatian: justifies BGE-M3 + BM25 hybrid and an
  embedding ablation.

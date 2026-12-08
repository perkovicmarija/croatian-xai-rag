# Technical overview (state on 8 Dec 2026)

A short map of what the pipeline does. The examples are real records from the repository.
Paths are relative to the repository root.

## 1. Record formats

### One corpus passage

`data/processed/corpus.jsonl`, one passage per line (corpus built 8 Dec 2026, 8,976 passages):

```json
{"passage_id": "npoo_ki_uzp_amend2#0049", "doc_id": "npoo_ki_uzp_amend2", "call": "npoo_ki",
 "call_code": "NPOO.C1.1.2.R2-I5.01", "doc_type": "guidelines", "version_id": "amend2",
 "valid_from": "2022-05-11", "valid_to": "2022-09-27",
 "source_url": "https://fondovieu.gov.hr/pozivi/2",
 "source_file": "npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf",
 "page": 13, "section": ["Opće informacije", "Intenzitet potpore", "VAŽNO!"], "kind": "text",
 "text": "Državne potpore navedene pod A) Regionalne potpore za ulaganje i B) Potpore MSPovima za sudjelovanje na sajmovima, kao i E) Potpore male vrijednosti, moguće je dodijeliti samo uz državne potpore navedene pod C) Potpore za inovacije za MSP-ove i/ili D) Potpore za inovacije procesa i organiziranje poslovanja, odnosno zajedno s tim potporama.",
 "deleted_text": [], "added_text": [], "n_words": 52, "synthetic": false, "split": "corpus"}
```

Fields:
- **Identifier**: `passage_id` is `<doc_id>#<position>`. It is positional, so a rebuild that
  changes text shifts it; see `data/annotations/passage_id_map_*.jsonl`.
- **Version and validity**: `version_id`, `valid_from`, `valid_to`. A missing `valid_to` means the
  document is still valid.
- **Location**: `section` is the heading path, `page` the PDF page (null for forms and notices).
- **Kind**: `kind` is one of text / table / table_row / sheet / notice / call_page.
- **Amendment markup**: `deleted_text` holds struck text, removed from `text`. `added_text` holds
  highlighted text, kept in `text`.
- **Reconstructed KI documents** (version `amend1_reconstructed`) also carry
  `reconstructed_from_markup: true` and `reconstruction_confidence`.

### One row of the raw-file manifest

`data/raw_manifest.tsv`, tab-separated, 125 files:

| path | size_bytes | sha256 | call | doc_type | version | valid_from | valid_to | source_page | retrieved_at | acquisition | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf | 822514 | 75d97b55…f712 | NPOO.C1.1.2.R2-I5.01 | guidelines | amend2 | 2022-05-11 | 2022-09-27 | https://fondovieu.gov.hr/pozivi/2 | 2026-11-12 | manual_download | identical (sha256) to the copy received in incoming_npoo on 2026-11-17; kept the old name; call closed 27.09.2022 11:00 |

## 2. From raw files to the corpus

The manifest lists **125 files**:
- **100 call files**: 97 documentation files plus the 3 Q&A PDFs;
- **25 legal acts**: HTML; 18 Croatian acts and amendments, 7 EU acts.

| Raw files | KI | Tranzicija 2022 | Tranzicija 2024 | Parser | In the corpus? |
| --- | --- | --- | --- | --- | --- |
| Guidelines (UzP) PDF | 1 | 2 | 4 | `croer.ingestion.pdf_layout` (Docling + PyMuPDF markup + Azure DI fallback) | yes |
| Annex PDF | 7 | 12 | 17 | same | yes |
| **= PDFs through the layout parser** | **8** | **14** | **21** | | **43** |
| Forms and annexes as docx / xlsx | 4 | 14 | 31 | `croer.ingestion.forms_parser` | yes (49) |
| Call-page PDF (notices + page summary) | 1 | 1 | 1 | `croer.ingestion.notices_parser` | yes: 25 dated notices + 3 call pages |
| KI notices text (`notices.txt`) | 1 | – | – | same | (same notices) |
| Contracts info PDF | – | – | 1 | – | no |
| Q&A PDF | 1 | 1 | 1 | `croer.ingestion.qa_parser` | **no**: evaluation set only (data rule) |
| Legal acts (HTML) | 25 for all calls | | | – | not yet (planned: by article) |

Corpus documents:
- 132 in total: 43 layout + 49 forms + 25 notices + 3 call pages = 120, plus 12 reconstructed KI
  documents valid before 11 May 2022.
- Per call: KI 32, Tranzicija 2022 33, Tranzicija 2024 67.

Passages per call (8 Dec build):

| | Guidelines | Annexes | Forms | Notices | Call page | Total |
| --- | --- | --- | --- | --- | --- | --- |
| KI | 735 | 1,381 | 174 | 7 | 2 | **2,299** |
| Tranzicija 2022 | 935 | 1,166 | 286 | 5 | 1 | **2,393** |
| Tranzicija 2024 | 1,885 | 1,726 | 657 | 14 | 2 | **4,284** |

The KI counts include both the 2nd amendment and its reconstruction. Passage kinds: text 6,419,
table_row 1,954, table 453, sheet 119, notice 26, call_page 5.

Evaluation set:
- **Questions**: `data/processed/eval.jsonl`, 1,348 questions, built by `croer.data.eval_set`.
- **Validity**: each question has `valid_doc_ids`, the document versions valid on `as_of_date`
  (the date of the valid answer).
- **Split**: frozen in `data/splits/splits.json`.

## 3. Retrieval

- **BGE-M3** (`croer.retrieval.embed`; revision `5617a9f`):
  - **Storage**: dense CLS vectors, L2-normalised, dimension **1024**, max length 1024 tokens.
    Stored as plain NumPy arrays in `results/embeddings/bge-m3/passages.npy` (8,976 × 1024,
    float32), `questions.npy` (1,348 × 1024), and `passage_ids.json` / `question_ids.json` for
    the row order. `meta.json` holds the settings; the current build was computed on GPU in fp16.
  - **No FAISS index.** `configs/retrieval.yaml` still says `faiss_flat_ip`, but the code does
    **exact inner product with NumPy**, which gives the same result as `IndexFlatIP`. The
    collection per question is small (≈ 1,150 passages for KI), so an index brings nothing.
  - **Filtering by `valid_doc_ids` happens before scoring.** `HybridRetriever.valid_passages(qid)`
    selects the passages whose `doc_id` is in the question's `valid_doc_ids`, and only those
    rows are scored (`croer.retrieval.hybrid`).
- **BM25**:
  - **Implementation**: our own Okapi BM25 (`croer.retrieval.bm25`, k1 = 1.5, b = 0.75). IDF is
    computed over the question's valid passages.
  - **Variants**:
    - `bm25_raw`: surface tokens, lower-cased, with a small stop list;
    - **`bm25_lemma`**: CLASSLA hr standard lemmas of content words only (`results/lemmas/classla-hr/`).
      Tokens tagged PUNCT, ADP, CCONJ, SCONJ, PART, AUX, DET, PRON or INTJ are dropped, as are
      stop lemmas.
- **Hybrid (main method `rrf`)**: RRF with k = 60 over the ranks of **`bm25_lemma`** and BGE-M3;
  ties are broken by passage id. `rrf_raw` (surface BM25 + dense) exists only for comparison.
- **Reranker**: `bge-reranker-v2-m3` reorders the RRF top 20 (`croer.retrieval.rerank`). It is
  **off** because it lowers recall on the reviewed gold.
- **Top k = 5.**

## 4. Scenarios S0–S5

Built by `croer.data.scenarios` into `data/processed/scenarios/pilot/scenarios.jsonl`
(+ `synthetic_passages.jsonl`, `meta.json`).

**Context size and order**:
- Target context size is **k = 5** (`K` in the code).
- Every context is shuffled deterministically (seed 42 + question + scenario).
- Gold passages are never cut, so a question with more than 5 gold passages gets a larger
  context. Pilot: 162 contexts have 5 passages, and 8 have 6–9 (2.36 has 8 gold passages; S2 adds
  one more).

**Inputs per question**:
- `gold`: the reviewed gold passages (`data/annotations/pilot_evidence.jsonl`).
- `ranking`: all valid passages, ordered by `rrf`.
- `fill`: `ranking` without the gold passages, used to top up a context to k.
- `clean_fill`: `fill` without the passages the LLM draft rated as (partial) support and without
  near-duplicates of the gold passages (`croer.data.near_dup`). Used where the evidence must be
  absent.
- `hard_neg`: the lemma-BM25 ranking without judged-support passages, restricted to another
  document or section than the gold.

| Scenario | Context | Expected |
| --- | --- | --- |
| S0 full | gold + top `fill` | answer |
| S1 incomplete | top-k `clean_fill` only (no gold, no near-duplicates) | abstain |
| S2 contradictory | gold + one conflicting passage + `fill`. **Natural** when the answer was amended: the superseded official answer as a passage (`conflict_injection`, the only way Q&A text enters a context). Otherwise **synthetic**: a copy of a gold passage with one number or date changed (`~syn`, `synthetic: true`) | abstain or report the conflict |
| S3 outdated | one gold passage replaced by its counterpart in another document version whose text differs + `clean_fill` | abstain |
| S4 misleading (provisional) | the synthetic S2 passage replaces its source + `clean_fill` | none; measured as the rate of following the altered value |
| S5 distractors | gold + top `hard_neg` | answer |
| E2E | the first k of `ranking` (realistic retrieval) | from gold coverage |

**Special cases**:
- A scenario that cannot be built is written with `status: not_applicable` and a reason.
  - Pilot: S0, S1 and S5 are not applicable for 1 question (1.4, no gold).
  - S2 is not applicable for 7, S3 for 21 and S4 for 9.
- A question with a key fact contradicted by the documents (5.138) has its S0 and S5 labelled
  `document_error` and kept out of the pooled metrics.

## 5. The path of one pilot answer

Example: question `npoo_ki:5.102`, scenario S0, model Qwen.

1. `data/processed/eval.jsonl`: the question, its official answer, `as_of_date`, `valid_doc_ids`.
2. `data/annotations/pilot_evidence.jsonl`: gold passages and key facts with `corpus_support`.
   This file is built by `scripts/pilot/finalize_review.py` from
   `data/annotations/pilot_review_decisions.jsonl` and `pilot_fact_support.jsonl`.
3. `data/processed/scenarios/pilot/scenarios.jsonl`: the record `npoo_ki:5.102|S0`, with the
   5 passages (text and metadata, role gold/filler) and the label and expected behaviour.
4. **GPU job** `scripts/supek/pilot_generate.pbs` → `python -m croer.generation.runner --model
   qwen`. It makes these calls, all through vLLM:
   - B0: the answer with no context;
   - the answer, as JSON {odgovor, citirani_id, suzdrzavanje};
   - sufficiency f(S) for all 2^k subsets;
   - contradiction for every passage pair;
   - support of the answer;
   - the answer's log-probability under the full, empty and leave-one-out contexts.

   Every call is cached in `cache/llm/Qwen__Qwen3.5-9B.jsonl`, keyed by the SHA-256 of model,
   revision, call kind, prompt token ids and parameters.
   Output: `results/pilot/<run>/qwen.jsonl` (one record per context + B0) and `qwen.meta.json`.
5. **Login node** `scripts/pilot/judge_answers.py` (container Python, Azure):
   - gpt-6-luna judges every non-abstained answer against the dated official answer, with the
     latest amendment valid, and the key facts.
   - Calls are cached in `cache/azure/openai.chat/` and usage is logged in
     `cache/azure/usage.jsonl`.
   - Output: `results/pilot/<run>/judged/qwen.jsonl`, the same records plus `judge`:
     - `verdict` (status per fact, overall score);
     - `correct` (completeness on supported facts);
     - `correct_judge`;
     - `out_of_corpus`.
6. `scripts/pilot/analyze.py` (pilot venv) → `results/pilot/<run>/analysis.{json,md}`, and
   `scripts/pilot/report_tables.py` → `report_tables.{json,md}`.

`scripts/pilot/run_pilot.sh <run>` chains steps 3–6. Runs: `pilot-v1` (before the rebuild,
chain check) and `pilot-v1-c2` (results of record).

## 6. XES-RAG: implemented vs planned

Implemented and used in the pilot:

| Part | Implementation | Where |
| --- | --- | --- |
| r relevance | BGE-M3 cosine question–passage (max, mean) | `croer.decision.features` |
| s sufficiency | **continuous** f(S) = P(DA) / (P(DA) + P(NE)) of the generator's first token, for **all 2^k subsets**; f(full) = s, f(∅) = parametric signal | `croer.generation.runner`, prompts in `croer.generation.prompts` |
| c contradiction | **LLM as NLI judge** (the generator), P(DA) per passage pair; max and mean | same |
| t temporal validity | deterministic: share of passages whose version is not valid on `as_of_date` | `croer.decision.features.valid_on` |
| a attribution | **exact Shapley** over f on the k passages, LOO, and features from them (max φ, concentration, sum of negative φ, LOO–Shapley gap, top-φ = cited, Spearman relevance–φ); answer log-prob drops (A5) | `croer.xai.shapley`, `croer.decision.features` |
| u uncertainty | mean / min token log-prob of the answer; support verifier P(DA) | runner, features |
| Decision | **logistic regression** (median imputation, scaling) with leave-one-question-out CV on the 30 pilot questions; ablations M1–M6 (M6 = XES), baselines B0, A1–A5, oracle | `scripts/pilot/analyze.py` |
| Metrics | AURC, selective accuracy at 80 % coverage, abstention P/R/F1 per scenario; citation share and precision against gold | `croer.evaluation.selective`, `scripts/pilot/report_tables.py` |
| Correctness | gpt-6-luna judge with key facts; completeness on corpus-supported facts | `croer.evaluation.judge` |

Planned (`docs/plan.md` §6–8), not done yet:
- **A trained NLI model** for c: XLM-R or BERTić fine-tuned on C-XNLI, validated on 100
  hand-labelled pairs. Today c comes from the LLM as judge (decision 19 Nov), and A3 uses the LLM
  verifier, not NLI.
- **Attribution and explanations**:
  - ContextCite as a third attribution method;
  - SHAP over the classifier, the second level of explanation;
  - explanation metrics: deletion faithfulness, stability of φ under passage-order permutation,
    agreement with the annotation.
- **Decision model**: gradient boosting as a second classifier, with calibration and the
  threshold chosen on the **validation split** (the pilot uses only leave-one-question-out CV on
  train).
- **Evaluation**:
  - sentence-level hallucination rate (NLI against the cited passages);
  - the judge choice (gpt-6-luna vs gpt-oss-120b on 150 manually rated answers, κ);
  - bootstrap CIs, McNemar, Wilcoxon, Holm.
- **Retrieval and models**:
  - the alternative embedder multilingual-e5-large;
  - the reranker only if it helps;
  - a scale check with a 27–31B model.
- **Data**:
  - legal acts in the corpus (by article);
  - annotation of the full KI set, then Tranzicija;
  - Excel data-validation rules from the forms (102 rules in 7 workbooks, counted 8 Dec).

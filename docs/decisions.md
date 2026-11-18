# Decision log and open questions

## Decisions

| Date | Decision | Reason |
| --- | --- | --- |
| 16 Nov 2026 | ~~Main domain: Croatian legislation from Narodne novine with hand-made questions~~ (superseded 17 Nov) | Supervisor's plan |
| 17 Nov 2026 | **Primary dataset: official Q&A of the NPOO call "Komercijalizacija inovacija"** (about 320 questions, 319 already parsed); **second dataset: Tax Administration opinions** over tax laws from Narodne novine (later phase) (second set superseded the same day, see below) | Supervisor: any data is fine, but questions must be official, not hand-made. Natural outdated/contradictory/insufficient cases with official answers; parsing already done |
| 17 Nov 2026 | Merge the old repository `croatian-rag-reliability` into `croatian-xai-rag`; the old one stays as an archive | One repository with Supek setup, plan and the existing parsers |
| 16 Nov 2026 | Position the work as a benchmark + controlled hypothesis test, not as a "new method" | Sufficient Context, HALT-RAG and GASP already do similar things in English; the closest Croatian work (Dokić et al. 2026) lacks outdated/unanswerable cases and attribution |
| 16 Nov 2026 | Vector store: FAISS `IndexFlatIP` (exact search) | Supervisor left LLM and vector DB choice open; exact search is deterministic |
| 16 Nov 2026 | At least 2–3 LLMs from different families, not one | Conclusions must hold across models; biggest effect on acceptance |
| 17 Nov 2026 | Models: Qwen3.5-9B, Gemma 4 12B-it, EuroLLM-9B-Instruct-2512 (replacing Qwen3-14B / Gemma 3 / EuroLLM-9B) | Newer generations; all three fit one A100 40 GB in bf16; same-size comparison |
| 17 Nov 2026 | vLLM pinned to v0.32.0-cu129 | Supek driver 565; v0.33+ needs CUDA 13 and driver 580+ |
| 17 Nov 2026 | Disable torchcodec on Supek with a Python shim (`scripts/supek/shims/torchcodec`, passed via `PYTHONPATH` in every PBS script) instead of changing the image | The cu129 image ships a CUDA 13 torchcodec that makes `import vllm` crash with OSError on driver 565; we need text only, and the container must not be modified (CLAUDE.md rule 4) |
| 17 Nov 2026 | Embedder BGE-M3 (main), multilingual-e5-large (comparison); reranker bge-reranker-v2-m3 only if it improves recall@5 in the pilot | Topić et al. 2026: cross-encoder weaker on specialised text |
| 17 Nov 2026 | The supervisor chooses the journal | She is the corresponding author; the choice does not change the experiments |
| 17 Nov 2026 | Repository content in English | Paper and code will be read internationally |
| 17 Nov 2026 | **KI = pilot; Tranzicija 2022 + 2024 = second main set** (NPOO.C1.1.1.R4-I1.01, 622 Q&A; NPOO.C1.1.1.R4-I1.02, 406 Q&A). The role of the Tax Administration opinions is open (see open questions) | Same document family and parser as KI (feasibility: 622/622 and 402/406 parsed, all dated), and a **version chain across amendments and notices** (`docs/call_timelines.md`) that gives natural outdated cases |
| 17 Nov 2026 | **All three models (Qwen3.5-9B, Gemma 4 12B-it, EuroLLM-9B-Instruct-2512) run in the pilot; the main model is chosen after the pilot, by accuracy and calibration on the pilot questions** | Decide on Croatian evidence, not on general benchmarks; calibration matters because the abstention decision uses model scores |
| 17 Nov 2026 | **External legal acts are not added to the corpus for the pilot.** Every question gets `external_refs` (cited EU acts, Croatian laws, decrees, ordinances) and `external_only` (cites only external acts); **pilot questions are drawn only from KI, among questions with `external_only = false`** (314 of 320) | Keeps the pilot inside the call documentation; external acts (mostly GBER, EU 651/2014) can be added later from EUR-Lex / Narodne novine if needed (counts in `docs/qa_document_dependencies.md`) |
| 17 Nov 2026 | **Only six external acts enter the corpus** (in force between 01.04.2022 and 30.06.2025, every version): EU, from EUR-Lex in Croatian: GBER 651/2014, de minimis 1407/2013 and 2023/2831; Croatia, from Narodne novine (ELI/API, not zakon.hr): Zakon o gradnji, Pravilnik o jednostavnim i drugim građevinama i radovima, Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije, Pravilnik o energetskom pregledu za velika poduzeća. Every Croatian amendment is a separate dated document. All other cited acts stay labelled external (`external_refs`). Raw files go to `data/raw/legal/` with manifest rows (sha256, source, valid_from, valid_to); download only after Marija confirms the version table | The most cited acts in the Q&A (GBER alone in 198 questions); keeps the corpus small and every version dated, so outdated cases stay checkable. Answers are not corrected: "2021/4476" stays as written, with a note that it is probably 2021/447 |
| 17 Nov 2026 | Gemma 4 12B-it served with `max_model_len` 4096 (other models 8192) | Prompts are 2–3k tokens; Gemma's KV cache allowed only 4.1 parallel 8k requests (job 1880174); at 4096: 8.19 (job 1880180) |
| 17 Nov 2026 | **Four changes of external acts between Tranzicija 2022 and 2024 are natural version conflicts:** GBER amended by 2023/1315 (01.07.2023); Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije NN 96/23 (31.08.2023); Pravilnik o jednostavnim i drugim građevinama i radovima NN 155/23 (30.12.2023); de minimis 1407/2013 → 2023/2831 (01.01.2024). Details in `docs/call_timelines.md` | The same question gets a different correct answer in the two calls because the law changed in between; these are official texts with dates, not synthetic edits |
| 17 Nov 2026 | **Corrigenda are a separate change type** (`change_type = corrigendum`), not amendments: a corrigendum corrects the published text ab initio (e.g. GBER C5, 17.05.2023, Croatian translation of Art. 17(4) "jedan od" → "sve" uvjete) | Legally the corrected rule applied from the start, but the published Croatian text said otherwise until 17.05.2023; mixing it with amendments would give a wrong valid_from |
| 17 Nov 2026 | Legal acts downloaded (25 files in `data/raw/legal/`): GBER 3 consolidated versions + HR corrigendum C5 (not in the 2021 version); 1407/2013 2 versions; 2023/2831 as the original act (the HR consolidated version is not on EUR-Lex; never amended); 18 NN acts, each a separate dated document. Croatian amendments are **not** merged into consolidated versions until after the pilot | Polite scripted download (`scripts/data/download_legal.py`); merging needs care and is not needed for the pilot |
| 17 Nov 2026 | **Document validity rule (raw manifest):** every file published in an amendment package is valid from the date of that amendment, also when the notice does not list it as changed (note "reissued, not listed as changed"), because every notice says the previous documentation stops being valid that day. `valid_to` = date of the next amendment, or the call closure (KI 27.09.2022; Tranzicija 2022 19.12.2022; Tranzicija 2024 30.06.2025). Tranzicija 2022 originals: valid from 01.07.2022 per the call page (the original UzP states no date). Tranzicija 2024 original Obrazac 4: the 06.06.2024 version (file metadata), not the 12.06.2024 correction | Validity must come from official evidence; this removes all 27 date TODOs without guessing |
| 17 Nov 2026 | **The train/validation/test splits are frozen from now on; the pilot uses train questions only** | Avoid tuning on validation/test (CLAUDE.md rule 5). Status 17 Nov: no split file exists yet (`data/splits/` is empty), so the first split generated with `croer.data.splits.split_by_group` (seed 42, by `topic_id`) is committed once and never regenerated |
| 17 Nov 2026 | **Azure resources: resource group `rg-croer`, region Sweden Central.** Azure OpenAI deployment `gpt-6-luna` (version 2026-09-22, Global Standard, 100K TPM) as a judge candidate; Document Intelligence (prebuilt-layout) for PDF parsing comparison. Secrets only in `.env` (git-ignored, chmod 600); every call through `croer.azure` (disk cache keyed by model, version, prompt and parameters; retry with backoff; token and cost log `cache/azure/usage.jsonl`). Calls run from the login node (compute nodes have no internet, job 1880193) | EU region; caching keeps every judge call reproducible and never billed twice (CLAUDE.md rule 6) |
| 17 Nov 2026 | **Judge candidates: `gpt-6-luna` (Azure) and `gpt-oss-120b` (open-weight). The final judge is chosen on 150 manually rated examples** (agreement with the manual ratings) | An open-weight judge keeps the evaluation reproducible without a commercial API; the choice rests on Croatian evidence, not on general benchmarks. Luna accepts `seed` and, only with `reasoning_effort="none"`, `temperature=0` and `logprobs` (probe, `thesis/notes/2026-11-17-azure-setup.md`) |
| 17 Nov 2026 | Forms (`.docx`, `.xlsx`) are read directly with python-docx and openpyxl (`croer.ingestion.forms_parser`), not through PDF parsers or Azure | The files are structured already; direct reading is exact and keeps amendment markup (highlight, strikethrough) |
| 18 Nov 2026 | **PDF parsing: Docling is the main parser** (text, structure, tables); **PyMuPDF is the layer for amendment markup** (struck-through and yellow text, matched to Docling blocks by coordinates); **Azure DI only as a fallback** for a table that fails the automatic check (shape against the PDF's ruled grid, word coverage, text order in each cell), used only when Azure's table passes the same check; every use is logged. Valid text per document version: struck text removed (`deleted_text`), highlighted text kept (`added_text`). Heading levels from chapter numbering, not fonts (`croer.ingestion.pdf_layout`) | Marija's decision after the comparison (`thesis/notes/2026-11-17-parsing-comparison.md`): **amendment markup is content** (struck "2023." changes the rule; Docling and Azure print it as valid text); Azure makes **OCR errors** where a line crosses text ("BASHODI", "AMORTIZACIIA") and scrambled a cell's line order on the check page; Docling tables were correct on 3 of 4 hard pages and runs locally |
| 18 Nov 2026 | `gpt-6-luna` provisional prices 0.10 USD input / 0.50 USD output per 1M tokens (OpenAI price list); to be checked in Azure Cost Management. Document Intelligence price stays null | Marija; cost reporting needs a number, marked provisional in `configs/azure.yaml` |
| 18 Nov 2026 | `uv.lock` is maintained on Supek with uv 0.13.9 (lockfile revision 5) | Marija does not use the laptop for this project |
| 18 Nov 2026 | **`gpt-6-luna` is not fully repeatable** with `seed=42`, `temperature=0`, `reasoning_effort="none"`: 4 of 5 identical outputs, the 5th differs from the 54th character on (`results/azure_probe/judge_repeatability.json`). Judge calls are therefore cached and the cached answer is the result of record; judge agreement should be reported on cached outputs | Measured; reproducibility comes from the cache, not from the API |
| 18 Nov 2026 | **Tables failing both parsers: take the milder failure** (shape > word recall > order inside one cell; tie → Docling). **Azure tables take their cell text from the PDF text layer** (PyMuPDF characters inside each cell box; Azure's OCR text kept as `ocr_text`) | Marija: the shape of a table matters more than one cell's order; OCR errors must not enter the corpus |
| 18 Nov 2026 | **Manual table fixes only for priority tables** (all KI tables with real errors, then the most-cited by Q&A answers), in `data/annotations/table_fixes/` (one file per table: PDF sha256, page, `method = "prepisano sa slike"`, empty `verified_by` until Marija checks), applied by the pipeline like `qa_manual_fixes`. 12 fixes on 18 Nov | Manual work where it matters for the pilot and for cited evidence |
| 18 Nov 2026 | False alarms of the table check are **not** reduced for now | Marija |
| 18 Nov 2026 | **Table headers**: glossary-like tables have no header (rows "term: definition"); a table continued from the previous page inherits the header of the page where it starts; its first rows count as header only if they repeat it; continuation rows (also after a repeated header, also over sub-rows) are appended to the previous page's last row. Manual fixes state `header_rows` | Marija's review of the fixes (KI UzP p. 56, Tranzicija 2024 UzP corr p. 47, KI Prilog 5 p. 29) |
| 18 Nov 2026 | **Corpus passages**: tables up to ~300 words as one passage, larger ones by row with column labels; blocks under ~30 words merged with the next block of the same section; retrieval for a question searches only the documents valid on its `as_of_date` (`valid_doc_ids`); other versions only for S3. Legal acts not included yet | Marija, approved plan with changes |
| 18 Nov 2026 | **Split frozen** (`data/splits/splits.json`): KI alone (stratified by category), Tranzicija 2022 + 2024 together (stratified by call and category) after merging similar topics across the two calls (3 merges at the review threshold 0.60; none reaches 0.90) | Marija: similar questions of the two Tranzicija calls must not fall into different splits |
| 18 Nov 2026 | **Pilot selection rule**: at most 5 of 30 questions chosen on purpose as natural amendment cases (labelled), the rest at random (seed 42); the list is shown to Marija before freezing | Marija |

## Open questions for the supervisor

1. **Workshop before the journal?** Two options:
   - EACL 2027 **Student Research Workshop**: student first author (master's students eligible),
     can be **non-archival** (the paper can later go to any venue except another SRW), grants for
     registration and possibly travel. Submission **15 Dec 2026**, notification 5 Jan 2027,
     camera-ready 19 Jan 2027.
   - **SlavicNLP 2027** (with EACL, Athens): archival (ACL Anthology). Submission **9 Jan 2027**,
     notification 23 Jan, camera-ready 30 Jan, workshop 9–14 Mar 2027.
   - An archival paper cannot be resubmitted as the same paper to ACL/EMNLP; a substantially
     extended journal version is common (check the journal's policy).
2. **Definition of scenario S4** (only the altered version, no original): the system cannot know the
   edit is false. Measure it as "sensitivity to a poisoned source", or merge it with S2?
3. **Journal and costs**: which journal; who pays the APC (MDPI Information about CHF 1,600),
   registration and travel to Athens.
4. **Public release of the benchmark** (Hugging Face): may the official NPOO Q&A and call documents
   (and later the tax opinions) be republished, or only IDs + scripts?
5. **Second annotator** for 20–25% of questions (Cohen's kappa): who?
6. **Winter term** (submission 12 Feb 2027) or summer term (25 Jun 2027)?
7. May the project folder `/lustre/group/NR-2026-10-022` be used for permanent storage?
8. **Thesis language and format**: English or Croatian, and which LaTeX template (FER template?).
9. **Role of Porezna uprava** (Tax Administration opinions): a second domain trained and evaluated
   like NPOO, or a held-out test domain used only once at the end?

## Candidate venues (indicative; verify before submitting)

| Venue | Notes |
| --- | --- |
| Information (MDPI) | Supervisor publishes there; fast (Topić et al.: received 7 Aug, published 4 Sep 2026); open access, APC about CHF 1,600 |
| Language Resources and Evaluation (Springer) | Best topical fit for a benchmark; median 36 days to first decision; IF 1.8 (2024) |
| Information Processing & Management (Elsevier) | IF 8.1 (2025), Q1; ambitious, if XES-RAG beats strong baselines |
| ACL / EMNLP 2027 (ACL Rolling Review) | Most prestigious in NLP; ACL 2027 in Kyoto, 17–22 Aug 2027 |

Submission is free everywhere. Costs come only after acceptance: workshop registration (student
workshop-only fees at past ACL events ranged from about USD 100 to 350) plus travel, and the APC for
open-access journals.

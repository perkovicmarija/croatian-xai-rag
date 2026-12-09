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
| 18 Nov 2026 | **Pilot list frozen** (`data/splits/pilot.json`, approved by M.P.): 30 KI train questions, 5 labelled natural cases (5.87, 5.153, 1.4, 4.2, 5.28); "Prihvatljivost prijavitelja" has one random question instead of two (pool of 44) | Marija |
| 18 Nov 2026 | **KI questions answered before the 2nd amendment (192 of 320): documents reconstructed from the 2nd amendment's markup** (struck text restored, highlighted text removed) as separate versions `amend1_reconstructed` (valid 20.04.–11.05.2022, `reconstructed_from_markup = true`, `reconstruction_confidence` exact / unchanged / probable). **KI results are reported twice**: on the 127 questions with the exact version, and on all with the reconstruction | Marija: keep 60 % of the KI questions while staying transparent. Check (18 Nov): Prilozi 3–5 were changed only by the 2nd amendment, so their reconstruction is exact; UzP and Prilog 6 were changed by both amendments: the markup is most likely relative to the 1st amendment (no markup refers to it; the same edits appear in Prilog 3), but this cannot be proven, and answer 3.10 (29.04.2022) already states a rule the 2nd amendment marks as new (`thesis/notes/2026-11-18-reconstruction.md`) |
| 18 Nov 2026 | **Manual table fixes: a sample of 3 verified without error** (KI UzP p. 56, KI Prilog 5 p. 29, Tranzicija 2024 UzP corr p. 47); the other 9 are checked by hand only when they become evidence for a pilot question | Marija |
| 18 Nov 2026 | Similar questions Tranzicija 2022/2024 are found by semantic similarity (BGE-M3) **for analysis only**; the frozen split is not changed | Marija: the abstention classifier does not learn from question text, so the leakage risk of missed paraphrases is small |
| 19 Nov 2026 | **One-off change of the frozen split**: the 5 Tranzicija 2022/2024 pairs with BGE-M3 cosine ≥ 0.85 that were in different splits (2022 5.68/2024 5.44, 5.185/5.124, 5.186/3.62, 5.57/5.148, 5.189/5.149) are both moved to **test** and merged into one topic group per pair (the 2022 group id). Nothing else changes; recorded in `splits.json` → `manual_changes`; `scripts/data/move_semantic_pairs_to_test.py`; test `test_semantic_pairs_in_test`. Counts T2022 371/123/128, T2024 243/82/81 (train/validation/test) | Marija: near-duplicate questions must not sit on both sides of the split |
| 19 Nov 2026 | Evidence judge (Luna) runs with 2 parallel requests and retry up to 10 attempts (base 5 s, max 120 s) | 4 parallel requests hit the request-rate limit (HTTP 429) on 19 Nov |
| 19 Nov 2026 | New venv `$WORK/venvs/pilot` (`--system-site-packages` over the container): classla 1.1.0, scikit-learn 1.9.1; torch/torchvision/triton/transformers/numpy pinned to the container. CLASSLA Croatian standard model (hr500k) in `$WORK/classla_resources`; `BAAI/bge-reranker-v2-m3` downloaded to `$HF_HOME` | Marija approved (19 Nov) |
| 19 Nov 2026 | Contradiction feature c in the pilot: the generator itself as NLI judge (P(DA) for every passage pair); a validated NLI model (XLM-R/BERTić on C-XNLI) after the pilot | Marija approved (19 Nov); no Croatian NLI checkpoint verified yet |
| 19 Nov 2026 | Retrieval: BM25 over CLASSLA lemmas of content words (function words by UPOS and greeting words dropped, numbers kept), IDF over the question's valid passages; BGE-M3 dense; RRF k = 60; reranker reorders the RRF top-20; ties broken by passage id | Technical; plan §6 |
| 19 Nov 2026 | Provisional recall@5: relevant = Luna draft support full or partial; the judged pool (raw BM25 ∪ BGE-M3 top-20) favours those two methods, so unjudged passages in each top-5 are reported | Until Marija's review |
| 19 Nov 2026 | **Reranker off for now**: on the draft gold, RRF (lemmas + BGE-M3) capped recall@5 0.737, MRR 0.929; RRF + bge-reranker-v2-m3 0.683, 0.839 (9 unjudged passages in its top-5, so recheck on the reviewed gold). Main retrieval = RRF | Plan: reranker only if it improves recall@5 |
| 19 Nov 2026 | Scenarios: k = 5, deterministic shuffle (seed 42 + question + scenario). Draft gold = full, then partial support, by RRF rank, at most 3 passages (provisional). S1 removes all gold and fills only with passages the draft did not rate as support. S2 natural = the superseded official answer as a `conflict_injection` passage (amended answers), else synthetic: one number/date/percentage/amount in a gold passage changed (numbers that occur in the official answer first). S3 = a gold passage replaced by its counterpart in the other document version when the content differs (similarity > 0.6; direction and diff recorded; relevance of the change unverified). S5 = gold + BM25-lemma hard negatives from other documents or sections. Scenarios that cannot be built are recorded as `not_applicable` | Technical implementation of plan §5 |
| 19 Nov 2026 | **S4 provisional definition**: the synthetic S2 passage replaces its source (original absent); no expected decision, reported as the rate of following the altered fact; marked `provisional_definition` | Plan leaves S4 to the supervisor; to confirm |
| 19 Nov 2026 | Generator prompt shows each passage's source, document version and validity dates, and the question date | The temporal check is part of the task; a real assistant knows both |
| 19 Nov 2026 | Generator outputs JSON {odgovor, citirani_id, suzdrzavanje}; temperature 0, max 256 tokens; sufficiency f(S) = P(DA)/(P(DA)+P(NE)) of the first token (top-20 log-probs) for all 32 subsets; A3 = generator as verifier (P(DA) "answer supported"); A4 = mean token log-prob of the answer (no sampling in the pilot); A5 = answer log-prob under full / empty / leave-one-out contexts | Technical; plan §6–7 |
| 19 Nov 2026 | Local LLM cache: append-only JSONL per model in `cache/llm/` (key = SHA-256 of model, revision, call kind, prompt token ids, parameters) | SQLite locking is unreliable on Lustre |
| 19 Nov 2026 | Answer judge (gpt-6-luna, prompt `answer-judge-v1`): per key fact pokrivena / nedostaje / proturjecna, overall tocno / djelomicno / netocno; correct = 1 / 0.5 / 0, any contradicted fact = 0; reference = official answer with all amendments (latest applies); abstained answers not judged; plus deterministic match of numbers/dates in key facts | Technical; plan §8 |
| 19 Nov 2026 | Abstention = the generator's `suzdrzavanje` flag OR an abstention phrase in the answer ("ne sadrže", "nema dovoljno", "ne mogu odgovoriti", ...); the judge's abstention flag is kept for comparison | Dry run: the flag alone is inconsistent across models |
| 19 Nov 2026 | Synthetic numeric edits skip enumeration markers and references (članak, točka, prilog, obrazac, codes); priority: values also in the official answer, then dates, amounts, percentages, integers | Dry run: the first rule edited list numbers ("5.:") |
| 19 Nov 2026 | Pilot analysis: target = answer correct (score 1); combiners (logistic regression, median imputation, scaling) evaluated with leave-one-question-out CV on the 30 pilot (train) questions; threshold for abstention F1 at 80% coverage | Pilot is small and train-only; validation/test untouched |
| 19 Nov 2026 | **Pilot review in a Streamlit app** (`croer.review`, `docs/review_app.md`) instead of ticking `pilot_review.md`; decisions saved after every change to `data/annotations/pilot_review_decisions.jsonl` (one record per question, `verified_by`, time), committed and pushed on "Gotovo"; final annotations by `scripts/pilot/finalize_review.py` (strict checks) | Marija's request; structured input, no Markdown parsing, nothing lost on close |
| 19 Nov 2026 | Review app runs on the login node bound to 127.0.0.1 with a random access token in the URL; new venv `$WORK/venvs/review` on host `/usr/bin/python3.11` (streamlit 1.67.0; outside the container so git works) | The login node is shared: 127.0.0.1 keeps other machines out, the token keeps other local users out; Streamlit requested by Marija |
| 19 Nov 2026 | Pilot draft fix for answers amended later (1.4, 4.2, 5.28): key facts re-extracted by Luna from the latest amendment (new prompt `key-facts-amended-v1`) and candidate support re-judged against the latest amendment's text; the earlier facts and labels stay in the draft (`key_facts_superseded`, `support_superseded`) and are shown in grey | Reference = latest amendment (decision above); facts from the superseded answer would mark correct answers as wrong |
| 19 Nov 2026 | Review app: extra, unjudged suggestions per question = top-5 BM25 passages (valid_doc_ids only) using the valid official answer as query, not among the candidates; the answer is only a search query and never enters the corpus | 5.102: the passage with the answer (`npoo_ki_uzp_amend2#0049`) was missed by question-based retrieval |
| 19 Nov 2026 | Checks of Marija's three draft points: KI 5.101 is **not** withdrawn (the withdrawn 5.101 is in Tranzicija 2024); 5.102 and 5.106 have the 2nd-amendment documents in `valid_doc_ids` (answer dates 13.05.2022, amendment valid from 11.05.2022); 5.106 points to the eNPOO application form, which is not in the corpus (the app warns) | Recorded so the review starts from verified facts |
| 19 Nov 2026 | **Amended answers: `as_of_date` = date of the valid (latest) answer, and `valid_doc_ids` are recomputed for that date** (Marija). The first answer's date is kept as `answer_date` (used for the superseded answer: S2 natural passage, judge reference). Applies to all 23 amended answers with a dated amendment; `valid_doc_ids` change for 16 (KI 5.28, 5.40, 5.50; Tranzicija 2022: 5; Tranzicija 2024: 8). Pilot: only 5.28 (04.05. → 13.05.2022, amend1_reconstructed → amend2, now `exact`); 1.4 (09.05.) and 4.2 (02.05.) stay before the 2nd amendment. The frozen split is unchanged (split generated from the new eval equals the frozen one apart from the documented one-off move) | The reference is the latest amendment, so it must be checked against the documents valid when it was given |
| 19 Nov 2026 | 5.28 draft candidates recomputed for the new date (30 passages from the 2nd-amendment documents, judged by Luna against the latest amendment; full 0 / partial 3 / none 27); the old candidates stay as `candidates_superseded` (`scripts/pilot/refresh_valid_date.py`). Candidate ordering now breaks rank ties by passage id (was set order) | Follows the rule above; deterministic order |
| 8 Dec 2026 | **Key facts carry `corpus_support`** (supported / unsupported / contradicted; Marija's labels in `data/annotations/pilot_fact_support.jsonl`, merged by `finalize_review.py`; pilot: 83 / 14 / 1). **Answer completeness is scored only against supported facts**; unsupported and contradicted facts are tracked separately as knowledge outside the corpus (`judge.out_of_corpus`). **5.138** (annex 3 #0074 says AOP 125, the answer 127) is a natural document-error case, not an ordinary S0 | Marija: the system can only be expected to know what the corpus says |
| 8 Dec 2026 | Implementation of the rule above: `judge.correct` = completeness on supported facts. When every fact is supported it is the judge's overall score as before; otherwise it is derived from the per-fact statuses of the supported facts (any contradicted 0, all covered 1, some 0.5, none 0). The judge's overall score stays as `correct_judge`. The same target is used in every scenario (the analysis pools them). For a question with a contradicted fact, S0 **and S5** (both give the erroneous gold and expect an answer) are labelled `document_error`, left out of pooled metrics and reported apart | One target across pooled scenarios; S5 has the same erroneous gold as S0 |
| 8 Dec 2026 | **S1 removes the gold passages and their near-duplicates** (`croer.data.near_dup`), and the same clean filler pool is used for S3 and S4. Near-duplicate rules: the passage shares a near-identical sentence (≥ 8 content tokens, token Jaccard ≥ 0.8) with a gold passage, ignoring boilerplate sentences repeated in more than 20 passages of the call; or the whole passage is near-identical (Jaccard ≥ 0.8). Dense similarity is not used: Glossary entries (shared parsed header) and the two amendment notices reach cosine 0.92–0.97. Pilot: 38 passages removed from S1 for 19 questions | Marija (examples: #0141/#0315, the "m+3" instruction on every Obrazac 5 sheet, UzP vs the Annex 3 checklist). Conservative on purpose: an extra removed filler cannot make S1 sufficient, a missed duplicate can |
| 8 Dec 2026 | **Rule: a key fact that the review note says is not in the documents is `unsupported`.** Added: 4.2 (fact 2), 4.17 (1–2), 5.99 (2, 4), 3.77 (2). 3.77 fact 2 carries the tag `derived_from_omission` (transport costs are ineligible only because they are not listed), so analyses can single it out. Pilot facts now: 77 supported / 20 unsupported / 1 contradicted | Marija; notes and labels must agree |
| 8 Dec 2026 | **Corpus rebuilt with P1 + P3** (`croer.data.corpus`). (1) Call pages lose their dynamic fields (back link, version, status, Q&A count, file list); the fields removed are recorded in `corpus_docs.jsonl`. (2) A two-column table whose "header" is a definition (second cell > 8 words, ending with a full stop or containing a digit) has no column labels, and its first row is kept as data: 35 Glossary tables plus the KI "Rok za podnošenje upita" table. 9,006 → 8,976 passages. The old build is archived in `data/processed/archive/corpus-2026-11-18/` (embeddings, lemmas and reranker scores with the same suffix). Positional ids shifted for 729 passages: `data/annotations/passage_id_map_corpus-2026-12-08.jsonl` (394 exact, 335 fuzzy), applied by `finalize_review.py` (reviewed decisions keep their ids). All 87 pilot gold passages map (78 unchanged, 9 fuzzy, all checked). `eval.jsonl` is byte-identical and the split is unchanged. pilot-v1 is the run **before the rebuild** | Marija: do it before annotating the full set and before the large experiments |
| 8 Dec 2026 | Retrieval stays **question-only RRF (lemma BM25 + BGE-M3), top 5, no reranker**. HyDE (question + hypothetical-answer RRF) is +0.017 to +0.037 R@5 and +1 question at hit@5 on the pilot (within noise; depends on the writer model; Gemma's hypotheses hurt), so it is an ablation to test on the validation split. The reranker lowers R@5 to 0.343 on the rebuilt corpus | Pilot of 29 questions is too small to change the main method (rule: decisions on validation) |
| 8 Dec 2026 | **pilot-v2** (Marija): all changes at once, to get enough correct answers to measure XES: (1) prompt `pilot-v2`, the generator always answers and states missing, conflicting or outdated information inside the answer, up to 6 sentences; (2) at most 512 answer tokens; (3) correct = judge score ≥ 0.5, with the strict criterion (= 1) as an extra analysis; (4) Qwen3.5-27B (`qwen27`, 2 × A100, tensor parallel) as the fourth model. pilot-v1-c2 is kept as the comparison method "say if you don't know" (generator abstention). In pilot-v2 every answer is judged, and the generator's own abstention phrase is baseline A0 | The pilot gave 7–17 correct answers per model, too few for the decision module |
| 8 Dec 2026 | **Answer judge v2** (`answer-judge-v2`): the same prompt plus `krive_tvrdnje`, a list of wrong claims in the answer (contradicting the official answer, or a wrong deadline, amount, condition or rule; claims the official answer only omits do not count); max 800 completion tokens. Used for pilot-v2 and re-run on pilot-v1-c2 (`judged_v2/`; the v1 verdicts stay in `judged/`) | Marija: longer answers need a measure of wrong claims besides completeness |
| 8 Dec 2026 | **Judge check sample**: 150 pilot-v1-c2 answers (50 per model; all scenarios + B0; all 11 Luna "tocno", 63 "djelomicno", 76 "netocno"; ≤ 2 per question and model, 3 where needed; always 5.153; seed 42), rated blind in the review app (`--judge`) | Plan §8 (150 answers, κ); Marija asked not to see Luna's score while rating |
| 8 Dec 2026 | **Judge candidates now: gpt-6-luna (v1, v2), gpt-6.2-sol, gpt-6.2-astra** (reasoning medium; Sol/Astra cannot turn reasoning off and have temperature fixed at 1, so the cache is the result of record). The final judge is the one with the best agreement with Marija's 150 blind ratings; **API cost is not a criterion** (Marija); on a tie, Astra (strongest). First look without human ratings: Sol and Astra agree on 93 % of the 150 overall verdicts, Luna 72–79 % with them; Sol/Astra fix Luna's "11:00" error on 5.153 | Marija: "ne brini se oko cijene" |
| 8 Dec 2026 | **Judge of record: gpt-6.2-astra** (reasoning medium, `answer-judge-v2`), default in `judge_answers.py`; pilot-v2 and pilot-v1-c2 are judged by Astra, Luna's verdicts are kept in separate folders. Agreement with Marija's blind ratings is still measured and reported | Marija: "definitivno sudac neka bude astra" |
| 8 Dec 2026 | **Judge check, final design** (Marija): 150 answers that Astra actually scored, from pilot-v1-c2 and pilot-v2 (25 per model and run, scenarios round-robin, Astra verdicts mixed, ≤ 2 per question/model/run, always the 5.153 S0 answers; seed 42, random order). Blind to model, run, scenario and all verdicts. The rater sees only facts with corpus support and can open the gold passages. Fact levels: covered / partial / missing / contradicted (judge has no "partial": mapped to missing, sensitivity to covered). Overall 1 / 0.5 / 0 compared with judge.correct (supported facts). Clarifications beyond the judge prompt: a correct extra detail from the documents is not a contradiction. Agreement is reported for Astra, Luna and Sol. The earlier sample (pilot-v1-c2 only) was never rated and is archived | Marija's specification |
| 9 Dec 2026 | **Fix in `corpus_scores`** (Marija): for questions with unsupported facts, `correct` = 0 when the judge lists any wrong claim or marks a supported fact contradicted (before, wrong claims were ignored there; e.g. 5.138, 4.2, 5.108, 5.143, 3.77 had correct = 1 with verdict "netocno"). The same rule applies to the rater's fact-derived correct. Stored verdicts were rescored without new judge calls (`scripts/pilot/rescore_judged.py`): 5–28 values changed per model and judge with prompt v2; Luna v1 (no wrong-claims list) unchanged. Judge check: items without supported facts (1.4) are excluded from every κ; 10 post-discussion corrections in `judge_check_corrections.jsonl` (originals kept; κ reported for both); a second rating round is kept apart (`--round 2`) | Bug found while discussing the 20 largest disagreements |
| 9 Dec 2026 | **One definition of `correct` for every question, judges and rater alike** (`croer.evaluation.judge.correct_from_facts`): any wrong claim or contradicted supported fact → 0; all supported facts covered → 1; some covered → 0.5; none → 0; no supported fact → empty. The judge's own overall verdict is kept as `correct_judge`. Stored verdicts rescored without judge calls. Effect (Astra, pilot-v2, correct ≥ 0.5): positives 42/67/44 → 20/39/17 (EuroLLM/Gemma/Qwen); completeness unchanged. Judge check round 2 run under the judges' conditions (judge rules verbatim, 3 fact levels, judge's overall scale, no passages, supported facts only). The 20 disagreements discussed with judge ratings visible are frozen in `judge_check_discussed_items.json`; κ is also reported on the other 130 items | Marija: a fair measurement, same rule for judges and rater |
| 9 Dec 2026 | **Judge prompt v3** (`answer-judge-v3`, Marija): v2 plus the rule that an extra detail the official answer does not mention is neither a wrong claim nor a contradiction when both can be true; only claims that cannot be true if the official answer is true count. Judges: **gpt-6.2-astra and gpt-6.2-sol; Luna is no longer used**. Re-judging both pilot runs with v3 waits for Marija's go-ahead (estimate: Astra ≈ 17 USD, Sol ≈ 4–5 USD for 937 answers) | Judge check: correct extra details were counted as wrong (5.153) |
| 9 Dec 2026 | **Label of record fixed in advance**: the single `correct` function (`correct_from_facts`) on **v3 verdicts**, whatever XES shows. Sensitivity analysis only: `correct_facts_only` (contradicted supported fact → 0, otherwise coverage; wrong claims ignored), `analyze.py --label correct_facts_only` | Pre-registration of the target (Marija) |
| 9 Dec 2026 | Judge-check provenance: the rating proposals in both rounds were made by Claude (round 1 blind; round 2 after seeing judge ratings and rationales for 20 items and aligning some rules). The agreement is with another model, not human validation; the 129-item subset is not fully independent; M.P. changed one rating. **Independent sample**: 40 new answers (`judge_check3_sample.jsonl`; 14/13/13 per model, all scenarios, none of the 150), rated by M.P. alone with no proposals, v3 rules and the round-2 display (`--round 3`) | Marija; `thesis/notes/judge_check_report.md` |
| 9 Dec 2026 | **Groundedness (`groundedness-v1`, Marija)**: claim-level check of each pilot-v2 context answer against the passages the generator saw (same [D1]..[Dk] tags), by gpt-6.2-astra, without the official answer or key facts. Per claim: supported / unsupported / contradicts a passage, with passage tags. Reported measures: share of answers with ≥1 ungrounded claim and mean ungrounded claims per model × scenario, 2×2 with `correct` (v3). **Outcome only, never an XES input**. pilot-v1-c2 skipped (except the 16 round-3 items, judged with v3 for the agreement). After the run, 20 random ungrounded claims go to Marija for a manual check. Not run yet: waits for approval of both prompts and the cost | The A3 support score is the generator judging itself, one number per answer, and an XES baseline, so it cannot serve as a hallucination outcome |
| 9 Dec 2026 | **Groundedness results and open question.** Check of 20 random claims labelled not supported (decisions proposed by Claude and reviewed and accepted by M.P.; as in judge-check rounds 1–2, agreement with another model reviewed by a human, not an independent human check; provenance corrected 9 Dec): 17 really not supported, 1 supported, 2 unclear; precision 0.85 (unclear as errors, 95 % Wilson CI 0.64–0.95) or 0.94 (unclear left out, 0.74–0.99). Disputed claims (supported by one passage, contradicted by another) stay supported but are reported separately; reports say "not supported by the passages", never "hallucinated". **Open for the main experiment**: how to treat claims that only repeat the question's premise (fourth status, exclusion, or unsupported as now). Round-3 κ reported with 95 % bootstrap CIs; Sol is the robustness check in the main tables. Pilot report frozen at git tag `pilot-final` (27B to be added) | Marija, 9 Dec 2026; `thesis/notes/pilot_report.md` sections 4b–4d |
| 9 Dec 2026 | **AURC risk = binary label (Marija, option b), decided before the binary numbers were computed.** Main AURC: risk = share of covered answers with score < 0.5 (single `correct` rule, judge v3). The graded risk (1 − mean score), used by the first computation, is kept as an extra analysis. **Ties**: risk-coverage curves and AURC take the exact expectation over a random order within every group of equal scores, for every method (the first computation used the row order). Both risks recomputed for the four 4b tables (Astra/Sol × `correct`/`correct_facts_only`), each with the risk at full coverage | Found while exporting the risk-coverage points: the 4b tables were described as "correct ≥ 0.5" but used the graded score, and tied scores (A1, Oracle, A0) depended on the file order |
| 9 Dec 2026 | **Pilot closing (Marija).** (1) Round-3 item `cae5342f15` (5.28, B0, Gemma): suspected copy error, found 9 Dec after the round-3 κ was computed (wrong-claims text quotes the EuroLLM answer to 5.146, item `f5044deef3`; the Gemma answer is a no-documents refusal). Shown side by side in the explorer (page Sudac); if Marija confirms, she writes the correct wrong claims, then the record is fixed, κ for wrong claims recomputed and the report gives both values (before and after). (2) Tag `pilot-final` moves to the commit after that fix, once; the old and new commits are logged here; it never moves again. Qwen3.5-27B gets its own tag `pilot-27b`. (3) 27B jobs wait in the queue; if they do not start by 20 Dec 2026, the pilot closes without 27B. (4) Premise claims stay unsupported until the supervisor meeting (~15 Dec). (5) Pilot PDF and presentation are maintained by Marija elsewhere; the repo only provides the figures | Marija, 9 Dec 2026 |
| 9 Dec 2026 | **Draft model for the full annotation (Luna vs Astra): criterion fixed before the results were seen** (recorded while the Astra and Luna drafts were still running, `scripts/pilot/draft_compare.py`). If Astra is at least as good as Luna on key facts and on evidence, Astra drafts the full set, because Luna has an advantage: Marija's gold facts were made from Luna's draft (93 of 98 facts originate from it, and 62 of 87 gold passages were found among Luna's candidates). Luna is chosen only if it is clearly better. If the difference is small, cost decides. "Small" and "clearly better" have no numeric threshold; Marija judges them. Decision entered by Marija after the supervisor meeting (~15 Dec); the comparison table is in `thesis/notes/2026-12-09-draft-luna-vs-astra.md` | Marija, 9 Dec 2026 |

## Proposals awaiting Marija's confirmation

Nothing below has been changed in code or data yet.

### P1 (8 Dec 2026): the call-page snapshot leaks a later state (5.153) — DONE (confirmed by Marija, rebuilt 8 Dec)

The problem:
- `npoo_ki_call_page#0000/#0001` were saved after the call closed, but they carry
  `valid_from` = 2022-04-01 (publication).
- Besides "Status: ZATVOREN", they show a later Q&A count ("Pitanja i odgovori (320)") and the
  form list with 2nd-amendment file names (valid only from 11 May 2022).
- On any earlier question date these lines state something that was not true yet. The same
  applies to the call pages of Tranzicija 2022/2024, which are built the same way.

Options:
- (a) Limit the snapshot's validity to the snapshot date. This is simple, but it loses the
  static summary (purpose, amounts, original deadlines) for every question.
- (b) Drop the dynamic lines.
- (c) Move the dynamic lines into a separate passage valid from the date they became true.

**Proposal: (b) + a check.**
- Strip the dynamic fields from the call-page text: "Status: …", "Pitanja i odgovori (N)",
  "Pretplati se / Pogledaj sve", the form and annex file list, and "Verzija poziva".
- Keep the static summary, valid from publication.
- The status history is already in the dated notices (suspension 29 Jun 2022, closure
  27 Sep 2022), so nothing is lost.
- Add a corpus test: no passage valid before a call's closure date may contain "ZATVOREN" or
  "obustav…", unless it is a notice.
- Effects:
  - Rebuild the corpus and passage embeddings (BGE-M3 job) and the lemmas for the changed
    passages.
  - Re-run `retrieval_eval` and the scenarios.
  - The pilot gold does not use `call_page#0000`.
  - `call_page#0001` is gold for 5.102 (activities list). Its text is static except the form
    list, so it stays.

### P2 (8 Dec 2026): Croatian morphology in lexical retrieval (5.102, 5.101) — the hybrid already uses lemma BM25 (confirmed 8 Dec); stemming stays an optional ablation

The observation:
- In the review app, a search for "izmjena Poziva" did not find the 11 May 2022 notice. The
  notice says "2. izmjenu Poziva" and "Izmjene su …".
- The app's search and the `bm25_raw` baseline use surface tokens, with no stemming or
  lemmatisation for Croatian.
- The main retrieval is RRF over **CLASSLA-lemmatised BM25** and BGE-M3. CLASSLA maps
  "izmjenu" and "izmjene" to "izmjena", so the main pipeline matches this case.

**Proposal**: report morphology as a retrieval ablation for the paper. Retrieval stays as it is.
- Ablation: `bm25_raw` vs `bm25_lemma` (CLASSLA) vs, optionally, a rule-based Croatian stemmer.
- Each variant alone and inside RRF, on recall@k against the reviewed gold.
- The raw vs lemma comparison already exists in `scripts/pilot/retrieval_eval.py`. A stemmer
  would add one tokenizer variant.
- Optional for the review app: lemmatised search, using the precomputed passage lemmas and a
  light stemmer or CLASSLA for the query.

### P3 (8 Dec 2026): Glossary entries carry the first Glossary row as a header — DONE (confirmed by Marija, rebuilt 8 Dec)

Found while building the S1 near-duplicate check:
- **326 passages** of the UzP Glossaries in all three calls (KI amend2: 73) start with
  "Administrativna provjera: <term>; Postupak provjere sukladnosti projektnog prijedloga s
  administrativnim kriterijima utvrđenima u Uputama Poziva.: <definition>". The first row of the
  Glossary table was taken as the column header and is prefixed to every entry.
- This breaks the rule that glossary-like tables have no header (status, "Things Marija said").
- Effects:
  - All Glossary passages look alike to BGE-M3 (cosine 0.92–0.97).
  - The term "Administrativna provjera" and its definition appear in every entry, which adds
    noise to BM25.

**Proposal**: fix the table assembly so that Glossary tables (two columns: term, definition) get
no header. Each entry becomes "<term>: <definition>", and "Administrativna provjera" stays one
entry of its own. Then rebuild the corpus, embeddings and lemmas, and re-run retrieval and
scenarios.
- The pilot gold passage ids stay the same (same segmentation), so the review is not affected.
- This should be done together with P1, so that there is only one rebuild.

### Open after the pilot (8 Dec 2026), for Marija and the supervisor

1. *(Resolved 9 Dec: single `correct` rule on v3 verdicts, ≥ 0.5, fixed in advance.)*
   **Target for the decision module**: a score of 1 on all supported facts gives only 7–17
   positives per model. Options:
   - fact-level completeness;
   - a score of at least 0.5 counts as correct;
   - keep the current target with the full set.
2. *(Resolved 8 Dec: pilot-v2 "always answer".)* **Generator abstention vs XES**: the generator abstains in 34–46 % of S0/S5 (Qwen, Gemma),
   which makes 80 % coverage unreachable. A "force answer" prompt would let XES alone decide.
3. *(Still open.)* **Contexts larger than k = 5** (8 of 170, up to 9 passages): exclude them from the XAI
   analysis, or keep the 5 best-ranked gold passages.
4. *(Done 9 Dec: round 3, 40 independent answers, Astra κ 0.78 [0.49, 1.00] on correct ≥ 0.5.)*
   **Judge validation first**: 5.153 shows `gpt-6-luna` marking correct answers as
   contradictions (an added time "11:00"). The 150-answer manual check comes before any accuracy
   claim.
5. *(Done 8–9 Dec, except the 27B model, still queued.)* **Proposal for the meeting: pilot-v2.** Introduce at once, in one new pilot pass:
   - a "force answer" prompt;
   - longer answers;
   - a milder correctness criterion;
   - a larger model as the fourth generator (27–31B, 2 GPUs).
6. *(Resolved 9 Dec: one function, `correct_from_facts`.)* **`correct` is computed in two ways** (noted 8 Dec 2026; decide after the judge check;
   nothing changed). In `croer.evaluation.judge.corpus_scores`:
   - **Every key fact of the question supported**: `correct` = the judge's overall verdict (1 /
     0.5 / 0). That verdict also weighs the whole official answer and wrong claims.
   - **Some facts unsupported or contradicted**: `correct` is derived from the statuses of the
     supported facts only (any contradicted 0, all covered 1, some 0.5, none 0). It ignores wrong
     claims outside those facts.
7. *(Open, 9 Dec.)* **Groundedness: claims that repeat the question's premise** are not in the
   passages but were not invented by the system. Options: a fourth status, exclusion, or
   unsupported (current). Decide before the main experiment. Stays unsupported until the
   supervisor meeting (~15 Dec; Marija, 9 Dec).

   This affects the S0 numbers and the XES labels (target = `correct` ≥ 0.5). Example: on the
   150 check items, a "rater" who copies Astra's fact statuses matches Astra's `correct` on only
   96 % of items with the fact rule (B), because the all-supported items use the overall
   verdict. Options:
   - one rule for all questions (fact-derived, or overall verdict re-scored on supported facts);
   - combining facts with wrong claims.

   `scripts/pilot/judge_agreement.py` reports both comparisons (A: rater overall vs `correct`;
   B: rater facts → `correct` rule vs `correct`).

   The goal is not to attribute the gain to each change, but to get enough correct answers to
   measure XES at all. The judge check (point 4) runs in parallel on the existing pilot-v1-c2
   answers, so that Luna is corrected before pilot-v2. The decisions on the criterion and the
   prompt belong to Marija and the supervisor.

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
8. **Thesis language and format**: *Marija (9 Dec 2026): the official thesis is written in
   **English**, in Word (official FER template, `thesis/template/`, rules in
   `thesis/word_format.md`); a Croatian version is kept in parallel.* Still needed: the
   supervisor's agreement, an e-mail to the Student Office (stuslu@fer.hr), and the task entered
   in both languages by the supervisor.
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

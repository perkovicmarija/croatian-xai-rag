# Project status

Read this at the start of every session; update it at the end of every task (CLAUDE.md).
Last updated: **10 Dec 2026**.

## Current state

- **Environment**: Supek, vLLM 0.32.0-cu129 container, three models (Qwen3.5-9B, Gemma 4 12B-it,
  EuroLLM-9B-Instruct-2512); smoke test passed (job 1880174). Compute nodes have no internet.
- **Data**: raw files for KI (pilot), Tranzicija 2022 and 2024 in `data/raw/`, all listed with
  validity dates in `data/raw_manifest.tsv`. Q&A parsed: KI 320/320, Tranzicija 2022 622/622,
  Tranzicija 2024 406/406. Six external legal acts downloaded (`data/raw/legal/`).
- **Parsers**: Q&A, UzP (with yellow highlights), notices, external references, forms
  (docx/xlsx, `croer.ingestion.forms_parser`, keeps highlight and strikethrough).
  **PDF layout parser** (`croer.ingestion.pdf_layout`, decision 18 Nov): Docling structure +
  PyMuPDF amendment markup (valid text without struck text; `deleted_text`, `added_text`) +
  Azure DI fallback for tables failing the automatic check. **Run on all 43 guideline and annex
  PDFs (1,204 pages)**; after the manual check, fixes and manual table fixes (final assembly jobs
  1881508–1881510): 495 tables; 12 replaced by manual fixes (`data/annotations/table_fixes/`,
  `verified_by` empty); Azure used for 36 (milder-failure rule; cell text from the PDF layer);
  62 fail the check and stay marked; 130 struck and 216 highlighted runs; 270 two-level numbered
  headings; KI UzP levels from its TOC; 60 continuation rows merged; no scanned pages
  (`thesis/notes/2026-11-18-full-layout-run.md`, `-layout-manual-check.md`, `-table-fixes.md`).
  Missed-strike audit: 181 accepted segments, 4 rejected candidates, all correctly rejected.
  Table headers: own, repeated or inherited across pages; 98 continuation blocks merged
  (`thesis/notes/2026-11-18-corpus-eval-splits.md`).
- **Corpus and evaluation set (18 Nov)**: `data/processed/corpus.jsonl` (120 documents, 7,867
  passages; legal acts not yet included), `data/processed/eval.jsonl` (1,348 questions with
  `valid_doc_ids` for their answer date). No `qa_answer` in the corpus; 4 answers quote a corpus
  document verbatim (flagged `answer_verbatim_in_docs`).
- **Pilot frozen** (18 Nov, `data/splits/pilot.json`): 30 KI train questions, 5 labelled natural
  cases.
- **KI reconstruction** (18 Nov): 12 KI documents before 11.05.2022 rebuilt from the 2nd
  amendment's markup (`amend1_reconstructed`; exact for Prilozi 3–5, probable for UzP and
  Prilog 6); corpus 132 documents, 9,006 passages; KI eval: 127 exact, 192
  reconstructed_probable (`thesis/notes/2026-11-18-reconstruction.md`).
- **Manual table fixes**: sample of 3 verified without error (M.P.); the other 9 are checked only
  when they become evidence for a pilot question.
- **Splits: frozen** on 18 Nov (`data/splits/splits.json`): KI 193/64/63, Tranzicija 2022
  371/123/128, Tranzicija 2024 243/82/81 (train/validation/test, after the one-off move of 5
  near-duplicate pairs to test on 19 Nov); 3 cross-call topic merges.
- **Pilot evidence draft (19 Nov)**: `data/annotations/pilot_evidence_draft.jsonl` (Luna; 1,000
  candidates: full 4, partial 272, none 724; 102 key facts); amended answers 1.4, 4.2, 5.28:
  key facts and support re-made from the latest amendment (old ones kept as `*_superseded`);
  amended answers use the latest amendment's date as `as_of_date` (5.28 → 2nd amendment,
  candidates recomputed).
  **Review in the app, waiting for Marija** (`docs/review_app.md`; decisions in
  `data/annotations/pilot_review_decisions.jsonl`)
  (`thesis/notes/2026-11-19-pilot-evidence-draft.md`, `-review-app.md`).
  Never regenerate (the generator refuses; test guards it).
- **Azure**: `rg-croer`, Sweden Central. Judge candidate `gpt-6-luna` 2026-09-22 probed;
  **not fully repeatable** (seed 42, temperature 0, reasoning none: 4/5 identical), so the cached
  output is the result of record. Provisional prices 0.10/0.50 USD per 1M tokens (to check in
  Azure Cost Management); Document Intelligence price null. Document Intelligence works (API
  2024-11-30). Shared client `croer.azure` (cache with `repeat` index, retry, usage log).
  Notes: `thesis/notes/2026-11-17-azure-setup.md`.
- **Embeddings (19 Nov)**: BGE-M3 (revision 5617a9f) for all passages and questions in
  `results/embeddings/bge-m3/` (CPU job 1881542; GPU job 1881540 cancelled). Cross-call semantic
  pairs (analysis only): 15 Tranzicija 2024 questions with a Tranzicija 2022 neighbour at cosine
  ≥ 0.85, 5 of them in different splits (`data/processed/analysis/cross_call_semantic_pairs.jsonl`).
  Pilot candidates: 21–40 passages per question (`data/interim/pilot_candidates.jsonl`).
- **Pilot chain ready (19 Nov)**, dry run on 3 questions passed end to end (GPU job 1883522;
  `thesis/notes/2026-11-19-pilot-chain-dryrun.md`): `scripts/pilot/run_pilot.sh RUN` runs
  scenarios → generation (PBS, 3 models, cached) → Luna judge → analysis. Retrieval: RRF over
  CLASSLA-lemmatised BM25 and BGE-M3, top-5 within `valid_doc_ids`; provisional capped
  recall@5 0.737, reranker off (no gain; `thesis/notes/2026-11-19-pilot-retrieval.md`).
  Scenarios for the 30 questions: S0/S1/S5 28, S2 23 (3 natural), S3 11, S4 23 (provisional).
  New venv `$WORK/venvs/pilot` (classla, scikit-learn), CLASSLA hr model, bge-reranker-v2-m3.
- **Literature (19 Nov)**: `paper/references.bib` (50 verified entries,
  `scripts/literature/build_references.py`), 44 open-access PDFs in `docs/literature/pdfs/`
  (not in git; list `docs/literature/pdfs.md`), notes on 14 key papers in
  `docs/literature/notes/` (CLAUDE.md rule 17). Missing PDFs: VERITAS (manual download), Hitl
  (paywall, ask supervisor), Eklund thesis (manual download)
  (`thesis/notes/2026-11-19-literature.md`).
- **Pilot annotations reviewed (8 Dec)**: 30/30 by M.P.; `data/annotations/pilot_evidence.jsonl`
  (87 gold passages, 98 key facts: 83 supported / 14 unsupported / 1 contradicted; 1.4 no
  evidence); natural cases in `docs/natural_cases.md`; retrieval against reviewed gold: RRF
  recall@5 0.429, hit@5 0.690 (reranker worse, stays off)
  (`thesis/notes/2026-12-08-pilot-review-and-run.md`).
- **Corpus rebuilt (8 Dec, P1 + P3)**: 8,976 passages; old build archived
  (`data/processed/archive/corpus-2026-11-18/`); passage id map in `data/annotations/`; pilot gold
  mapped (87/87); eval and split unchanged.
- **Pilot results (8 Dec)**: XES not yet distinguishable from baselines (too few correct answers:
  7–17 per model; generator abstention preempts coverage); judge errors found (5.153). Retrieval:
  RRF R@5 0.429, hit@5 0.690; HyDE +≤0.037 R@5 (ablation for validation).
- **Review app (19 Nov)**: `python -m croer.review <draft>` (Streamlit, 127.0.0.1 + token,
  venv `$WORK/venvs/review`); final annotations by `scripts/pilot/finalize_review.py`
  (`thesis/notes/2026-11-19-review-app.md`).
- **GitHub access (8 Dec)**: after Srce's security notice, the passphrase-less account key
  `id_ed25519` was removed from GitHub; pushes use a repository deploy key with a passphrase
  (`id_ed25519_croer`), unlocked per session with `github-unlock` (`docs/supek.md`).
- **Dependencies**: `uv.lock` maintained on Supek with uv 0.13.9 (`docs/supek.md`).

## Open decisions (and why they are open)

| Decision | Who | Why open / what it depends on |
| --- | --- | --- |
| Layout parser output acceptable? | Marija | First 5 pages and 4 of the 12-page sample checked by Marija (1 missed strike, 3 minor errors, all fixed); I compared all 12 pages (list in the manual-check note). Remaining known Docling issues: row-boundary errors in long multi-line cells, one not caught by the check (Tranzicija 2024 UzP amend3 p. 73) |
| Confirm the 4 answers that quote corpus documents | Marija | `data/interim/answer_quotes_review.md` (tick boxes) |
| S3 coverage (11/30 KI questions), S4 definition, reference answer for amended answers (latest amendment), draft gold capped at 3 passages | Marija / supervisor | Decided provisionally (decisions.md 19 Nov); confirm when reviewing the pilot |
| Pilot evidence and key facts | Marija | Review in the app (`docs/review_app.md`); final annotations by `scripts/pilot/finalize_review.py` |
| ~~Final LLM judge~~ | Marija | **Decided**: gpt-6.2-astra, prompt `answer-judge-v3`, single `correct` rule (fixed in advance); gpt-6.2-sol as robustness check; validated on 40 independent answers (round 3) |
| Groundedness: claims that repeat the question's premise | Marija, before the main run | Fourth status, exclusion, or unsupported (current); `docs/decisions.md` |
| Main generator model | after the pilot | By accuracy and calibration on pilot questions (decision 17 Nov) |
| Workshop (EACL SRW 15 Dec or SlavicNLP 9 Jan) | supervisor, 6 Dec | Depends on pilot results |
| S4 definition, journal/APC, public release of the benchmark, second annotator, term, `/lustre/group` storage, thesis language/template, role of the Tax Administration opinions | supervisor | Listed in `docs/decisions.md` ("Open questions for the supervisor") |
| Topic groups for KI Q&A (`data/annotations/topic_group_candidates.md`) | Marija | Candidates proposed 12 Nov, manual review not done; affects topic-based splits |

## Next steps

1. **Pilot final (9 Dec, git tag `pilot-final`)**: `thesis/notes/pilot_report.md`. Label of
   record = single `correct` rule on Astra v3 verdicts, ≥ 0.5 (fixed in advance); Sol v3 as the
   robustness check. Binary AURC (9 Dec fix): with Astra, A3 is best for all three models; Sol
   gives the same except for Gemma, where A2 and A3 are tied (0.472 vs 0.475). XES is not best
   for any model (also with the facts-only label) and for EuroLLM is worse than random order
   (Astra 0.914 vs 0.841; Sol 0.916 vs 0.812). Judge validation round 3 (40 answers rated by M.P.
   alone): Astra κ 0.78 [0.49, 1.00], Sol 0.86 [0.62, 1.00] on correct ≥ 0.5. Groundedness
   (`groundedness-v1`): Gemma 48 % of answers with a claim not supported by the passages,
   EuroLLM 94 %, Qwen 89 %; disputed claims concentrate in S2; precision of the check 0.85–0.94
   (20 claims; decisions proposed by Claude, reviewed and accepted by M.P.: agreement with
   another model reviewed by a human, not an independent human check).
2. **Qwen3.5-27B**: **deadline 20 Dec 2026**: if the jobs have not started by then, the pilot
   closes without 27B (Marija, 9 Dec). When it runs, its results get a separate tag `pilot-27b`.
   Smoke job 2248307 waits for 2 GPUs on one node (since 8 Dec 18:45); the full
   pilot-v2 run (job 2249808) is held with `depend=afterok:2248307`. Marija chose to wait for
   bf16 (no FP8). After generation: judge with v3 (Astra, Sol) and the groundedness check, then
   add to the pilot report.
2b. **Pilot figures and tables** (9 Dec): `scripts/pilot/make_figures.py` generates them from
   result files only into `thesis/figures/pilot/{en,hr}/` and `thesis/tables/pilot/`.
   Marija's corrections (9 Dec): decimal comma in HR figures; recall figure with HR labels and the
   main method (RRF, lemma BM25 + BGE-M3) in thick solid black; v1-c2 vs v2 per context with
   abstention = 0, and the report's "Answers" table generated from the same rule (correct counts
   changed, listed in 4b); judge-agreement note points to the 10 later round-1 corrections.
2c. **Pilot explorer** (9 Dec): read-only Streamlit app `croer.explore`, start and tunnel in
   `docs/explorer.md`. Start page "Uvod" explains the pilot in plain Croatian (Marija asked for a
   friendly overview so she does not get lost in the results). `analyze.py` now also stores per-context method scores (XES, A2, A3, …),
   Shapley, LOO and relevance in `feature_rows`; re-run on 9 Dec: all four pilot-v2 variants
   identical apart from the new fields. `results/pilot/pilot-v1-c2/analysis_judged_astra_thr0.5.json`
   was still in the pre-9-Dec form and now follows the binary-risk decision (not cited anywhere).
   **Waiting for Marija** (9 Dec): she compares the two items side by side in the explorer
   (page Sudac, "Usporedba dviju stavki kruga 3"); if confirmed she writes the correct wrong claims,
   then: fix the record, log in decisions.md (found after κ), recompute κ for wrong claims and
   report before/after, then move tag `pilot-final` (currently 98fb8a6) once to the commit after
   the fix and log old/new commit. Round-3 rating of item `cae5342f15` (5.28, B0, Gemma) has a
   wrong-claims text copied from item `f5044deef3` (5.146) and a note about another answer
   (last saved 13:32, after the other items); wrong claims = 2 may be wrong, which would affect
   the round-3 κ for wrong claims. Annotation not changed.
2d. **Pilot figures for Marija** (9 Dec): `thesis/figures/pilot/hr/` (decimal comma) and
   `thesis/figures/pilot/en/`; regenerated from results, identical. Pilot PDF and presentation are
   Marija's (maintained elsewhere), not touched here.
2e. **Draft model for the full annotation, Luna vs Astra** (9–10 Dec, Marija's request):
   `scripts/pilot/draft_compare.py`; table in `thesis/notes/2026-12-09-draft-luna-vs-astra.md`;
   criterion fixed before the results in `docs/decisions.md` (commit 193d912). New candidate pool
   with BM25 on the official answer text (84/87 gold in the pool, was 62). **Waiting for
   Marija**: check `data/annotations/draft_compare_fact_match_check.md` (Sol's fact matchings);
   decision after the supervisor meeting. Nothing decided.
2f. **Simulator page in the explorer** (10 Dec, Marija's request): own context for a pilot
   question, GPU worker started from the app (`scripts/supek/simulator_worker.pbs`, file queue in
   `results/simulator/`), pilot XES folds (`scripts/pilot/export_xes_folds.py`, exact), Astra
   judge on click. Docs in `docs/explorer.md`. First GPU test: job 2252074.
3. **Meeting with the supervisor around 15 Dec**: workshop decision (SlavicNLP 9 Jan 2027),
   open points in `docs/decisions.md` ("Open after the pilot": 3 and 7 still open). Update the
   pilot PDF and presentation from `pilot_report.md` (not yet done for the 9 Dec changes).
4. Marija confirms the 4 answer quotes.
5. Pending manual fix: KI Q&A 3.53 has "Invalid DateTime" as answer date in the source PDF.
6. Legal acts into the corpus from HTML by article (later).

## Jobs in progress

- **10 Dec**: 2252074 (simulator worker, Qwen, test request `20261210-133822-db6618`).
- **Queued (9 Dec)**: 2248307 (Qwen3.5-27B smoke, 2 GPUs), 2249808 (27B full pilot-v2 run,
  held until 2248307 succeeds).
- 8 Dec: 2248034 (pilot-v1 generation), 2248118 (lemmas), 2248119 (embeddings,
  killed at walltime), 2248280 (embeddings on GPU), 2248281 (reranker), 2248282 (pilot-v1-c2
  generation), 2248283 (HyDE).
- Finished 19 Nov: 1883501 (CLASSLA lemmas), 1883502 (reranker scores), 1883510
  (dry run, failed: token ids), 1883522 (dry run, OK); 1881542 (BGE-M3 embeddings).
- The overnight chain (`scripts/pilot/run_after_embeddings.sh`) failed at the Luna judge step
  with HTTP 429 (request-rate limit, 4 parallel workers); rerun on 19 Nov with 2 workers and a
  longer backoff (cached calls are not re-sent).
- Finished earlier: 1880193, 1880214, 1881382, 1881418–1881420, 1881477–1881520 (layout).

## Things Marija said that are not recorded elsewhere

- **Thesis draft started (9 Dec)**: chapter 3 (Data) first draft in `thesis/draft/en/03_data.md` (master) and `thesis/draft/hr/03_data.md`; glossary `thesis/draft/glossary.md`; tables from `scripts/thesis/data_tables.py` (`thesis/tables/data/`); Word build on the FER template: `python scripts/thesis/build_docx.py --pdf` -> `thesis/build/thesis_{en,hr}.{docx,pdf}` (not in git; PDF preview through LibreOffice, container `$WORK/containers/libreoffice.sif` (linuxserver/libreoffice, pulled 9 Dec with Marija's OK); submission PDF/A is made in Word). Introduction and Conclusion unnumbered as in the template, so Data is chapter 2. Marija: rough look only, text will be revised later.
- 9 Dec: the thesis will be a **Word document** (not LaTeX); figures and tables must work in Word.
  FER template in `thesis/template/`, rules in `thesis/word_format.md`. She wants the thesis written in
  parallel with the work the whole time, aiming for the best possible thesis.
  Thesis in **English** (official), with a parallel **Croatian** version (9 Dec). To do: supervisor's
  OK, e-mail to stuslu@fer.hr, task in both languages.

- 9 Dec: "not supported by the passages" in reports, never "hallucinated" (general knowledge
  outside the passages can be true). Wait for the bf16 27B run rather than FP8.

- Never print or commit the values in `.env` (endpoints, keys, deployment names); refer to them
  only by variable name.
- For comparisons that lead to a choice (e.g. parsers), do not decide alone: send her a table and
  concrete examples.
- Ask before installing anything new into a venv on scratch (she approved the Docling venv on
  17 Nov; the review venv with Streamlit follows her request for a Streamlit app, 19 Nov).
- Review app: Streamlit, part of the package (`croer.review`), generic (full set, second
  annotator), server on 127.0.0.1 only, every change saved at once (19 Nov).
- She does not use the laptop for this project: everything (including `uv lock`) runs on Supek.
- Heading levels: from chapter numbering; for KI UzP (no numbers) from the TOC indentation;
  numbered points inside articles ("4.1.") are paragraphs, not headings.
- Continuation rows: a table row starting a page with empty first columns belongs to the last
  row of the table on the previous page.
- Clean text has no table span markers; "n- 1" style breaks are joined only for
  letter/number-sign-number.
- Manual table fixes: priority tables only (KI, then most-cited); written from the page image
  into `data/annotations/table_fixes/`, `verified_by` empty until Marija checks.
- When Docling and Azure both fail, take the milder failure; Azure cell text always comes from
  the PDF text layer. False alarms of the table check are not reduced for now.
- Tables: glossary-like tables have no header; a continued table inherits the header of its
  first page; continuation rows go to the previous page's last row.
- The split is generated once and never regenerated; KI alone, Tranzicija 2022+2024 together
  with similar topics merged across the calls.
- KI results are reported twice: questions with the exact documentation version, and all
  questions with the reconstructed pre-11.05.2022 version.
- Similar Tranzicija 2022/2024 questions are paired semantically for analysis only.
- Pilot: at most 5 of 30 questions chosen on purpose as natural cases (labelled), the rest random.
- Before writing code for a new pipeline step (corpus, eval, splits, pilot), show Marija a plan
  in a few points; show the pilot selection before freezing it.
- Failing tables repeated across versions of one document count as one; KI tables first, then
  tables cited by Q&A answers.
- Legal acts are not parsed with the PDF parser: they will be parsed from HTML by article.
- Tables failing both Docling and Azure stay marked; manual fixes are decided once their number
  and nature are known.
- Struck-through and highlighted text in amended documents is content, not formatting: never
  drop it silently; keep it as `deleted_text` / `added_text`.
- Priority is progress towards the pilot (6 Dec); literature PDFs that need a manual download are
  skipped for now (19 Nov).
- Small technical decisions: make them alone and log them in `docs/decisions.md`; ask only about
  what changes the methodology. After every step: note, commit, push, status (19 Nov).
- Earlier sessions were cleared before this file existed, so instructions given only in those
  chats may be missing here. Marija: add anything that is missing.

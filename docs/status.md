# Project status

Read this at the start of every session; update it at the end of every task (CLAUDE.md).
Last updated: **18 Nov 2026**.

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
  Not done yet: passage builder
  (`docs/schemas.md` §2), `corpus.jsonl`; legal acts later from HTML by article.
- **Splits**: not generated yet (`data/splits/` is empty). Once generated they are frozen
  (decision 17 Nov).
- **Azure**: `rg-croer`, Sweden Central. Judge candidate `gpt-6-luna` 2026-09-22 probed;
  **not fully repeatable** (seed 42, temperature 0, reasoning none: 4/5 identical), so the cached
  output is the result of record. Provisional prices 0.10/0.50 USD per 1M tokens (to check in
  Azure Cost Management); Document Intelligence price null. Document Intelligence works (API
  2024-11-30). Shared client `croer.azure` (cache with `repeat` index, retry, usage log).
  Notes: `thesis/notes/2026-11-17-azure-setup.md`.
- **Dependencies**: `uv.lock` maintained on Supek with uv 0.13.9 (`docs/supek.md`).

## Open decisions (and why they are open)

| Decision | Who | Why open / what it depends on |
| --- | --- | --- |
| Layout parser output acceptable? | Marija | First 5 pages and 4 of the 12-page sample checked by Marija (1 missed strike, 3 minor errors, all fixed); I compared all 12 pages (list in the manual-check note). Remaining known Docling issues: row-boundary errors in long multi-line cells, one not caught by the check (Tranzicija 2024 UzP amend3 p. 73) |
| Verify the 12 manual table fixes | Marija | Fill `verified_by` after checking; start with 3: KI UzP p. 56, KI Prilog 5 p. 29, Tranzicija 2024 UzP amend1_corr p. 47 (review copies in `data/interim/table_fix_review/`) |
| Plan for corpus.jsonl, eval.jsonl, splits, pilot selection | Marija | Plan sent 18 Nov; code only after approval. Splits are generated once and frozen; the pilot selection is shown before freezing |
| **Final LLM judge**: `gpt-6-luna` vs `gpt-oss-120b` | Marija, on data | Chosen by agreement with 150 manually rated examples, which do not exist yet |
| Main generator model | after the pilot | By accuracy and calibration on pilot questions (decision 17 Nov) |
| Workshop (EACL SRW 15 Dec or SlavicNLP 9 Jan) | supervisor, 6 Dec | Depends on pilot results |
| S4 definition, journal/APC, public release of the benchmark, second annotator, term, `/lustre/group` storage, thesis language/template, role of the Tax Administration opinions | supervisor | Listed in `docs/decisions.md` ("Open questions for the supervisor") |
| Topic groups for KI Q&A (`data/annotations/topic_group_candidates.md`) | Marija | Candidates proposed 12 Nov, manual review not done; affects topic-based splits |

## Next steps

1. Marija approves the plan for steps 5–8 (corpus.jsonl, eval.jsonl, splits, pilot selection).
2. Build corpus.jsonl and eval.jsonl; generate the split once (seed 42, 0.6/0.2/0.2 by topic),
   commit and freeze it.
3. Propose 30 pilot questions (KI train, external_only = false); Marija approves before freezing.
4. Pilot: 30 KI train questions × 6 scenarios, all three models, by **6 Dec 2026**.
5. Marija verifies the manual table fixes (`verified_by`).
6. Judge: 150 manually rated examples for the choice between `gpt-6-luna` and `gpt-oss-120b`;
   confirm Luna prices in Azure Cost Management.
7. Pending manual fix: KI Q&A 3.53 has "Invalid DateTime" as answer date in the source PDF.

## Jobs in progress

None (18 Nov 2026, `qstat -u mperkovi2` empty). Finished: 1880193 (network check, 17 Nov),
1880214 (Docling comparison, 17 Nov), 1881382 (Docling on the 14 layout-check pages, 18 Nov),
1881418–1881420 (Docling, all call PDFs), 1881477–1881510 (layout assembly; final:
1881508–1881510).

## Things Marija said that are not recorded elsewhere

- Never print or commit the values in `.env` (endpoints, keys, deployment names); refer to them
  only by variable name.
- For comparisons that lead to a choice (e.g. parsers), do not decide alone: send her a table and
  concrete examples.
- Ask before installing anything new into a venv on scratch (she approved the Docling venv on
  17 Nov).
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
- Before writing code for a new pipeline step (corpus, eval, splits, pilot), show Marija a plan
  in a few points; show the pilot selection before freezing it.
- Failing tables repeated across versions of one document count as one; KI tables first, then
  tables cited by Q&A answers.
- Legal acts are not parsed with the PDF parser: they will be parsed from HTML by article.
- Tables failing both Docling and Azure stay marked; manual fixes are decided once their number
  and nature are known.
- Struck-through and highlighted text in amended documents is content, not formatting: never
  drop it silently; keep it as `deleted_text` / `added_text`.
- Earlier sessions were cleared before this file existed, so instructions given only in those
  chats may be missing here. Marija: add anything that is missing.

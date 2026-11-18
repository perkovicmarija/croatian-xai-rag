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
  PDFs (1,204 pages)** on 18 Nov → `data/processed/<call>/layout/<doc_id>/`: 495 tables, 90 fail
  the check (kept from Docling, marked), Azure used for 15; 127 struck and 236 highlighted runs;
  281 two-level numbered headings; no scanned pages
  (`thesis/notes/2026-11-18-full-layout-run.md`). Not done yet: passage builder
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
| Layout parser output acceptable? | Marija | Manual checks pending: first 5 pages (`data/interim/layout_check/`), then the second sample of 12 pages (`data/interim/layout_check2/index.tsv`). If errors are found, the parser is fixed and the run repeated |
| Manual fixes for the 90 tables failing both Docling and Azure | Marija | Decide after seeing how many are real errors; some may be false alarms of the check (67 fail on shape with both parsers) |
| Heading levels in KI UzP | Marija | KI UzP has no heading numbers (neither text nor TOC), so all its headings are level 1; option: take levels from TOC indentation |
| Numbered paragraphs in Opći uvjeti labelled as headings by Docling (11, e.g. "4.1. Korisnik dostavlja podneske ...") | Marija | Option: inside "Članak" sections treat "N.M." as paragraphs |
| **Final LLM judge**: `gpt-6-luna` vs `gpt-oss-120b` | Marija, on data | Chosen by agreement with 150 manually rated examples, which do not exist yet |
| Main generator model | after the pilot | By accuracy and calibration on pilot questions (decision 17 Nov) |
| Workshop (EACL SRW 15 Dec or SlavicNLP 9 Jan) | supervisor, 6 Dec | Depends on pilot results |
| S4 definition, journal/APC, public release of the benchmark, second annotator, term, `/lustre/group` storage, thesis language/template, role of the Tax Administration opinions | supervisor | Listed in `docs/decisions.md` ("Open questions for the supervisor") |
| Topic groups for KI Q&A (`data/annotations/topic_group_candidates.md`) | Marija | Candidates proposed 12 Nov, manual review not done; affects topic-based splits |

## Next steps

1. Marija checks the 5 + 12 sample pages; fix and re-run the layout parser if needed
   (`scripts/parsing/parse_call_pdfs.py`, PBS `docling_call.pbs`, `layout_assemble.pbs`,
   `fetch-azure` on the login node).
2. Inspect a sample of the 90 failing tables (parser error or false alarm of the check).
3. Review topic-group candidates → generate and freeze splits (seed 42, by `topic_id`).
4. Passage builder → `corpus.jsonl` with version metadata.
5. Pilot: 30 KI train questions × 6 scenarios, all three models, by **6 Dec 2026**.
6. Judge: 150 manually rated examples for the choice between `gpt-6-luna` and `gpt-oss-120b`;
   confirm Luna prices in Azure Cost Management.
7. Pending manual fix: KI Q&A 3.53 has "Invalid DateTime" as answer date in the source PDF.

## Jobs in progress

None (18 Nov 2026, `qstat -u mperkovi2` empty). Finished: 1880193 (network check, 17 Nov),
1880214 (Docling comparison, 17 Nov), 1881382 (Docling on the 14 layout-check pages, 18 Nov),
1881418–1881420 (Docling, all call PDFs), 1881477–1881486 (layout assembly; final:
1881484–1881486).

## Things Marija said that are not recorded elsewhere

- Never print or commit the values in `.env` (endpoints, keys, deployment names); refer to them
  only by variable name.
- For comparisons that lead to a choice (e.g. parsers), do not decide alone: send her a table and
  concrete examples.
- Ask before installing anything new into a venv on scratch (she approved the Docling venv on
  17 Nov).
- She does not use the laptop for this project: everything (including `uv lock`) runs on Supek.
- Legal acts are not parsed with the PDF parser: they will be parsed from HTML by article.
- Tables failing both Docling and Azure stay marked; manual fixes are decided once their number
  and nature are known.
- Struck-through and highlighted text in amended documents is content, not formatting: never
  drop it silently; keep it as `deleted_text` / `added_text`.
- Earlier sessions were cleared before this file existed, so instructions given only in those
  chats may be missing here. Marija: add anything that is missing.

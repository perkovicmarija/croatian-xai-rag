# Project status

Read this at the start of every session; update it at the end of every task (CLAUDE.md).
Last updated: **17 Nov 2026**.

## Current state

- **Environment**: Supek, vLLM 0.32.0-cu129 container, three models (Qwen3.5-9B, Gemma 4 12B-it,
  EuroLLM-9B-Instruct-2512); smoke test passed (job 1880174). Compute nodes have no internet.
- **Data**: raw files for KI (pilot), Tranzicija 2022 and 2024 in `data/raw/`, all listed with
  validity dates in `data/raw_manifest.tsv`. Q&A parsed: KI 320/320, Tranzicija 2022 622/622,
  Tranzicija 2024 406/406. Six external legal acts downloaded (`data/raw/legal/`).
- **Parsers**: Q&A, UzP (with yellow highlights), notices, external references, forms
  (docx/xlsx, `croer.ingestion.forms_parser`, keeps highlight and strikethrough).
  Not done yet: annex PDFs, passage builder (`docs/schemas.md` §2), `corpus.jsonl`.
- **Splits**: not generated yet (`data/splits/` is empty). Once generated they are frozen
  (decision 17 Nov).
- **Azure**: `rg-croer`, Sweden Central. Judge candidate `gpt-6-luna` 2026-09-22 probed;
  Document Intelligence works (API 2024-11-30). Shared client `croer.azure` (cache, retry,
  usage log). Notes: `thesis/notes/2026-11-17-azure-setup.md`.
- **PDF parsing comparison** (PyMuPDF, Docling, Azure DI on 4 hard table pages) done:
  `thesis/notes/2026-11-17-parsing-comparison.md`. No parser chosen yet.

## Open decisions (and why they are open)

| Decision | Who | Why open / what it depends on |
| --- | --- | --- |
| **PDF parser for UzP and annexes** (PyMuPDF, Docling, Azure DI, or a combination) | Marija | She asked to see the comparison first and decide herself. Trade-off: Azure/Docling give correct tables but lose struck-through text (amendment markup that the outdated scenarios need); PyMuPDF keeps markup but breaks tables |
| **Final LLM judge**: `gpt-6-luna` vs `gpt-oss-120b` | Marija, on data | Chosen by agreement with 150 manually rated examples, which do not exist yet |
| Main generator model | after the pilot | By accuracy and calibration on pilot questions (decision 17 Nov) |
| Workshop (EACL SRW 15 Dec or SlavicNLP 9 Jan) | supervisor, 6 Dec | Depends on pilot results |
| S4 definition, journal/APC, public release of the benchmark, second annotator, term, `/lustre/group` storage, thesis language/template, role of the Tax Administration opinions | supervisor | Listed in `docs/decisions.md` ("Open questions for the supervisor") |
| Topic groups for KI Q&A (`data/annotations/topic_group_candidates.md`) | Marija | Candidates proposed 12 Nov, manual review not done; affects topic-based splits |

## Next steps

1. Marija chooses the PDF parser (or a combination) → parse annexes and UzP for all three calls.
2. Fill Azure prices in `configs/azure.yaml` (tokens and pages are already logged).
3. Run `uv lock` on the laptop (`pyproject.toml` gained `python-docx`, `openpyxl`).
4. Review topic-group candidates → generate and freeze splits (seed 42, by `topic_id`).
5. Passage builder → `corpus.jsonl` with version metadata.
6. Pilot: 30 KI train questions × 6 scenarios, all three models, by **6 Dec 2026**.
7. Judge: repeatability test of `gpt-6-luna` (`seed`, `temperature=0`,
   `reasoning_effort="none"`); later 150 manually rated examples for the judge choice.
8. Pending manual fix: KI Q&A 3.53 has "Invalid DateTime" as answer date in the source PDF.

## Jobs in progress

None (17 Nov 2026, `qstat -u mperkovi2` empty). Finished today: 1880193 (network check),
1880214 (Docling comparison).

## Things Marija said that are not recorded elsewhere

- Never print or commit the values in `.env` (endpoints, keys, deployment names); refer to them
  only by variable name.
- For comparisons that lead to a choice (e.g. parsers), do not decide alone: send her a table and
  concrete examples.
- Ask before installing anything new into a venv on scratch (she approved the Docling venv on
  17 Nov).
- Earlier sessions were cleared before this file existed, so instructions given only in those
  chats may be missing here. Marija: add anything that is missing.

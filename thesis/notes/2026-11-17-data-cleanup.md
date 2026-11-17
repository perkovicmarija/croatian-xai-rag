# 2026-11-17: validity dates, notices from call-page PDFs, withdrawn answers, document dependencies

Follows `2026-11-17-raw-data.md` (which has a correction note on two points fixed here).

## 1. Validity dates in the raw manifest (all 27 TODOs closed)

Rule (recorded in `docs/decisions.md`): every file published in an amendment package is valid from
the date of that amendment, also when the notice does not list it as changed (note "reissued, not
listed as changed"), because every notice says the previous documentation stops being valid that
day. `valid_to` = date of the next amendment, or the call closure.

| Call | Closure used as final `valid_to` | Source |
| --- | --- | --- |
| KI | 2022-09-27 | notice of 26.09.2022 (closure 27.09.2022 11:00) |
| Tranzicija 2022 | 2022-12-19 | call page: submission deadline 19.12.22, 11:00 |
| Tranzicija 2024 | 2025-06-30 | 3rd amendment / call page: final deadline 30.06.25, 11:00 |

Evidence for the two open cases:

- **Tranzicija 2022 originals:** `valid_from` 2022-07-01 from the call page ("Datum objave:
  01.07.22, 10:00"). The original UzP (78 pages) states **no publication date** in its text; its
  PDF metadata says created 2022-06-30 17:09, consistent with publication the next day. Side
  finding: the original UzP gives the submission window **01.08.2022 – 01.12.2022**, the 1st
  amendment (28.07.2022) **01.09.2022 – 19.12.2022**: a natural outdated case.
- **Tranzicija 2024 original Obrazac 4:** the **06.06.2024 version**, not the 12.06.2024 correction.
  The xlsx `docProps/core.xml` says last modified 2024-06-06T11:54:14Z, before the call was
  published (06.06.2024 17:00); the 1st-amendment file says 2024-07-15T10:08:49Z. The date-cell
  formats (`numFmtId` 14 and the custom `dd/mm/yyyy`) were not conclusive on their own. The
  corrected 12.06.2024 file is therefore not on the page.

Result: every versioned file (92) has `valid_from` and `valid_to`; 0 TODOs
(`data/raw_manifest.tsv`). The three call-page captures were renamed `poziv_stranica.txt` →
`poziv_stranica.pdf` (content and sha256 unchanged).

## 2. Notices from the call-page PDFs

`python -m croer.ingestion.notices_parser --call <call>` (new `parse_call_page_pdf`). Handles
upper-case markers, multi-line titles, attachments, print headers/footers and icon glyphs. Every
notice is its own corpus document (`doc_type = "notice"`, `valid_from` = publication date from the
title, else the "Posljednje ažuriranje" date). Output `data/processed/<call>/notices.jsonl`.

| Call | Notices | Date from title / from last update | Parse issues |
| --- | ---: | --- | ---: |
| KI | 7 | 6 / 1 | 0 |
| Tranzicija 2022 | 4 | 1 / 3 | 0 |
| Tranzicija 2024 | 14 | 9 / 5 | 0 |

Checks: KI gives exactly the same 7 dates as the hand-copied `notices.txt`; Tranzicija 2024
gives exactly the 14 notices of `docs/call_timelines.md`, including the GFI-POD AOP-code notice of
31.03.2025 (a change that exists only in a notice).

## 3. Q&A parser

- **Withdrawn answers.** New field "Datum povlačenja odgovora". The item is kept with
  `withdrawn = true`, `withdrawn_date`, the withdrawn `answer`, and `answer_date = null`. Addenda
  dated "Invalid DateTime" in the source are kept with `date = null`, `date_raw` and a warning.
  Tranzicija 2024: **3 withdrawn answers** (1.23 withdrawn 10.09.2024; 3.62 and 5.101 withdrawn
  26.08.2024), plus 2.35, which is not withdrawn but has an addendum dated "Invalid DateTime".
  Example 1.23: the answer said 1,9987 % is not eligible (threshold ≥ 2,00 %); withdrawn and
  corrected: rounded to two decimals as the UzP prescribes, 2,00 % is eligible.
- **NBSP-indented lines.** The column is now decided by the first visible character, not by the
  line box. This fixes the NACE list (10, 13, 16, 17, 20, 23, 24) in Tranzicija 2022 Q&A **1.48**:
  it is in the *question*, not in an answer as reported earlier.
- Generic document title on page 1 (wrapping title no longer reported as stray text).
- `--call` option with per-call provenance (`source_doc`, `source_url`, `retrieved_at`).

| Call | Parsed / declared | Addenda | Withdrawn | Issues |
| --- | --- | ---: | ---: | --- |
| KI | 320 / 320 | 5 | 0 | none (output identical to before, apart from the new fields) |
| Tranzicija 2022 | 622 / 622 | 9 | 0 | none |
| Tranzicija 2024 | 406 / 406 | 16 | 3 | 4 warnings: addenda dated "Invalid DateTime" |

## 4. Document dependencies (`docs/qa_document_dependencies.md`)

`qa_doc_refs` now works per call: references by number are generic, references by name are
per call (e.g. Prilog 7 = guarantee in KI, savings calculation in Tranzicija 2022; in Tranzicija
2024 the savings calculation is Obrazac 7), and availability is read from the manifest. All
UzPs, annexes, forms and notices of all three calls are now in `data/raw/`; what we do not have
are national laws and EU regulations (not downloaded) and the eNPOO application form (not a file).

| Call | Questions | Refer to a document we do not have | Only to such documents | Laws / EU regulations | eNPOO form | Depend on an amendment |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KI | 320 | 44 (13.8 %) | 14 (4.4 %) | 22 | 22 | 22 (older versions not available) |
| Tranzicija 2022 | 622 | 216 (34.7 %) | 55 (8.8 %) | 165 | 68 | 40 (all versions available) |
| Tranzicija 2024 | 406 | 97 (23.9 %) | 34 (8.4 %) | 91 | 7 | 16 (uncorrected 1st amendment not available) |

Note: the KI value 44 is the same number as on 12 Nov but means something else. Then it counted
references to KI annexes and forms not yet downloaded; those are now 0, and the 44 are references
to laws, EU regulations or the eNPOO form. KI UzP references (178) are unchanged, so the rules did
not regress. All counts are lower bounds (explicit references only). The Tranzicija name rules
(e.g. "proračun ušteda", 99 hits in 2022) may also match mentions of the concept; check a sample
before using these numbers in text.

**Implication:** about a quarter to a third of Tranzicija answers cite EU regulations (mostly
GBER) or national laws. Either add the cited legal acts to the corpus (EUR-Lex / Narodne novine)
or label these questions as depending on external law in the pilot.

## Tests

`PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python -m pytest -q`: 62 passed,
3 skipped (corpus/eval files not built yet); about 2 minutes because the real Tranzicija PDFs are
parsed.

## Next steps

- Decide how to treat answers that cite external law (corpus vs label).
- Segment UzP/annexes into passages with version metadata (all calls); the guidelines parser is
  KI-specific (running header "N. Izmjena Poziva").
- Generate and commit the frozen splits before the pilot.

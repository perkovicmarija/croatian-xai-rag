# 2026-11-18: Manual table fixes, milder-failure rule, Azure text from the PDF layer

Follows `thesis/notes/2026-11-18-layout-manual-check.md`. Marija's decisions (18 Nov):
manual fixes only for the priority tables; when both parsers fail, take the milder failure; take
Azure cell text from the PDF text layer; check KI Prilog 6 p. 8–10 and the four verdicts that had
been made without the image; do not reduce the false alarms of the check for now.

## Rules added to the layout parser (`croer.ingestion.pdf_layout`)

- **Milder failure**: when Docling fails the table check, Azure is used if it passes, or if its
  failure is milder. Severity order: shape > word recall > order inside one cell. On a tie,
  Docling stays.
- **Azure text from the PDF text layer**: when an Azure table is used, each cell's text is
  rebuilt from the PyMuPDF characters inside the cell box, line by line. Azure's OCR text is
  kept as `ocr_text` for the record. All 36 Azure tables in the corpus have text from the PDF
  layer.
- **Manual table fixes** (`data/annotations/table_fixes/*.json`), applied like
  `qa_manual_fixes`. A fix matches by PDF sha256, page and table box overlap (≥ 0.5 both ways)
  and replaces the parser's cells. Struck and highlighted text are then marked again from the
  page. The record shows `table.source = "manual_fix"` with `fix_id`, `method` and
  `verified_by`. `summary.json` lists applied and unmatched fixes.
- Text-layer extraction: real space characters are kept, and spaces are inferred only in lines
  that have none. A stray space lying over a letter is dropped (it had produced "i znosa").

## Check of the remaining verdicts (with the page image)

- KI Prilog 6 p. 8, 9, 10: **false alarms**. Docling is correct in all rows and values.
- Tranzicija 2022 Prilog 3 amend1 p. 11: real error, minor. "29." is in the last column.
- Tranzicija 2024 UzP amend1_corr p. 48: real error, minor. The number and document columns
  are merged; no text is lost.
- Tranzicija 2024 UzP amend1_corr p. 12: real error, minor. One cell is split into two rows;
  no text is lost.
- Tranzicija 2022 Prilog 3 amend1 p. 13: real error. One cell's text is split across two
  columns.

Updated tally of the 25 reviewed tables: **14 real errors (5 minor), 10 false alarms, 1
undecided** (Tranzicija 2024 UzP amend2/3 p. 41).

## Manual fixes (12 tables)

All KI tables with real errors (8) and the most-cited non-KI tables with real errors (4):

| fix_id | Q&A refs | Manual corrections |
| --- | ---: | --- |
| npoo_ki_uzp_amend2_p56_t0 (pojmovnik) | 27 | none (row 1 is the TRL picture: empty cells) |
| npoo_ki_annex3_amend2_p10_t0 | – | none |
| npoo_ki_annex5_amend2_p7_t0 | – | none |
| npoo_ki_annex5_amend2_p8_t0 | – | none |
| npoo_ki_annex5_amend2_p19_t0 | – | none |
| npoo_ki_annex5_amend2_p29_t0 | – | split at "Nepravilnosti povezene s povredom" (source typo "povezene" kept) |
| npoo_ki_annex5_amend2_p30_t0 | – | split at "2. Paušalni iznosi" |
| npoo_ki_annex6_amend2_p7_t0 | – | none (fixes "voda" moved between rows 37 and 38) |
| npoo_tranzicija_2024_uzp_amend1_corr_p47_t0 | 22 | none |
| npoo_tranzicija_2022_annex3_amend1_p11_t0 | 15 | split at "Za projekte za koje proveden postupak" (criteria 31/32) |
| npoo_tranzicija_2022_annex3_amend1_p12_t0 | 6 | none |
| npoo_tranzicija_2022_annex3_amend1_p13_t0 | 11 | none |

Method (field `method = "prepisano sa slike"`, details in `method_detail`):
1. `scripts/parsing/table_fix_draft.py` drafts the table: rows and columns from the ruled lines
   of the PDF, with cells merged into rectangles where no separating line is drawn, and cell text
   from the PDF text layer inside each box.
2. Each draft was compared with the page image cell by cell. Where a separating line was not
   detected, the cell was split by hand with `scripts/parsing/table_fix_split.py`; three splits
   were needed and are recorded in `notes`.
3. A word check against PyMuPDF's own text of the table area gives recall 0.997–1.000 and
   precision 0.993–1.000. The only differences are a footnote marker ("projekt19") and one
   split word in PyMuPDF's text ("j avnoj").

`verified_by` is empty in all 12 until Marija checks them. Review copies (rendered table and page
image): `data/interim/table_fix_review/<fix_id>.md|.png`. Tests: `tests/test_table_fixes.py`
(fields, sha256 against the manifest, no overlapping cells) and a fix-application test in
`tests/test_pdf_layout.py`.

## Re-run (PBS jobs 1881508–1881510)

All 12 fixes were applied (none unmatched); 11 pass the check. KI Prilog 6 p. 7 still fails on
shape, a known false alarm: column 0 has no drawn lines and there is no top line at the page top.
**Azure is now used for 36 tables** (was 14) because of the milder-failure rule. **62 tables fail
the check** (KI 6, Tranzicija 2022 16, Tranzicija 2024 40). This count includes tables where
Azure was taken as the milder failure. Struck / highlighted runs: 130 / 216.

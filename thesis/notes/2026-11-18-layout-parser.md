# 2026-11-18: Layout parser (Docling + PyMuPDF markup + Azure table fallback) and check

Decision (Marija, 18 Nov; `docs/decisions.md`): Docling is the main PDF parser, PyMuPDF supplies
amendment markup, and Azure Document Intelligence serves only as a fallback for tables that fail an
automatic check. Code: `src/croer/ingestion/pdf_layout.py`; tests: `tests/test_pdf_layout.py`
(synthetic PDFs, no network).

## Method

1. **Docling** 2.150.1 (CPU job; no OCR, TableFormer `accurate`, cell matching) writes the
   document JSON (`scripts/parsing/run_docling.py`). Running headers and footers are dropped:
   Docling's `page_header`/`page_footer` labels, plus text that is only "N. izmjena Poziva",
   "Stranica N od M" or a page number (Docling sometimes labels these as headings). The
   dropped headers are kept in `summary.json`.
2. **PyMuPDF markup** per character:
   - *struck*: a thin horizontal segment (≤ 2.5 pt; in these PDFs, 0.6 pt black filled
     rectangles) crosses the middle of the letter height, i.e. (baseline − y) / font size ∈
     [0.10, 0.50]. It must cover ≥ 50 % of the character's width, and ≥ 80 % of the segment's
     length must lie over characters. The last rule rejects the footnote separator on Tranzicija
     2024 Prilog 3 (2nd amendment) p. 4. That line is 1.5 pt thick, runs from x = 69 to 526 while
     the text ends at x = 377, so only 67 % of it lies over characters.
   - *highlighted*: the character centre lies in a yellow filled rectangle.
3. **Markup transfer**: every Docling text block and table cell is aligned with the PyMuPDF
   characters in its box (cells: box + 4 pt), using difflib on whitespace-free strings with
   normalised dashes, quotes and bullets. Output per block:
   - `text`: valid text, with struck runs removed and highlighted runs kept;
   - `raw_text`: Docling's text;
   - `deleted_text`: the struck runs;
   - `added_text`: the highlighted runs, excluding any that are also struck;
   - `review`: the text with `~~deleted~~` and `<mark>added</mark>` marks;
   - `match_ratio`: the share of the block's characters found in the PDF in order.

   A hyphen that is absent from the PDF text layer and touches a struck run counts as part of
   the strike. Azure reads strike lines as hyphens ("2023-godini").
4. **Heading levels from numbering**:
   - "5.2.1." → 3;
   - "Članak N." → one level below the last numbered heading, or 2 when there is none, and
     `article` = N;
   - "A)" and unnumbered headings → one level below the last numbered heading.

   `level_source` records which rule was used.
5. **Table check** (`check_table`). All three conditions must hold:
   - the numbers of non-empty rows and columns equal those of the PDF's ruled grid (thin
     segments inside the table box; strike lines and horizontal segments shorter than
     min(40 pt, 20 % of the table width) are excluded);
   - the cells contain ≥ 95 % of the words in the table box;
   - every cell with ≥ 20 characters has `match_ratio` ≥ 0.97 against the PDF characters in
     its box (catches scrambled line order).

   If Docling fails, the Azure table on the same page (cached call; on a cache miss the call is
   sent from the container) is checked the same way. It is used only if it passes; otherwise
   Docling is kept, marked as failed. `table.source`, `table.check`, `table.docling_check` and
   `summary.json["azure_fallbacks"]` record what happened.

Problems found and fixed while building it:
- Strike lines were first counted as row rules (13 instead of 6 rows on p. 4).
- Characters of neighbouring spans were joined without spaces, which lowered word recall.
- Docling's cell boxes can clip the first letter of a line, which gave a false order failure on
  Prilog 5 (Tranzicija 2022) p. 15 until the 4 pt cell margin was added.

## Check run (14 pages)

- Pages: the 4 parsing-comparison pages plus 10 random pages (seed 42) from 10 other guideline
  and annex PDFs. `scripts/parsing/layout_check.py select` →
  `data/interim/layout_check/pages.json`.
- Docling: PBS job **1881382** (`scripts/supek/docling_layout_check.pbs`, queue `cpu-test`,
  8 CPUs), 0.6–2.0 s per page plus 12.3 s for the first (model loading).
- Assembly: `scripts/parsing/layout_check.py assemble`. Outputs per page in
  `data/interim/layout_check/<id>/` (not in git): `blocks.jsonl`, `clean.md` (valid text),
  `review.md` (with marks), `summary.json`, `source.png`; overview in `index.tsv`.

| Page | Blocks | Tables | Failed check | Azure used | Deleted | Added |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KI Prilog 3, p. 14 (comparison) | 16 | 1 | 0 | 0 | 0 | 1 |
| KI UzP, p. 12 (comparison) | 12 | 1 | 0 | 0 | 0 | 0 |
| Tranzicija 2024 Prilog 3 (2nd amendment), p. 4 (comparison) | 2 | 1 | 1 | 0 | 7 | 18 |
| Tranzicija 2024 UzP (3rd amendment), p. 24 (comparison) | 10 | 2 | 0 | 0 | 0 | 0 |
| Tranzicija 2022 Prilog 1 (1st amendment), p. 3 | 18 | 0 | – | – | 0 | 0 |
| KI Prilog 2 (2nd amendment), p. 1 | 24 | 0 | – | – | 0 | 0 |
| Tranzicija 2022 Prilog 6 (original), p. 1 | 4 | 0 | – | – | 0 | 0 |
| Tranzicija 2022 Prilog 5 (1st amendment), p. 14 | 1 | 1 | 0 | 0 | 0 | 0 |
| Tranzicija 2022 Prilog 5 (original), p. 15 | 2 | 1 | 0 | 0 | 0 | 0 |
| Tranzicija 2022 Prilog 2 (original), p. 5 | 15 | 0 | – | – | 0 | 0 |
| Tranzicija 2022 Prilog 1 (original), p. 2 | 12 | 0 | – | – | 0 | 0 |
| KI Prilog 7 (2nd amendment), p. 1 | 6 | 0 | – | – | 0 | 0 |
| Tranzicija 2022 UzP (original), p. 70 | 1 | 1 | 0 | 0 | 0 | 0 |
| Tranzicija 2022 Prilog 4 (1st amendment), p. 7 | 11 | 0 | – | – | 0 | 0 |

- **Strikes**: p. 4 has 7 struck runs ("2023." or "2023"), all in the table, and all 7 are
  removed from the valid text, e.g. "Poslovni prihodi 2 prijavitelja u godini za koju
  prijavitelj ima zadnje dostupne službene podatke …". The footnote "EBITDA = (POSLOVNI PRIHODI −
  POSLOVNI RASHODI) + AMORTIZACIJA" is not struck. No other page has struck text.
- **Highlights**: p. 4 has 18 (the new wording); KI Prilog 3 p. 14 has "/tehnologije". The
  yellow "N. izmjena Poziva" label is dropped as a running header.
- **Tables**: 8 tables, 7 pass with Docling. One fails: p. 4. Docling places "7." in the third
  column (shape: 3 non-empty columns against 2 in the grid). Azure fails too: its cell 7 has
  scrambled line order (`match_ratio` 0.914). So Docling is kept and marked failed. **Azure was
  not used on any of the 14 pages.** The fallback path is covered by a unit test.
- **Headings**: no page in the sample has a decimal-numbered heading, so that rule is covered
  only by unit tests. "Članak 7."–"Članak 9." get level 2 with `article`. Single pages carry no
  heading context from earlier pages ("A)" on KI UzP p. 12 gets level 1). A full-document run
  keeps the context.
- Limits: 14 pages; the random sample has 8 of 10 pages from Tranzicija 2022, 2 from KI and none from
  Tranzicija 2024; most random pages have no tables or markup.

## Manual check (5 pages chosen for Marija)

1. Tranzicija 2024 Prilog 3 (2nd amendment) p. 4: strikes, highlights, footnote, failed table.
2. KI Prilog 3 p. 14: scoring table with bullets in cells, highlight "/tehnologije".
3. Tranzicija 2024 UzP (3rd amendment) p. 24: two intensity tables, footnote marker.
4. Tranzicija 2022 Prilog 5 (original) p. 15: the table that exposed the cell-margin bug.
5. Tranzicija 2022 Prilog 2 (original) p. 5: article headings, plain contract text.

Paths are in `data/interim/layout_check/index.tsv` (PDF, page, output folder).

## Next

- Marija's manual check of the 5 pages.
- Full-document Docling run for all UzP and annex PDFs, then the passage builder.
- Decide what to do with tables that fail both Docling and Azure (now: Docling kept and marked).

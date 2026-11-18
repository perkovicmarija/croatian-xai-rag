# 2026-11-18: Manual check of the layout parser, fixes, re-run and review of failing tables

Follows `thesis/notes/2026-11-18-full-layout-run.md`. The numbers below **supersede** the
numbers in that note (tables failing 90 → 86, struck runs 127 → 130, highlighted runs 236 → 219,
decimal-numbered headings 281 → 270).

## 1. Marija's manual check (4 pages of `data/interim/layout_check2/`)

Pages: KI UzP p. 10, KI Prilog 3 p. 13, Tranzicija 2022 Prilog 3 (1st amendment) p. 14,
Tranzicija 2024 Prilog 3 (2nd amendment) p. 5. Findings: **1 missed amendment mark and 3 minor
errors**.

1. **Missed strike** (Tranzicija 2022 Prilog 3, p. 14, criterion 1.6): "koji su manji od 20%" is
   struck in the PDF but was not marked; "neto" on the same page was caught. Cause: the line is
   justified, so the gaps between words are wide and are not drawn as characters. The strike
   line (0.6 pt, mid letter height) therefore had only about 70 % of its length over
   characters, below the 80 % threshold. The thickness and position were correct, and the line
   was a single segment. Fix: word gaps (≤ 1.5 × font size) between struck characters of one
   line count as covered. A test on the real page checks that "koji su manji od 20%" and all
   three "neto" are found. The same line had also been counted as a table row rule, which is
   why this page's table falsely failed the check (point 5 below).
2. **Continuation row as table header** (KI UzP p. 10): the first row on the page continues the
   last cell of the table on p. 9, but became the header of a new table. Fix: when a table
   starts a page with a row whose first column is empty, that row is appended to the last row
   of the table on the previous page (same number of columns). Three conditions guard this:
   Docling omits empty cells, so a missing column-0 cell counts as empty; column 0 must be
   filled in most other rows of the table (KI Prilog 6 leaves it empty by design); and the
   previous table must reach the bottom 25 % of its page. Without the last condition,
   Tranzicija 2024 UzP p. 72, whose table ends mid-page, had a split DNSH cell from p. 73
   appended to the wrong row. 60 rows were merged in the corpus. Five merges were checked
   against the PDF and are correct: KI UzP 9/10, KI Prilog 3 4/5, KI Prilog 5 22/23,
   Tranzicija 2022 UzP amend1 36/37, and Tranzicija 2024 UzP p. 72/73 (correctly no longer
   merged).
3. **"n- 1" instead of "n-1"** after a line break: fixed only for the form letter-or-number,
   sign, number ("n- 1" → "n-1", "m+ 2" → "m+2"). "2023- godini" and "5 - 9,99%" are not
   changed.
4. **Span marker "←" in clean.md**: span markers (← ↑) now appear only in review.md; in
   clean.md the spanned positions are empty.
5. Tranzicija 2022 Prilog 3 p. 14 was a **false alarm** of the table check: the structure is
   correct. After fix 1, the strike line no longer counts as a row rule, and the table passes.

## 2. My comparison of all 12 pages (source.png vs review.md / clean.md)

Rows of every table were compared one by one, along with struck and highlighted text and
missing or repeated paragraphs. **No missing or repeated paragraphs were found on any of the
12 pages.**

| Page | Differences found |
| --- | --- |
| KI UzP p. 10 | "n- 1" (fixed); continuation row as header (fixed) |
| KI UzP p. 27 | running header "2. Izmjena Poziva" kept as a list item and counted as added text: Docling had put "2." in the list marker (fixed, see 3); footnote marker glued ("PMF 12 metodi"); "–" normalised to "-"; list rendered as "- ·" |
| KI Prilog 3 p. 13 | none in content (all 7 rows, merged "Max 9 bodova (min 5 bodova)", strike and highlight correct); "–" → "-" |
| KI Prilog 4 p. 6 | none in content (struck old URL, highlighted new URL, numbered points 10.1–10.3 kept as paragraphs); list rendered as "- -" |
| Tranzicija 2022 UzP amend1 p. 20 | both tables correct row by row; a header cell spanning 2 rows is empty in its second row instead of ↑ (Docling gives no row span) |
| Tranzicija 2022 UzP amend1 p. 34 | none in content (checked at 300 dpi that the ";" after the struck text is not struck); footnote marker separated ("Vijeća 16 :") |
| Tranzicija 2022 Prilog 3 amend1 p. 14 | **missed strike "koji su manji od 20%"** (fixed, see 1) |
| Tranzicija 2022 Prilog 3 amend1 p. 12 | **Docling table errors** (the check catches them): three header rows merged into one with mixed cells ("Bodovi (min", "Izvor provjere Max 66 bodova 27 bodova)"); row boundaries shifted: "Rezultat se zaokružuje na jednu decimalu." (end of 1.1) at the start of 1.2, and the highlighted "Uputa: ..." (end of 1.2) at the start of 1.3. Strikes and highlights correct |
| Tranzicija 2024 UzP amend3 p. 73 | **Docling table error not caught by the check**: the last line of the "Glavni projekt" cell ("... se također naziva Glavni projekt") is moved to the start of the next row ("Goriva iz biomase") |
| Tranzicija 2024 UzP amend1_corr p. 34 | "dokazuje se: ..." lines attached to the list item above instead of separate paragraphs (no text lost); footnote marker separated ("; 13") |
| Tranzicija 2024 Prilog 3 amend2 p. 5 | none in content (6 rows, highlighted note); the two empty check columns are dropped |
| Tranzicija 2024 Prilog 3 amend1 p. 9 | none in content (6 rows, struck "sektoru čelika, sektoru ugljena,"); line breaks inside cells joined |

## 3. Other fixes in this round (Marija's answers, 18 Nov)

- **KI UzP heading levels from the table of contents** (KI UzP has no heading numbers). The
  levels come from the indentation of the "Sadržaj" entries, read with `guidelines_parser`:
  all 52 TOC entries were matched (8 at level 1, 44 at level 2). Headings that are not in the
  TOC ("Napomena:", "Predmet Poziva") get one level below. `level_source = "toc"`.
- **Numbered paragraphs inside articles** (Opći uvjeti, Ugovor: "4.1. Korisnik dostavlja
  podneske ...") are paragraphs, not headings: 11 demoted (`heading_demoted`).
- **Strikes running past the struck text** (over the following space or tab) were missed. The
  corpus audit below found two: "15." and "od" in Tranzicija 2022 UzP amend1 p. 47. A tail of
  up to 1.5 × font size now does not count in the coverage.
- **Cell-order check**: a cell now fails only if at least 3 characters are out of place. One
  first letter clipped by Docling's cell box ("P", "i") had made short cells fail.

## 4. Audit for missed strikes (whole corpus)

`scripts/parsing/strike_audit.py` lists every horizontal thin segment that crosses the middle
of a letter but was not accepted as a strike (`data/interim/strike_audit.tsv`).

- Before the tail fix there were 6 candidates. Two were real missed strikes ("15." and "od",
  Tranzicija 2022 UzP amend1 p. 47), now fixed.
- After the fix: **181 accepted strike segments and 4 rejected candidates, all correctly
  rejected.** These are the footnote separator on Tranzicija 2024 Prilog 3 amend2 p. 4 (listed
  twice; it runs 151 pt past the text) and a table rule crossing a clipped last line on
  Tranzicija 2024 UzP amend2/amend3 p. 77 (runs 230 pt past the text).
- **Missed strikes found in total in this round: 3** (one by Marija, two by the audit).

## 5. Re-run (PBS jobs 1881499–1881501, assembly; Docling output unchanged)

43 documents, 1,204 pages, 495 tables. **86 fail the check** (KI 13, Tranzicija 2022 23,
Tranzicija 2024 50) and are kept from Docling, marked. **Azure was used for 14.** There are
130 struck and 219 highlighted runs. Highlights fell from 236 because the leaked running
headers are gone, e.g. KI Prilog 1 4 → 0. There are 270 headings with two-level decimal
numbering and none with three levels. 60 continuation rows were merged.

Struck / highlighted runs per document (others have none):

| Document | Struck | Highlighted |
| --- | ---: | ---: |
| KI UzP amend2 | 6 | 17 |
| KI Prilog 3 / 4 / 5 / 6 (amend2) | 10 / 2 / 3 / 5 | 12 / 2 / 3 / 9 |
| Tranzicija 2022 UzP amend1 | 19 | 38 |
| Tranzicija 2022 Prilog 3 amend1 | 10 | 19 |
| Tranzicija 2024 UzP amend1_corr / amend2 / amend3 | 16 / 26 / 8 | 26 / 60 / 5 |
| Tranzicija 2024 Prilog 3 amend1 / amend2 | 9 / 16 | 7 / 20 |
| Tranzicija 2024 Prilog 1 amend1 | 0 | 1 |

## 6. Review of the tables failing the check

`scripts/parsing/failed_tables.py` groups the same table across versions of one document
(same call and document kind, same start of the first cell, page ±3): **86 failing tables in 56
groups** (`data/interim/failed_tables/groups.tsv`, one folder per group with source.png and
table.md). Ranking: KI first, then by the number of Q&A answers referring to the table. Q&A
references in `qa_doc_refs` are document-level only, so an answer counts when it names the
table's document and shares at least one 6-word sequence with the table.

Reviewed: all 13 KI groups, the 10 non-KI groups with the most Q&A references (counted before
the last re-run), and two tables from the 12-page sample.

| Table | Verdict | What |
| --- | --- | --- |
| KI UzP p. 56 (pojmovnik; 27 Q&A refs) | **error** | words of column 2 in column 1, rows mixed ("Usluge podrške inovacijama" / "Upućivanje na rad"), text lost ("Velika ... Uredbe") |
| KI Prilog 3 p. 2 | false alarm | Docling correct; a row boundary is only a fill edge, not a drawn line |
| KI Prilog 3 p. 10 | **error** | three header rows merged; intro of criterion 1.3 at the end of 1.2 |
| KI Prilog 5 p. 7 | **error** | "Financijska korekcija" split into 3 columns with changed word order ("100% iznosa / od / ugovorenog"); merged left cell split |
| KI Prilog 5 p. 8 | **error** | continuation row from the page top merged into row 4; merged left cell split |
| KI Prilog 5 p. 19 | error (minor) | two sub-rows of "Opis" merged; text kept |
| KI Prilog 5 p. 29 | **error** | sub-rows split and shifted ("6." next to the wrong text) |
| KI Prilog 5 p. 30 | **error** | continuation row merged into row 7 |
| KI Prilog 6 p. 6 | false alarm | Docling correct (22 rows); column 0 has no drawn lines, only fill |
| KI Prilog 6 p. 7 | false alarm (shape) + 1 minor error | no top rule at the page top; the word "voda" moved from row 37 to 38 |
| KI Prilog 6 p. 8–10 | not inspected | same layout and same +1 row / +1 column difference as p. 6–7 |
| Tranzicija 2022 UzP original p. 39 (38 refs) | false alarm | two first letters clipped by the cell box (now passes) |
| Tranzicija 2024 UzP p. 37 (4 versions; 23 refs) | error (minor) | right cell split into 6 sub-rows; header word "aktivnosti)" moved into the body |
| Tranzicija 2024 UzP amend1_corr p. 47 (22 refs) | **severe error** | 6×4 table read as 35×2 with scattered words; Azure has the right shape and fails only cell order |
| Tranzicija 2024 UzP amend2/3 p. 41 (19 refs) | not decided | order failure was one clipped letter (false); the shape difference (7 vs 6 rows) was not inspected |
| Tranzicija 2022 UzP p. 45/46 (2 versions; 18 refs) | false alarm | Docling correct (11 rows); no bottom rule where the table runs onto the next page |
| Tranzicija 2024 UzP amend1_corr p. 39 (17 refs) | false alarm | one clipped letter (now passes) |
| Tranzicija 2022 Prilog 3 amend1 p. 11 (15 refs) | error (from table text) | "29." in the last column instead of the first |
| Tranzicija 2024 UzP amend1_corr p. 48 (15 refs) | error, minor (from table text) | number and document columns merged; text kept |
| Tranzicija 2024 UzP p. 12 (4 versions; 12 refs) | error, minor (from table text) | one row split into two; text kept |
| Tranzicija 2022 Prilog 3 amend1 p. 13 (11 refs) | error (from table text) | column shift |
| Tranzicija 2022 Prilog 3 amend1 p. 12 | **error** | see section 2 |
| Tranzicija 2022 Prilog 3 amend1 p. 14 | false alarm | see section 1 (now passes) |

**Result (25 tables reviewed):** 14 real errors (4 of them minor, with no text lost), 7 false
alarms (3 of which now pass after the fixes), and 4 not decided or not inspected (Tranzicija
2024 UzP p. 41, and KI Prilog 6 p. 8–10, which are probably false alarms by pattern). Four verdicts are from the table text only,
without the image.

- **Real errors** are mostly row-boundary problems in long multi-line cells: text moved to the
  neighbouring row, continuation rows merged into the next row, merged cells split. KI Prilog 5
  (financial corrections) is the worst document.
- **False alarms** come from missing drawn lines: fill-only borders, and no top or bottom rule
  where a table crosses a page. Clipped first letters were the other cause and are fixed.
- **Not caught** by the check: Tranzicija 2024 UzP amend3 p. 73 (a line moved to the next row),
  so the check does not find every error.
- **Idea, not implemented:** when both parsers fail, prefer the one with the milder failure.
  On Tranzicija 2024 UzP amend1_corr p. 47, Azure has the correct shape and fails only the
  cell order.

## Files

- Code: `src/croer/ingestion/pdf_layout.py`; tests: `tests/test_pdf_layout.py`, 19 tests,
  including the real Tranzicija 2022 Prilog 3 p. 14, which is skipped when the raw PDF is
  absent.
- Scripts: `scripts/parsing/strike_audit.py`, `scripts/parsing/failed_tables.py`, and
  `scripts/parsing/layout_sample.py --refresh` (re-renders the 12 pages from the current
  output).

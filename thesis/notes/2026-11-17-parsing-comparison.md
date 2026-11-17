# 2026-11-17: PDF parsing comparison on four hard table pages (PyMuPDF, Docling, Azure DI)

Status: **comparison only; no parser has been chosen** (Marija decides).

## Pages

Chosen with PyMuPDF `find_tables` (pages with tables, many merged cells, keywords "intenzitet",
"prihvatljivi troškovi", "kriterij", "bodov") and checked visually. Page numbers are 1-based.

| ID | File (data/raw/) | Page | Why it is hard |
| --- | --- | ---: | --- |
| `ki_uzp_p12_intensity` | `npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf` | 12 | aid intensity by NUTS 2 region; two-row header with merged cells; two regions in one cell |
| `terug2_uzp3_p24_intensity` | `npoo_tranzicija_2024/guidelines/UZP_TERUG2_3_izmjena.pdf` | 24 | two coloured intensity tables; merged row and column headers; values with italic formulas "(40 + 20 + 15)"; footnote marker in a header cell |
| `ki_prilog3_p14_scoring` | `npoo_ki/annexes/Prilog 3. Postupak dodjele ..._ki_2.izmjena Poziva.pdf` | 14 | scoring criteria; bullet lists inside cells; merged total and threshold rows (60, 42) |
| `terug2_prilog3_p4_eligibility` | `npoo_tranzicija_2024/annexes/Prilog 3_kriteriji postupka dodjeleTERUG2_2_izmjena.pdf` | 4 | eligibility criteria with **amendment markup**: struck-through "2023." next to new wording, yellow highlights; long cells; footnote crossed by the separator line |

## Setup

- Script: `scripts/parsing/compare_parsers.py --engine pymupdf|azure|docling`; raw outputs in
  `data/interim/parsing_comparison/<page>/` (not in git; reproducible), with `source.png` (page
  rendered at 110 dpi), `page.json` and `meta_<engine>.json` (versions, seconds, git hash).
- **PyMuPDF** 2.1 + pymupdf4llm 2.1 (dev venv, login node): `pymupdf_text.txt` (text layer),
  `pymupdf_tables.md` (`find_tables`), `pymupdf4llm.md` (the Markdown used below).
- **Docling** 2.150.1, docling-ibm-models 4.0.4 (venv `$WORK/venvs/docling`, CPU job 1880214,
  8 CPUs): OCR off (born-digital PDFs), TableFormer mode `accurate`, cell matching on.
  `docling.md`, `docling.json`.
- **Azure Document Intelligence** `prebuilt-layout`, **API version 2024-11-30** (from the response),
  Markdown output, one call per page through the cached client (`croer.azure.AzureLayout`).
  `azure_di.md`, `azure_di.json`.
- Seconds per page: PyMuPDF 0.9–1.5 (text, tables, Markdown and rendering together); Docling
  2.9–4.0 (first page 28.9 including model loading); Azure 4.9–5.1 (including polling every
  2 s). Azure cost: 4 pages (price not yet in `configs/azure.yaml`).

## Automatic checks (`scripts/parsing/score_parsers.py` → `scores.tsv`)

Reference = PDF text layer (exact characters, since the PDFs are born-digital). Word recall and
precision are multiset overlaps of words with the reference. These checks do **not** see table
structure, struck text or row alignment.

| Page | Engine | č ć đ š ž (out / ref) | Word recall | Word precision |
| --- | --- | ---: | ---: | ---: |
| ki_uzp_p12 | PyMuPDF | 34 / 34 | 0.989 | 0.986 |
| | Docling | 36 / 34 | 0.975 | 0.975 |
| | Azure DI | 34 / 34 | 0.986 | 1.000 |
| terug2_uzp3_p24 | PyMuPDF | 33 / 33 | 0.983 | 0.977 |
| | Docling | 42 / 33 | 0.987 | 0.863 |
| | Azure DI | 33 / 33 | 0.997 | 1.000 |
| ki_prilog3_p14 | PyMuPDF | 30 / 30 | 0.981 | 0.962 |
| | Docling | 30 / 30 | 0.987 | 0.975 |
| | Azure DI | 30 / 30 | 0.987 | 1.000 |
| terug2_prilog3_p4 | PyMuPDF | 71 / 71 | 0.960 | 0.964 |
| | Docling | 71 / 71 | 0.984 | 0.994 |
| | Azure DI | 71 / 71 | 0.988 | 0.996 |

No engine lost or replaced a Croatian character. Docling's extra diacritics and lower precision
on p24 come from repeating header text in every column ("Maksimalan intenzitet ... - mala"), not
from wrong characters.

## Manual comparison against the page images

| Criterion | PyMuPDF (pymupdf4llm) | Docling | Azure DI |
| --- | --- | --- | --- |
| Table cells and values | values right on p12, **wrong rows on p24** | right on all four (p4: row 7 shifted, see below) | right on all four |
| Merged cells | not represented; header text split across columns | flattened: column headers joined ("X - mala"), spanned values repeated ("60 \| 60") | `rowspan`/`colspan` in HTML, matches the PDF |
| Words at cell borders | **cut** ("5. O\|DRŽIVOST", "Ma\|ksimalni", "inten\|zitet") and spaces lost ("veličinipoduzeća", "godinuprije") | correct | correct |
| Struck-through text (amendments) | **kept** as `~~..~~` (span boundary off by about one character) | **lost** (plain text) | **lost**, strike line sometimes read as "-" |
| Yellow highlights | kept as `<mark>` | lost | lost |
| Footnote markers | `<sup>9</sup>` | "u % 9" | "u %9", "EBITDA1" (glued) |
| Reading order | one merge of two lines after the table (p14) | correct | correct |
| Headings | from bold text (`#`), also "Napomena:" | `##` for all headings, also "Napomena:" | `#`/`##`/`###` levels |
| Page header/footer | kept as text | amendment label ("N. izmjena Poziva") kept only on p14 (as a heading), dropped on the other three; footer always dropped | kept as text / HTML comment |
| Characters | exact (text layer) | exact | **OCR errors** where a line crosses text (p4 footnote) |

### Examples

1. **Amendment markup (p4, criterion 7).** The PDF strikes "2023." and adds "za koju prijavitelj
   ima zadnje dostupne službene podatke".
   - PyMuPDF: `prijavitelja u~~2023. g~~odiniza koju prijavitelj ima` (strike kept, but the
     strike span includes the "g" of "godini" and a space is lost).
   - Docling: `prijavitelja u 2023. godini za koju prijavitelj ima` (struck year looks current).
   - Azure: `prijavitelja u 2023. godini za koju ...`; criterion 8: `u 2023-godini`; criterion
     10: `u-2023.godini` (the strike line read as a hyphen).
   For outdated-evidence scenarios this matters: Docling and Azure turn deleted text into valid-looking text.
2. **Row alignment (p24, first table).** PDF: row "HR02, HR03 i HR06" → 75 / 65 / 55; row
   "HR05 Grad Zagreb" → 65 / 55 / 45.
   - PyMuPDF: `|HR02 Panonska Hrvatska,<br>HR03 Jadranska Hrvatska i|**75**|**65**|**55**|`, then
     `|<br>HR06 Sjeverna Hrvatska|_(40 + 20 + 15)_|...|`, then `||**65**|**55**|**45**|` (no
     region), then `|HR05 Grad Zagreb|_(40 + 20 + 5)_|...|`. Values and regions come apart.
   - Docling and Azure: two rows, each with its value and formula in one cell, e.g.
     `HR05 Grad Zagreb | 65 (40 + 20 + 5) | 55 (40 + 10 + 5) | 45 (40 + 5)`.
3. **Footnote crossed by the separator line (p4).** PDF: "EBITDA = (POSLOVNI PRIHODI – POSLOVNI
   RASHODI) + AMORTIZACIJA".
   - PyMuPDF: `EBITD ~~A = (POSLOVNI PRIHODI – POSLOVNI RASHODI) + AMORTIZACIJA~~` (false strike).
   - Docling: `EBITDA = (POSLOVNI PRIHODI - POSLOVNI RASHODI) + AMORTIZACIJA` (correct, dash
     normalised).
   - Azure: `EBITDA = (POSLOVNI PRIHODI POSLOVNI BASHODI) + AMORTIZACIIA` (character errors,
     dash lost).
4. **Scoring table (p14).** PyMuPDF merges the "0-3" and "PO" columns (`0-3<br>PO`) and cuts the
   first letters of words into the first column (`|**Ma**|**ksimalni broj bodova ...**|**60**|`).
   Azure splits every bullet into its own row with `rowspan` for "0-3"/"PO" (nothing lost).
   Docling gives one row per criterion with bullets inline (`· Djelomično - 1 bod · ...`).
5. **Intensity header (p12).** PyMuPDF: `Maksimalan intenzi<br>veličinipod | tet potpore prema<br>uzeća u %`.
   Azure: `<th colspan="2">Maksimalan intenzitet potpore prema veličini poduzeća u %</th>`.
   Docling: `Maksimalan intenzitet potpore prema veličini poduzeća u % - Mikro i mala`.

Table shape on p4: the PDF has four columns (number, criterion, two empty check columns). Azure
and Docling return 6 × 3 (the two empty columns merged), pymupdf4llm two columns and merges
criteria 11 and 12 into one cell. Docling puts criterion 7 in the header row with "7." in the
last column.

## Observations for the decision (not a decision)

- No engine is best on every criterion. Azure has the best table structure; Docling is close and
  runs locally; PyMuPDF is the only one that keeps the amendment markup, which the outdated and
  version scenarios rely on, but its tables are unreliable.
- A combination is possible: tables from Docling or Azure, strike and highlight spans from the
  PyMuPDF text layer (the UzP parser already extracts highlights with offsets).
- Four pages are a small sample; error counts above are per page, not rates.

## Forms (.docx, .xlsx)

Read directly with python-docx 1.2.0 and openpyxl 3.1.5 (`croer.ingestion.forms_parser`,
`python -m croer.ingestion.forms_parser`), no PDF parser or Azure. Output
`data/processed/<call>/forms.jsonl`: KI 4 files, Tranzicija 2022 14, Tranzicija 2024 31. Kept:
headings, paragraphs and tables in reading order (merged cells once), sheets with cached values,
formulas, merged ranges and drop-down lists, version metadata from `data/raw_manifest.tsv`, and
the amendment markup (`<mark>`, `~~..~~`; Tranzicija 2024: 64 highlighted and 27 struck spans).
Example of a natural change: Tranzicija 2024 Obrazac 3, 1st amendment (corr.):
"U godini n-1, pri čemu je n tekuća ~~fiskalna~~ godina". Not every highlight is an amendment:
in Obrazac 8 the yellow spans are fields to fill in ("naziv Poduzeća Prijavitelja"), and in the
xlsx forms they are mostly the "N. izmjena Poziva" label. One docx (Tranzicija 2022 Obrazac 6,
original) contains 2 tracked insertions; inserted text is kept, deleted tracked text is dropped.

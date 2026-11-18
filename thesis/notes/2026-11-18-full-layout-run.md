# 2026-11-18: Layout parser on all guideline and annex PDFs of the three calls

> **Superseded numbers:** after the manual check and fixes, the re-run gives 86 failing tables
> (56 groups), 14 Azure fallbacks, 130 struck and 219 highlighted runs, and 270 decimal headings.
> See `thesis/notes/2026-11-18-layout-manual-check.md`.

Parser: `croer.ingestion.pdf_layout` (Docling structure, PyMuPDF amendment markup, Azure DI table
fallback; method in `thesis/notes/2026-11-18-layout-parser.md`). Legal acts are not parsed here
(later from HTML by article). Forms (docx/xlsx) are read directly by `forms_parser`, which
includes Tranzicija 2024 Prilog 3 (original) because it was published as .docx.

## Runs

- `scripts/parsing/parse_call_pdfs.py list` → `data/interim/docling/<call>/docs.json`
  (`doc_id` = `<call>_<uzp|annexN>_<version>` from `data/raw_manifest.tsv`).
- Docling: PBS jobs **1881418** (KI), **1881419** (Tranzicija 2022) and **1881420** (Tranzicija
  2024), via `scripts/supek/docling_call.pbs` in queue `cpu-test` with 8 CPUs. Docling 2.150.1,
  same options as the check. Output: `data/interim/docling/<call>/<doc_id>/docling.json`.
  Docling's log reports a few tables whose structure was discarded at the 1024-step decode
  limit, plus cells it dropped.
- Assembly as PBS jobs (`scripts/supek/layout_assemble.pbs`, `CROER_AZURE_OFFLINE=1`).
  Compute nodes have no internet, so Azure fallbacks come from the cache. Misses are recorded
  and then fetched from the login node (`parse_call_pdfs.py fetch-azure`, 71 + 9 pages), after
  which assembly is re-run. The first assembly of KI and Tranzicija 2022 ran on the login node
  and took more than 10 min, which is why it moved to PBS. Final jobs: 1881484–1881486.
- Output: `data/processed/<call>/layout/<doc_id>/` (`blocks.jsonl` with document metadata on
  every block, `clean.md`, `review.md`, `summary.json`) and `data/processed/<call>/layout_report.json`.
- Fix made during the run: underlined text (e.g. "ne unosi vrijednosti" in KI UzP p. 8) had
  been counted as a table row rule. Underlines are now excluded (segment just below the
  baseline, ≥ 70 % covered by characters above it). Tables failing the check fell from 103 to
  90, and Azure fallbacks from 23 to 15.

## Results

- 43 documents (KI 8, Tranzicija 2022 14, Tranzicija 2024 21), 1,204 PDF pages.
- **No scanned documents**: every page has a text layer, and no page has images covering more
  than 30 % of its area.
- 495 tables. **90 fail the automatic check** and are kept from Docling, marked
  `check.passed = false`, because Azure's table failed as well. **Azure was used for 15
  tables.** Reasons (a table can have several) for Docling: shape 83, cell order 21,
  word recall 8; for Azure: shape 70, cell order 34, word recall 12, no matching Azure table 5.
  In 67 of the 90 both fail on shape, so some may be false alarms of the check rather than
  parser errors (one such cause, underlines, is fixed). They have not all been inspected.
- Struck runs (`deleted_text`): 127. Highlighted runs (`added_text`): 236. Spot check: the KI
  Prilog 4 deletion "www.planoporavka.gov.hr" is a real amendment (replaced by the highlighted
  "fondovieu.gov.hr/portal").
- Headings: 281 with decimal numbering, all two-level ("2.6. Prihvatljivost projekta",
  "5.4 Povrat sredstava"). **No three-level numbering ("5.2.1.") occurs.** 45 single-number
  headings ("5. ..."). Problems:
  - **KI UzP has no heading numbers at all**, neither in the text nor in its table of contents,
    so all its headings get level 1.
  - 11 numbered paragraphs in Opći uvjeti (Prilog 1, e.g. "4.1. Korisnik dostavlja podneske
    ...", "28.1. Na ovaj se Ugovor primjenjuje pravo ...") are labelled as headings by Docling.

### Per document

| Document | PDF pages | Tables | Failed | Azure used | Deleted | Added | Decimal headings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `npoo_ki_annex1_amend2` | 35 | 0 | 0 | 0 | 0 | 4 | 1 |
| `npoo_ki_annex2_amend2` | 7 | 1 | 0 | 0 | 0 | 0 | 0 |
| `npoo_ki_annex3_amend2` | 16 | 17 | 2 | 1 | 10 | 12 | 0 |
| `npoo_ki_annex4_amend2` | 12 | 0 | 0 | 0 | 2 | 2 | 0 |
| `npoo_ki_annex5_amend2` | 34 | 27 | 5 | 1 | 3 | 8 | 0 |
| `npoo_ki_annex6_amend2` | 11 | 5 | 5 | 0 | 5 | 10 | 0 |
| `npoo_ki_annex7_amend2` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_ki_uzp_amend2` | 58 | 19 | 1 | 0 | 6 | 23 | 0 |
| `npoo_tranzicija_2022_annex1_amend1` | 36 | 0 | 0 | 0 | 0 | 0 | 2 |
| `npoo_tranzicija_2022_annex1_original` | 35 | 0 | 0 | 0 | 0 | 0 | 1 |
| `npoo_tranzicija_2022_annex2_amend1` | 7 | 2 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex2_original` | 7 | 1 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex3_amend1` | 18 | 17 | 5 | 1 | 9 | 19 | 0 |
| `npoo_tranzicija_2022_annex3_original` | 17 | 16 | 3 | 1 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex4_amend1` | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex4_original` | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex5_amend1` | 34 | 29 | 6 | 1 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex5_original` | 34 | 28 | 3 | 1 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex6_amend1` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_annex6_original` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2022_uzp_amend1` | 77 | 32 | 4 | 0 | 17 | 39 | 45 |
| `npoo_tranzicija_2022_uzp_original` | 78 | 31 | 4 | 0 | 0 | 0 | 45 |
| `npoo_tranzicija_2024_annex1_amend1` | 38 | 0 | 0 | 0 | 0 | 1 | 3 |
| `npoo_tranzicija_2024_annex1_amend2` | 38 | 0 | 0 | 0 | 0 | 0 | 3 |
| `npoo_tranzicija_2024_annex1_original` | 38 | 0 | 0 | 0 | 0 | 0 | 1 |
| `npoo_tranzicija_2024_annex2_amend1` | 7 | 2 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex2_amend2` | 7 | 2 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex2_original` | 7 | 1 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex3_amend1` | 19 | 18 | 6 | 1 | 9 | 7 | 0 |
| `npoo_tranzicija_2024_annex3_amend2` | 20 | 19 | 8 | 0 | 16 | 20 | 0 |
| `npoo_tranzicija_2024_annex4_amend1` | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex4_amend2` | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex4_original` | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex5_amend1` | 35 | 29 | 6 | 2 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex5_amend2` | 35 | 29 | 5 | 2 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex5_original` | 35 | 28 | 4 | 2 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex6_amend1` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex6_amend2` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_annex6_original` | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| `npoo_tranzicija_2024_uzp_amend1_corr` | 83 | 34 | 6 | 2 | 16 | 26 | 45 |
| `npoo_tranzicija_2024_uzp_amend2` | 86 | 38 | 7 | 0 | 26 | 60 | 45 |
| `npoo_tranzicija_2024_uzp_amend3` | 86 | 37 | 7 | 0 | 8 | 5 | 45 |
| `npoo_tranzicija_2024_uzp_original` | 82 | 33 | 3 | 0 | 0 | 0 | 45 |
| **Total** | 1204 | 495 | 90 | 15 | 127 | 236 | 281 |


### Tables failing the check (Docling reasons / Azure reasons)

- `data/raw/npoo_ki/annexes/Prilog 3. Postupak dodjele bespovratnih sredstava_ki_2.izmjena Poziva.pdf`: p. 2 (shape / Azure: shape); p. 10 (shape / Azure: shape+cell_order)
- `data/raw/npoo_ki/annexes/Prilog 5. Pravila o financijskim korekcijama_2.izmjena Poziva.pdf`: p. 7 (shape / Azure: shape+word_recall+cell_order); p. 8 (shape / Azure: cell_order); p. 19 (shape / Azure: shape); p. 29 (shape / Azure: shape); p. 30 (shape / Azure: shape)
- `data/raw/npoo_ki/annexes/Prilog 6. Metodologija obračuna troškova prema PMF metodi_2.izmjena Poziva.pdf`: p. 6 (shape / Azure: shape); p. 7 (shape / Azure: shape); p. 8 (shape / Azure: shape); p. 9 (shape / Azure: shape); p. 10 (shape / Azure: shape)
- `data/raw/npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf`: p. 56 (shape / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2022/annexes/Prilog 3. Kriteriji postupka dodjele_1 izmjena.pdf`: p. 2 (shape / Azure: shape); p. 11 (shape / Azure: shape+cell_order); p. 12 (shape+cell_order / Azure: shape); p. 13 (shape / Azure: shape); p. 14 (shape / Azure: shape+word_recall)
- `data/raw/npoo_tranzicija_2022/annexes/Prilog 3. Kriteriji postupka dodjele.pdf`: p. 2 (shape / Azure: shape); p. 9 (cell_order / Azure: cell_order); p. 12 (shape+word_recall+cell_order / Azure: shape)
- `data/raw/npoo_tranzicija_2022/annexes/Prilog 5. Pravila o financijskim korekcijama_1 izmjena.pdf`: p. 7 (shape / Azure: shape+word_recall+cell_order); p. 8 (shape / Azure: cell_order); p. 13 (shape+word_recall+cell_order / Azure: no Azure table); p. 31 (shape / Azure: shape); p. 32 (shape / Azure: shape); p. 33 (cell_order / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2022/annexes/Prilog 5. Pravila o financijskim korekcijama.pdf`: p. 7 (shape / Azure: shape+word_recall); p. 31 (shape / Azure: shape); p. 32 (shape / Azure: shape)
- `data/raw/npoo_tranzicija_2022/guidelines/UzP_tranzicija na energetski i resursno_1 izmjena.pdf`: p. 14 (shape+word_recall / Azure: shape); p. 25 (shape / Azure: no Azure table); p. 45 (shape / Azure: shape); p. 67 (cell_order / Azure: cell_order)
- `data/raw/npoo_tranzicija_2022/guidelines/UzP Potpora poduzećima za tranziciju na energetski i resursno učinkovito gosp.pdf`: p. 14 (shape+word_recall / Azure: shape); p. 39 (cell_order / Azure: shape+word_recall); p. 46 (shape / Azure: shape); p. 68 (cell_order / Azure: cell_order)
- `data/raw/npoo_tranzicija_2024/annexes/Prilog 3_kriteriji postupka dodjele_TERUG2_1_izmjena.pdf`: p. 2 (shape / Azure: shape); p. 6 (shape / Azure: cell_order); p. 8 (shape+cell_order / Azure: shape+cell_order); p. 10 (shape / Azure: cell_order); p. 12 (shape+word_recall / Azure: shape); p. 15 (shape / Azure: shape)
- `data/raw/npoo_tranzicija_2024/annexes/Prilog 3_kriteriji postupka dodjeleTERUG2_2_izmjena.pdf`: p. 2 (shape / Azure: shape); p. 2 (shape / Azure: shape); p. 4 (shape / Azure: cell_order); p. 6 (shape+cell_order / Azure: cell_order); p. 8 (shape / Azure: shape+cell_order); p. 9 (shape+cell_order / Azure: cell_order); p. 11 (shape / Azure: shape+cell_order); p. 13 (shape+word_recall+cell_order / Azure: shape)
- `data/raw/npoo_tranzicija_2024/annexes/Prilog 5_Pravila o financ korekcijama_TERUG2_1_izmjena.pdf`: p. 7 (shape / Azure: shape+word_recall); p. 8 (shape / Azure: cell_order); p. 10 (cell_order / Azure: shape); p. 13 (shape+word_recall+cell_order / Azure: no Azure table); p. 30 (shape / Azure: shape); p. 33 (shape+cell_order / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2024/annexes/Prilog 5_Pravila o fin korekc_TERUG2_2_izmjena.pdf`: p. 7 (shape / Azure: shape+word_recall); p. 8 (shape / Azure: cell_order); p. 13 (shape+word_recall+cell_order / Azure: no Azure table); p. 30 (shape / Azure: shape); p. 33 (shape+cell_order / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2024/annexes/Prilog 5_Pravila o financ korekcijama_TERUG2.pdf`: p. 7 (shape / Azure: shape+word_recall); p. 8 (shape / Azure: cell_order); p. 30 (shape / Azure: shape); p. 33 (shape+cell_order / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2024/guidelines/UZP_TERUG2_1_izmjena_corr.pdf`: p. 12 (shape / Azure: shape); p. 37 (shape / Azure: shape+cell_order); p. 39 (cell_order / Azure: no Azure table); p. 47 (shape / Azure: cell_order); p. 48 (shape / Azure: cell_order); p. 70 (shape / Azure: shape+cell_order)
- `data/raw/npoo_tranzicija_2024/guidelines/UZP_TERUG2_2_izmjena.pdf`: p. 13 (shape / Azure: shape); p. 14 (shape / Azure: shape); p. 17 (shape / Azure: shape); p. 38 (shape / Azure: shape+cell_order); p. 39 (shape / Azure: shape+word_recall); p. 40 (shape / Azure: shape); p. 41 (shape+cell_order / Azure: shape+word_recall)
- `data/raw/npoo_tranzicija_2024/guidelines/UZP_TERUG2_3_izmjena.pdf`: p. 13 (shape / Azure: shape); p. 14 (shape / Azure: shape); p. 17 (shape / Azure: shape); p. 38 (shape / Azure: shape+cell_order); p. 39 (shape / Azure: shape+word_recall+cell_order); p. 40 (shape / Azure: shape); p. 41 (shape+cell_order / Azure: shape+word_recall)
- `data/raw/npoo_tranzicija_2024/guidelines/UZP_TERUG2.pdf`: p. 12 (shape / Azure: shape); p. 37 (shape / Azure: shape+cell_order); p. 73 (shape / Azure: shape+cell_order)

## Second manual-check sample (12 pages)

`scripts/parsing/layout_sample.py` (seed 42): 4 pages per call, guidelines and annexes mixed,
weighted towards tables and markup, excluding pages from the first check. Output in
`data/interim/layout_check2/<id>/` (`clean.md`, `review.md`, `source.png`, `blocks.jsonl`);
list in `data/interim/layout_check2/index.tsv`. In Tranzicija 2022, both annex slots come from
Prilog 3 (1st amendment), the only annex of that call with struck text. Two of the 12 pages have
a table that fails the check.

## Open

- Heading levels for KI UzP (no numbering): use the levels of its table of contents (indentation,
  as in `guidelines_parser`), or leave them flat?
- Numbered paragraphs in Opći uvjeti labelled as headings: treat "N.M." inside "Članak" sections
  as paragraphs?
- The 90 failing tables: inspect a sample to separate parser errors from false alarms of the
  check before deciding on manual fixes.

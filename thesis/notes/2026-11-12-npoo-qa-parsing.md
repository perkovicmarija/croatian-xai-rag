# 2026-11-12: NPOO KI Q&A parsing and first data findings

Done in the old repository `croatian-rag-reliability` (merged 17 Nov 2026). Translated from its
`thesis/paper_notes.md`, with settings and paths added. Nothing here is a model result yet.

## What was done

- Parsed the official Q&A PDF of the NPOO call "Komercijalizacija inovacija"
  (`Komercijalizacija_inovacija_pitanja_i_odgovori.pdf`, 124 pages) with the coordinate-based
  parser now at `src/croer/ingestion/qa_parser.py`.
- Grouped duplicates (`qa_duplicates.py`: trigram-Jaccard pre-filter 0.35, SequenceMatcher ratio
  ≥ 0.90 auto, 0.60–0.90 for review) and linked topics by hand
  (`data/annotations/qa_manual_fixes.jsonl`).
- Detected which documents each official answer refers to (`qa_doc_refs.py`, table in
  `docs/qa_document_dependencies.md`).
- Parsed the UzP (2nd amendment; TOC-based headings, yellow highlights) and the call page notices
  (`guidelines_parser.py`, `notices_parser.py`).

## Key numbers (source: parser output on the real PDFs, 12 Nov 2026)

- 320 questions (12 + 40 + 89 + 22 + 157 in categories 1–5); 325 "Redni broj" blocks
  (320 questions + 5 official addenda/corrections: 1.4.1, 4.2.1 and three of 13 May 2022).
- 319/320 blocks structurally clean; 1 block (3.53) has no answer date in the source PDF
  ("Invalid DateTime"); handled by a manual fix with `answer_date = null`.
- 54 answers contain the phrase "Bez uvida u konkretnu prijavu…" (34 start with it) → candidates
  for `partial`.
- 10 groups of literally repeated questions under different codes; some received the same answer
  and the same addendum (5.28/5.50). Relevant for splits (leakage through duplicates).
- UzP 2nd amendment: 58 pages, 52 TOC headings, all located (`tests/test_guidelines_parser.py`).
- Notices: 7 dated notices (2022-04-20 … 2024-10-03).

## Findings worth using in the paper

- Q&A 5.2 (3t0AphE): the official answer gives a wrong date for the 1st call amendment
  ("20.01.2022." instead of 20 Apr 2022). Example that official sources are not error-free
  (a note on source quality).
- The body published the same reversal (GFI-POD "for public disclosure" → "for statistical
  purposes") in two addenda 4 days apart (1.4.1 on 9 May, 5.40.1 on 13 May 2022); in between, the
  official answers contradicted each other. An example of a time-dependent correct answer
  (`as_of_date`).
- Natural contradiction cluster around the correction of 13mrKpl7 (4.2 vs 4.3, corrected in
  4.2.1): `docs/data_sources.md`, natural example 2.

## Problems and decisions

- Splits are made by topic (`topic_id`), not by question, because of duplicates and shared
  corrections.
- Manual corrections never touch raw files; they live in `data/annotations/` and are applied by
  the parser.
- Open: the answer date of 3.53 (Marija checks on fondovieu.gov.hr); the call page `source_url`.
- Count discrepancy to resolve when the parser is re-run on Supek: the old CLAUDE.md speaks of
  "14 dup_groups of 2–3 near-identical questions", this note of "10 groups of literally repeated
  questions"; `docs/data_sources.md` says 286 topics. Re-run `python -m croer.ingestion.qa_parser`
  and record the printed summary here.

## Paths

- Parser outputs: `data/processed/npoo_ki/` (not in git; regenerate from the raw PDFs).
- Raw files and checksums: `data/raw/npoo_ki/`, `data/raw_manifest.tsv`.

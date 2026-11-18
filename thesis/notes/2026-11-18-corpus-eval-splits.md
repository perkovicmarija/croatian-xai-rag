# 2026-11-18: Table headers, corpus.jsonl, eval.jsonl, frozen split, pilot proposal

## Table headers and continued tables (`croer.ingestion.pdf_layout`)

Marija's review of three fixes found two header problems. A glossary table has no header row:
its first row ("TRL") is data. A table continued from the previous page (Tranzicija 2024 UzP
amend1_corr p. 47) had its continuation row taken as a header. Rules now:

- **Own header**: the leading rows that Docling or Azure flag as column headers *and* that look
  like a header. A row is rejected when any cell has more than 25 words, the row has more than
  50, a cell is only a number ("9.599", "66,97"), or its single non-empty cell starts in lower
  case (a text fragment such as "skladu je sa"). Manual fixes state `header_rows` explicitly
  (added to all 12 fix files). A top row spanning all columns is the table caption, not a
  column label.
- **Continued table**: the first block of its page, after a table that reaches the bottom 25 %
  of the previous page with the same number of non-empty columns. It inherits the caption and
  column labels of the table where it starts (`header_from_page`). Its leading rows count as a
  header only when they repeat that header (`header_repeated`); otherwise it has no header row
  of its own.
- **Continuation block**: after the (repeated) header, the rows that lack text in a column that
  is normally filled in this table (≥ 80 % of its units; a cell spanning rows is one unit, and
  a row with no cell in that column, because Docling omits empty cells, is an empty unit), up to
  the first complete row. The block is appended to the last row of the previous table, mapping
  columns by order of non-empty columns. This covers sub-rows (KI Prilog 5 p. 29: item 5 from
  p. 28, after the repeated header), text that continues in column 0 (Tranzicija 2022 Prilog 3
  p. 13) and tables whose first column is empty by design (KI Prilog 6: no merge).

Effect on 495 tables:
- 207 continue a table from the previous page: 77 repeat the header and 130 inherit it.
- In 16 of the inheriting tables the parser had flagged the first (continued or data) row as a
  header; this is now corrected.
- 11 tables on their own page had a flagged first row that is data (glossary, key-value
  tables), now treated as having no header.
- 127 own tables have a header; 161 have none, either because they are key-value or glossary
  tables or because the parser did not flag the header (not separated further).
- **98 continuation blocks merged.**

Known limit: inheritance needs the same number of non-empty columns. Where Docling misreads the
previous page, the chain breaks (e.g. Tranzicija 2022 Prilog 3 p. 11 has no labels).

All 12 manual fixes link as intended. Examples: KI Prilog 5 p. 29 merged into p. 28 and p. 30
into p. 29; Tranzicija 2022 Prilog 3 p. 13 merged into p. 12; Tranzicija 2024 UzP corr p. 47
inherits "RB | Dokument ... | Obvezno (da ili ne) | Referenca" from p. 46, and its row 10
continuation is merged. In that table, row 12's `added_text` contains "96/23" and the
highlighted note on Glavni projekt (checked).

**Natural case found** (`docs/call_timelines.md`): the original Tranzicija 2024 UzP cites the
savings rulebook as "NN 98/21, 30/22" in all six places, although NN 96/23 had been in force
since 31.08.2023. From the 1st amendment on, three places add 96/23 and three do not. This gives
an outdated reference at publication, and an inconsistency within one version.

## corpus.jsonl (`python -m croer.data.corpus`)

Passages built per the approved plan:
- the heading path is kept with every passage;
- blocks under 30 words merge with the next block of the same section; a short lead-in before
  a table becomes the table's intro, and a short block at the end of a section joins the
  previous passage;
- blocks over 300 words are split at sentence ends;
- tables of up to 300 words are one passage, larger ones one passage per row, written as
  "label: value; ..." (glossaries as "term: definition") with the caption;
- notices and the call page are separate documents; forms are one document per file (xlsx by
  sheet).

Legal acts are not included.

- **120 documents, 7,867 passages**: KI 20 documents, Tranzicija 2022 33, Tranzicija 2024 67.
- Passages by kind: text 5,640, table rows 1,695, whole tables 409, sheets 90, notices 26,
  call page 7.
- Words per passage: median 46, maximum 300; 800 passages are under 30 words (mostly table
  rows and one-paragraph sections).
- 182 passages carry `deleted_text` and 279 carry `added_text` (files in `data/processed/`,
  not in git).
- **Leak checks**: no `qa_answer` document is in the corpus. **4 official answers appear
  verbatim in a corpus document**, because the answer quotes the official text: Tranzicija
  2022 2.88 (UzP), Tranzicija 2024 2.55 (identical to the notice of 31.03.2025, published the
  same day), 5.19 (Obrazac 6) and 5.86 (UzP). These are not leaks of Q&A text into the corpus;
  they are flagged in `eval.jsonl` (`answer_verbatim_in_docs`).

## eval.jsonl (`python -m croer.data.eval_set`)

All 1,348 questions, with `as_of_date` (official answer date), the documentation valid on that
date (`valid_doc_ids`: for each document family the version with valid_from ≤ date < valid_to,
plus the notices published up to that date), `external_refs`, `external_only`, `withdrawn`,
`topic_id` and `answer_amendments`. Retrieval for a question searches only `valid_doc_ids`; the
other versions are for S3.

| Call | Questions | Valid version in corpus | Valid version missing | No date |
| --- | ---: | ---: | ---: | ---: |
| KI | 320 | 127 | **192** | 1 |
| Tranzicija 2022 | 622 | 622 | 0 | 0 |
| Tranzicija 2024 | 406 | 403 | 0 | 3 (withdrawn) |

**192 KI answers predate the 2nd amendment (11.05.2022).** The original and 1st-amendment
documents are no longer published, so for these questions the earliest available version (the
2nd amendment) is listed (`valid_version_status = later_version_only`,
`missing_valid_versions`). This needs Marija's decision (see open questions).

## Split (frozen; `data/splits/splits.json`, generated once on 18 Nov 2026)

`python -m croer.data.make_splits` with seed 42, fractions 0.6/0.2/0.2, groups = `topic_id`.
KI is split on its own (stratified by category); Tranzicija 2022 and 2024 are split together
(stratified by call and category), after merging similar topics across the two calls.

- **Cross-call merges: 3 topics.** At the automatic duplicate threshold (0.90) there are none:
  the highest cross-call similarity is 0.704. The three pairs above the review threshold (0.60)
  are the same topic (e.g. "kupnja viličara" / "nabava električnog viličara") and were merged.
  Lexical similarity can miss paraphrases.
- Counts: KI 193 / 64 / 63; Tranzicija 2022 372 / 126 / 124; Tranzicija 2024 245 / 83 / 78
  (train / validation / test).
- No group falls in two splits (checked, and guarded by `tests/test_splits_frozen.py`; the
  generator refuses to overwrite the file).

## Pilot proposal (not frozen; `scripts/pilot/propose_pilot.py`)

The pool contains 127 questions (KI train, `external_only = false`, dated, not withdrawn, citing
a call document). Only **44** of them (41 topics) have their valid documentation version in the
corpus.

The proposal has 30 questions:
- **5 chosen on purpose as natural amendment cases** (labelled):
  - 5.87: the answer cites "DOH (pozicija 4.3.1.)", struck in the 2nd amendment;
  - 5.153: deadline question; UzP says 30.06.2023, the call closed on 27.09.2022;
  - 1.4, 4.2, 5.28: official answers amended later.
- **25 drawn at random** (seed 42, one per topic) from the 41 topics with an exact version,
  proportionally by category: Ostalo 13, Prihvatljivost troškova 7, aktivnosti 2, projekta 2,
  prijavitelja 1.

List: `data/interim/pilot_proposal.tsv`. Three of the natural cases (1.4, 4.2, 5.28) are
`later_version_only`: retrieval gives the 2nd-amendment text, which is newer than the answer.

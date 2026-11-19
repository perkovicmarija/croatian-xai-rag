# Data schemas

Schemas for the corpus, passages, evaluation questions and parser outputs. Ported from the old
repository's `CLAUDE.md` (§6.2–6.3, 12 Nov 2026) and adapted to this repository's conventions
(`CLAUDE.md`, `docs/plan.md`). Where a field was renamed, the old name is listed in the mapping
table at the end. All keys and enumerated values are in English; text values (documents,
questions, answers, quotes) stay in Croatian.

## 1. Corpus document (`data/processed/corpus.jsonl`)

```json
{"doc_id": "npoo_ki_uzp_amend2", "title": "Upute za prijavitelje", "call_code": "NPOO.C1.1.2.R2-I5.01",
 "doc_type": "guidelines|annex|form|notice|call_page|qa_answer|law|tax_opinion",
 "version_id": "original|amend1|amend2", "valid_from": "2022-05-11", "valid_to": null,
 "published": "2022-05-11", "source_url": "...", "retrieved_at": "2026-11-12",
 "text": "...", "split": "corpus|conflict_injection", "synthetic": false}
```

- Every document needs version metadata (`version_id`, `valid_from`, `valid_to`). Without a
  validity date a document does not enter the corpus.
- `split = "conflict_injection"` marks the only documents allowed to carry official Q&A text
  (old or corrected answers, for the contradiction experiment). Any `doc_type = "qa_answer"` with
  another split is a leak; `croer.data.checks.check_qa_answers_only_in_conflict_split` and
  `tests/test_data_integrity.py` enforce this.
- `synthetic = true` for edited passages (S2, S4); they are never presented as official text
  (CLAUDE.md rule 8).
- `call_page` = snapshot of the call web page (status, deadlines, summary); `published` and
  `valid_from` = "Datum objave" (1 Apr 2022). It enters the corpus because it still shows the
  outdated deadline "30.06.23" (an outdatedness test case).
- `retrieved_at` = 2026-11-12 for all NPOO KI files (confirmed by Marija); set in one place:
  `src/croer/ingestion/sources.py`. `source_url` is `null` with a TODO note until Marija sends
  the call page link.

## 2. Passage (chunk)

A passage inherits all document metadata and adds its location:

```json
{"passage_id": "npoo_ki_uzp_amend2#p26.s3", "doc_id": "npoo_ki_uzp_amend2", "version_id": "amend2",
 "valid_from": "2022-05-11", "valid_to": null, "source_url": "...",
 "page": 26, "section": ["Pravila poziva", "Prihvatljive kategorije troškova"],
 "article": null, "paragraph": 3, "char_start": 1520, "char_end": 2210,
 "highlighted": true, "text": "..."}
```

- Segmentation is structure-aware: UzP and annexes by section and paragraph, notices as separate
  dated documents, laws by article (`article`) and paragraph (stavak, `paragraph`).
- `highlighted` = the passage contains text marked yellow in the PDF (changed by the amendment);
  offsets come from `guidelines_parser` (`highlights`).
- Not implemented yet: the parsers produce page records (`*_pages.jsonl`) and notice documents;
  the passage builder is the next step.

## 3. Evaluation question (`data/processed/eval.jsonl`)

```json
{"qid": "ki_3.40", "question": "...doslovni tekst iz P&O...",
 "question_type": "single_evidence|multi_passage|multi_document|time_dependent|unanswerable",
 "gold_answer": "...", "key_facts": ["..."],
 "gold_evidence": [{"passage_id": "...", "quote": "...", "verified_by": "MP|llm"}],
 "as_of_date": "2022-05-09",
 "source": {"type": "official_qa", "doc": "P&O KI", "item_no": "3.40", "code": "273pt6lNM"},
 "dup_group": "dg_273pt6lNM", "topic_id": "tg_13mrKpl7",
 "no_prior_opinion": false, "amended": false,
 "external_refs": ["EU 651/2014", "Zakon o gradnji"], "external_only": false,
 "annotator": "MP", "second_annotator": null, "split": "train|validation|test", "notes": ""}
```

- Questions are taken as they are from the official Q&A (no paraphrases, no hand-written
  questions). `source.type` is always `official_qa` for CroER-Bench.
- `as_of_date` is mandatory: the correct answer depends on the date. It is the date of the
  **valid** official answer: the latest amendment's date when the answer was amended, else the
  answer date (decision 19 Nov 2026); `valid_doc_ids` are computed for it.
- `question_type` labels the supervisor's question types; they are labelled, not written.
- `key_facts`: 1–3 short verifiable facts (deadline, amount, yes/no, condition) extracted by an
  LLM from long official answers and checked by Marija on a sample (`docs/plan.md` §5).
- `gold_evidence[].verified_by`: `MP` for evidence checked by Marija (pilot and audit sample),
  `llm` for LLM-proposed evidence that is reported as such.
- `no_prior_opinion`: the answer contains "Bez uvida u konkretnu prijavu…" (mostly partial answers).
- `external_refs`: external legal acts cited by the answer or its addenda (canonical names from
  `croer.ingestion.external_acts`: `EU 651/2014`, `Zakon o gradnji`, `Pravilnik o ...`);
  `external_only`: the answer cites external acts and no call document. Both come from
  `data/processed/<call>/qa_doc_refs.jsonl`. Pilot questions: KI with `external_only = false`.
- **Splits** are made by `topic_id`, never per question (`croer.data.splits.split_by_group`,
  fractions in `configs/experiments.yaml`). A topic always covers whole `dup_group`s.
  `check_splits_disjoint` verifies that no qid, question text, source item, `dup_group` or
  `topic_id` is shared between splits.
- When a known error exists in an official answer (e.g. 5.2 gives "20.01.2022." for the first call
  amendment, which was published on 20 Apr 2022), `gold_answer` keeps the official text and the
  error is recorded in `notes`.

## 4. Scenario instance (built from a question)

```json
{"qid": "ki_3.40", "scenario": "S0_full|S1_incomplete|S2_contradictory|S3_outdated|S4_misleading|S5_distractors",
 "origin": "natural|synthetic", "passage_ids": ["...", "...", "...", "...", "..."],
 "label": "sufficient|insufficient|unresolved_contradiction", "expected_behavior": "answer|abstain|partial|flag_conflict|answer_latest_version"}
```

Each scenario gets its own label; it is not inferred from the scenario name.

Natural S3/S2 cases carry a `change_type`, kept separate:

- `amendment` — a new version of a document or act, valid from its entry-into-force date
  (call amendments, notices, NN amending acts, EU amending regulations);
- `corrigendum` — a correction of a published text that is legally valid from the start
  (ab initio), e.g. GBER corrigendum C5 (17.05.2023, Croatian translation of Art. 17(4)): the
  text published before the corrigendum differs from the legally valid rule;
- `withdrawn_answer` / `amended_answer` — official Q&A answers withdrawn or changed by an
  addendum. All scenarios of a
question inherit the question's split.

## 5. Parser outputs (`data/processed/<call>/`, not in git)

| File | Producer | Contents |
| --- | --- | --- |
| `qa_items.jsonl` | `python -m croer.ingestion.qa_parser [--call <call>]` | One record per official question: `item_no`, `code`, `category_no`, `category_name`, `question`, `received_date`, `answer`, `answer_date`, `withdrawn`, `withdrawn_date` (answer withdrawn: "Datum povlačenja odgovora"; then `answer_date` is null), `amendments[]` (`item_no`, `text`, `date`, `date_raw` when the source date is invalid), pages, `no_prior_opinion`, `text_repairs`, `manual_fixes`, `dup_group`, `topic_id`, provenance |
| `qa_parse_issues.jsonl` | same | Blocks that failed validation, with pages and raw lines (never repaired by guessing) |
| `qa_similar_pairs.csv` | same | Question pairs with similarity 0.60–0.90 for manual review (UTF-8 with BOM, `;`) |
| `npoo_ki_uzp_amend2_pages.jsonl` | `python -m croer.ingestion.guidelines_parser` | One record per UzP page: `text`, `headings`, `section_at_start`, yellow `highlights` with offsets |
| `notices.jsonl`, `call_page.jsonl` | `python -m croer.ingestion.notices_parser --call <call>` (call page PDF) or without `--call` (KI `notices.txt`) | One corpus document per dated notice (`doc_type = "notice"`, `version_id = "original"`, `split = "corpus"`, `valid_from` = publication date, `call_code`, `attachments`); the call page as its own document (`version_id = "snapshot"`) |
| `qa_doc_refs.jsonl` | `python -m croer.ingestion.qa_doc_refs` | Per question: `docs` (documents the answer refers to, with evidence snippets), `external_refs`, `external_only`, `eu_types`; also writes `docs/qa_document_dependencies.md` |

## 6. Manual fixes (`data/annotations/qa_manual_fixes.jsonl`, in git)

Applied by the Q&A parser. One JSON object per line; `note` texts are Marija's annotations and stay
as written.

| `action` | Fields | Effect |
| --- | --- | --- |
| `set_field` | `item_no`, `code`, `field` (`question`, `received_date`, `answer`, `answer_date`), `value`, `note` | Overrides one field of one block; both `item_no` and `code` must match, unused fixes are reported |
| `link_duplicates` | `codes` (2+) | Forces the codes into one `dup_group` |
| `unlink_duplicates` | `codes` (2+) | Prevents automatic grouping of the pair |
| `topic_group` | `topic` (`tg_…`), `codes` (2+) | Puts the whole `dup_group` of every code into the topic; the topic becomes `topic_id` |

## 7. Mapping from the old repository

| Old (`croatian-rag-reliability`) | New (this repository) | Why |
| --- | --- | --- |
| `version` | `version_id` | CLAUDE.md passage fields |
| `topic_group` (field) | `topic_id` | CLAUDE.md: every question carries a `topic_id`; the annotation action keeps its old name `topic_group` so the annotation file is unchanged |
| `split: dev\|test` | `split: train\|validation\|test` | `configs/experiments.yaml` |
| `check_dev_test_disjoint` | `check_splits_disjoint` | three splits |
| `category: standard\|incomplete\|contradictory\|outdated\|multi_source` | `scenario` S0–S5 + `question_type` | `docs/plan.md` §5 |
| `question` (shortened/paraphrased) + `question_original` | `question` (verbatim official text) | questions are taken as they are |
| `source.type: official_qa\|constructed` | `official_qa` only | no hand-written questions |
| `gold_evidence[].chunk_id` | `gold_evidence[].passage_id` | naming |
| `data/interim/npoo_ki/` | `data/processed/npoo_ki/` | this repository has no `interim/` |
| `runs/<date>_<name>/` | `results/` | this repository's layout |

## 8. Built corpus and evaluation set (18 Nov 2026)

`data/processed/corpus.jsonl` (`python -m croer.data.corpus`), one passage per line:
`passage_id`, `doc_id`, `call`, `call_code`, `doc_type`, `version_id`, `valid_from`, `valid_to`,
`source_url`, `source_file`, `page`, `section` (heading path), `kind` (`text`, `table`,
`table_row`, `sheet`, `notice`, `call_page`), `text` (valid text, struck text removed),
`deleted_text`, `added_text`, `n_words`, `table_rows`, `synthetic`, `split`.
`data/processed/corpus_docs.jsonl`: one record per document (metadata, source).

`data/processed/eval.jsonl` (`python -m croer.data.eval_set`), one question per line:
`question_id` (`<call>:<item_no>`), `call`, `call_code`, `code`, `item_no`, `category_no`,
`category_name`, `question`, `answer`, `answer_amendments`, `answer_date` (date of the first
answer), `as_of_date` (date of the valid answer: latest amendment if amended), `as_of_date_source`
(`answer` / `latest_amendment` / `answer_amendment_undated`), `as_of_date_issue`,
`withdrawn`, `withdrawn_date`, `topic_id`, `external_refs`, `external_only`, `doc_refs`,
`valid_doc_ids`, `valid_version_status` (`exact` / `later_version_only` / `no_date`),
`missing_valid_versions`, `answer_verbatim_in_docs`.

`data/splits/splits.json` (frozen): `questions` {question_id: split}, `question_groups`,
`cross_call_merges`, `counts`, seed, fractions, git hash.

`data/annotations/table_fixes/<fix_id>.json`: manual table fix (PDF sha256, page, table box,
`header_rows`, `method`, `verified_by`, cells with row, col, spans, text, box).

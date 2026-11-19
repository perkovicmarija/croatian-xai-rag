# Annotation review app and draft fixes (19 Nov 2026)

## What was done

- **Review app**: a Streamlit app (`src/croer/review/`, `docs/review_app.md`) for reviewing the
  pilot evidence draft. It replaces ticking `data/interim/pilot_review.md`.
  - It reads the structured draft, eval set and corpus.
  - Per question it shows:
    - the question and the valid official answer (latest amendment highlighted, the superseded
      answer in grey);
    - natural-case notes, document version and warnings (eNPOO form, external acts, a valid
      answer given under a newer document version);
    - key facts with Točno / Izbaci / Ispravi and a field for missing facts;
    - candidate passages ordered full, partial, then best rank, each with labels, ranks,
      version, a reconstruction mark and the rationale;
    - other candidates;
    - passages suggested by the official answer text (BM25);
    - BM25 search restricted to `valid_doc_ids`.
  - Each change is saved at once to `data/annotations/pilot_review_decisions.jsonl` (one record
    per question, `verified_by`, timestamps, sha256 of the draft).
  - "Gotovo" commits and pushes that file.
  - `scripts/pilot/finalize_review.py` builds `data/annotations/pilot_evidence.jsonl`, the format
    the scenario builder, the answer judge and `retrieval_eval.py` read.
- **Security on the shared login node**: the server binds to 127.0.0.1 only and the URL carries a
  random token.
- **Environment**: new venv `$WORK/venvs/review` on host Python 3.11 with streamlit 1.67.0. It
  runs outside the container so git works.
- **Tests**: `tests/test_review.py` has 10 tests:
  - store, checks, final format, CLI overwrite protection, compatibility with the scenario
    builder and restricted search;
  - two UI tests with Streamlit AppTest: the token, and clicks saved and visible after a reopen.

  A headless render of all 30 pilot questions took about 0.1 s each, with no exception.

## Draft fixes (Marija's three points)

1. **Amended answers (1.4, 4.2, 5.28)**.
   - The key facts were re-extracted from the latest amendment (Luna, new prompt
     `key-facts-amended-v1`, 3 calls).
   - The support of their 96 candidates was re-judged against the amendment text.
   - The old facts and labels stay in the draft as `key_facts_superseded` and
     `support_superseded`, and the app shows them in grey.
   - Support counts (full/partial/none), before → after:

     | Question | Before | After |
     | --- | --- | --- |
     | 1.4 | 0/7/27 | 0/10/24 |
     | 4.2 | 0/3/29 | 0/4/28 |
     | 5.28 | 1/3/26 | 0/4/26 |

   - Script: `scripts/pilot/refresh_amended_facts.py`.
2. **5.101** in KI is **not withdrawn** (`withdrawn = false`). The three withdrawn answers are
   Tranzicija 2024 1.23, 3.62 and 5.101. It stays in the pilot.
3. **5.102 and 5.106**: both have the 2nd-amendment documents in `valid_doc_ids`. The answer
   date is 13.05.2022 and the 2nd amendment is valid from 11.05.2022.
   - 5.102: the passage with the answer, `npoo_ki_uzp_amend2#0049` (UzP p. 13, "VAŽNO!"), is
     in the corpus. Question-based retrieval missed it because the question is about scoring and
     the answer about combining aid types. It is the first answer-based suggestion in the app.
   - 5.106: the answer points to the instructions of the eNPOO application form (Prijavni
     obrazac), which is not a file and not in the corpus. The app warns. A likely "no evidence"
     case (insufficient by construction).

## Found while checking

- **5.28**: the valid answer (amendment of 13.05.2022) was given after the 2nd amendment came
  into force (11.05.2022). `valid_doc_ids` follow the original answer date (04.05.2022, i.e.
  amend1_reconstructed). The app warns. Whether the reference answer should be checked against
  amend2 is a methodology question for Marija.
- The text of `npoo_ki_uzp_amend1_reconstructed#0049` equals the amend2 text, although the 5.102
  answer says the point was "corrected in the 2nd amendment". The reconstruction cannot restore
  changes that carry no strike or highlight markup. This is relevant to S3 version counterparts;
  to keep in mind when writing up the reconstruction.

## Files

- Code: `src/croer/review/{store,app,__main__,finalize}.py`,
  `scripts/pilot/finalize_review.py`, `scripts/pilot/refresh_amended_facts.py`.
- Data: `data/annotations/pilot_evidence_draft.jsonl` (3 records updated) and
  `data/annotations/pilot_review_decisions.jsonl` (created by the app).

## Follow-up: as_of_date of amended answers (Marija's decision)

- Rule: `as_of_date` is the date of the valid (latest) answer, and `valid_doc_ids` are
  recomputed for that date. The first answer's date is kept as `answer_date`
  (`croer.data.eval_set`).
- Eval set: 23 amended answers have a dated amendment. `valid_doc_ids` changed for 16 of them:

  | Call | Questions |
  | --- | --- |
  | KI | 5.28, 5.40, 5.50 |
  | Tranzicija 2022 | 1.17, 1.18, 2.1, 5.16, 5.81 |
  | Tranzicija 2024 | 1.27, 2.3, 2.9, 2.45, 5.67, 5.87, 5.164, 5.166 |

- KI 5.28, 5.40 and 5.50 move from amend1_reconstructed to the 2nd amendment and become `exact`.
- Pilot: only 5.28 changes. 1.4 (amended 09.05.) and 4.2 (02.05.) are before the 2nd
  amendment of 11.05.2022.
- 5.28 candidates were recomputed: 30 passages, Luna 0 full / 3 partial / 27 none. The old
  candidates are kept as `candidates_superseded` (`scripts/pilot/refresh_valid_date.py`).
- Splits: `splits.json` is untouched. A split generated from the new eval into a scratch file is
  identical, apart from the 7 questions moved by the documented one-off change of 19 Nov.
- Tests: `tests/test_eval_dates.py`.

# Annotation review app

A small Streamlit app for reviewing key facts and gold evidence per question. It replaces ticking
`data/interim/pilot_review.md`. It reads the structured files directly: the evidence draft, the
eval set and the corpus. It never parses Markdown.

Code: `src/croer/review/`
- `store.py`: decisions file, checks, final format.
- `app.py`: the user interface.
- `__main__.py`: the launcher.
- `finalize.py`: builds the final annotations.

Tests: `tests/test_review.py`. The UI tests use Streamlit's AppTest and run only in the review
venv; the dev venv skips them.

## Start (Supek login node)

The app runs on the login node. It is light: no model, no GPU, only BM25 over the corpus in
memory. From `~/croatian-xai-rag`:

```
PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/review/bin/python -m croer.review data/annotations/pilot_evidence_draft.jsonl
```

The command prints a URL of the form `http://127.0.0.1:<port>/?token=<random>`.
- The server binds to **127.0.0.1 only**. The login node is shared, so it is not reachable from
  other machines.
- The random token keeps other users of the same node out: without it the app shows only an
  error.
- The port is the first free one from 8501.

To open the app:
- **VS Code Remote-SSH**: VS Code forwards the port automatically ("Ports" tab). Open the printed
  URL, keeping the token. If VS Code chose another local port, change the port in the URL.
- **Plain SSH from Windows PowerShell** (alternative):
  `ssh -L 8501:127.0.0.1:<port> mperkovi2@<supek login host>`, then open
  `http://127.0.0.1:8501/?token=...` locally.

Stop the app with Ctrl+C in the terminal. Nothing is lost: see "Saving".

Options:

| Option | Default | Meaning |
| --- | --- | --- |
| `--annotator` | `M.P.` | stored as `verified_by` |
| `--decisions` | derived | `<prefix>_review_decisions.jsonl` in `data/annotations/`; for a second annotator, `_<initials>` is appended (e.g. `pilot_review_decisions_ab.jsonl` for `A.B.`) |
| `--eval`, `--corpus` | `data/processed/eval.jsonl`, `corpus.jsonl` | |
| `--notes` | `data/splits/pilot.json` | `natural_cases` notes shown per question (optional) |
| `--port` | 8501 | first port to try |
| `--no-git` | off | do not commit and push on "Gotovo" |

The app is generic. Any draft JSONL with `question_id`, `key_facts` and `candidates` (and
optionally `key_facts_superseded`) works. The same app serves the full set and a second
annotator: give another `--annotator` and the decisions go to a separate file.

## Screen

**Sidebar**
- All questions with their status: ⚪ not started, 🟡 in progress, ✅ done.
- Progress counter.
- A "commit and push now" button with the result of the last git operation.

**Main page**

1. **Question header**
   - Withdrawn answers are flagged in red.
   - The natural-case note, if the question has one.
   - Documentation version: `valid_version_status` and the version ids in `valid_doc_ids`.
   - Warnings:
     - the answer points to the eNPOO application form (not in the corpus);
     - the answer points to external acts;
     - the valid (amended) answer was given when other document versions were already valid.
2. **Official answer**
   - If the answer was amended, the latest amendment is shown as the valid answer.
   - The superseded answer is shown in grey.
3. **Key facts**
   - Each fact has three buttons: Točno / Izbaci / Ispravi. "Ispravi" opens a field for the
     corrected text.
   - Clicking the selected button again does nothing. The small ↺ button clears the decision
     (fixed 8 Dec 2026: the second click used to clear it silently).
   - Facts from the superseded answer are shown in grey, for comparison only.
   - "Nedostaje činjenica" takes one fact per line. An optional kind prefix such as `rok: ...` sets
     the kind: rok, iznos, da_ne, uvjet, dokument or ostalo.
4. **Evidence**
   - The model's full and partial candidates first, then the best rank.
   - Each passage shows:
     - the "dokaz" checkbox;
     - the model's label (and, for amended answers, the label against the superseded answer);
     - its BM25 and BGE-M3 ranks;
     - the document version and validity;
     - a "rekonstruirano" mark for KI text rebuilt from amendment markup;
     - the model's rationale;
     - the text, folded when long.
   - Folded below:
     - "Ostali kandidati": the candidates the model rated as no support;
     - "Prijedlozi po tekstu službenog odgovora": the 5 passages most similar to the valid answer
       by BM25 that are not candidates;
     - a BM25 search restricted to the question's `valid_doc_ids`.

   The answer-based suggestions are an annotation aid, not retrieval. The official answer is used
   only as a search query and never enters the corpus.
5. **Finish**
   - "Nijedan odlomak ne sadrži odgovor".
   - A note field.
   - "Gotovo → sljedeće". The button is disabled while something is missing:
     - a fact without a decision;
     - a correction without text;
     - no fact left;
     - neither evidence nor "no evidence" ticked;
     - both evidence and "no evidence" ticked.

## Saving

Every change is written immediately to the decisions file. Checkboxes and buttons save at once;
text fields save when you click outside them. There is one record per question, and the file is
rewritten atomically.

The app re-reads the file on every interaction, so after closing and reopening, everything is
there.

"Gotovo" also commits only the decisions file and pushes it, in the background. The result
appears in the sidebar. Changing a done question keeps it done while it still passes the checks;
otherwise it goes back to "in progress".

Decisions record (`review-decisions-v1`):

```json
{"question_id": "npoo_ki:1.4", "status": "done", "verified_by": "M.P.",
 "started_at": "...", "updated_at": "...", "done_at": "...",
 "input": {"path": ".../pilot_evidence_draft.jsonl", "sha256": "..."},
 "facts": {"0": {"draft_text": "...", "decision": "correct|drop|fix", "text": "..."}},
 "missing_facts": "rok: ...", "evidence": {"<passage_id>": "candidate|other_candidate|answer_match|search"},
 "no_evidence": false, "note": "", "app_version": "review-decisions-v1"}
```

## Final annotations

When every question is done, build the final file:

```
PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/finalize_review.py
```

This writes `data/annotations/pilot_evidence.jsonl` (`reviewed-evidence-v1`), which the pilot
reads automatically:
- the scenario builder (`gold_passage_ids`, used as is, without the draft cap of 3);
- the answer judge (`key_facts`);
- `retrieval_eval.py` (reviewed gold, output `pilot_recall.json`).

The script is strict and writes nothing if any of these checks fails:
- every question must be done;
- every reviewed draft fact must be unchanged;
- every evidence passage must be in the corpus and in the question's `valid_doc_ids`.

It also protects existing output:
- it does not replace an existing output that would change without `--force`;
- `--allow-incomplete` writes only the done questions, and only together with an explicit
  `--out`.

Commit and push the output immediately (CLAUDE.md rule 14).

## Environment

The review venv is `/lustre/scratch/mperkovi2/venvs/review` (19 Nov 2026). It uses the login
node's `/usr/bin/python3.11`, which has SSL, and has streamlit 1.67.0, numpy, pyyaml and pytest.
It was installed with uv from the dev venv. It runs outside the container, so `git` is available
for the commits.

```
/usr/bin/python3.11 -m venv --without-pip /lustre/scratch/mperkovi2/venvs/review
/lustre/scratch/mperkovi2/venvs/dev/bin/uv pip install --python /lustre/scratch/mperkovi2/venvs/review/bin/python streamlit numpy pyyaml pytest
```

## Judge check (blind)

The second mode of the app is the manual check of the LLM answer judge (plan §8). Start it with:

```
PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/review/bin/python -m croer.review --judge data/annotations/judge_check_sample.jsonl
```

- **Sample**: `data/annotations/judge_check_sample.jsonl`, 150 answers, frozen (seed 42) and built
  by `scripts/pilot/judge_check_sample.py`.
  - Only answers gpt-6.2-astra actually scored, from pilot-v1-c2 and pilot-v2.
  - 25 per model and run.
  - Round-robin over scenarios, with Astra's verdicts mixed.
  - At most 2 per question, model and run.
  - The 5.153 S0 answers are always included.
  - The order is random.

  An earlier, unused sample is archived in `data/annotations/archive/`.
- **Blind**: the sample file holds only what the rater sees. Model, run, scenario and every
  judge's verdict are in `judge_check_key.jsonl`, which the app never reads.
- **Shown**:
  - the judge's rules plus Marija's clarifications, at the top;
  - the question and the valid official answer;
  - the key facts **with corpus support**;
  - the system answer;
  - the gold passages behind "Prikaži prave odlomke".
- **Rating**: for every fact Pokrivena / Djelomično / Nedostaje / Proturječna; the number of wrong
  claims (0–5+); an overall score of 1 / 0,5 / 0; and an optional note. Every click is saved at
  once, with a progress bar (e.g. 37/150).
- **Saving**: `data/annotations/judge_check_ratings.jsonl`; "Gotovo" commits and pushes it.
- **Agreement**: `scripts/pilot/judge_agreement.py` gives Cohen's κ for Astra, Luna and Sol at
  fact level and for "correct ≥ 0.5", plus wrong claims (`results/pilot/judge_agreement.json`).
  The largest disagreements with Astra are written to `results/pilot/judge_disagreements.md`.
- **Proposals (optional)**: `data/annotations/judge_check_proposals.csv` with the columns
  `item` (the app's item number or the item id), `question_id`, `facts`
  (`1=pokrivena;2=nedostaje;3=proturječna`; values pokrivena / djelomično / nedostaje /
  proturječna), `wrong_claims` (number), `wrong_claims_text` (claims separated by ` | `),
  `overall` (1, 0.5 or 0) and `note`.
  - For an item without a rating record the form is pre-filled from the proposal. Edits stay in
    the session, and nothing is saved as the rating until "Gotovo".
  - The final record then keeps the original proposal (`proposal`) and the fields the rater
    changed (`changed_from_proposal`).
  - Items that already have a record ignore the proposal.
- **Blind readable export**: `scripts/pilot/export_judge_check_blind.py` writes
  `data/annotations/judge_check_blind.md` (not in git): item numbers and fact numbers as in the
  app, the valid official answer, the facts with corpus support and the system answer.
- **Second round** (9 Dec 2026): `python -m croer.review --judge data/annotations/judge_check_sample.jsonl --round 2`
  reads `judge_check_proposals_v2.csv` (same format) and saves to `judge_check_ratings_v2.jsonl`.
  The first round (`judge_check_ratings.jsonl`) is untouched. `judge_agreement.py` reports the
  second round as its own version.
- **Corrections** after discussing disagreements: `data/annotations/judge_check_corrections.jsonl`
  (laid over the first-round ratings in the "corrected" version; the originals are unchanged).
- **Round 3, independent** (9 Dec 2026): `python -m croer.review --judge data/annotations/judge_check3_sample.jsonl --round 3`.
  40 new answers (`scripts/pilot/judge_check3_sample.py`), no proposals (any proposals file is
  ignored), the v3 judge rules, the round-2 display. Saved to `judge_check_ratings_v3.jsonl`;
  compared with the v3 verdicts of Astra and Sol.


# Pilot explorer (read-only, plus the Simulator page)

A local Streamlit app that shows everything the pilot produced in one place: main tables and
figures, every context, the full detail of a question, risk-coverage curves with the ranking
behind them, the judge check and the groundedness check. Same stack and start-up as the review
app (`docs/review_app.md`): Streamlit from the `review` venv, bound to 127.0.0.1, random token.

Code: `src/croer/explore/`
- `data.py`: read-only data layer (no Streamlit, no pandas).
- `views.py`: the six pages (UI text in Croatian).
- `meeting_view.py`: the walkthrough page "Pilot".
- `app.py`: navigation; `__main__.py`: launcher.

Tests: `tests/test_explore.py`. Data tests run in the dev venv (skipped where `results/` is
missing); the page tests (every page × both runs × both judges) use Streamlit's AppTest and run
only in the review venv.

## Rules

The rules below hold for every page except **Simulator** (see its section).

- **Read only.** It opens files in `data/`, `results/`, `thesis/` and `docs/natural_cases.md` for
  reading and never writes to them (a test blocks every write mode while the loaders run).
- **No new numbers.** It calls no model or judge and recomputes no metric. AURC, κ,
  groundedness shares and the 2×2 table are shown as stored. The only operations are lookups,
  joins by `scenario_id`, sorting, and simple comparisons for filters (e.g. "Astra and Sol
  disagree" = their stored `correct` lie on different sides of 0.5; "A3 and XES diverge" =
  difference of their within-model ranks, a filter, not a metric).
- **Missing file = clear message.** If a file does not exist the page says which one
  (`Nedostaje datoteka: …`) and shows nothing for that part; nothing is guessed.
- **127.0.0.1 only** (the Supek login node is shared) plus a random token in the URL.

Per-context method scores (XES probability, A2, A3, every other method), per-passage Shapley and
leave-one-out values and relevance are written by `scripts/pilot/analyze.py` into
`feature_rows` of `analysis_*.json` (added 9 Dec 2026; re-running gave identical AURC and other
numbers for all four pilot-v2 variants). The explorer only reads them.

## Start

On the Supek login node, from `~/croatian-xai-rag`:

```
PYTHONPATH=src $WORK/venvs/review/bin/python -m croer.explore
```

The menu shows two pages, **Pilot** (basic results, one scrolling page) and **Primjer** (one
question step by step). Add `--all` to show every detail page listed below.

It prints `Open: http://127.0.0.1:<port>/?token=<token>`. The port is the first free one from
8601 (so it does not clash with the review app on 8501). Stop with Ctrl+C.

## Tunnel (Windows PowerShell, on your own computer)

In a **new PowerShell window** (not in the Supek terminal), with the port the app printed
(8601 below):

```
ssh -L 18601:127.0.0.1:8601 supek
```

Leave that window open and open `http://127.0.0.1:18601/?token=<token>` in the browser (the
printed URL with the port changed to 18601). A local port above 10000 avoids the Windows
"bind … Permission denied" error seen with 8501.

The tunnel must reach the same login node the app runs on. The app prints nothing about the
node; check with `hostname` in the Supek terminal. If the
`supek` alias lands on another node, go through it explicitly:

```
ssh -L 18601:127.0.0.1:8601 -J supek <user>@<login node>
```

In VS Code Remote-SSH the port can also be forwarded from the "Ports" tab.

## Pages

Top: run (pilot-v2 by default: the model always answers and XES decides whether the answer is
released or the system says "I don't know"; or pilot-v1-c2: the model itself may abstain) and
judge (Astra v3 by default, or Sol v3).
Every page has a short "Kako čitati ovu stranicu" note and a "Što znače kratice" glossary;
short codes (S0–S5, E2E, B0, A1–A5, M1–M5, XES, Oracle) are shown with a friendly name next to
them (`SCEN_HR`, `METHOD_HR` in `views.py`).

- **Pilot** (start page, 20 Dec 2026, for the meeting with the supervisor;
   `meeting_view.py`): the pilot in nine tabs, in the order data → versions and outdated
   documents → scenarios → annotation → checks → model answers → grading → XES → plan. Counts
   are read from `corpus_docs.jsonl`, `corpus.jsonl`, `eval.jsonl`, `scenarios.jsonl`,
   `pilot_evidence.jsonl`, `results/retrieval/pilot_recall.json`, `report_tables*.json`,
   `judge_agreement.json`, `groundedness.json`, the v3 analysis and `xes_frozen_halves.json`.
   The parsing figures (43 PDFs, 1,204 pages, 495 tables, 86 flagged) exist only in
   `thesis/notes/2026-11-18-full-layout-run.md` and are shown with that source. Each tab links
   to the page with the detail. Basic results only: a few numbers and one highlighted sentence per tab (scenario table; XES = A1, A3, XES AURC).
- **Kako sve radi**: a short plain-Croatian history of what was run (dry run,
   pilot-v1, pilot-v1-c2, pilot-v2, 27B pending; judges, judge-check rounds, groundedness,
   retrieval; counts read from the files), then the path of one real pilot question step by step
   (question and official answer, key facts, passages, "may stay silent" vs "always answers",
   the judge and what "correct" means, groundedness and what "not supported" means, the decision
   module, AURC). The example question is picked from the data (default: first where the v2
   answer is correct but has an unsupported claim and v1-c2 stayed silent); any can be chosen.
0. **Uvod i rezultati**: the idea of the pilot in plain Croatian (the question, the scenarios,
   how answers and the decision module are judged, what A2/A3/XES are), where to find what, and
   "Što smo zasad naučili": sentences assembled from the result files at every load (best method
   per model, XES against random order, the Sol check, round-3 κ, groundedness shares), with no
   number typed in by hand.

1. **Pregled**: AURC (binary, main) for the four variants (Astra/Sol × `correct` /
   `correct_facts_only`) with the random column (A1) and methods worse than random in red;
   graded AURC; judge agreement in all three rounds with the provenance note; groundedness by
   model and scenario; the 2×2 table; the Croatian figures.
2. **Svi konteksti**: one table of every context (question, scenario, model, correct Astra and
   Sol, wrong claims, claims not supported by the passages, XES probability, A2, A3), sortable,
   with filters (Astra/Sol disagree; wrong but grounded; XES confident but wrong; A3 and XES
   diverge; natural cases). A row click opens the context.
3. **Pitanje**: question with date, official answer with all amendments, key facts with
   evidence status, gold passages; per scenario the three models side by side (answer, refusal,
   citations with cited gold marked ★, Astra and Sol verdicts per fact with wrong claims and
   rationale, correct, groundedness claims with supporting passages, XES signals, A2, A3,
   Shapley and leave-one-out per passage); the context passages [D1]–[Dk] with role (gold,
   synthetic, outdated, …).
4. **Krivulje**: risk-coverage curves per model with methods on/off and the random line; for a
   method, the first 20 and last 20 contexts in its order, marked correct/incorrect, clickable.
5. **Sudac**: round 3 (M.P.'s 40 ratings) next to Astra v3 and Sol v3 with disagreements
   highlighted; rounds 1 and 2 apart, marked as model proposals reviewed by M.P., with the 10
   later round-1 corrections flagged. Below round 3, two items side by side (question, official answer, system answer, M.P. wrong claims, note, save times); default `cae5342f15` vs `f5044deef3` (suspected copied text, 9 Dec).
6. **Utemeljenost**: the 20 checked claims with decisions and provenance (proposed by Claude,
   reviewed and accepted by M.P.); a click on a 2×2 cell lists those answers (and warns if the
   list does not match the count in the file).

7. **Simulator** (10 Dec 2026, Marija's request): see the next section.

## Simulator page

Pick a pilot question and a generator, build a context, generate, and see how XES decides.
Code: `src/croer/explore/simulator_view.py` (UI), `src/croer/simulator/core.py` (queue, PBS
control, scoring, judge), `src/croer/simulator/worker.py` (GPU), `scripts/supek/simulator_worker.pbs`.

- **Context**: load a pilot situation (S0–S5, E2E, B0), retrieve with a method
  (`croer.retrieval.hybrid`: RRF, RRF raw, BM25 lemma/raw, BGE-M3, RRF + reranker where scores
  exist; k ≤ 6), or add/remove passages by hand (gold, top-20 of a method, BM25 search in the valid
  documents, passages from versions not valid on the question date for a manual S3). A passage
  text can be edited (e.g. a wrong number); it is then marked synthetic with `edited_from` and its
  relevance uses the source vector, as in the pilot. At most 6 passages (Shapley needs 2^k calls).
- **Generation**: pilot-v2 settings (always answer, max 512 tokens, temperature 0, seed 42). If
  the context is identical to a pilot-v2 context (same passage ids and texts), the stored pilot
  record (with its Astra v3 verdict) is shown and no GPU is used. Otherwise the request goes to a
  file queue (`results/simulator/queue/<model>/`) and the GPU worker runs
  `croer.generation.runner.run_model` on it (answer, sufficiency over all subsets, contradiction,
  support, answer log-probs; same LLM cache as the pilot). Results: `results/simulator/out/<id>/`.
- **GPU worker**: started by the "Pokreni GPU" button (qsub, 1 GPU, walltime 2 h), one model per
  job; stops after 30 idle minutes, on "Ugasi GPU" (stop file + qdel) or at walltime. Worker
  state: `results/simulator/workers/<model>.json`; log: `results/simulator/logs/`.
- **XES**: `croer.decision.features` on the new record, then the pilot XES (M6, Astra v3,
  correct ≥ 0.5) exported as plain numbers by `scripts/pilot/export_xes_folds.py`
  (`results/simulator/xes_models.json`; checked against the stored pilot scores, max difference
  2e-16). A pilot question is scored by the fold that left it out, as in the pilot. The page shows
  the probability, a threshold slider (no threshold has been chosen; default 0.5), the
  per-feature contribution (coefficient × standardised value, in log-odds), Shapley/LOO per
  passage, A2/A3/A4, and percentiles against the pilot contexts of that model.
- **Judge**: only on a click ("Ocijeni Astrom"), Astra v3 with the judge-of-record settings,
  cached. Paid (about 0.01 USD per answer).
- **Never** offers validation or test questions (only the 30 pilot questions, all train).

## Files it reads

| File | Used for |
| --- | --- |
| `results/pilot/<run>/judged_astra_v3/<model>.jsonl`, `judged_sol_v3/<model>.jsonl` | answers, citations, passages, verdicts, correct |
| `results/pilot/<run>/analysis_[correct_facts_only_]judged_{astra,sol}_v3_thr0.5.json` | AURC tables; per-context scores (XES, A2, A3), signals, Shapley, LOO |
| `results/pilot/<run>/grounded/<model>.jsonl` | groundedness claims per context |
| `results/pilot/<run>/groundedness.json`, `groundedness_judged_sol_v3.json` | groundedness by model × scenario, 2×2 table |
| `results/pilot/<run>/risk_coverage_astra_v3_binary.csv` (and `_sol_v3_` if it exists) | curves |
| `results/pilot/judge_agreement.json` (via `thesis/tables/pilot/judge_agreement.md`) | κ for rounds 1–3 |
| `data/processed/scenarios/pilot/scenarios.jsonl` | passage roles, synthetic edits, scenario labels |
| `data/processed/eval.jsonl` | question, dates, official answer, amendments |
| `data/processed/corpus.jsonl` | text of gold passages |
| `data/annotations/pilot_evidence.jsonl` | key facts, evidence status, gold passages |
| `data/annotations/judge_check3_sample.jsonl`, `judge_check3_key.jsonl`, `judge_check_ratings_v3.jsonl` | round 3 |
| `data/annotations/judge_check_sample.jsonl`, `judge_check_key.jsonl`, `judge_check_ratings.jsonl`, `judge_check_ratings_v2.jsonl`, `judge_check_corrections.jsonl` | rounds 1 and 2 |
| `data/annotations/grounded_check_<run>_key.jsonl` | the 20 checked claims |
| `docs/natural_cases.md` | list of natural cases (summary table) |
| `thesis/figures/pilot/hr/*.png`, `thesis/tables/pilot/judge_agreement.md` | figures, κ table |

Files that do not exist for pilot-v1-c2 (no groundedness check, no v3 analysis, no Sol curve
file) are reported as missing on the page.

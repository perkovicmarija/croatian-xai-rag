# What this thesis is about

Master's thesis of Marija Perković (FER): reliability and explainability of RAG over Croatian text, on real applicant questions and official answers for three NPOO funding calls, with all versions of the call documentation.

The main contribution is XES: a decision module on top of a generator that always answers. After the answer is written, XES uses reliability signals (relevance, sufficiency, contradiction, document validity, reliance via Shapley values, uncertainty) to decide whether to show the answer, with the passage it relies on, or to abstain and say why.

Everything else (dataset, scenarios S0–S5, LLM judge, groundedness check) exists to build, train and fairly evaluate XES. When choosing what to work on, prefer what improves or explains XES. After the pilot, the single signal A3 (u_support) beats XES, so the next work is understanding and improving XES: per-feature AURC, ablations, a compact XES built around u_support, and implementing and evaluating its explanations.

# croatian-xai-rag: instructions for Claude Code

## Project

Master's thesis of Marija Perković (FER, University of Zagreb, Data Science profile), supervised by
Assoc. Prof. Marina Bagić Babac. Thesis task no. 1696: "Assessing the reliability and explainability
of retrieval-augmented generation systems over Croatian text data". Submission 12 Feb 2027, defence
by 26 Feb 2027.

Goals, in order: a strong thesis, at least one published paper, and ideally something useful that
Croatian companies could use. The supervisor left the choice of LLM and vector database to Marija;
choices are made to maximise the chance of publication.

Three contributions:
- **C1 CroER-Bench**: **official** Croatian questions with **official answers**, primarily the Q&A
  of the NPOO call "Komercijalizacija inovacija" (about 320 questions), later Tax Administration
  opinions over tax laws from Narodne novine. Outdated, contradictory and insufficient cases occur
  naturally; controlled evidence scenarios S0–S5 (full, incomplete, contradictory, outdated,
  misleading, distractors) are built automatically from these questions.

  The supervisor does not mind which data is used, but questions must be official, not written by
  hand. This replaces the legislation-with-hand-made-questions domain of `docs/mentor_plan_hr.md`.
- **C2 XES-RAG**: an answer/abstain decision from features z = [r, s, c, t, a, u]
  (relevance, sufficiency, contradiction, temporal validity, attribution, uncertainty).
- **C3 analysis**: does document attribution (LOO, Shapley) add anything beyond sufficiency, NLI and
  temporal checks, and how faithful and stable are explanations under bad evidence?

## Key documents (read before larger changes)

| File | Contents |
| --- | --- |
| `docs/status.md` | **current state, open decisions, next steps, running jobs; read first in every session** |
| `docs/plan.md` | shared plan: strategy, related work, venues, RQs, data, implementation, baselines, evaluation, schedule, risks |
| `docs/data_sources.md` | NPOO and Tax Administration data: what exists, what is parsed, natural examples, **data rules** |
| `docs/call_timelines.md` | version timelines of the three NPOO calls (amendments, notices, natural outdated cases) |
| `docs/literature_review.md` | literature review of about 30 papers (only cite numbers from here or from the paper itself); Croatian original in `docs/literature_review_hr.md` |
| `docs/schemas.md` | JSON schemas: corpus documents, passages, questions, scenarios, parser outputs, manual fixes |
| `docs/research_tips.md` | practical tips from the literature (check numbers before citing) |
| `docs/qa_document_dependencies.md` | which documents the official answers refer to (generated) |
| `docs/merge_old_repo.md` | one-off task (done 17 Nov 2026): merge of the old repository; report in `thesis/notes/2026-11-17-merge.md` |
| `docs/mentor_plan_hr.md` | the supervisor's original detailed plan (Croatian); `plan.md` extends it, it does not replace it |
| `docs/thesis_task.md` | official thesis task (English translation + Croatian original) and deadlines |
| `docs/decisions.md` | decision log and open questions for the supervisor |
| `docs/supek.md` | Supek environment, paths and common commands |
| `docs/explorer.md` | read-only pilot explorer (Streamlit, `croer.explore`): start command, tunnel, pages, files it reads |
| `docs/review_app.md` | annotation review app (Streamlit): start command, screen, saving, final annotations |
| `thesis/outline.md` | thesis chapter structure and what each chapter needs |
| `thesis/writing_rules.md` | style, language and results-table rules for the thesis and papers |
| `thesis/word_format.md` | FER Word template rules (page, styles, captions, page order, submission, AI-use statement); template in `thesis/template/` |
| `docs/literature/notes/` | notes on the 14 key papers (method, data, numbers from the PDF, how we differ, what to adopt); index in `README.md` |
| `docs/literature/pdfs.md` | all references with links and PDF status; PDFs in `docs/literature/pdfs/` (not in git) |
| `paper/references.bib` | verified BibTeX (generated by `scripts/literature/build_references.py`; do not edit by hand) |
| `docs/literature/` | Topić, Bagić Babac, Mornar (2026), Information 17, 859: the supervisor's previous RAG paper, a template for paper structure and statistics |

## Environment

- Work happens on Supek (Srce HPC). User `mperkovi2`, project group `NR-2026-10-022`.
- Repository: `~/croatian-xai-rag`; GitHub `perkovicmarija/croatian-xai-rag` (private).
- `$WORK=/lustre/scratch/mperkovi2`. Container: `$WORK/containers/vllm-0.32.0-cu129.sif`.
  Models: `$HF_HOME=$WORK/hf_cache`.
- GPU: A100-SXM4 40 GB, driver 565 (CUDA 12.7). **vLLM stays at v0.32.0-cu129**: v0.33+ requires
  CUDA 13 and driver 580+.
- Downloaded models: `Qwen/Qwen3.5-9B`, `google/gemma-4-12B-it`, `utter-project/EuroLLM-9B-Instruct-2512`.
  Qwen3.5 has thinking mode on by default: always pass `chat_template_kwargs={"enable_thinking": False}`.

## Rules (mandatory)

1. **Nothing heavy on the login node.** No model loading, no GPU work, no long computations. Those
   run as PBS jobs (`qsub`) modelled on `scripts/supek/smoke_test.pbs`: queue `gpu`,
   `-l select=1:ncpus=8:ngpus=1:mem=64GB`, `apptainer exec --nv -B /lustre $SIF ...`,
   `HF_HUB_OFFLINE=1`.
2. Allowed on the login node: editing code, git, short CPU scripts (a few minutes), `qsub`, `qstat`,
   reading logs.
3. **Commit messages never mention Claude**: no Co-Authored-By trailer, no session links, no
   "Generated with". Short messages in English.
4. Do not modify the container (no `hf update`, no installs into it). Extra packages for GPU code go
   into a venv on scratch layered on the container (see `docs/supek.md`); ask first.
5. **Do not touch the test split** until methods and thresholds are frozen. All decisions are made
   on the validation split; the test split is run once, at the end.
6. Cache every LLM call (key = hash of model, prompt, context and parameters). `results/` and
   `cache/` are not in git.
7. **Annotations (`data/annotations/`) are the most valuable part of the project.** Never overwrite
   them without asking; they always go into git.
8. Synthetic edits (S2, S4) are always labelled as synthetic and never presented as official text.
   Natural and synthetic cases are reported separately.
9. **Data rules** (details in `docs/data_sources.md`): official Q&A answers never enter the corpus
   (except the labelled `conflict_injection` subset; a test checks this); **never scrape
   fondovieu.gov.hr** (its terms forbid automated use; Marija downloads manually); check
   porezna-uprava.gov.hr terms before any automated download; laws come from Narodne novine
   (ELI/API), not zakon.hr; `data/raw/` is never modified; every document needs version metadata.
10. **Never invent citations, numbers or results.** If a claim has no source, write
    `[CITATION NEEDED]`. Numbers from literature come only from `docs/literature_review.md` or the
    paper itself.
11. Determinism: seed 42, temperature 0. Model version and git hash go into every result.
12. Everything in the repository is in English (code, comments, docs, commits). Exceptions: Croatian
    prompts and data, and original source documents. Marija chats in Croatian; reply in the language
    she writes in. She works on Windows (PowerShell) locally; the VS Code Remote-SSH terminal is on
    Supek. Give shell commands one at a time, because pasting several lines at once has broken before.
13. **Push after every commit (data safety).** Never end a task with commits that are not on
    GitHub. If a job result is pending, push what is finished and add the result later in a new
    commit.
14. Every change in `data/annotations/` is committed and pushed immediately.
15. At the end of every task check that `git status` is clean and that there are no commits ahead
    of `origin/main` (`git status -sb` shows no `[ahead N]`).
16. **`docs/status.md`**: read it at the start of every session; update it at the end of every
    task (state, open decisions, next steps, job IDs, instructions from Marija that are not
    recorded elsewhere), then commit and push.
17. **Related work is written from `docs/literature/notes/`** (and the PDFs in
    `docs/literature/pdfs/`), citing keys from `paper/references.bib`. A number marked
    `[CITATION NEEDED]` in a note is not used until checked against the PDF. A paper without a
    note gets one (same template) before it is discussed in more than one sentence.

## Writing the thesis in parallel

The thesis (and the paper) are written alongside the experiments, not at the end. The workshop
paper text later becomes the skeleton of the thesis chapters.

- `thesis/outline.md`: chapter structure mapped to the plan and to the evidence each chapter needs.
- `thesis/notes/`: after every finished step (data collection, annotation round, baseline run,
  experiment), add a note `YYYY-MM-DD-<topic>.md` with what was done, settings and config files
  used, key numbers, paths to result files and figures, problems and decisions. Write it so it can
  be turned into thesis text later. Do this without being asked.
- `thesis/figures/`: final figures (PDF/PNG) produced by scripts in the repository, never by hand.
- `paper/`: drafts of the workshop and journal papers.
- When an experiment changes a number already used in `thesis/` or `paper/`, flag it.
- The thesis is a **Word** document in the official FER template (`thesis/template/`; rules in
  `thesis/word_format.md`). Official language **English**, with a parallel Croatian version (Marija, 9 Dec 2026;
  supervisor's agreement pending, `docs/decisions.md`).

## Code conventions

- Python 3.11/3.12, package `croer` in `src/`, tests in `tests/` (pytest), ruff with line length 100.
- Configs in `configs/*.yaml` (models, retrieval, experiments).
- Results in JSONL. Each record holds: config, model, `question_id`, scenario, document IDs,
  retrieved passages, answer, abstain decision, XAI values, metrics, runtime and git hash.
- Segmentation is structure-aware: UzP and annexes by section and paragraph, notices as separate
  dated documents, laws by article and paragraph. Every passage carries `doc_id`, `version_id`,
  `valid_from`, `valid_to`, `source_url` and its location (page/article, paragraph).
- Every question carries `as_of_date` (the official answer date) and a `topic_id`; splits are made
  by topic.

## Status (17 Nov 2026)

- Environment is set up (Supek, container, models, repository, VS Code Remote-SSH, Claude Code).
- Smoke test passed on 17 Nov (job 1880174) for all three models, after a torchcodec shim
  (job 1879966 failed: CUDA 13 torchcodec in the image; `docs/supek.md`). Every PBS script must
  pass `--env PYTHONPATH=$PBS_O_WORKDIR/scripts/supek/shims`. Notes:
  `thesis/notes/2026-11-17-smoke-test.md`.
- Old repository merged (17 Nov): NPOO parsers in `src/croer/ingestion/`, data checks and splits
  in `src/croer/data/`, annotations, schemas, translated docs. Report and conflicts:
  `thesis/notes/2026-11-17-merge.md`.
- Raw data (17 Nov): KI (pilot) plus Tranzicija 2022/2024 (second main set) in `data/raw/`, listed
  with versions and validity dates in `data/raw_manifest.tsv`; timelines in `docs/call_timelines.md`.
  Q&A parsed: KI 320/320, Tranzicija 2022 622/622, Tranzicija 2024 406/406 (3 withdrawn answers
  kept). Notices from the call-page PDFs are dated corpus documents. All manifest dates filled.
  External legal acts per question (`external_refs`, `external_only`); pilot pool = KI questions
  with `external_only = false` (314). Six legal acts (GBER, de minimis, Zakon o gradnji, three
  pravilnici) downloaded to `data/raw/legal/`. All three models run in the pilot.
  Splits are frozen once generated; the pilot uses train questions only. Details:
  `thesis/notes/2026-11-17-raw-data.md`, `thesis/notes/2026-11-17-data-cleanup.md`,
  `thesis/notes/2026-11-17-external-acts.md`.
- Tests on the login node: `PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python -m pytest -q`
  (dev venv, CPU only; see `docs/supek.md`).
- Azure (17 Nov): `rg-croer`, Sweden Central; judge candidate `gpt-6-luna` 2026-09-22 (accepts
  `temperature=0` and `logprobs` only with `reasoning_effort="none"`), Document Intelligence.
  Every call through `croer.azure` (cache, retry, usage log). **Compute nodes have no internet**:
  Azure calls run on the login node with the container's Python (the dev venv has no SSL).
  Notes: `thesis/notes/2026-11-17-azure-setup.md`.
- PDF parsing (18 Nov): **Docling main parser, PyMuPDF layer for amendment markup (struck text
  removed into `deleted_text`, yellow kept as `added_text`), Azure DI only as fallback for tables
  failing the automatic check** (`croer.ingestion.pdf_layout`). Run on all 43 call PDFs
  (1,204 pages; after the manual check and fixes 86 of 495 tables fail the check and stay
  marked; 12 manual table fixes in `data/annotations/table_fixes/`): `thesis/notes/2026-11-18-full-layout-run.md`,
  `thesis/notes/2026-11-18-layout-manual-check.md`. Assembly runs as a PBS job with cache-only Azure
  (`CROER_AZURE_OFFLINE=1`); missed Azure pages are fetched on the login node. Forms (docx/xlsx) are read directly:
  `croer.ingestion.forms_parser`. `gpt-6-luna` is not fully repeatable (4/5 identical); the
  cached output is the result of record.
- Corpus, eval set and frozen split (18 Nov): `data/processed/corpus.jsonl`, `eval.jsonl`,
  `data/splits/splits.json` (never regenerate); pilot list proposed, not yet frozen
  (`thesis/notes/2026-11-18-corpus-eval-splits.md`).
- Next: the pilot: 30 NPOO questions × 6 scenarios, by 6 Dec 2026. The pilot decides whether a
  workshop paper is submitted (see `docs/decisions.md`).

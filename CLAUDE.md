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
- **C1 CroER-Bench**: human-verified Croatian questions over versioned legislation from Narodne
  novine (the official gazette), with evidence scenarios S0–S5 (full, incomplete, contradictory,
  outdated, misleading, distractors).
- **C2 XES-RAG**: an answer/abstain decision from features z = [r, s, c, t, a, u]
  (relevance, sufficiency, contradiction, temporal validity, attribution, uncertainty).
- **C3 analysis**: does document attribution (LOO, Shapley) add anything beyond sufficiency, NLI and
  temporal checks, and how faithful and stable are explanations under bad evidence?

## Key documents (read before larger changes)

| File | Contents |
| --- | --- |
| `docs/plan.md` | shared plan: strategy, related work, venues, RQs, data, implementation, baselines, evaluation, schedule, risks |
| `docs/mentor_plan_hr.md` | the supervisor's original detailed plan (Croatian); `plan.md` extends it, it does not replace it |
| `docs/thesis_task.md` | official thesis task (English translation + Croatian original) and deadlines |
| `docs/decisions.md` | decision log and open questions for the supervisor |
| `docs/supek.md` | Supek environment, paths and common commands |
| `thesis/outline.md` | thesis chapter structure and what each chapter needs |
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
9. The data source is Narodne novine (ELI URIs, API), not zakon.hr.
10. Determinism: seed 42, temperature 0. Model version and git hash go into every result.
11. Everything in the repository is in English (code, comments, docs, commits). Exceptions: Croatian
    prompts and data, and original source documents. Marija chats in Croatian; reply in the language
    she writes in. She works on Windows (PowerShell) locally; the VS Code Remote-SSH terminal is on
    Supek. Give shell commands one at a time, because pasting several lines at once has broken before.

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
- Thesis language and LaTeX template are still to be confirmed with the supervisor
  (see `docs/decisions.md`).

## Code conventions

- Python 3.11/3.12, package `croer` in `src/`, tests in `tests/` (pytest), ruff with line length 100.
- Configs in `configs/*.yaml` (models, retrieval, experiments).
- Results in JSONL. Each record holds: config, model, `question_id`, scenario, document IDs,
  retrieved passages, answer, abstain decision, XAI values, metrics, runtime and git hash.
- The evidence unit is a paragraph (stavak) of an article, with metadata `law_id`, `article`,
  `paragraph`, `nn_issue`, `effective_from`, `effective_to`, `version_id`.

## Status (17 Nov 2026)

- Environment is set up (Supek, container, models, repository, VS Code Remote-SSH, Claude Code).
- Smoke test `scripts/supek/smoke_test.pbs` submitted (job 1879966); output in `smoke_test.o*`
  and `results/smoke/`.
- Next: the pilot, with 5–6 laws and 30 questions × 6 scenarios, by 6 Dec 2026. The pilot decides
  whether a workshop paper is submitted (see `docs/decisions.md`).

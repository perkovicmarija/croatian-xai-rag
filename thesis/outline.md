# Thesis outline

Working structure, written in parallel with the experiments. Each chapter lists what it needs and
where that comes from. Format: Word, FER template (`thesis/word_format.md`); English official, Croatian version in parallel (supervisor to confirm).

| # | Chapter | Content | Needs (source) | Status |
| --- | --- | --- | --- | --- |
| — | Abstract (EN + HR), keywords | Problem, CroER-Bench, XES-RAG, main numbers | Final results | not started |
| 1 | Introduction | Why RAG reliability matters for official guidance (EU funding calls, tax rules) where commercial tools claim reliability nobody measures; RQ1–RQ4; contributions C1–C3; thesis structure | `docs/plan.md` §1, §4 | not started |
| 2 | Background and related work | RAG; sufficiency and abstention; knowledge conflicts and temporal RAG; attribution and XAI (LOO, Shapley, ContextCite); RAG for less-resourced languages and Croatian NLP | `docs/plan.md` §2, references | not started |
| 3 | Data: CroER-Bench | NPOO call Q&A (official questions and answers), corpus documents and versions, notices; natural cases (amended and contradicting answers); segmentation; question types; evidence and key-fact annotation, kappa; scenarios S0–S5 (natural vs synthetic); artefact test; topic-based splits; statistics (Table 1); later the tax-opinion dataset | `docs/data_sources.md`, `thesis/notes/` | first draft EN + HR (`thesis/draft/{en,hr}/03_data.md`), 9 Dec 2026 |
| 4 | Method | RAG baselines B0–B3; abstention baselines A1–A5; XES-RAG: signals s, c, t, a, u; Shapley/LOO definitions incl. f(∅); decision classifier and calibration; architecture figure (Figure 1) | `docs/plan.md` §6–7, code | not started |
| 5 | Experimental setup | Models, serving (vLLM on Supek), retrieval settings, metrics, statistical tests, compute budget | `configs/`, `docs/supek.md` | not started |
| 6 | Results | Retrieval and RAG comparison (Table 2); results per scenario (Table 3); ablation M1–M6 (Table 4); XAI faithfulness and stability (Table 5); risk–coverage curves (Figure 2); attribution examples (Figure 3); counterfactual effects (Figure 4) | `results/`, `thesis/figures/` | not started |
| 7 | Discussion | Answers to RQ1–RQ4; error analysis with 3–5 examples (Figure 5); practical implications for Croatian institutions and companies; limitations | Results, error analysis notes | not started |
| 8 | Conclusion | Summary, future work | — | not started |
| — | Appendices | Annotation guidelines; prompts; full hyperparameters; extra tables | `data/annotations/`, `configs/` | not started |

## Rules

- Every number in the text comes from a result file in the repository; note the file next to it in
  the draft.
- Figures are produced by scripts and saved to `thesis/figures/`.
- The workshop paper (if submitted) is drafted in `paper/` and reused for chapters 3–6.

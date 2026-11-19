# cohenwang2024contextcite: ContextCite: Attributing Model Generation to Context

Cohen-Wang et al., NeurIPS 37 (2024), pp. 95764–95807, DOI 10.52202/079017-3035. PDF read.

## What they do
Attribute a generated statement to the parts of the context that caused it (context
attribution), as opposed to citations the model writes itself.

## Method
- Ablate random subsets of context sources (sentences), record the logit-scaled probability of the
  response, fit a sparse linear surrogate (LASSO); weights = attribution scores.
- Uniformly sampled ablation vectors; evaluated with 32, 64, 128 and 256 ablations. Example in the
  paper: 32 ablations for a context of 98 sources.
- Evaluation: top-k log-probability drop (remove the k highest-scored sources; k = 1, 3, 5) and
  the linear datamodeling score (LDS, Spearman correlation between predicted and actual effects
  of ablations). Leave-one-out is used as a reference for k = 1.
- A source counts as "relevant" if removing it changes the response probability by a factor of at
  least δ = 2.

## Main results (from the PDF)
LASSO gives an accurate surrogate with few ablations (lower RMSE than OLS; CNN/DailyMail and
Natural Questions). Applications: verifying statements, pruning context, detecting poisoning.
Exact headline numbers per model: [CITATION NEEDED: copy from the tables if cited].

## How we differ
We attribute at document/passage level and use attribution as a feature for abstention, then
test whether it carries information beyond sufficiency/NLI/temporal features (C3); we also
measure stability of attributions under bad evidence (S2–S5).

## What we can adopt
- LDS and top-k drop as faithfulness metrics for our attributions.
- The surrogate with 32–64 ablations as the cheap approximation of Shapley over ~5–10 passages.

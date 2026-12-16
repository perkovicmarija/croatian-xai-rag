"""EXPLORATORY: learning curve of XES on the main run (does XES improve with more training
questions, i.e. is it worth adding questions?). Not part of the pre-registered test; does not
touch the test split, docs/decisions.md or the pre-registration lock.

Per generator (qwen, gemma, eurollm), for the full XES (M6) and `u_support + s`:
* training sets of 10, 25, 50, 75 and 100 % of the train questions, sampled BY QUESTION (all
  contexts of a question together, never single answers); 5 repeats per size below 100 %, each
  repeat one random permutation of the sorted train question ids (seed [42, repeat]), so the
  subsets are nested within a repeat (10 % ⊂ 25 % ⊂ 50 % ⊂ 75 % ⊂ 100 %) and identical across
  generators and variants;
* the same pipeline and hyperparameters as the final XES (scripts/main/xes_main.py: median
  imputation -> standard scaling -> logistic regression, the frozen C, max_iter 5000), fitted on
  the labelled contexts of the sampled questions (E2E included, as in xes_main FIT_POOL
  "labelled"); nothing tuned per size;
* AURC on the fixed validation pool of final_test_eval.py (S0-S5, E2E excluded, no document-error
  cases, judged only); A3, random risk and oracle AURC as reference lines.
Sanity check: the 100 % fit reproduces the frozen models (AURC in final_eval_validation.json,
coefficients in the frozen export).

    PYTHONPATH=src python scripts/main/xes_learning_curve.py              # needs sklearn
    PYTHONPATH=src python scripts/main/xes_learning_curve.py --plot-only  # needs matplotlib
Output: results/main/main-v1/learning_curve/learning_curve.{json,md,png}
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import A3, XES_COMPACT, XES_FULL, score_frozen
from xes_main import THRESHOLD, load_split, make_pipe, rows_for

from croer.evaluation.selective import aurc
from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENERATORS = ("qwen", "gemma", "eurollm")
VARIANTS = (XES_FULL, XES_COMPACT)
FRACTIONS = (0.10, 0.25, 0.50, 0.75, 1.00)
N_REPEATS = 5
SEED = 42
COLORS = {XES_FULL: "#257de0", XES_COMPACT: "#f47230", A3: "#00b894"}  # validated default slots 1-3
GREY = "#666666"


def fit_score(rows: list[dict], cols: list[str], C: float, fit: np.ndarray,
              y: np.ndarray) -> tuple[np.ndarray, object]:
    X = np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in cols]
                  for x in rows], float)
    pipe = make_pipe(C)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pipe.fit(X[fit], y[fit])
    return pipe.predict_proba(X)[:, 1], pipe


def plot(out: dict, path: Path) -> None:
    try:
        import matplotlib
    except ImportError:  # the sklearn venv has no matplotlib: plot later with --plot-only
        print("matplotlib missing: run again with --plot-only in an environment that has it")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(GENERATORS), figsize=(12.5, 3.9))
    for ax, g in zip(axes, GENERATORS):
        r = out["generators"][g]
        for v in VARIANTS:
            pts = r["variants"][v]
            n = np.array([p["n_questions"] for p in pts])
            mu = np.array([p["mean"] for p in pts])
            sd = np.array([p["std"] for p in pts])
            ax.fill_between(n, mu - sd, mu + sd, color=COLORS[v], alpha=0.18, lw=0)
            ax.plot(n, mu, color=COLORS[v], lw=2, marker="o", ms=5, label=v)
        refs = ((r["a3_aurc"], "A3 (no training)", COLORS[A3], "-", -1),  # label below
                (r["random_risk"], "random", GREY, "--", 1),
                (r["oracle_aurc"], "oracle", GREY, ":", 1))
        for val, lab, col, ls, side in refs:
            ax.axhline(val, color=col, lw=1.2, ls=ls)
            ax.annotate(f"{lab} {val:.3f}", (1.0, val), xycoords=("axes fraction", "data"),
                        xytext=(-3, 3 * side), textcoords="offset points", ha="right",
                        va="bottom" if side > 0 else "top", fontsize=7.5, color="#191919")
        ax.set_title(g, fontsize=10)
        ax.set_xlabel("train questions used for fitting")
        ax.grid(axis="y", color="#e5e5e5", lw=0.6)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(labelsize=8)
    axes[0].set_ylabel("validation AURC (lower is better)")
    axes[0].legend(fontsize=8, frameon=False, loc="center right")
    fig.suptitle("EXPLORATORY: XES learning curve (mean ± std over 5 nested question subsets)",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def markdown(out: dict) -> str:
    md = ["# EXPLORATORY: XES learning curve", "",
          ("Not part of the pre-registered test. Fit on nested subsets of the train questions "
           f"(sampled by question; repeat seeds {out['repeat_seeds']}), same pipeline and C as "
           "the frozen XES; AURC on the fixed validation pool (S0–S5, E2E excluded, judged "
           "only), lower is better. 100 % = one fit (all train questions)."), "",
          "| Generator | Variant | train questions | AURC per repeat | mean | std |",
          "| --- | --- | --- | --- | --- | --- |"]
    for g, r in out["generators"].items():
        for v in VARIANTS:
            for p in r["variants"][v]:
                reps = ", ".join(f"{a:.3f}" for a in p["aurc_repeats"])
                md.append(f"| {g} | {v} | {p['n_questions']} ({p['fraction']:.0%}) | {reps} | "
                          f"{p['mean']:.3f} | {p['std']:.3f} |")
    md += ["", "| Generator | A3 | random risk | oracle AURC | validation pool (questions) |",
           "| --- | --- | --- | --- | --- |"]
    for g, r in out["generators"].items():
        md.append(f"| {g} | {r['a3_aurc']:.3f} | {r['random_risk']:.3f} | "
                  f"{r['oracle_aurc']:.3f} | {r['n_validation']} ({r['n_validation_q']}) |")
    md += ["", "## Sanity check: 100 % fit vs the frozen models", "",
           ("| Generator | Variant | AURC 100 % | AURC frozen (final_eval_validation) | "
           "max coef diff |"), "| --- | --- | --- | --- | --- |"]
    for g, r in out["generators"].items():
        for v, c in r["check"].items():
            md.append(f"| {g} | {v} | {c['aurc_100']:.6f} | {c['aurc_frozen']:.6f} | "
                      f"{c['max_coef_diff']:.1e} |")
    md += ["", "## Change from 75 % to 100 % (mean AURC; negative = better with more questions)",
           "", "| Generator | Variant | 75 % mean | 100 % | change | 75 % std |",
           "| --- | --- | --- | --- | --- | --- |"]
    for g, r in out["generators"].items():
        for v in VARIANTS:
            p75, p100 = r["variants"][v][-2], r["variants"][v][-1]
            md.append(f"| {g} | {v} | {p75['mean']:.3f} | {p100['mean']:.3f} | "
                      f"{p100['mean'] - p75['mean']:+.3f} | {p75['std']:.3f} |")
    return "\n".join(md)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="main-v1")
    ap.add_argument("--judged", default="judged_astra_v3")
    ap.add_argument("--frozen", default=str(RESULTS_DIR / "main" / "main-v1" /
                                            "xes_frozen_judged_astra_v3"))
    ap.add_argument("--scenarios", default=str(PROCESSED_DIR / "scenarios" / "main" /
                                                "scenarios.jsonl"))
    ap.add_argument("--plot-only", action="store_true",
                    help="only draw the PNG from an existing learning_curve.json")
    a = ap.parse_args(argv)
    base = RESULTS_DIR / "main" / a.run
    outdir = base / "learning_curve"
    outdir.mkdir(exist_ok=True)
    if a.plot_only:
        plot(json.loads((outdir / "learning_curve.json").read_text()),
             outdir / "learning_curve.png")
        return
    scen = {r["scenario_id"]: r for r in map(
        json.loads, Path(a.scenarios).read_text(encoding="utf-8").splitlines())}
    split = load_split(None)
    rel = relevance_fn()
    fe = json.loads((base / "final_eval_validation.json").read_text())
    train_q = sorted(q for q, s in split.items() if s == "train")
    seeds = [[SEED, r] for r in range(N_REPEATS)]
    perms = [list(np.random.default_rng(s).permutation(train_q)) for s in seeds]
    sizes = [round(f * len(train_q)) for f in FRACTIONS]
    out = {"exploratory": True, "run": a.run, "judged": a.judged, "frozen": a.frozen,
           "variants": list(VARIANTS), "fractions": list(FRACTIONS), "sizes": sizes,
           "n_train_questions": len(train_q), "n_repeats": N_REPEATS, "repeat_seeds": seeds,
           "subset_rule": "first n of a permutation of the sorted train question ids, "
                          "seed [42, repeat]; nested within a repeat; same for all generators",
           "label_threshold": THRESHOLD, "git_hash": git_hash(), "generators": {}}
    for g in GENERATORS:
        frozen = json.loads((Path(a.frozen) / f"{g}.json").read_text())["models"]
        recs = [json.loads(x) for x in (base / a.judged / f"{g}.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        rows = rows_for(recs, scen, rel)
        qid = np.array([x["qid"] for x in rows])
        sp = np.array([split.get(q) for q in qid])
        if (sp == "test").any():
            raise SystemExit("test contexts found: the test split is not used here")
        y = np.array([1.0 if (x["correct"] or 0) >= THRESHOLD else 0.0 for x in rows])
        labelled = np.array([x["correct"] is not None and not x["s"].get("excluded_from_pooled")
                             for x in rows])
        va = np.array([x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
                       and x["correct"] is not None for x in rows]) & (sp == "validation")
        tr = labelled & (sp == "train")
        yv = y[va]
        r = {"n_validation": int(va.sum()), "n_validation_q": len(set(qid[va])),
             "a3_aurc": aurc(score_frozen(frozen[A3], rows)[va], yv),
             "random_risk": float(1 - yv.mean()), "oracle_aurc": aurc(yv.copy(), yv),
             "variants": {}, "check": {}}
        for v in VARIANTS:
            cols, C = frozen[v]["features"], frozen[v]["C"]
            pts = []
            for f, n in zip(FRACTIONS, sizes):
                reps = [0] if f == 1.0 else range(N_REPEATS)
                vals = []
                for rep in reps:
                    fit = tr & np.isin(qid, perms[rep][:n])
                    s, pipe = fit_score(rows, cols, C, fit, y)
                    vals.append(aurc(s[va], yv))
                    if f == 1.0:
                        coef = np.concatenate([pipe.steps[2][1].coef_[0],
                                               pipe.steps[2][1].intercept_])
                        ref = np.array([*frozen[v]["coef"], frozen[v]["intercept"]])
                        r["check"][v] = {
                            "aurc_100": vals[-1],
                            "aurc_frozen": fe["generators"][g]["methods"][v]["aurc"],
                            "max_coef_diff": float(np.max(np.abs(coef - ref))),
                            "n_fit_contexts": int(fit.sum())}
                pts.append({"fraction": f, "n_questions": n, "aurc_repeats": vals,
                            "mean": float(np.mean(vals)),
                            "std": float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0})
            r["variants"][v] = pts
        out["generators"][g] = r
        print(g, "done", flush=True)
    bad = [(g, v) for g, r in out["generators"].items() for v, c in r["check"].items()
           if abs(c["aurc_100"] - c["aurc_frozen"]) > 1e-9]
    out["check_passed"] = not bad
    (outdir / "learning_curve.json").write_text(json.dumps(out, indent=1))
    (outdir / "learning_curve.md").write_text(markdown(out))
    plot(out, outdir / "learning_curve.png")
    print(markdown(out))
    if bad:
        raise SystemExit(f"sanity check FAILED for {bad}: 100 % fit differs from the frozen model")


if __name__ == "__main__":
    main()

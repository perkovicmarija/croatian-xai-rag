"""Fair check of XES against A3 on the pilot, without pooling the scores of several fitted
models into one ranking (the leave-one-question-out bias found 14 Dec 2026,
thesis/notes/2026-12-14-xes-ablation-loqo-bias.md).

Repeated random halves of the 30 pilot questions (100 splits, seed 42): fit each combiner ONCE
on all contexts of the 15 training questions, freeze it, and score the pooled controlled
contexts of the other 15 questions; A3 (raw u_support, nothing fitted) is scored on exactly the
same contexts. This is the protocol proposed for the main experiment (fit on train, evaluate the
frozen model on held-out questions), in miniature. The halves share questions across splits, so
the 100 differences are not independent: they show the spread, not a significance test.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF $WORK/venvs/pilot/bin/python scripts/pilot/xes_frozen_halves.py
Output: results/pilot/pilot-v2/xes_frozen_halves.{json,md}
"""

from __future__ import annotations

import json
import warnings

import numpy as np

from croer.decision.features import FEATURE_SETS
from croer.evaluation.selective import aurc
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

RUN = "pilot-v2"
ANALYSIS = RESULTS_DIR / "pilot" / RUN / "analysis_judged_astra_v3_thr0.5.json"
OUT = RESULTS_DIR / "pilot" / RUN / "xes_frozen_halves"
THRESHOLD = 0.5
N_SPLITS = 100
VARIANTS = {
    "XES (M6, 16 signals)": FEATURE_SETS["M6"],
    "XES, C=0.1": FEATURE_SETS["M6"],
    "u group (3 signals)": ["u_mean_logprob", "u_min_logprob", "u_support"],
    "u_support + s": ["u_support", "s", "s_empty"],
    "u_support + a": ["u_support", "a_phi_max", "a_phi_concentration", "a_phi_neg_sum",
                      "a_loo_max", "a_loo_phi_gap", "a_top_cited"],
    "u_support + c": ["u_support", "c_max", "c_mean"],
}


def fit_predict(Xtr, ytr, Xte, C=1.0):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                      StandardScaler(), LogisticRegression(C=C, max_iter=5000))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(Xtr, ytr)
    return m.predict_proba(Xte)[:, 1]


def main() -> None:
    a = json.loads(ANALYSIS.read_text())
    res = {"run": RUN, "analysis": ANALYSIS.name, "n_splits": N_SPLITS, "seed": 42,
           "git_hash": git_hash(), "models": {}}
    md = ["# XES vs A3 with a frozen model (repeated halves of the pilot questions)", "",
          ("AURC on the held-out half (lower is better); Δ = variant - A3 on the same contexts. "
          f"{N_SPLITS} random 15/15 splits of the 30 pilot questions (overlapping, not "
          "independent)."), ""]
    for name, r in sorted(a["models"].items()):
        rows = r["feature_rows"]
        g = np.array([x["scenario_id"].split("|")[0] for x in rows])
        y = np.array([1.0 if (x["correct"] or 0) >= THRESHOLD else 0.0 for x in rows])
        pooled = np.array([x["in_pooled"] for x in rows])

        def X(cols, rows=rows):
            return np.array([[np.nan if x.get(c) is None else x[c] for c in cols] for x in rows],
                            float)
        a3 = np.nan_to_num(X(["u_support"])[:, 0], nan=-1e9)
        qs = np.array(sorted(set(g)))
        rng = np.random.default_rng(42)
        d: dict[str, list[float]] = {v: [] for v in VARIANTS}
        a3_vals, rnd = [], []
        for _ in range(N_SPLITS):
            tr_q = rng.choice(qs, len(qs) // 2, replace=False)
            tr = np.isin(g, tr_q)
            ev = ~tr & pooled
            if y[tr].sum() == 0 or y[ev].sum() == 0:
                continue
            base = aurc(a3[ev], y[ev])
            a3_vals.append(base)
            rnd.append(1 - y[ev].mean())
            for v, cols in VARIANTS.items():
                s = fit_predict(X(cols)[tr], y[tr], X(cols)[ev], 0.1 if "C=0.1" in v else 1.0)
                d[v].append(aurc(s, y[ev]) - base)
        out = {"n_used": len(a3_vals), "a3_mean": float(np.mean(a3_vals)),
               "random_mean": float(np.mean(rnd)), "variants": {}}
        md += [f"## {name}", "", (f"Splits used {len(a3_vals)}; mean A3 {np.mean(a3_vals):.3f}; "
               f"mean random (1 - accuracy) {np.mean(rnd):.3f}."), "",
               "| Variant | mean Δ vs A3 | median Δ | 5–95 % of Δ | splits where variant beats A3 |",
               "| --- | --- | --- | --- | --- |"]
        for v, vals in d.items():
            v_ = np.array(vals)
            p5, p50, p95 = np.percentile(v_, [5, 50, 95])
            out["variants"][v] = {"mean_diff": float(v_.mean()), "median_diff": float(p50),
                                  "p5": float(p5), "p95": float(p95),
                                  "share_better": float((v_ < 0).mean())}
            md.append(f"| {v} | {v_.mean():+.3f} | {p50:+.3f} | [{p5:+.3f}, {p95:+.3f}] | "
                      f"{100 * (v_ < 0).mean():.0f} % |")
        md.append("")
        res["models"][name] = out
    OUT.with_suffix(".json").write_text(json.dumps(res, indent=1))
    OUT.with_suffix(".md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()

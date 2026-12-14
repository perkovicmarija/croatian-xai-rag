"""Why does XES not beat the single signal A3 (u_support)? Per-signal AURC, group ablations,
compact XES variants built around u_support, and the effect of regularisation, on the pilot
(30 train questions; nothing touches validation or test).

Same protocol as scripts/pilot/analyze.py: label of record (Astra v3, correct >= 0.5), pilot-v2
(the generator always answers), binary-risk AURC over the pooled controlled contexts
(`in_pooled`), every combiner fitted with leave-one-question-out cross-validation (median
imputation, standardisation, logistic regression). Inputs are the stored `feature_rows` of the
analysis of record, so the reproduced XES and A3 AURC must equal the stored ones (checked).

Single signals are scored twice: raw, with the direction fixed in advance (DIRECTION below), and
through a one-feature logistic regression whose direction is learned in each training fold.
Uncertainty: cluster bootstrap over questions (2,000 resamples, seed 42) of the AURC difference
to A3; a difference whose 95 % interval contains 0 is not distinguishable on 30 questions.

EXPLORATORY: choosing a variant or C by these numbers is model selection on the same 30
questions, so the best numbers here are optimistic. A choice must be confirmed on the
validation split.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF $WORK/venvs/pilot/bin/python scripts/pilot/xes_ablation.py
Output: results/pilot/pilot-v2/xes_ablation.json and .md
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import functools
import operator

from croer.decision.features import FEATURE_SETS
from croer.evaluation.selective import aurc
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

RUN = "pilot-v2"
ANALYSIS = RESULTS_DIR / "pilot" / RUN / "analysis_judged_astra_v3_thr0.5.json"
OUT = RESULTS_DIR / "pilot" / RUN / "xes_ablation"
THRESHOLD = 0.5
N_BOOT = 2000
M6 = FEATURE_SETS["M6"]
GROUPS = {
    "r": ["r_max", "r_mean"],
    "s": ["s", "s_empty"],
    "c": ["c_max", "c_mean"],
    "t": ["t_invalid_share"],
    "a": ["a_phi_max", "a_phi_concentration", "a_phi_neg_sum", "a_loo_max", "a_loo_phi_gap",
          "a_top_cited"],
    "u": ["u_mean_logprob", "u_min_logprob", "u_support"],
}
assert sorted(functools.reduce(operator.iadd, GROUPS.values(), [])) == sorted(M6)
# direction fixed in advance for the raw single-signal scores: +1 = higher means more confident
DIRECTION = {"r_max": 1, "r_mean": 1, "s": 1, "s_empty": 1, "c_max": -1, "c_mean": -1,
             "t_invalid_share": -1, "a_phi_max": 1, "a_phi_concentration": 1,
             "a_phi_neg_sum": 1, "a_loo_max": 1, "a_loo_phi_gap": -1, "a_top_cited": 1,
             "u_mean_logprob": 1, "u_min_logprob": 1, "u_support": 1}


def loqo(X: np.ndarray, y: np.ndarray, g: np.ndarray, C: float = 1.0) -> np.ndarray:
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    out = np.full(len(y), np.nan)
    for q in sorted(set(g)):
        te, tr = g == q, g != q
        m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                          StandardScaler(), LogisticRegression(C=C, max_iter=5000))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(X[tr], y[tr])
        out[te] = m.predict_proba(X[te])[:, 1]
    return out


def boot_diff(s: np.ndarray, ref: np.ndarray, y: np.ndarray, gq: np.ndarray,
              rng: np.random.Generator) -> tuple[float, float]:
    qs = np.array(sorted(set(gq)))
    idx = {q: np.where(gq == q)[0] for q in qs}
    d = []
    for _ in range(N_BOOT):
        rows = np.concatenate([idx[q] for q in rng.choice(qs, len(qs), replace=True)])
        d.append(aurc(s[rows], y[rows]) - aurc(ref[rows], y[rows]))
    lo, hi = np.percentile(d, [2.5, 97.5])
    return float(lo), float(hi)


def analyse_model(name: str, res: dict) -> dict:
    rows = res["feature_rows"]
    g_all = np.array([r["scenario_id"].split("|")[0] for r in rows])
    y_all = np.array([1.0 if (r["correct"] or 0) >= THRESHOLD else 0.0 for r in rows])
    pooled = np.array([r["in_pooled"] for r in rows])

    def col(c):
        return np.array([np.nan if r.get(c) is None else r[c] for r in rows], float)

    def fit(cols, C=1.0):  # trained on all rows (as analyze.py), evaluated on pooled rows
        return loqo(np.column_stack([col(c) for c in cols]), y_all, g_all, C)

    y, gq = y_all[pooled], g_all[pooled]
    stored = res["methods"]
    a3 = np.nan_to_num(col("u_support"), nan=-1e9)[pooled]
    xes = fit(M6)[pooled]
    check = {"xes": (aurc(xes, y), stored["XES"]["aurc"]), "a3": (aurc(a3, y),
                                                                  stored["A3"]["aurc"])}
    for k, (mine, ref) in check.items():
        assert abs(mine - ref) < 1e-9, (name, k, mine, ref)
    rng = np.random.default_rng(42)
    out = {"n_pooled": int(pooled.sum()), "n_positive_pooled": int(y.sum()),
           "random_aurc": stored["A1"]["aurc"], "oracle_aurc": stored["Oracle"]["aurc"],
           "a3_aurc": aurc(a3, y), "rows": []}

    def add(kind, label, s):
        a = aurc(s, y)
        lo, hi = boot_diff(s, a3, y, gq, rng)
        out["rows"].append({"kind": kind, "variant": label, "aurc": a,
                            "diff_vs_a3": a - out["a3_aurc"], "ci95_diff": [lo, hi]})

    for c in M6:
        add("single_raw", c, np.nan_to_num(DIRECTION[c] * col(c), nan=-1e9)[pooled])
        add("single_lr", c, fit([c])[pooled])
    add("xes", "XES (M6, all 16)", xes)
    for gname, cols in GROUPS.items():
        add("drop_group", f"XES without {gname}", fit([c for c in M6 if c not in cols])[pooled])
    add("compact", "u_support only (LR)", fit(["u_support"])[pooled])
    for gname, cols in GROUPS.items():
        if gname != "u":
            add("compact", f"u_support + {gname}", fit(["u_support", *cols])[pooled])
    add("compact", "u group (3 signals)", fit(GROUPS["u"])[pooled])
    for C in (0.01, 0.1):
        add("regularisation", f"XES, C={C}", fit(M6, C)[pooled])
    return out


def fmt(x):
    return "–" if x is None else f"{x:.3f}"


def markdown(all_res: dict) -> str:
    out = [("# XES ablation (pilot-v2, Astra v3, correct >= 0.5, binary-risk AURC; lower is "
           "better)"), "", ("Exploratory: selected on the same 30 train questions. "
           "CI = 95 % cluster-bootstrap interval of AURC(variant) - AURC(A3) over questions."), ""]
    for m, r in all_res["models"].items():
        out += [f"## {m}", "", (f"Pooled contexts {r['n_pooled']} ({r['n_positive_pooled']} "
                f"correct). Random {fmt(r['random_aurc'])}, A3 {fmt(r['a3_aurc'])}, oracle "
                f"{fmt(r['oracle_aurc'])}."), "",
                "| Kind | Variant | AURC | Δ vs A3 | 95 % CI of Δ |", "| --- | --- | --- | --- | --- |"]
        for x in r["rows"]:
            out.append(f"| {x['kind']} | {x['variant']} | {fmt(x['aurc'])} | "
                       f"{x['diff_vs_a3']:+.3f} | [{x['ci95_diff'][0]:+.3f}, "
                       f"{x['ci95_diff'][1]:+.3f}] |")
        out.append("")
    return "\n".join(out)


def main() -> None:
    a = json.loads(ANALYSIS.read_text())
    res = {"run": RUN, "analysis": ANALYSIS.name, "git_hash": git_hash(), "n_boot": N_BOOT,
           "seed": 42, "models": {m: analyse_model(m, r) for m, r in sorted(a["models"].items())}}
    OUT.with_suffix(".json").write_text(json.dumps(res, indent=1))
    md = markdown(res)
    OUT.with_suffix(".md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()

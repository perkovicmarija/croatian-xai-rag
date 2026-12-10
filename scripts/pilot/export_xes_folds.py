"""Export the pilot XES (M6) logistic regressions as plain numbers for the simulator page of the
explorer (croer.simulator.score), which runs without scikit-learn.

For every generator, one model per left-out pilot question (exactly the leave-one-question-out
folds of scripts/pilot/analyze.py: median imputation, standardisation, logistic regression C=1,
fitted on the other 29 questions) plus one model on all 30 questions (for questions outside the
pilot). Training rows and labels come from the analysis of record (pilot-v2, Astra v3, correct
>= 0.5; correct None counts as 0, as in analyze.py). The export is checked against the stored
leave-one-question-out XES scores.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF $WORK/venvs/pilot/bin/python scripts/pilot/export_xes_folds.py
Output: results/simulator/xes_models.json
"""

from __future__ import annotations

import json
import warnings

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from croer.decision.features import FEATURE_SETS
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

RUN = "pilot-v2"
ANALYSIS = RESULTS_DIR / "pilot" / RUN / "analysis_judged_astra_v3_thr0.5.json"
THRESHOLD = 0.5
OUT = RESULTS_DIR / "simulator" / "xes_models.json"
COLS = FEATURE_SETS["M6"]


def fit(X, y) -> dict:
    m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                      StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(X, y)
    imp, sc, lr = m.steps[0][1], m.steps[1][1], m.steps[2][1]
    return {"median": imp.statistics_.tolist(), "mean": sc.mean_.tolist(),
            "scale": sc.scale_.tolist(), "coef": lr.coef_[0].tolist(),
            "intercept": float(lr.intercept_[0]), "n_train": len(y),
            "n_positive": int(y.sum())}


def predict(p: dict, x: np.ndarray) -> float:
    x = np.where(np.isnan(x), p["median"], x)
    z = (x - np.array(p["mean"])) / np.array(p["scale"])
    return float(1 / (1 + np.exp(-(z @ np.array(p["coef"]) + p["intercept"]))))


def main() -> None:
    a = json.loads(ANALYSIS.read_text())
    out = {"run": RUN, "analysis": str(ANALYSIS.relative_to(RESULTS_DIR.parent)),
           "label": f"correct >= {THRESHOLD} (Astra v3)", "features": COLS,
           "git_hash": git_hash(), "models": {}}
    for model, res in sorted(a["models"].items()):
        rows = res["feature_rows"]
        X = np.array([[np.nan if r.get(c) is None else r[c] for c in COLS] for r in rows], float)
        y = np.array([1.0 if (r["correct"] or 0) >= THRESHOLD else 0.0 for r in rows])
        g = np.array([r["scenario_id"].split("|")[0] for r in rows])
        folds, diffs = {}, []
        for q in sorted(set(g)):
            tr = g != q
            folds[q] = fit(X[tr], y[tr])
            for i in np.where(~tr)[0]:
                stored = rows[i]["scores"]["XES"]
                if stored is not None:
                    diffs.append(abs(predict(folds[q], X[i]) - stored))
        out["models"][model] = {"folds": folds, "all": fit(X, y),
                                "max_abs_diff_vs_analysis": max(diffs)}
        print(model, "folds", len(folds), "max |diff| vs stored XES", max(diffs))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print("->", OUT)


if __name__ == "__main__":
    main()

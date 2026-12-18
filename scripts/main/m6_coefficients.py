"""What the frozen full XES (M6) learned: standardised coefficients and signal correlations.

Descriptive and EXPLORATORY, TRAIN split only (no validation or test data, no model or judge
calls, nothing refitted). For every generator it reads the frozen M6 of
results/main/main-v1/xes_frozen_judged_astra_v3/<generator>.json and reports

- the standardised coefficients (log-odds per one training standard deviation, after the median
  imputation of the fitted pipeline), with a flag where the sign is opposite to the direction of
  the signal table (scripts/pilot/xes_ablation.py DIRECTION; thesis table "signals");
- the correlations between the 16 signals on the contexts M6 was fitted on (labelled train
  contexts, E2E included, as scripts/main/xes_main.py): Pearson on the median-imputed values (what
  M6 sees) and Spearman on the pairwise complete values.

The script checks that it rebuilds the fit pool: the medians of the rebuilt pool must equal the
imputation medians stored in the frozen model.

    PYTHONPATH=src python scripts/main/m6_coefficients.py
Output: results/main/main-v1/m6_coefficients.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from xes_ablation import DIRECTION
from xes_main import load_split, rows_for

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENS = ("qwen", "gemma", "eurollm")
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
M6 = "XES (M6)"


def rank(a: np.ndarray) -> np.ndarray:
    """Ranks with ties averaged (as scipy.stats.rankdata)."""
    o = np.argsort(a, kind="mergesort")
    r = np.empty(len(a))
    sa = a[o]
    i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and sa[j + 1] == sa[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ok = ~np.isnan(a) & ~np.isnan(b)
    return float(np.corrcoef(rank(a[ok]), rank(b[ok]))[0, 1])


def main() -> None:
    scen = {r["scenario_id"]: r for r in map(json.loads, (
        PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl").read_text(
            encoding="utf-8").splitlines())}
    split = load_split(None)
    rel = relevance_fn()
    out = {"run": "main-v1", "judged": JUDGED, "model": M6, "split": "train",
           "pool": "labelled train contexts, E2E included (the M6 fit pool)",
           "coef_scale": "log-odds per training SD after median imputation",
           "direction": DIRECTION, "git_hash": git_hash(), "generators": {}}
    for g in GENS:
        m = json.loads((RUN / f"xes_frozen_{JUDGED}" / f"{g}.json").read_text())["models"][M6]
        feats = m["features"]
        coef = dict(zip(feats, np.ravel(m["coef"]).tolist()))
        recs = [json.loads(x) for x in (RUN / JUDGED / f"{g}.jsonl").read_text(
            encoding="utf-8").splitlines()]
        rows = [x for x in rows_for(recs, scen, rel)
                if split.get(x["qid"]) == "train" and x["correct"] is not None
                and not x["s"].get("excluded_from_pooled")]
        X = np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in feats]
                      for x in rows], float)
        med = np.array(m["impute_median"])
        if not np.allclose(np.nanmedian(X, axis=0), med):
            raise SystemExit(f"{g}: rebuilt pool does not match the M6 fit pool")
        Xi = np.where(np.isnan(X), med, X)
        P = np.corrcoef(Xi, rowvar=False)
        S = np.array([[spearman(X[:, i], X[:, j]) for j in range(len(feats))]
                      for i in range(len(feats))])
        out["generators"][g] = {
            "n_contexts": len(rows), "n_questions": len({x["qid"] for x in rows}),
            "intercept": m["intercept"], "features": feats, "coef": coef,
            "opposite_sign": [c for c in feats if np.sign(coef[c]) * DIRECTION[c] < 0],
            "missing_share": dict(zip(feats, np.isnan(X).mean(axis=0).round(4).tolist())),
            "pearson_imputed": P.round(4).tolist(), "spearman": S.round(4).tolist()}
        print(g, "done", flush=True)
    (RUN / "m6_coefficients.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (RUN / "m6_coefficients.md").write_text(markdown(out), encoding="utf-8")
    print(markdown(out))


def markdown(out: dict) -> str:
    G = out["generators"]
    feats = G[GENS[0]]["features"]
    order = sorted(feats, key=lambda c: -np.mean([abs(G[g]["coef"][c]) for g in GENS]))
    pool = ", ".join(f"{g} {G[g]['n_contexts']}" for g in GENS)
    L = ["# Frozen M6: standardised coefficients and train correlations (exploratory)", "",
         (f"Train fit pool: {pool} contexts. git {out['git_hash'][:7]}. "
          "* = sign opposite to the signal-table direction."), "",
         "| signal | dir | " + " | ".join(GENS) + " | mean abs |",
         "| --- | --- |" + " --- |" * (len(GENS) + 1)]
    for c in order:
        cells = [f"{G[g]['coef'][c]:+.3f}{' *' if c in G[g]['opposite_sign'] else ''}"
                 for g in GENS]
        L.append(f"| {c} | {'+' if out['direction'][c] > 0 else '-'} | " + " | ".join(cells)
                 + f" | {np.mean([abs(G[g]['coef'][c]) for g in GENS]):.3f} |")
    L += ["", "Intercepts: " + ", ".join(f"{g} {G[g]['intercept']:+.3f}" for g in GENS),
          "Opposite signs: " + ", ".join(f"{g} {len(G[g]['opposite_sign'])}" for g in GENS), "",
          "## Correlation of u_support and s with every signal (Pearson imputed / Spearman)", ""]
    for ref in ("u_support", "s"):
        i = feats.index(ref)
        L += [f"### {ref}", "", "| signal | " + " | ".join(GENS) + " |",
              "| --- |" + " --- |" * len(GENS)]
        for j, c in enumerate(feats):
            if c != ref:
                L.append(f"| {c} | " + " | ".join(
                    f"{G[g]['pearson_imputed'][i][j]:+.2f} / {G[g]['spearman'][i][j]:+.2f}"
                    for g in GENS) + " |")
        L.append("")
    L += ["## Pairs with |Pearson| >= 0.6", ""]
    for g in GENS:
        P = G[g]["pearson_imputed"]
        pairs = sorted(((feats[i], feats[j], P[i][j]) for i in range(len(feats))
                        for j in range(i + 1, len(feats)) if abs(P[i][j]) >= 0.6),
                       key=lambda p: -abs(p[2]))
        L.append(f"- {g}: " + "; ".join(f"{a}-{b} {c:+.2f}" for a, b, c in pairs))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

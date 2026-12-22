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

- the variance inflation factor (VIF) of every signal on the median-imputed fit pool (diagonal of
  the inverse correlation matrix);
- with --boot (decisions.md, 22 Dec 2026): the stability of the weights, by refitting M6 with the
  frozen pipeline (xes_main.make_pipe, C = 1.0) on 1,000 cluster-bootstrap resamples of the train
  questions (seed 42): the 95 % percentile interval of every standardised coefficient and the share
  of resamples with the frozen sign. A refit on the whole pool must reproduce the frozen weights.

The script checks that it rebuilds the fit pool: the medians of the rebuilt pool must equal the
imputation medians stored in the frozen model.

    PYTHONPATH=src python scripts/main/m6_coefficients.py [--boot]
Output: results/main/main-v1/m6_coefficients.{json,md}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from xes_ablation import DIRECTION
from xes_main import THRESHOLD, load_split, make_pipe, rows_for

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENS = ("qwen", "gemma", "eurollm")
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
M6 = "XES (M6)"
N_BOOT = 1000
SEED = 42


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


def vif(Xi: np.ndarray) -> np.ndarray:
    """Variance inflation factors: diagonal of the inverse correlation matrix."""
    return np.diag(np.linalg.inv(np.corrcoef(Xi, rowvar=False)))


def boot_coef(X: np.ndarray, y: np.ndarray, q: np.ndarray, frozen: np.ndarray) -> dict:
    """Refit M6 on cluster-bootstrap resamples of the questions; standardised coefficients."""
    full = make_pipe(1.0).fit(X, y).steps[2][1].coef_[0]
    if not np.allclose(full, frozen, atol=1e-4):
        raise SystemExit("refit on the whole pool does not reproduce the frozen weights")
    rng = np.random.default_rng(SEED)
    qs = np.array(sorted(set(q)))
    idx = {k: np.where(q == k)[0] for k in qs}
    B = np.empty((N_BOOT, X.shape[1]))
    for b in range(N_BOOT):
        r = np.concatenate([idx[k] for k in rng.choice(qs, len(qs), replace=True)])
        B[b] = make_pipe(1.0).fit(X[r], y[r]).steps[2][1].coef_[0]
    lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
    return {"n_boot": N_BOOT, "seed": SEED, "lo": lo.round(4).tolist(),
            "hi": hi.round(4).tolist(),
            "same_sign": (np.sign(B) == np.sign(frozen)).mean(axis=0).round(4).tolist()}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--boot", action="store_true", help="bootstrap stability of the weights")
    args = ap.parse_args(argv)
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
        y = np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in rows])
        boot = (boot_coef(X, y, np.array([x["qid"] for x in rows]), np.array(m["coef"]).ravel())
                if args.boot else None)
        out["generators"][g] = {
            "n_contexts": len(rows), "n_questions": len({x["qid"] for x in rows}),
            "intercept": m["intercept"], "features": feats, "coef": coef,
            "opposite_sign": [c for c in feats if np.sign(coef[c]) * DIRECTION[c] < 0],
            "missing_share": dict(zip(feats, np.isnan(X).mean(axis=0).round(4).tolist())),
            "vif": vif(Xi).round(3).tolist(), "boot": boot,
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
          "## Variance inflation factor (median-imputed fit pool)", "",
          "| signal | " + " | ".join(GENS) + " |", "| --- |" + " --- |" * len(GENS)]
    for c in order:
        i = feats.index(c)
        L.append(f"| {c} | " + " | ".join(f"{G[g]['vif'][i]:.2f}" for g in GENS) + " |")
    L.append("")
    if G[GENS[0]].get("boot"):
        b0 = G[GENS[0]]["boot"]
        L += [(f"## Bootstrap stability ({b0['n_boot']} resamples of train questions, seed "
              f"{b0['seed']}): 95 % interval / share with the frozen sign"), "",
              "| signal | " + " | ".join(GENS) + " |", "| --- |" + " --- |" * len(GENS)]
        for c in order:
            i = feats.index(c)
            L.append(f"| {c} | " + " | ".join(
                f"[{G[g]['boot']['lo'][i]:+.2f}, {G[g]['boot']['hi'][i]:+.2f}] / "
                f"{G[g]['boot']['same_sign'][i]:.2f}" for g in GENS) + " |")
        L.append("")
        L.append("Signs stable (interval excludes 0): " + ", ".join(
            f"{g} {sum(1 for i in range(len(feats)) if G[g]['boot']['lo'][i] > 0 or G[g]['boot']['hi'][i] < 0)}/{len(feats)}"
            for g in GENS))
        L.append("")
    L += [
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

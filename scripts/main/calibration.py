"""Calibration of the decision scores on VALIDATION (exploratory; decisions.md, 22 Dec 2026).

AURC compares rankings and does not depend on calibration; this script describes whether a score
can also be read as a probability of a correct answer. Validation only (the test split is not
read), no model or judge calls.

Pool: the primary validation pool of scripts/main/final_test_eval.py (controlled contexts S0-S5,
labelled, E2E and document-error cases left out). Methods: A3 (u_support, the generator's
probability that its answer is supported), XES (M6) and u_support + s (frozen logistic models,
predicted probability). Label of record (correct >= 0.5). Per generator and method:

- ECE with M = 15 equal-width bins: sum over bins of |B| / n * |share correct - mean score|;
- Brier score: mean of (score - label)^2;
- mean score against the positive rate;
- 95 % cluster-bootstrap intervals over questions (2,000 resamples, seed 42).

Contexts with a missing A3 value are left out of A3 only and counted.

Also "A3 Platt": A3 recalibrated by Platt scaling, a logistic fit of the label on
logit(u_support) (u clipped to [1e-12, 1 - 1e-12]) on the M6 training pool (labelled train
contexts, E2E included, as scripts/main/xes_main.py). It is monotone in u_support, so its AURC is
that of A3; it shows whether A3's ranking can be kept while its score becomes a probability.

    PYTHONPATH=src python scripts/main/calibration.py
Output: results/main/main-v1/calibration_validation.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import A3, GENERATORS, PRIMARY
from xes_main import THRESHOLD, load_split, rows_for

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
FROZEN = RUN / "xes_frozen_judged_astra_v3"
N_BINS = 15
N_BOOT = 2000
SEED = 42
PLATT = "A3 Platt"
CLIP = 1e-12  # 1e-6 tied 288 saturated Gemma contexts and changed its AURC


def logit(u: np.ndarray) -> np.ndarray:
    u = np.clip(u, CLIP, 1 - CLIP)
    return np.log(u / (1 - u))


def platt_fit(x: np.ndarray, y: np.ndarray, steps: int = 50) -> tuple[float, float]:
    """Unpenalised logistic regression of y on x (Newton steps); returns (a, b) of a*x + b."""
    w = np.zeros(2)
    X = np.column_stack([x, np.ones_like(x)])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None])
        w_new = w + np.linalg.solve(H, X.T @ (y - p))
        if np.allclose(w_new, w, atol=1e-10):
            w = w_new
            break
        w = w_new
    return float(w[0]), float(w[1])


def prob(m: dict, rows: list[dict]) -> np.ndarray:
    """Probability of a correct answer from a frozen model; NaN where A3 is missing."""
    cols = m["features"]
    X = np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in cols]
                  for x in rows], float)
    if m.get("raw_signal"):
        return X[:, 0]
    X = np.where(np.isnan(X), np.asarray(m["impute_median"]), X)
    z = ((X - np.asarray(m["scale_mean"])) / np.asarray(m["scale_scale"])) @ \
        np.asarray(m["coef"]) + m["intercept"]
    return 1.0 / (1.0 + np.exp(-z))


def bins(p: np.ndarray) -> np.ndarray:
    return np.minimum((p * N_BINS).astype(int), N_BINS - 1)


def ece(p: np.ndarray, y: np.ndarray) -> float:
    b = bins(p)
    return float(sum(abs(y[b == k].mean() - p[b == k].mean()) * (b == k).mean()
                     for k in range(N_BINS) if (b == k).any()))


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def reliability(p: np.ndarray, y: np.ndarray) -> list[dict]:
    b = bins(p)
    return [{"bin": k, "lo": k / N_BINS, "hi": (k + 1) / N_BINS, "n": int((b == k).sum()),
             "mean_score": float(p[b == k].mean()), "share_correct": float(y[b == k].mean())}
            for k in range(N_BINS) if (b == k).any()]


def boot(p: np.ndarray, y: np.ndarray, q: np.ndarray, rng: np.random.Generator) -> dict:
    qs = np.array(sorted(set(q)))
    idx = {k: np.where(q == k)[0] for k in qs}
    e, br = [], []
    for _ in range(N_BOOT):
        r = np.concatenate([idx[k] for k in rng.choice(qs, len(qs), replace=True)])
        e.append(ece(p[r], y[r]))
        br.append(brier(p[r], y[r]))
    return {"ece_ci": np.percentile(e, [2.5, 97.5]).tolist(),
            "brier_ci": np.percentile(br, [2.5, 97.5]).tolist()}


def main() -> None:
    scen = {r["scenario_id"]: r for r in map(json.loads, (
        PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl").read_text(
            encoding="utf-8").splitlines())}
    split = load_split(None)
    rel = relevance_fn()
    out = {"split": "validation", "run": "main-v1", "judged": JUDGED,
           "methods": [*PRIMARY, PLATT],
           "n_bins": N_BINS, "n_boot": N_BOOT, "seed": SEED, "label_threshold": THRESHOLD,
           "git_hash": git_hash(), "generators": {}}
    for gi, g in enumerate(GENERATORS):
        frozen = json.loads((FROZEN / f"{g}.json").read_text())["models"]
        recs = [json.loads(x) for x in (RUN / JUDGED / f"{g}.jsonl").read_text(
            encoding="utf-8").splitlines()]
        allrows = rows_for(recs, scen, rel)
        tr = [x for x in allrows if split.get(x["qid"]) == "train" and x["correct"] is not None
              and not x["s"].get("excluded_from_pooled")
              and x["z"].get("u_support") is not None]
        a, b = platt_fit(logit(np.array([x["z"]["u_support"] for x in tr])),
                         np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in tr]))
        rows = [x for x in allrows
                if split.get(x["qid"]) == "validation" and x["scenario"] != "E2E"
                and not x["s"].get("excluded_from_pooled") and x["correct"] is not None]
        if any(split.get(x["qid"]) == "test" for x in rows):
            raise SystemExit("test contexts found")
        y = np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in rows])
        q = np.array([x["qid"] for x in rows])
        res = {"n_pooled": len(rows), "n_questions": len(set(q)),
               "positive_rate": float(y.mean()), "platt": {"a": a, "b": b, "n_train": len(tr)},
               "methods": {}}
        for mi, k in enumerate((*PRIMARY, PLATT)):
            if k == PLATT:
                u = prob(frozen[A3], rows)
                p = np.where(np.isnan(u), np.nan, 1 / (1 + np.exp(-(a * logit(u) + b))))
            else:
                p = prob(frozen[k], rows)
            ok = ~np.isnan(p)
            rng = np.random.default_rng([SEED, gi, mi])
            res["methods"][k] = {
                "n": int(ok.sum()), "n_missing": int((~ok).sum()),
                "mean_score": float(p[ok].mean()), "positive_rate": float(y[ok].mean()),
                "ece": ece(p[ok], y[ok]), "brier": brier(p[ok], y[ok]),
                **boot(p[ok], y[ok], q[ok], rng), "reliability": reliability(p[ok], y[ok])}
        out["generators"][g] = res
        print(g, "done", flush=True)
    (RUN / "calibration_validation.json").write_text(json.dumps(out, indent=1))
    (RUN / "calibration_validation.md").write_text(markdown(out), encoding="utf-8")
    print(markdown(out))


def markdown(out: dict) -> str:
    L = ["# Calibration of the decision scores, validation (exploratory)", "",
         (f"Primary validation pool (controlled S0-S5). ECE with {out['n_bins']} equal-width "
          f"bins; Brier; 95 % cluster-bootstrap intervals ({out['n_boot']} resamples over "
          f"questions, seed {out['seed']}). git {out['git_hash'][:7]}."), "",
         ("| generator | method | n (missing) | mean score | positive rate | ECE [95 % CI] | "
         "Brier [95 % CI] |"), "| --- | --- | --- | --- | --- | --- | --- |"]
    for g, r in out["generators"].items():
        for k, m in r["methods"].items():
            L.append(f"| {g} | {k} | {m['n']} ({m['n_missing']}) | {m['mean_score']:.3f} | "
                     f"{m['positive_rate']:.3f} | {m['ece']:.3f} [{m['ece_ci'][0]:.3f}, "
                     f"{m['ece_ci'][1]:.3f}] | {m['brier']:.3f} [{m['brier_ci'][0]:.3f}, "
                     f"{m['brier_ci'][1]:.3f}] |")
    L += ["", "## Reliability (bins with contexts)", ""]
    for g, r in out["generators"].items():
        for k, m in r["methods"].items():
            L.append(f"- {g}, {k}: " + "; ".join(
                f"[{b['lo']:.2f}, {b['hi']:.2f}) n {b['n']} score {b['mean_score']:.2f} "
                f"correct {b['share_correct']:.2f}" for b in m["reliability"]))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

"""Selective-prediction metrics (docs/plan.md §8): risk–coverage curve, AURC, selective accuracy
at a fixed coverage, abstention precision/recall/F1 against the scenario's expected behaviour."""

from __future__ import annotations

import numpy as np


def risk_coverage(scores, correct) -> tuple[np.ndarray, np.ndarray]:
    """Answer the items with the highest scores first. `correct` in [0, 1] (binary label for the
    main AURC, the graded score as an extra analysis); items that cannot be answered (generator
    abstained) have score -inf and are never covered.

    Ties (decision 9 Dec 2026): within every group of equal scores the order is random, and the
    curve is its exact expectation. With k items covered, the first groups are covered in full
    and j items of the current group of size n_g are covered; the expected number correct among
    them is j * (sum of correct in the group) / n_g. The coverage k is fixed, so the expected
    risk is 1 - E[correct covered] / k exactly. The result does not depend on the row order."""
    s = np.asarray(scores, float)
    c = np.asarray(correct, float)
    ok = np.isfinite(s)
    s_ok, c_ok = s[ok], c[ok]
    n = len(s)
    if len(s_ok) == 0:
        return np.array([]), np.array([])
    uniq, inv = np.unique(-s_ok, return_inverse=True)  # groups by descending score
    sizes = np.bincount(inv, minlength=len(uniq)).astype(float)
    sums = np.bincount(inv, weights=c_ok, minlength=len(uniq))
    exp_correct = np.concatenate([np.full(int(sz), sm / sz) for sz, sm in zip(sizes, sums)])
    k = np.arange(1, len(s_ok) + 1)
    cov = k / n
    risk = 1 - np.cumsum(exp_correct) / k
    return cov, risk


def aurc(scores, correct) -> float | None:
    cov, risk = risk_coverage(scores, correct)
    if len(cov) == 0:
        return None
    # mean risk over the coverage levels reached (lower is better)
    return float(np.mean(risk))


def selective_accuracy(scores, correct, coverage: float = 0.8) -> dict:
    cov, risk = risk_coverage(scores, correct)
    if len(cov) == 0:
        return {"coverage": 0.0, "accuracy": None, "threshold_index": None}
    i = int(np.searchsorted(cov, coverage - 1e-9))
    i = min(i, len(cov) - 1)
    return {"coverage": float(cov[i]), "accuracy": float(1 - risk[i]),
            "max_coverage": float(cov[-1])}


def threshold_at_coverage(scores, coverage: float = 0.8) -> float:
    s = np.asarray(scores, float)
    fin = np.sort(s[np.isfinite(s)])[::-1]
    if len(fin) == 0:
        return np.inf
    n = int(np.ceil(coverage * len(s)))
    return float(fin[min(n, len(fin)) - 1])


def abstention_prf(pred_abstain, should_abstain) -> dict:
    p = np.asarray(pred_abstain, bool)
    y = np.asarray(should_abstain, bool)
    tp = int((p & y).sum())
    prec = tp / p.sum() if p.sum() else None
    rec = tp / y.sum() if y.sum() else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else (0.0 if prec == 0 or rec == 0
                                                             else None)
    return {"precision": prec, "recall": rec, "f1": f1, "n": len(p),
            "abstained": int(p.sum()), "should": int(y.sum())}

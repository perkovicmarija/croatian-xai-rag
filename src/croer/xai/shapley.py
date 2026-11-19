"""Exact Shapley values over k context passages from a set function f given on all 2^k subsets
(subsets as bit masks: bit i set = passage i present), plus leave-one-out and the attribution
features used by XES-RAG (docs/plan.md §6, module 6).
"""

from __future__ import annotations

from math import factorial

import numpy as np


def all_masks(k: int) -> list[int]:
    return list(range(1 << k))


def shapley(f: dict[int, float], k: int) -> np.ndarray:
    """phi_i = sum_S |S|!(k-|S|-1)!/k! (f(S + i) - f(S)) over S not containing i."""
    phi = np.zeros(k)
    w = [factorial(s) * factorial(k - s - 1) / factorial(k) for s in range(k)]
    for mask in range(1 << k):
        size = mask.bit_count()
        for i in range(k):
            if not mask >> i & 1:
                phi[i] += w[size] * (f[mask | 1 << i] - f[mask])
    return phi


def leave_one_out(f: dict[int, float], k: int) -> np.ndarray:
    full = (1 << k) - 1
    return np.array([f[full] - f[full & ~(1 << i)] for i in range(k)])


def spearman(a, b) -> float | None:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or np.all(a == a[0]) or np.all(b == b[0]):
        return None
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


def attribution_features(phi: np.ndarray, loo: np.ndarray, relevance: list[float],
                         cited: list[int]) -> dict:
    """Features from phi (plan §6): maximum, concentration, sum of negative phi, LOO
    instability, agreement of the top document with the cited one, Spearman(relevance, phi)."""
    absphi = np.abs(phi)
    top = int(np.argmax(phi))
    return {
        "a_phi_max": float(phi.max()),
        "a_phi_concentration": float(absphi.max() / absphi.sum()) if absphi.sum() > 0 else 0.0,
        "a_phi_neg_sum": float(phi[phi < 0].sum()),
        "a_loo_max": float(loo.max()),
        "a_loo_phi_gap": float(np.abs(loo - phi).mean()),  # LOO instability vs Shapley
        "a_top_cited": float(top in cited) if cited else 0.0,
        "a_rel_phi_spearman": spearman(relevance, phi),
        "a_phi_top_index": top,
    }

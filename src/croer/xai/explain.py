"""Diagnostic explanation rules over the reliability signals (RQ4).

These rules are NOT an explanation of the fitted XES (M6) decision: many M6 coefficients have the
sign opposite to the signal's meaning (collinear features, the model predicts correctness), so
its contributions are not interpretable. The decision model (M6 or A3) says whether to answer;
these rules say which passage the answer relies on and why the system abstains.

Shown passage (index into the context's passages, or None):
* P1 `passage_phi`: argmax of the Shapley values over the sufficiency function (None if <= 0);
* P2 `passage_loo_answer`: the passage whose removal lowers the mean token log-probability of
  the ORIGINAL answer the most (None if no drop is positive);
* P3 `passage_cited`: the first passage the generator cited;
* P4 `passage_retrieval`: the passage with the highest retrieval relevance r.

Reason for abstaining:
* R1 `ReasonR1`: sign-aware deficit rule. For each user-facing group (s, c, t, r, u) the
  deficit of the observed value is the share of reference values that are strictly better in
  the signal's good direction; the reference is fitted on TRAIN contexts that the judge marked
  correct (per generator). Reason = largest deficit (ties broken by TIE_ORDER).
* R2 `reason_contrib`: the group with the most negative M6 contribution (naive comparator).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import numpy as np

REASONS = ("s", "c", "t", "r", "u")  # user-facing: insufficient, contradiction, outdated,
#                                     irrelevant, answer not supported
TIE_ORDER = ("t", "c", "s", "u", "r")
# one signal per group (default) and the whole group (pre-listed option)
R1_SIGNALS = {
    "single": {"s": ["s"], "c": ["c_max"], "t": ["t_invalid_share"], "r": ["r_max"],
               "u": ["u_support"]},
    "group": {"s": ["s"], "c": ["c_max", "c_mean"], "t": ["t_invalid_share"],
              "r": ["r_max", "r_mean"], "u": ["u_support", "u_mean_logprob", "u_min_logprob"]},
}
DIRECTION = {"s": 1, "c_max": -1, "c_mean": -1, "t_invalid_share": -1, "r_max": 1, "r_mean": 1,
             "u_support": 1, "u_mean_logprob": 1, "u_min_logprob": 1}
M6_GROUPS = {"r": ["r_max", "r_mean"], "s": ["s", "s_empty"], "c": ["c_max", "c_mean"],
             "t": ["t_invalid_share"],
             "u": ["u_mean_logprob", "u_min_logprob", "u_support"]}


def _argmax_positive(v: Iterable[float | None]) -> int | None:
    a = np.array([-np.inf if x is None else x for x in v], float)
    if a.size == 0 or not np.isfinite(a).any() or a.max() <= 0:
        return None
    return int(np.argmax(a))


def passage_phi(phi: Iterable[float] | None) -> int | None:
    return None if phi is None else _argmax_positive(phi)


def loo_answer_drops(answer_logprob: Mapping, k: int) -> list[float | None]:
    """mean log-prob(answer | full) - mean log-prob(answer | full without passage i)."""
    full = (answer_logprob.get("full") or {}).get("mean")
    out = []
    for i in range(k):
        x = (answer_logprob.get(f"loo{i}") or {}).get("mean")
        out.append(None if full is None or x is None else full - x)
    return out


def passage_loo_answer(answer_logprob: Mapping, k: int) -> int | None:
    return _argmax_positive(loo_answer_drops(answer_logprob, k))


def passage_cited(passage_ids: list[str], cited_ids: list[str]) -> int | None:
    for c in cited_ids or []:
        if c in passage_ids:
            return passage_ids.index(c)
    return None


def passage_retrieval(relevance: list[float]) -> int | None:
    return int(np.argmax(relevance)) if len(relevance) else None


class ReasonR1:
    """Sign-aware deficit rule; `fit` takes the feature dicts of the reference contexts (train,
    judged correct, one generator)."""

    def __init__(self, option: str = "single"):
        self.option = option
        self.signals = R1_SIGNALS[option]
        self.ref: dict[str, np.ndarray] = {}

    def fit(self, zs: Iterable[Mapping]) -> ReasonR1:
        zs = list(zs)
        cols = {c for cs in self.signals.values() for c in cs}
        for c in cols:
            v = np.array([z.get(c) for z in zs if z.get(c) is not None], float)
            self.ref[c] = np.sort(DIRECTION[c] * v)  # oriented: higher = better
        return self

    def deficits(self, z: Mapping) -> dict[str, float]:
        out = {}
        for g, cols in self.signals.items():
            ds = []
            for c in cols:
                if z.get(c) is None or not len(self.ref.get(c, [])):
                    continue
                x = DIRECTION[c] * z[c]
                ref = self.ref[c]
                ds.append(float((len(ref) - np.searchsorted(ref, x, side="right")) / len(ref)))
            out[g] = max(ds) if ds else 0.0
        return out

    def reason(self, z: Mapping) -> str:
        d = self.deficits(z)
        return max(TIE_ORDER, key=lambda g: (d.get(g, 0.0), -TIE_ORDER.index(g)))


def reason_contrib(z: Mapping, m6: Mapping) -> str:
    """R2: group (s, c, t, r, u) with the most negative M6 contribution coef * standardised
    value (median-imputed), summed over the group's features. Naive: signs are not meaningful."""
    feats = m6["features"]
    contrib = {}
    for g, cols in M6_GROUPS.items():
        tot = 0.0
        for c in cols:
            if c not in feats:
                continue
            j = feats.index(c)
            v = z.get(c)
            v = m6["impute_median"][j] if v is None else v
            tot += m6["coef"][j] * (v - m6["scale_mean"][j]) / m6["scale_scale"][j]
        contrib[g] = tot
    return min(TIE_ORDER, key=lambda g: (contrib[g], TIE_ORDER.index(g)))


# ---------------------------------------------------------------- answer change (no judge)

def chrf(hyp: str, ref: str, n: int = 6, beta: float = 2.0) -> float:
    """Character n-gram F-score (chrF, n = 1..6, beta = 2; whitespace removed, as in sacreBLEU's
    default). 1.0 for identical strings; 0.0 if one side is empty and the other is not."""
    h, r = "".join(hyp.split()), "".join(ref.split())
    if not h and not r:
        return 1.0
    if not h or not r:
        return 0.0
    precs, recs = [], []
    for k in range(1, n + 1):
        hg = _ngrams(h, k)
        rg = _ngrams(r, k)
        if not hg or not rg:
            continue
        overlap = sum(min(c, rg.get(g, 0)) for g, c in hg.items())
        precs.append(overlap / sum(hg.values()))
        recs.append(overlap / sum(rg.values()))
    if not precs:
        return 0.0
    p, rc = float(np.mean(precs)), float(np.mean(recs))
    if p + rc == 0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * p * rc / (b2 * p + rc)


def _ngrams(s: str, k: int) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in range(len(s) - k + 1):
        g = s[i:i + k]
        out[g] = out.get(g, 0) + 1
    return out


def numeric_facts(text: str) -> set[str]:
    """Numbers, dates and amounts in an answer, normalised (thousand separators removed)."""
    import re

    out = set()
    for m in re.finditer(r"\d{1,2}\.\s?\d{1,2}\.\s?\d{4}\.?|\d+(?:[.,]\d+)*\s?%?", text or ""):
        tok = re.sub(r"\s", "", m.group(0)).rstrip(".")
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", tok):
            tok = tok.replace(".", "")
        out.add(tok)
    return out


def jaccard_distance(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return 1.0 - len(a & b) / len(a | b)

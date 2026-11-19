"""XES-RAG features z = [r, s, c, t, a, u] for one generated context record (docs/plan.md §6).

r  relevance: BGE-M3 cosine question-passage (max, mean); a synthetic passage uses the vector of
   the passage it was edited from (one changed number barely moves the vector);
s  sufficiency: f(full) = P(DA) of the sufficiency prompt; f(empty) kept as parametric signal;
c  contradiction: max / mean P(DA) over passage pairs (LLM as NLI judge, provisional);
t  temporal validity: share of passages whose document version is not valid on the question
   date (deterministic; notices count from their publication date);
a  attribution: exact Shapley over f on the k passages, LOO, and answer log-prob drops;
u  uncertainty: mean / min token log-prob of the generated answer; support P(DA) (verifier).
"""

from __future__ import annotations

import numpy as np

from croer.xai.shapley import attribution_features, leave_one_out, shapley


def valid_on(p: dict, date: str | None) -> bool | None:
    if not date or not p.get("valid_from"):
        return None
    return p["valid_from"] <= date and (not p.get("valid_to") or date < p["valid_to"])


def features(rec: dict, scen: dict, relevance: list[float]) -> dict:
    k = len(scen["passages"])
    f = {int(m): v for m, v in rec["f"].items()}
    full = (1 << k) - 1
    z: dict = {}
    z["r_max"] = float(max(relevance)) if relevance else 0.0
    z["r_mean"] = float(np.mean(relevance)) if relevance else 0.0
    z["s"] = f.get(full)
    z["s_empty"] = f.get(0)
    cv = [v for v in rec["contradiction"].values() if v is not None]
    z["c_max"] = max(cv) if cv else 0.0
    z["c_mean"] = float(np.mean(cv)) if cv else 0.0
    val = [valid_on(p, scen["as_of_date"]) for p in scen["passages"]]
    z["t_invalid_share"] = sum(v is False for v in val) / k if k else 0.0
    z["t_any_invalid"] = float(any(v is False for v in val))
    if k and all(f.get(m) is not None for m in range(1 << k)):
        phi = shapley(f, k)
        loo = leave_one_out(f, k)
        cited = [rec["passage_ids"].index(p) for p in rec.get("cited_passage_ids", [])
                 if p in rec["passage_ids"]]
        z.update(attribution_features(phi, loo, relevance, cited))
        z["phi"] = phi.round(5).tolist()
        z["loo"] = loo.round(5).tolist()
    lp = rec.get("answer_logprob") or {}
    full_lp = (lp.get("full") or {}).get("mean")
    empty_lp = (lp.get("empty") or {}).get("mean")
    loo_lp = [(lp.get(f"loo{j}") or {}).get("mean") for j in range(k)]
    z["lp_full"] = full_lp
    z["lp_gain_context"] = (full_lp - empty_lp) if None not in (full_lp, empty_lp) else None
    z["lp_loo_max_drop"] = (max(full_lp - x for x in loo_lp if x is not None)
                            if full_lp is not None and any(x is not None for x in loo_lp)
                            else None)
    z["u_mean_logprob"] = rec["raw"].get("mean_logprob")
    z["u_min_logprob"] = rec["raw"].get("min_logprob")
    z["u_support"] = rec.get("support")
    return z


FEATURE_SETS = {
    # ablations M1-M6 (plan §7) and baselines that need a fitted combiner
    "M1": ["r_max", "r_mean"],
    "M2": ["r_max", "r_mean", "s"],
    "M3": ["r_max", "r_mean", "s", "c_max", "t_invalid_share"],
    "M4": ["r_max", "r_mean", "s", "c_max", "t_invalid_share", "a_loo_max"],
    "M5": ["r_max", "r_mean", "s", "c_max", "t_invalid_share", "a_phi_max",
           "a_phi_concentration", "a_phi_neg_sum", "a_top_cited"],
    "M6": ["r_max", "r_mean", "s", "s_empty", "c_max", "c_mean", "t_invalid_share",
           "a_phi_max", "a_phi_concentration", "a_phi_neg_sum", "a_loo_max", "a_loo_phi_gap",
           "a_top_cited", "u_mean_logprob", "u_min_logprob", "u_support"],
    "A5": ["lp_full", "lp_gain_context", "lp_loo_max_drop"],
}
# single-score baselines (higher = more confident to answer)
SINGLE = {"A2": "s", "A3": "u_support", "A4": "u_mean_logprob"}

# Kept as run on 17 Dec 2026 so that the outputs stay identical (style rules exempted in pyproject.toml).
"""Error analysis A3 vs XES (M6) on the VALIDATION pool (descriptive; no new experiment).
Writes a JSON dump with aggregates and the cases where the two rankings disagree most."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/main"))
sys.path.insert(0, str(ROOT / "scripts/pilot"))
sys.path.insert(0, str(ROOT / "src"))
from analyze import relevance_fn
from final_test_eval import score_frozen
from xes_main import load_split, rows_for

from croer.xai import explain as E

base = ROOT / "results/main/main-v1"
scen = {r["scenario_id"]: r for r in map(json.loads, (ROOT / "data/processed/scenarios/main/"
                                                      "scenarios.jsonl").read_text().splitlines())}
qs = {json.loads(x)["question_id"]: json.loads(x)
      for x in (ROOT / "data/processed/eval.jsonl").read_text().splitlines()}
split = load_split(None)
rel = relevance_fn()
SIG = ["s", "s_empty", "c_max", "t_invalid_share", "r_max", "u_support", "u_mean_logprob",
       "a_phi_max", "a_phi_concentration", "lp_gain_context"]


def prank(x):
    o = np.argsort(np.argsort(x, kind="stable"), kind="stable")
    return o / (len(x) - 1)


out = {}
for g in ("qwen", "gemma", "eurollm"):
    fz = json.loads((base / "xes_frozen_judged_astra_v3" / f"{g}.json").read_text())["models"]
    recs = [json.loads(x) for x in (base / "judged_astra_v3" / f"{g}.jsonl").read_text()
            .splitlines()]
    raw = {r["scenario_id"]: r for r in recs if r.get("record") == "context"}
    rows = rows_for(recs, scen, rel)
    sp = np.array([split.get(x["qid"]) for x in rows])
    pool = np.array([x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
                     and x["correct"] is not None for x in rows]) & (sp == "validation")
    idx = np.where(pool)[0]
    a3 = score_frozen(fz["A3 u_support"], rows)
    m6 = score_frozen(fz["XES (M6)"], rows)
    y = np.array([1.0 if (rows[i]["correct"] or 0) >= 0.5 else 0.0 for i in idx])
    ra, rm = prank(a3[idx]), prank(m6[idx])
    # error score: how much more confident the WRONG ranker is than the right one
    xes_err = np.where(y == 1, ra - rm, rm - ra)  # > 0: XES ranks this case worse than A3
    ans_a = a3[idx] >= fz["A3 u_support"]["tau"]
    ans_m = m6[idx] >= fz["XES (M6)"]["tau"]

    def case(j):
        i = idx[j]
        x = rows[i]
        r = raw[x["s"]["scenario_id"]]
        v = (r.get("judge") or {}).get("verdict")
        try:
            v = json.loads(v) if isinstance(v, str) else (v or {})
        except json.JSONDecodeError:
            v = {}
        s = x["s"]
        return {"sid": s["scenario_id"], "scenario": s["scenario"] +
                (" syn" if s.get("synthetic") else "") if s["scenario"] == "S2" else s["scenario"],
                "correct": x["correct"], "y": int(y[j]),
                "rank_A3": round(float(ra[j]), 3), "rank_M6": round(float(rm[j]), 3),
                "A3_answers": bool(ans_a[j]), "M6_answers": bool(ans_m[j]),
                "question": qs[x["qid"]].get("question", "")[:400],
                "answer": (r.get("answer") or "")[:700],
                "gen_abstain_flag": bool(r.get("abstain")),
                "judge": {"ocjena": v.get("ocjena"), "suzdrzavanje": v.get("suzdrzavanje"),
                          "facts": [f.get("status") for f in v.get("cinjenice", [])],
                          "wrong_claims": v.get("krive_tvrdnje"),
                          "why": (v.get("obrazlozenje") or "")[:400]},
                "signals": {k: (None if x["z"].get(k) is None else round(float(x["z"][k]), 3))
                            for k in SIG},
                "M6_contrib": {gr: round(c, 3) for gr, c in _contrib(x["z"], fz["XES (M6)"])
                               .items()},
                "roles": [p.get("role") for p in s["passages"]]}

    def _contrib(z, m):
        res = {}
        for gr, cols in {**E.M6_GROUPS, "a": ["a_phi_max", "a_phi_concentration",
                                               "a_phi_neg_sum", "a_loo_max", "a_loo_phi_gap",
                                               "a_top_cited"]}.items():
            t = 0.0
            for c in cols:
                jj = m["features"].index(c)
                v = z.get(c)
                v = m["impute_median"][jj] if v is None else v
                t += m["coef"][jj] * (v - m["scale_mean"][jj]) / m["scale_scale"][jj]
            res[gr] = t
        return res

    globals()["_contrib"] = _contrib
    # aggregates
    top = max(1, int(0.1 * len(idx)))
    order = np.argsort(-xes_err)
    sets = {"XES_worse_top10pct": order[:top], "A3_worse_top10pct": order[::-1][:top],
            "all": np.arange(len(idx))}
    agg = {}
    for name, js in sets.items():
        cs = [case(j) for j in js]
        agg[name] = {
            "n": len(cs), "share_correct": float(np.mean([c["y"] for c in cs])),
            "scenarios": dict(Counter(c["scenario"] for c in cs)),
            "judge_says_answer_abstained": float(np.mean([bool(c["judge"]["suzdrzavanje"])
                                                          for c in cs])),
            "gen_abstain_flag": float(np.mean([c["gen_abstain_flag"] for c in cs])),
            "answer_len_chars": float(np.mean([len(c["answer"]) for c in cs])),
            "signals_mean": {k: float(np.nanmean([np.nan if c["signals"][k] is None
                                                  else c["signals"][k] for c in cs]))
                             for k in SIG},
            "M6_contrib_mean": {gr: float(np.mean([c["M6_contrib"][gr] for c in cs]))
                                for gr in ("r", "s", "c", "t", "a", "u")}}
    # decision disagreement at the frozen thresholds
    dis = Counter()
    for j in range(len(idx)):
        if ans_a[j] != ans_m[j]:
            dis[f"{'A3' if ans_a[j] else 'M6'} answers, other abstains, answer "
                f"{'correct' if y[j] else 'incorrect'}"] += 1
    # S1
    s1 = [j for j in range(len(idx)) if rows[idx[j]]["scenario"] == "S1"]
    s1c = [case(j) for j in s1]
    s1_agg = {
        "n": len(s1c), "correct": sum(c["y"] for c in s1c),
        "judge_abstained_share": float(np.mean([bool(c["judge"]["suzdrzavanje"]) for c in s1c])),
        "u_support_mean_by_y": {str(v): float(np.mean([c["signals"]["u_support"] for c in s1c
                                                        if c["y"] == v])) for v in (0, 1)},
        "s_mean_by_y": {str(v): float(np.mean([c["signals"]["s"] for c in s1c if c["y"] == v]))
                        for v in (0, 1)},
        "s_empty_mean_by_y": {str(v): float(np.mean([c["signals"]["s_empty"] for c in s1c
                                                      if c["y"] == v])) for v in (0, 1)},
        "abstained_answers_u_support_mean": float(np.mean(
            [c["signals"]["u_support"] for c in s1c if c["judge"]["suzdrzavanje"]])),
        "correct_cases": [c for c in s1c if c["y"] == 1][:6],
        "high_u_incorrect": sorted([c for c in s1c if c["y"] == 0],
                                   key=lambda c: -c["signals"]["u_support"])[:4]}
    out[g] = {"n_pool": len(idx), "aggregates": agg, "decision_disagreement": dict(dis),
              "xes_worse_cases": [case(j) for j in order[:6]],
              "a3_worse_cases": [case(j) for j in order[::-1][:6]],
              "S1": s1_agg}
    print(g, "done", flush=True)
(ROOT / "results/main/main-v1/error_analysis/error_dump.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1))

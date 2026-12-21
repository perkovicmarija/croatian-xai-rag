# Kept as run on 17 Dec 2026 so that the outputs stay identical (style rules exempted in pyproject.toml).
"""Descriptive, validation only: contradiction signals (generator as NLI judge over passage
pairs) by scenario and generator; pair-level: gold-vs-edited (conflict) pair vs other pairs."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
q = json.loads((ROOT / "data/splits/splits.json").read_text())
q = q.get("questions", q)
split = {k: (v if isinstance(v, str) else v.get("split")) for k, v in q.items()}
scen = {}
for l in open(ROOT / "data/processed/scenarios/main/scenarios.jsonl"):
    s = json.loads(l)
    scen[s["scenario_id"]] = s


def name(s):
    if s["scenario"] == "S2":
        return "S2 syn" if s.get("synthetic") else "S2 nat"
    return s["scenario"]


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    if not len(pos) or not len(neg):
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


out = {}
for g in ("qwen", "gemma", "eurollm"):
    by = {}
    pairs = {"conflict-gold": [], "conflict-other": [], "gold-gold": [], "gold-filler": [],
             "filler-filler": [], "S1 any": []}
    for l in open(ROOT / f"results/main/main-v1/judged_astra_v3/{g}.jsonl"):
        r = json.loads(l)
        if r.get("record") != "context":
            continue
        s = scen.get(r["scenario_id"])
        if s is None or split.get(s["question_id"]) != "validation":
            continue
        n = name(s)
        cv = {k: v for k, v in (r.get("contradiction") or {}).items() if v is not None}
        if not cv:
            continue
        by.setdefault(n, {"max": [], "mean": [], "sat": []})
        by[n]["max"].append(max(cv.values()))
        by[n]["mean"].append(float(np.mean(list(cv.values()))))
        by[n]["sat"].append(float(np.mean([v > 0.5 for v in cv.values()])))
        roles = [p.get("role") for p in s["passages"]]
        for k, v in cv.items():
            a, b = (int(x) for x in k.split("-"))
            ra, rb = sorted([roles[a], roles[b]])
            if n == "S2 syn":
                if "conflict" in (ra, rb):
                    other = rb if ra == "conflict" else ra
                    pairs["conflict-gold" if other == "gold" else "conflict-other"].append(v)
            if n in ("S0", "S5", "S1"):
                key = f"{ra}-{rb}"
                if n == "S1":
                    pairs["S1 any"].append(v)
                elif key in pairs:
                    pairs[key].append(v)
    res = {"scenarios": {n: {"n": len(d["max"]),
                             "c_max_mean": float(np.mean(d["max"])),
                             "c_max_median": float(np.median(d["max"])),
                             "c_mean_mean": float(np.mean(d["mean"])),
                             "share_pairs_p_gt_0.5": float(np.mean(d["sat"]))}
                         for n, d in sorted(by.items())},
           "auc_c_max_S2syn_vs_S1": auc(by["S2 syn"]["max"], by["S1"]["max"]),
           "auc_c_mean_S2syn_vs_S1": auc(by["S2 syn"]["mean"], by["S1"]["mean"]),
           "auc_c_max_S2syn_vs_S0": auc(by["S2 syn"]["max"], by["S0"]["max"]),
           "pairs": {k: {"n": len(v), "mean": float(np.mean(v)) if v else None,
                         "share_gt_0.5": float(np.mean(np.array(v) > 0.5)) if v else None}
                     for k, v in pairs.items()},
           "auc_pair_conflictgold_vs_goldgold": auc(pairs["conflict-gold"], pairs["gold-gold"]),
           "auc_pair_conflictgold_vs_S1": auc(pairs["conflict-gold"], pairs["S1 any"])}
    out[g] = res
json.dump(out, open(ROOT / "results/main/main-v1/error_analysis/c_signal.json", "w"), indent=1)
for g, r in out.items():
    print("=====", g)
    for n, v in r["scenarios"].items():
        print(f"  {n:7s} n={v['n']:4d} c_max mean {v['c_max_mean']:.3f} med {v['c_max_median']:.3f}"
              f" c_mean {v['c_mean_mean']:.3f} pairs>0.5 {v['share_pairs_p_gt_0.5']:.3f}")
    print("  AUC c_max S2syn vs S1 %.3f | c_mean %.3f | c_max S2syn vs S0 %.3f" % (
        r["auc_c_max_S2syn_vs_S1"], r["auc_c_mean_S2syn_vs_S1"], r["auc_c_max_S2syn_vs_S0"]))
    for k, v in r["pairs"].items():
        print(f"  pair {k:15s} n={v['n']:5d} mean {v['mean']} >0.5 {v['share_gt_0.5']}")
    print("  AUC pair conflict-gold vs gold-gold %.3f, vs S1 pairs %.3f" % (
        r["auc_pair_conflictgold_vs_goldgold"], r["auc_pair_conflictgold_vs_S1"]))

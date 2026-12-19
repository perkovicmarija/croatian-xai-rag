"""Worked example of XES for the introduction ("XES in brief"): one training question of the pilot
(KI 3.76, the question of the scenario-example table) through the frozen system, per generator
and evidence condition, from stored results only (no model or judge calls):

correct (judge, >= 0.5), u_support (A3), the decision of A3 and of the full XES (M6) at their
frozen validation thresholds (with both scores and both thresholds), the contribution of each
signal group (r, s, c, t, a, u) to the linear score of M6 on the log-odds scale, measured from the
training mean (coefficient x standardised value, summed over the group's features after median
imputation; a description of the linear score, not a causal account), the shown passage P1 (largest Shapley value; its role in the
context and its document) for shown answers, and the reason R3 for abstentions.

The question is in the TRAIN split: M6 and R3 were fitted on train contexts that include it, so
their outputs here are in-sample and serve only as an illustration (stated in the caption).

    PYTHONPATH=src python scripts/thesis/xes_example.py [question_id]
Output: thesis/tables/intro/{en,hr}/xes_example.md and results/main/main-v1/xes_example.json
"""

from __future__ import annotations

import json
import re
import sys
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "main"))
sys.path.insert(0, str(ROOT / "scripts" / "pilot"))
import numpy as np
import rq4_eval as R
from analyze import relevance_fn
from final_test_eval import score_frozen
from xes_main import THRESHOLD, load_split

from croer import xai  # noqa: F401
from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.xai import explain as E

GENS = ("qwen", "gemma", "eurollm")
SHOW = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}  # display names
ORDER = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E")
TABLE = ("S0", "S1", "S3")  # the introduction shows these; all conditions are in the JSON
T = {
    "en": {"head": ["Generator", "Condition", "Correct", "u_support", "A3", "XES (M6)",
                    "Explanation (XES)"],
           "show": "shown", "abst": "abstains", "yes": "yes", "no": "no",
           "none": "no passage", "passage": "passage {i} ({role}, {doc})",
           "reason": {"s": "insufficient evidence", "c": "contradictory evidence",
                      "t": "outdated evidence", "ok": "evidence OK"},
           "cond": {"S2 synthetic": "S2 (syn.)"}},
    "hr": {"head": ["Generator", "Scenarij", "Točno", "u_support", "samoprovjera", "XES",
                    "Objašnjenje (XES)"],
           "show": "prikazuje", "abst": "suzdržava se", "yes": "da", "no": "ne",
           "none": "bez odlomka", "passage": "odlomak {i} ({role}, {doc})",
           "reason": {"s": "nedostatni dokazi", "c": "proturječni dokazi",
                      "t": "zastarjeli dokazi", "ok": "dokazi u redu"},
           "cond": {"S2 synthetic": "S2 (umj.)"},
           "role": {"gold": "referentni", "filler": "popuna", "distractor": "ometač",
                    "retrieved": "dohvaćeni", "outdated": "zastarjeli"}},
}


def doc_name(pid: str, lang: str) -> str:
    """npoo_ki_uzp_amend2#0012 -> Guidelines / UzP; npoo_ki_annex6_amend2#0004 -> Annex 6."""
    doc = pid.split("#", 1)[0]
    if "_uzp" in doc:
        return "Guidelines" if lang == "en" else "UzP"
    m = re.search(r"_annex(\d+)", doc)
    if m:
        return f"{'Annex' if lang == 'en' else 'Prilog'} {m.group(1)}"
    return doc


def m6_parts(m: dict, z: dict) -> dict:
    """Linear score of the frozen M6 split by signal group (log-odds, from the training mean)."""
    x = np.array([np.nan if z.get(c) is None else z[c] for c in m["features"]], float)
    x = np.where(np.isnan(x), np.asarray(m["impute_median"]), x)
    contrib = (x - np.asarray(m["scale_mean"])) / np.asarray(m["scale_scale"]) * \
        np.ravel(m["coef"])
    groups: dict[str, float] = {}
    for f, v in zip(m["features"], contrib):
        groups[f[0]] = groups.get(f[0], 0.0) + float(v)
    logit = float(m["intercept"] if np.isscalar(m["intercept"]) else np.ravel(m["intercept"])[0])
    return {"intercept": logit, "groups": groups, "logit": logit + sum(groups.values())}


def main(qid: str = "npoo_ki:3.76") -> None:
    a = Namespace(run="main-v1", judged="judged_astra_v3",
                  frozen=str(RESULTS_DIR / "main" / "main-v1" / "xes_frozen_judged_astra_v3"))
    split = load_split(None)
    if split.get(qid) != "train":
        raise SystemExit(f"{qid} is not a training question; the example uses train only")
    scen = {s["scenario_id"]: s for s in
            R.load(PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl")}
    rel = relevance_fn()
    out = {"question_id": qid, "in_sample": True, "generators": {}}
    for g in GENS:
        ctx, frozen = R.contexts(g, a, split, scen, rel)
        tr = [c for c in ctx if c["split"] == "train" and c["pooled"] and c["scen"] in E.R3_LABEL]
        r3 = E.ReasonR3(frozen[R.XES_FULL]["features"]).fit(
            [c["z"] for c in tr], [E.R3_LABEL[c["scen"]] for c in tr])
        rows = {}
        m6, a3 = frozen[R.XES_FULL], frozen[R.A3]
        for c in ctx:
            if c["qid"] != qid:
                continue
            shown = c["decide"][R.XES_FULL]
            s_m6 = float(score_frozen(m6, [c])[0])
            s_a3 = float(score_frozen(a3, [c])[0])
            parts = m6_parts(m6, c["z"])
            assert abs(1 / (1 + np.exp(-parts["logit"])) - s_m6) < 1e-9
            assert (s_m6 >= m6["tau"]) == shown and (s_a3 >= a3["tau"]) == c["decide"][R.A3]
            p1 = c["P1"]
            rows[c["scen"]] = {
                "correct": c["correct"], "u_support": c["support"],
                "A3_shows": c["decide"][R.A3], "M6_shows": shown,
                "A3_score": s_a3, "A3_tau": a3["tau"], "M6_score": s_m6, "M6_tau": m6["tau"],
                "M6_logit": parts["logit"], "M6_logit_tau": float(np.log(m6["tau"] /
                                                                         (1 - m6["tau"]))),
                "M6_intercept": parts["intercept"], "M6_groups": parts["groups"],
                "P1": None if p1 is None else {"index": p1 + 1, "role": c["roles"][p1],
                                               "passage_id": c["pids"][p1]},
                "R3": None if shown else r3.reasons([c["z"]])[0]}
        out["generators"][g] = rows
    (RESULTS_DIR / "main" / "main-v1" / "xes_example.json").write_text(json.dumps(out, indent=1))
    for lang, W in T.items():
        lines = ["| " + " | ".join(W["head"]) + " |", "|" + " --- |" * len(W["head"])]
        for g in GENS:
            for i, sc in enumerate(s for s in TABLE if s in out["generators"][g]):
                x = out["generators"][g][sc]
                if x["M6_shows"]:
                    p = x["P1"]
                    expl = W["none"] if p is None else W["passage"].format(
                        i=p["index"], role=W.get("role", {}).get(p["role"], p["role"]),
                        doc=doc_name(p["passage_id"], lang))
                else:
                    expl = W["reason"][x["R3"]]
                u = "–" if x["u_support"] is None else f"{x['u_support']:.3f}"
                if lang == "hr":
                    u = u.replace(".", ",")
                ok = "–" if x["correct"] is None else \
                    (W["yes"] if x["correct"] >= THRESHOLD else W["no"])
                lines.append(f"| {SHOW[g] if i == 0 else ''} | {W['cond'].get(sc, sc)} | {ok} | {u} | "
                             f"{W['show'] if x['A3_shows'] else W['abst']} | "
                             f"{W['show'] if x['M6_shows'] else W['abst']} | {expl} |")
        d = ROOT / "thesis" / "tables" / "intro" / lang
        d.mkdir(parents=True, exist_ok=True)
        (d / "xes_example.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print((ROOT / "thesis/tables/intro/en/xes_example.md").read_text())


if __name__ == "__main__":
    main(*sys.argv[1:])

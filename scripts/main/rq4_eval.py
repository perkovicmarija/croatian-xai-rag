"""RQ4: are the XES explanations correct? (plan: thesis notes 2026-12-17-rq4-plan.md)

Diagnostic rules over the reliability signals (src/croer/xai/explain.py), evaluated for the
decisions of the frozen M6 and of A3 (each at its frozen validation threshold), per generator:
(a) reason correctness on abstained S1 / S2 synthetic / S3 contexts: macro-recall (primary;
    with and without S3), accuracy, confusion matrix; R1 (deficit rule, reference = train
    contexts judged correct) vs R0 (majority reason on train abstentions) and R2 (M6
    contributions) and R3 (supervised classifier on train contexts labelled with their designed
    cause: S1 s, S2 synthetic c, S3 t, S0/S5 ok; two pre-listed feature sets, the one with the
    higher mean macro-recall with S3 over generators and decision models is selected);
(b) plausibility of the shown passage on answered S0 / S5 contexts: hit@1 against the gold
    passages, P1 (argmax phi) and P2 (LOO answer) vs P4 (highest retrieval relevance), random
    (exact expectation) and P3 (first cited);
(c) faithfulness on answered S0-S5 contexts: regenerated answer without the shown passage vs
    without a random other passage (1 - chrF primary; numeric facts, abstention flag, u_support
    drop, decision flip secondary), and the drop of the original answer's log-probability
    (secondary; it defines P2);
(d) stability under passage-order permutation (descriptive).
Cluster bootstrap over questions (10,000 replicates, seed [42, generator, part, method]),
one-sided p, Holm over the three generators (alpha 0.025).

Variants: results/main/<run>-rq4/ (`~del_top` = P1 deleted, `~del_rand`, `~perm1/2`) and, where
P2 != P1, results/main/<run>-rq4loo/ (`~del_loo`); missing files are reported, not faked.

    PYTHONPATH=src python scripts/main/rq4_eval.py --split validation
    PYTHONPATH=src python scripts/main/rq4_eval.py --write-lock      (after Marija's OK)
    PYTHONPATH=src python scripts/main/rq4_eval.py --split test --confirm-test   (once)
Output: results/main/main-v1/rq4_eval_validation.{json,md}; test:
results/main/main-v1-test/rq4_eval_test.{json,md}. The test pass takes the train contexts (R1
reference, R0, R3 training) from the main run and the evaluated contexts from main-v1-test, with
variants in results/main/main-v1-test-rq4{,loo}/ (scenarios main_rq4_test, main_rq4_loo_test);
it refuses to run without the committed lock of docs/decisions.md "PRE-REGISTRATION: RQ4
explanations" (configs/rq4_preregistration.sha256) and --confirm-test.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import A3, XES_FULL, holm, score_frozen
from xes_main import THRESHOLD, load_split, rows_for

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.prereg import RQ4_LOCK, RQ4_MARK, check_lock, write_lock
from croer.provenance import git_hash
from croer.xai import explain as E
from croer.xai.shapley import shapley, spearman

GENERATORS = ("qwen", "gemma", "eurollm")
MODELS = (XES_FULL, A3)
N_BOOT = 10_000
SEED = 42
EXPECTED = {"S1": "s", "S2 synthetic": "c", "S3": "t"}
LENIENT = {"S1": {"s", "u", "r"}, "S2 synthetic": {"c"}, "S3": {"t", "s"}}
PART_IDX = {"a": 0, "b": 1, "c": 2}
TEST_RUN = "main-v1-test"
R3_CANDIDATES = ("R3 all", "R3 evidence")  # all 16 M6 signals; without the u group
R3_SELECTED = "R3 all"  # chosen on validation, pre-registered (docs/decisions.md)


def scen_name(s: dict) -> str:
    if s["scenario"] == "S2":
        return "S2 synthetic" if s.get("synthetic") else "S2 natural"
    return s["scenario"]


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


# ---------------------------------------------------------------- cluster bootstrap

def boot_mean_diff(vals: np.ndarray, q: np.ndarray, seed: list[int]) -> dict:
    """Mean of paired per-unit differences `vals` with a cluster bootstrap over questions."""
    qs, inv = np.unique(q, return_inverse=True)
    sums = np.bincount(inv, weights=vals, minlength=len(qs))
    cnts = np.bincount(inv, minlength=len(qs)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(qs), (N_BOOT, len(qs)))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"diff": float(vals.mean()), "ci": [float(lo), float(hi)], "n": len(vals),
            "n_questions": len(qs),
            "p_one_sided": float((np.sum(bs <= 0) + 1) / (N_BOOT + 1))}


def macro_recall(exp: list[str], got: list[str], classes: list[str]) -> float:
    r = [np.mean([g == c for e, g in zip(exp, got) if e == c]) for c in classes
         if any(e == c for e in exp)]
    return float(np.mean(r)) if r else float("nan")


def boot_macro_recall_diff(exp, got_a, got_b, q, classes, seed) -> dict:
    """macro-recall(a) - macro-recall(b), cluster bootstrap over questions."""
    if not len(exp):
        return None
    qs, inv = np.unique(q, return_inverse=True)
    C = len(classes)
    tot = np.zeros((len(qs), C))
    ha = np.zeros((len(qs), C))
    hb = np.zeros((len(qs), C))
    for i, e in enumerate(exp):
        if e not in classes:
            continue
        c = classes.index(e)
        tot[inv[i], c] += 1
        ha[inv[i], c] += got_a[i] == e
        hb[inv[i], c] += got_b[i] == e
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(qs), (N_BOOT, len(qs)))
    T, A, B = tot[idx].sum(1), ha[idx].sum(1), hb[idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = np.nanmean(A / T, 1) - np.nanmean(B / T, 1)
    lo, hi = np.nanpercentile(d, [2.5, 97.5])
    point = macro_recall(exp, got_a, classes) - macro_recall(exp, got_b, classes)
    return {"diff": point, "ci": [float(lo), float(hi)], "n": len(exp),
            "n_questions": len(qs),
            "p_one_sided": float((np.sum(d <= 0) + 1) / (N_BOOT + 1)),
            "macro_recall_a": macro_recall(exp, got_a, classes),
            "macro_recall_b": macro_recall(exp, got_b, classes)}


# ---------------------------------------------------------------- per generator

def contexts(g: str, a, split: dict, scen: dict, rel, run: str | None = None
             ) -> tuple[list[dict], dict]:
    base = RESULTS_DIR / "main" / (run or a.run)
    frozen = json.loads((Path(a.frozen) / f"{g}.json").read_text())["models"]
    recs = load(base / a.judged / f"{g}.jsonl")
    raw = {r["scenario_id"]: r for r in recs if r.get("record") == "context"}
    rows = rows_for(recs, scen, rel)
    sc = {k: score_frozen(frozen[k], rows) for k in MODELS}
    out = []
    for i, x in enumerate(rows):
        s = x["s"]
        r = raw[s["scenario_id"]]
        k = len(s["passages"])
        roles = [p.get("role") for p in s["passages"]]
        out.append({
            "sid": s["scenario_id"], "qid": x["qid"], "split": split.get(x["qid"]),
            "scen": scen_name(s), "scenario": s["scenario"],
            "pooled": s["scenario"] != "E2E" and not s.get("excluded_from_pooled")
            and x["correct"] is not None,
            "correct": x["correct"], "z": x["z"], "k": k, "roles": roles,
            "pids": [p["passage_id"] for p in s["passages"]],
            "answer": r.get("answer") or "", "abstain_flag": bool(r.get("abstain")),
            "support": r.get("support"),
            "decide": {m: bool(sc[m][i] >= frozen[m]["tau"]) for m in MODELS},
            "P1": E.passage_phi(phi_full(r, k)),  # full precision, as rq4_scenarios.py
            "P2": E.passage_loo_answer(r.get("answer_logprob") or {}, k),
            "P3": E.passage_cited([p["passage_id"] for p in s["passages"]],
                                  r.get("cited_passage_ids", [])),
            "P4": E.passage_retrieval(rel(x["qid"], s["passages"])),
            "lp_drops": E.loo_answer_drops(r.get("answer_logprob") or {}, k)})
    return out, frozen


def phi_full(rec: dict, k: int):
    """Shapley values at full precision (z['phi'] is rounded, which can move the argmax)."""
    f = {int(m): v for m, v in (rec.get("f") or {}).items()}
    if k < 1 or any(f.get(m) is None for m in range(1 << k)):
        return None
    return shapley(f, k)


def variants(g: str, a, rel, frozen: dict) -> tuple[dict[str, dict], dict[str, int]]:
    """Variant records by scenario id (base~variant) with recomputed decisions, and the number
    of failed variant generations per run (treated as missing)."""
    out, failed = {}, {}
    test = a.split == "test"
    for run_sfx, scen_dir in (("-rq4", "main_rq4"), ("-rq4loo", "main_rq4_loo")):
        rp = RESULTS_DIR / "main" / f"{TEST_RUN if test else a.run}{run_sfx}" / f"{g}.jsonl"
        sp = PROCESSED_DIR / "scenarios" / (scen_dir + ("_test" if test else "")) / f"{g}.jsonl"
        if not rp.exists() or not sp.exists():
            print(f"{g}: no {rp} (variants missing)", flush=True)
            continue
        vs = {s["scenario_id"]: s for s in load(sp)}
        recs = [r for r in load(rp) if r.get("record") == "context"]
        # a variant whose generation failed (e.g. "prompt too long" at gemma's 4096 window) has
        # an empty answer; it is treated as missing, not as a changed answer
        bad = [r["scenario_id"] for r in recs if (r.get("raw") or {}).get("error")]
        if bad:
            print(f"{g}: {len(bad)} variants in {rp.parent.name} without an answer "
                  f"({Counter((r.get('raw') or {}).get('error') for r in recs if r['scenario_id'] in set(bad))}); "
                  "treated as missing", flush=True)
        failed[rp.parent.name] = len(bad)
        recs = [r for r in recs if not (r.get("raw") or {}).get("error")]
        rows = rows_for(recs, vs, rel)
        sc = {k: score_frozen(frozen[k], rows) for k in MODELS}
        for i, (r, x) in enumerate(zip(recs, rows)):
            out[r["scenario_id"]] = {
                "answer": r.get("answer") or "", "abstain_flag": bool(r.get("abstain")),
                "support": r.get("support"), "z": x["z"], "rq4": vs[r["scenario_id"]]["rq4"],
                "pids": r["passage_ids"],
                "decide": {m: bool(sc[m][i] >= frozen[m]["tau"]) for m in MODELS}}
    return out, failed


def change(base: dict, var: dict, m: str) -> dict:
    return {"chrf_dist": 1 - E.chrf(var["answer"], base["answer"]),
            "numeric": E.jaccard_distance(E.numeric_facts(base["answer"]),
                                          E.numeric_facts(var["answer"])),
            "abstain_flag": float(var["abstain_flag"] != base["abstain_flag"]),
            "support_drop": (base["support"] - var["support"]
                             if None not in (base["support"], var["support"]) else np.nan),
            "decision_flip": float(var["decide"][m] != base["decide"][m])}


def evaluate(g: str, gi: int, a, split: dict, scen: dict, rel, want: str) -> dict:
    ctx, frozen = contexts(g, a, split, scen, rel)
    if want == "test":  # train reference from the main run, evaluated contexts from the test run
        ctx_t, _ = contexts(g, a, split, scen, rel, run=TEST_RUN)
        ctx = ([c for c in ctx if c["split"] == "train"]
               + [c for c in ctx_t if c["split"] == "test"])
    var, failed = variants(g, a, rel, frozen)
    res = {"generator": g, "parts": {}, "variants_failed": failed}
    # reference for R1: train contexts judged correct; R0: majority expected reason on train
    ref = [c["z"] for c in ctx if c["split"] == "train" and c["correct"] is not None
           and c["correct"] >= THRESHOLD]
    r1 = {opt: E.ReasonR1(opt).fit(ref) for opt in E.R1_SIGNALS}
    res["r1_reference_n"] = len(ref)
    feats = frozen[XES_FULL]["features"]
    r3_feats = {"R3 all": feats,
                "R3 evidence": [f for f in feats if f not in E.M6_GROUPS["u"]]}
    tr = [c for c in ctx if c["split"] == "train" and c["pooled"] and c["scen"] in E.R3_LABEL]
    r3 = {n: E.ReasonR3(r3_feats[n]).fit([c["z"] for c in tr],
                                         [E.R3_LABEL[c["scen"]] for c in tr])
          for n in R3_CANDIDATES}
    res["r3_train_n"] = dict(Counter(E.R3_LABEL[c["scen"]] for c in tr))
    res["r3_features"] = r3_feats
    ev = [c for c in ctx if c["split"] == want and c["pooled"]]
    allc = [c for c in ev if c["scen"] in E.R3_LABEL]
    res["r3_all_contexts"] = {}
    for n in R3_CANDIDATES:
        exp4 = [E.R3_LABEL[c["scen"]] for c in allc]
        got4 = r3[n].reasons([c["z"] for c in allc])
        res["r3_all_contexts"][n] = {
            "n": len(allc), "macro_recall_4": macro_recall(exp4, got4, list(E.R3_CLASSES)),
            "recall": {k: macro_recall(exp4, got4, [k]) for k in E.R3_CLASSES},
            "confusion": {f"{e}->{x}": k for (e, x), k in sorted(Counter(zip(exp4, got4)).items())}}
    for mi, m in enumerate(MODELS):
        tr_abst = [EXPECTED[c["scen"]] for c in ctx if c["split"] == "train" and c["pooled"]
                   and c["scen"] in EXPECTED and not c["decide"][m]]
        r0 = Counter(tr_abst).most_common(1)[0][0]
        out = {"R0": r0, "n_answered": sum(c["decide"][m] for c in ev),
               "n_abstained": sum(not c["decide"][m] for c in ev)}
        # (a) reasons
        un = [c for c in ev if not c["decide"][m] and c["scen"] in EXPECTED]
        exp = [EXPECTED[c["scen"]] for c in un]
        q = np.array([c["qid"] for c in un])
        got = {f"R1 {opt}": [r1[opt].reason(c["z"]) for c in un] for opt in r1}
        got["R2"] = [E.reason_contrib(c["z"], frozen[XES_FULL]) for c in un]
        got["R0"] = [r0] * len(un)
        for n in R3_CANDIDATES:
            got[n] = r3[n].reasons([c["z"] for c in un])
        pa = {"n": len(un), "by_scenario": dict(Counter(c["scen"] for c in un)), "rules": {}}
        for name, gl in got.items():
            conf = Counter(zip(exp, gl))
            pa["rules"][name] = {
                "accuracy": float(np.mean([e == x for e, x in zip(exp, gl)])) if un else None,
                "lenient_accuracy": float(np.mean([x in LENIENT[c["scen"]]
                                                   for c, x in zip(un, gl)])) if un else None,
                "macro_recall_with_S3": macro_recall(exp, gl, ["s", "c", "t"]),
                "macro_recall_without_S3": macro_recall(
                    [e for e in exp if e != "t"], [x for e, x in zip(exp, gl) if e != "t"],
                    ["s", "c"]),
                "recall": {c: macro_recall(exp, gl, [c]) for c in ("s", "c", "t")},
                "confusion": {f"{e}->{x}": n for (e, x), n in sorted(conf.items())}}
        tests = {}
        keep = [i for i, e in enumerate(exp) if e != "t"]
        for name in [n for n in got if n.startswith("R1")] + ["R2"]:
            for cmp in ("R0",) + (("R2",) if name.startswith("R1") else ()):
                seed = [SEED, gi, PART_IDX["a"], mi, len(tests)]
                tests[f"{name} vs {cmp}, with S3"] = boot_macro_recall_diff(
                    exp, got[name], got[cmp], q, ["s", "c", "t"], seed)
                tests[f"{name} vs {cmp}, without S3"] = boot_macro_recall_diff(
                    [exp[i] for i in keep], [got[name][i] for i in keep],
                    [got[cmp][i] for i in keep], q[keep] if keep else q[:0], ["s", "c"],
                    seed + [1])
        for name in R3_CANDIDATES:
            for cmp in ("R0", "R1 single", "R2"):
                seed = [SEED, gi, PART_IDX["a"], mi, len(tests)]
                tests[f"{name} vs {cmp}, with S3"] = boot_macro_recall_diff(
                    exp, got[name], got[cmp], q, ["s", "c", "t"], seed)
                tests[f"{name} vs {cmp}, without S3"] = boot_macro_recall_diff(
                    [exp[i] for i in keep], [got[name][i] for i in keep],
                    [got[cmp][i] for i in keep], q[keep] if keep else q[:0], ["s", "c"],
                    seed + [1])
        ok_ab = [c for c in ev if not c["decide"][m] and c["scen"] in ("S0", "S5")]
        pa["r3_on_abstained_S0_S5"] = {
            n: {"n": len(ok_ab), **dict(Counter(r3[n].reasons([c["z"] for c in ok_ab])))}
            for n in R3_CANDIDATES}
        # secondary (Marija, 17 Dec): share of abstained S0/S5 contexts (evidence fine, error in
        # the answer) that R3 labels "ok", vs R0 (always its majority reason, so 0 unless R0 is
        # "ok"); R0-4 = majority designed cause over train abstentions in all five scenarios
        # (descriptive extra comparator).
        tr4 = [E.R3_LABEL[c["scen"]] for c in ctx if c["split"] == "train" and c["pooled"]
               and c["scen"] in E.R3_LABEL and not c["decide"][m]]
        r0_4 = Counter(tr4).most_common(1)[0][0]
        qo = np.array([c["qid"] for c in ok_ab])
        okm = {"n": len(ok_ab), "R0": r0, "R0-4": r0_4}
        for j, n in enumerate(R3_CANDIDATES):
            ind = np.array([x == "ok" for x in r3[n].reasons([c["z"] for c in ok_ab])], float)
            if not len(ind):
                continue
            base = [SEED, gi, PART_IDX["a"], mi, 100 + 10 * j]
            okm[n] = {"share": boot_mean_diff(ind, qo, base),
                      "vs R0": boot_mean_diff(ind - float(r0 == "ok"), qo, base + [1]),
                      "vs R0-4": boot_mean_diff(ind - float(r0_4 == "ok"), qo, base + [2])}
        pa["ok_share_abstained_S0_S5"] = okm
        pa["tests"] = tests
        out["a"] = pa
        # (b) plausibility
        ans = [c for c in ev if c["decide"][m] and c["scen"] in ("S0", "S5")]
        pb = {"n": len(ans), "hit": {}, "tests": {}}
        qb = np.array([c["qid"] for c in ans])

        def hit(c, key):
            i = c[key]
            return float(i is not None and c["roles"][i] == "gold")
        hits = {key: np.array([hit(c, key) for c in ans]) for key in ("P1", "P2", "P3", "P4")}
        hits["P5 random"] = np.array([sum(r == "gold" for r in c["roles"]) / c["k"]
                                      for c in ans])
        pb["hit"] = {k: float(v.mean()) if len(v) else None for k, v in hits.items()}
        pb["shown_none"] = {k: int(sum(c[k] is None for c in ans)) for k in ("P1", "P2")}
        pb["P1_equals_P2"] = float(np.mean([c["P1"] == c["P2"] for c in ans])) if ans else None
        for j, (x, y) in enumerate((("P1", "P4"), ("P2", "P4"), ("P1", "P5 random"),
                                    ("P2", "P5 random"), ("P1", "P3"), ("P2", "P3"),
                                    ("P1", "P2"))):
            if len(ans):
                pb["tests"][f"{x} vs {y}"] = boot_mean_diff(
                    hits[x] - hits[y], qb, [SEED, gi, PART_IDX["b"], mi, j])
        s2 = [c for c in ev if c["decide"][m] and c["scen"] == "S2 synthetic"]
        pb["S2_synthetic_hit"] = {k: float(np.mean([hit(c, k) for c in s2])) if s2 else None
                                  for k in ("P1", "P2", "P3", "P4")}
        out["b"] = pb
        # (c) faithfulness
        ans_c = [c for c in ev if c["decide"][m]]
        pc = {"n_answered": len(ans_c), "candidates": {}}
        for j, key in enumerate(("P1", "P2")):
            rows_c, skipped = [], Counter()
            for c in ans_c:
                p = c[key]
                if p is None:
                    skipped["no shown passage"] += 1
                    continue
                v_top = var.get(f"{c['sid']}~del_top")
                v_rnd = var.get(f"{c['sid']}~del_rand")
                if v_top is None or v_rnd is None:
                    skipped["variants missing"] += 1
                    continue
                if p == v_top["rq4"]["removed_index"]:
                    v_sh = v_top
                else:
                    v_sh = var.get(f"{c['sid']}~del_loo")
                    if v_sh is None or v_sh["rq4"]["removed_index"] != p:
                        skipped["del_loo missing"] += 1
                        continue
                if v_rnd["rq4"]["removed_index"] == p:
                    skipped["random hit the shown passage"] += 1
                    continue
                d = c["lp_drops"]
                others = [d[i] for i in range(c["k"]) if i != p and d[i] is not None]
                rows_c.append({"qid": c["qid"], "shown": change(c, v_sh, m),
                               "random": change(c, v_rnd, m),
                               "lp": (d[p] - np.mean(others)) if d[p] is not None and others
                               else np.nan})
            cand = {"n": len(rows_c), "skipped": dict(skipped), "means": {}, "tests": {}}
            if rows_c:
                qc = np.array([r["qid"] for r in rows_c])
                for mj, meas in enumerate(("chrf_dist", "numeric", "abstain_flag",
                                           "support_drop", "decision_flip")):
                    sh = np.array([r["shown"][meas] for r in rows_c], float)
                    rn = np.array([r["random"][meas] for r in rows_c], float)
                    ok = ~(np.isnan(sh) | np.isnan(rn))
                    cand["means"][meas] = {"shown": float(sh[ok].mean()),
                                           "random": float(rn[ok].mean())}
                    cand["tests"][meas] = boot_mean_diff(
                        sh[ok] - rn[ok], qc[ok], [SEED, gi, PART_IDX["c"], mi, j, mj])
                lp = np.array([r["lp"] for r in rows_c], float)
                ok = ~np.isnan(lp)
                cand["tests"]["lp_drop_vs_others"] = boot_mean_diff(
                    lp[ok], qc[ok], [SEED, gi, PART_IDX["c"], mi, j, 9])
            pc["candidates"][key] = cand
        # noise floor: answer change under permutation only
        pf = [1 - E.chrf(var[f"{c['sid']}~perm1"]["answer"], c["answer"]) for c in ans_c
              if f"{c['sid']}~perm1" in var]
        pc["noise_floor_chrf_dist_perm1"] = float(np.mean(pf)) if pf else None
        out["c"] = pc
        # (d) stability
        st = Counter()
        sp_vals = []
        for c in ev:
            for n in (1, 2):
                v = var.get(f"{c['sid']}~perm{n}")
                if v is None or v["z"].get("phi") is None or c["z"].get("phi") is None:
                    continue
                order = v["rq4"]["order"]  # new position j holds old passage order[j]
                phi_new_aligned = [None] * c["k"]
                for j, old in enumerate(order):
                    phi_new_aligned[old] = v["z"]["phi"][j]
                p1v = E.passage_phi(v["z"]["phi"])
                st["n"] += 1
                st["same_P1"] += (order[p1v] if p1v is not None else None) == c["P1"]
                st["same_decision"] += v["decide"][m] == c["decide"][m]
                st["same_R1"] += r1["single"].reason(v["z"]) == r1["single"].reason(c["z"])
                rho = spearman(c["z"]["phi"], phi_new_aligned)
                if rho is not None:
                    sp_vals.append(rho)
        out["d"] = {"n_pairs": st["n"],
                    **{k: st[k] / st["n"] for k in ("same_P1", "same_decision", "same_R1")
                       if st["n"]},
                    "mean_spearman_phi": float(np.mean(sp_vals)) if sp_vals else None}
        res["parts"][m] = out
    return res


def add_holm(out: dict) -> None:
    """Holm over the generators for every test name (per decision model and part)."""
    gens = list(out["generators"])
    for m in MODELS:
        names = {(part, key) for g in gens for part in ("a", "b")
                 for key in out["generators"][g]["parts"][m][part]["tests"]}
        for part, key in names:
            p = {g: out["generators"][g]["parts"][m][part]["tests"][key]["p_one_sided"]
                 for g in gens if out["generators"][g]["parts"][m][part]["tests"].get(key)}
            for g, h in holm(p).items():
                t = out["generators"][g]["parts"][m][part]["tests"][key]
                t.update(p_holm=h["p_holm"], holm_reject=h["reject"],
                         decision=bool(h["reject"] and t["ci"][0] > 0))
        for cand in ("P1", "P2"):
            keys = {k for g in gens for k in
                    out["generators"][g]["parts"][m]["c"]["candidates"][cand]["tests"]}
            for key in keys:
                p = {g: out["generators"][g]["parts"][m]["c"]["candidates"][cand]["tests"][key]
                     ["p_one_sided"] for g in gens if key in
                     out["generators"][g]["parts"][m]["c"]["candidates"][cand]["tests"]}
                for g, h in holm(p).items():
                    t = out["generators"][g]["parts"][m]["c"]["candidates"][cand]["tests"][key]
                    t.update(p_holm=h["p_holm"], holm_reject=h["reject"],
                             decision=bool(h["reject"] and t["ci"][0] > 0))


def fmt_t(t: dict | None) -> str:
    if not t:
        return "–"
    flag = " ✓" if t.get("decision") else ""
    return (f"{t['diff']:+.3f} [{t['ci'][0]:+.3f}, {t['ci'][1]:+.3f}] "
            f"p_Holm {t.get('p_holm', float('nan')):.3f}{flag}")


def markdown(out: dict) -> str:
    gens = out["generators"]
    title = ("PRE-REGISTERED TEST PASS" if out["split"] == "test" else "DEVELOPMENT")
    md = [f"# RQ4 explanation evaluation, {out['split']} split ({title})", "",
          ("Diagnostic rules over the signals, for the decisions of the frozen M6 and of A3. "
          "✓ = CI above 0 and Holm (3 generators, one-sided α 0.025) rejects."), ""]
    if out.get("rq4_lock"):
        md += [f"RQ4 pre-registration lock: `{out['rq4_lock']}`", ""]
    md += summary(out)
    for m in MODELS:
        md += [f"## Decisions of {m}", "", ("### (a) Reason for abstaining (abstained S1, S2 "
               "synthetic, S3)"), "",
               ("| Generator | n (S1/S2syn/S3) | R0 | rule | macro-recall with S3 | without S3 | "
               "accuracy | lenient | recall s / c / t |"),
               "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for g, r in gens.items():
            pa = r["parts"][m]["a"]
            bs = pa["by_scenario"]
            for name, v in pa["rules"].items():
                rc = v["recall"]
                md.append(f"| {g} | {pa['n']} ({bs.get('S1', 0)}/{bs.get('S2 synthetic', 0)}/"
                          f"{bs.get('S3', 0)}) | {r['parts'][m]['R0']} | {name} | "
                          f"{v['macro_recall_with_S3']:.3f} | {v['macro_recall_without_S3']:.3f}"
                          f" | {v['accuracy']:.3f} | {v['lenient_accuracy']:.3f} | "
                          + " / ".join("–" if np.isnan(rc[c]) else f"{rc[c]:.2f}"
                                       for c in ("s", "c", "t")) + " |")
        md += ["", "| Generator | test (macro-recall difference) | result |", "| --- | --- | --- |"]
        for g, r in gens.items():
            for name, t in r["parts"][m]["a"]["tests"].items():
                md.append(f"| {g} | {name} | {fmt_t(t)} |")
        md += ["", "Confusion (expected->given), R1 single:", ""]
        for g, r in gens.items():
            md.append(f"- {g}: " + ", ".join(f"{k} {v}" for k, v in
                                              r["parts"][m]["a"]["rules"]["R1 single"]
                                              ["confusion"].items()))
        for n in R3_CANDIDATES:
            md += ["", f"Confusion (expected->given), {n}:", ""]
            for g, r in gens.items():
                pa = r["parts"][m]["a"]
                md.append(f"- {g}: " + ", ".join(f"{k} {v}" for k, v in
                                                  pa["rules"][n]["confusion"].items())
                          + f"; abstained S0/S5: {pa['r3_on_abstained_S0_S5'][n]}")
        md += ["", "### (b) Shown passage is gold (answered S0, S5): hit@1", "",
               ("| Generator | n | P1 φ | P2 LOO-answer | P3 cited | P4 retrieval | P5 random | "
               "P1 = P2 | S2 syn P1 / P2 |"),
               "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for g, r in gens.items():
            pb = r["parts"][m]["b"]
            h = pb["hit"]
            s2 = pb["S2_synthetic_hit"]
            md.append(f"| {g} | {pb['n']} | {h['P1']:.3f} | {h['P2']:.3f} | {h['P3']:.3f} | "
                      f"{h['P4']:.3f} | {h['P5 random']:.3f} | {pb['P1_equals_P2']:.2f} | "
                      f"{s2['P1']:.2f} / {s2['P2']:.2f} |")
        md += ["", "| Generator | test (hit@1 difference) | result |", "| --- | --- | --- |"]
        for g, r in gens.items():
            for name, t in r["parts"][m]["b"]["tests"].items():
                md.append(f"| {g} | {name} | {fmt_t(t)} |")
        md += ["", "### (c) Deleting the shown passage vs a random other passage (answered S0–S5)",
               "", ("| Generator | candidate | n (skipped) | measure | shown | random | "
               "difference [95 % CI] |"), "| --- | --- | --- | --- | --- | --- | --- |"]
        for g, r in gens.items():
            pc = r["parts"][m]["c"]
            for cand, v in pc["candidates"].items():
                sk = ", ".join(f"{k} {n}" for k, n in v["skipped"].items())
                for meas, t in v["tests"].items():
                    mm = v["means"].get(meas, {})
                    md.append(f"| {g} | {cand} | {v['n']} ({sk}) | {meas} | "
                              f"{mm.get('shown', float('nan')):.3f} | "
                              f"{mm.get('random', float('nan')):.3f} | {fmt_t(t)} |")
            md.append(f"| {g} | noise floor | | 1 − chrF original vs perm1 | "
                      f"{pc['noise_floor_chrf_dist_perm1'] or float('nan'):.3f} | | |")
        md += ["", "### (d) Stability under permutation (descriptive)", "",
               "| Generator | pairs | same P1 | Spearman φ | same decision | same R1 |",
               "| --- | --- | --- | --- | --- | --- |"]
        for g, r in gens.items():
            d = r["parts"][m]["d"]
            md.append(f"| {g} | {d['n_pairs']} | {d.get('same_P1', float('nan')):.3f} | "
                      f"{d['mean_spearman_phi'] or float('nan'):.3f} | "
                      f"{d.get('same_decision', float('nan')):.3f} | "
                      f"{d.get('same_R1', float('nan')):.3f} |")
        md.append("")
    md += ["## Secondary: abstained S0 / S5 contexts labelled \"evidence OK\" by R3", "",
           ("| Decisions | Generator | n | R0 / R0-4 | candidate | share ok [95 % CI] | "
            "vs R0 | vs R0-4 |"), "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in MODELS:
        for g, r in gens.items():
            o = r["parts"][m]["a"]["ok_share_abstained_S0_S5"]
            for n in R3_CANDIDATES:
                if n not in o:
                    continue
                s = o[n]["share"]
                md.append(f"| {m} | {g} | {o['n']} | {o['R0']} / {o['R0-4']} | {n} | "
                          f"{s['diff']:.3f} [{s['ci'][0]:.3f}, {s['ci'][1]:.3f}] | "
                          f"{o[n]['vs R0']['diff']:+.3f} [{o[n]['vs R0']['ci'][0]:+.3f}, "
                          f"{o[n]['vs R0']['ci'][1]:+.3f}] | {o[n]['vs R0-4']['diff']:+.3f} "
                          f"[{o[n]['vs R0-4']['ci'][0]:+.3f}, {o[n]['vs R0-4']['ci'][1]:+.3f}] |")
    md += ["", "## R3 on all evaluated S0, S1, S2 synthetic, S3, S5 contexts (decision-independent)",
           "", ("| Generator | candidate | train n (s/c/t/ok) | n | macro-recall (4 classes) | "
                "recall s / c / t / ok |"), "| --- | --- | --- | --- | --- | --- |"]
    for g, r in gens.items():
        tn = r["r3_train_n"]
        for n, v in r["r3_all_contexts"].items():
            md.append(f"| {g} | {n} | {'/'.join(str(tn.get(k, 0)) for k in E.R3_CLASSES)} | "
                      f"{v['n']} | {v['macro_recall_4']:.3f} | "
                      + " / ".join(f"{v['recall'][k]:.2f}" for k in E.R3_CLASSES) + " |")
    if out.get("r3_selection"):
        s = out["r3_selection"]
        md += ["", f"R3 selection ({s['rule']}): "
               + ", ".join(f"{n} {v:.3f}" for n, v in s["mean"].items())
               + f" → **{s['selected']}**", ""]
    return "\n".join(md)


PRIMARY = (("(a) reason, without S3 (claim)", "a", ("R3 all vs R0, without S3",)),
           ("(a) reason, with S3", "a", ("R3 all vs R0, with S3",)),
           ("(b) P1 vs P4", "b", ("P1 vs P4",)),
           ("(c) P1 shown vs random, 1 − chrF", "c", ("P1", "chrf_dist")))
SECONDARY_P2 = (("(b) P2 vs P4", "b", ("P2 vs P4",)),
                ("(c) P2 shown vs random, 1 − chrF", "c", ("P2", "chrf_dist")),
                ("(c) P2 shown vs random, numeric facts", "c", ("P2", "numeric")),
                ("(c) P2 shown vs random, abstention flag", "c", ("P2", "abstain_flag")))


def _test_of(part: dict, kind: str, key: tuple) -> dict | None:
    if kind == "c":
        return part["c"]["candidates"].get(key[0], {}).get("tests", {}).get(key[1])
    return part[kind]["tests"].get(key[0])


def summary(out: dict) -> list[str]:
    """Pre-registered primary tests (and the secondary P2 comparisons): criterion = CI above 0
    and Holm rejection for all three generators."""
    gens = out["generators"]
    md = ["## Pre-registered tests (summary)", "",
          "| Decisions | Test | " + " | ".join(gens) + " | all three |",
          "| --- | --- | " + " | ".join("---" for _ in gens) + " | --- |"]
    for m in MODELS:
        for label, rows in (("primary", PRIMARY), ("secondary", SECONDARY_P2)):
            for name, kind, key in rows:
                ts = [_test_of(gens[g]["parts"][m], kind, key) for g in gens]
                ok = all(t and t.get("decision") for t in ts)
                md.append(f"| {m} | {label}: {name} | " + " | ".join(fmt_t(t) for t in ts)
                          + f" | {'MET' if ok else 'not met'} |")
    return md + [""]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["validation", "test"])
    ap.add_argument("--write-lock", action="store_true",
                    help="write configs/rq4_preregistration.sha256 from docs/decisions.md and stop")
    ap.add_argument("--run", default="main-v1")
    ap.add_argument("--judged", default="judged_astra_v3")
    ap.add_argument("--frozen", default=str(RESULTS_DIR / "main" / "main-v1" /
                                            "xes_frozen_judged_astra_v3"))
    ap.add_argument("--scenarios", default=str(PROCESSED_DIR / "scenarios" / "main" /
                                                "scenarios.jsonl"))
    ap.add_argument("--confirm-test", action="store_true")
    a = ap.parse_args(argv)
    if a.write_lock:
        print(RQ4_LOCK.name, write_lock(RQ4_MARK, RQ4_LOCK))
        return
    if a.split is None:
        ap.error("--split is required")
    lock = None
    if a.split == "test":
        if not a.confirm_test:
            raise SystemExit("refusing the test split: --confirm-test is missing")
        lock = check_lock(RQ4_MARK, RQ4_LOCK)
    scen = {r["scenario_id"]: r for r in load(Path(a.scenarios))}
    if a.split == "test":
        scen.update({r["scenario_id"]: r for r in load(
            PROCESSED_DIR / "scenarios" / "main_test" / "scenarios.jsonl")})
    split = load_split(None)
    rel = relevance_fn()
    out = {"split": a.split, "run": a.run, "n_boot": N_BOOT, "seed": SEED,
           "git_hash": git_hash(), "development": a.split != "test", "generators": {}}
    if lock:
        out.update(rq4_lock=lock, test_run=TEST_RUN, r3_selected=R3_SELECTED)
    for gi, g in enumerate(GENERATORS):
        out["generators"][g] = evaluate(g, gi, a, split, scen, rel, a.split)
        print(g, "done", flush=True)
    add_holm(out)
    if a.split == "validation":
        mean = {n: float(np.mean([out["generators"][g]["parts"][m]["a"]["rules"][n]
                                  ["macro_recall_with_S3"] for g in GENERATORS for m in MODELS]))
                for n in R3_CANDIDATES}
        # ties -> the smaller feature set
        best = max(reversed(R3_CANDIDATES), key=lambda n: mean[n])
        out["r3_selection"] = {"rule": "higher mean macro-recall with S3 over generators x "
                               "decision models; ties -> R3 evidence", "mean": mean,
                               "selected": best}
    stem = RESULTS_DIR / "main" / (TEST_RUN if a.split == "test" else a.run) / f"rq4_eval_{a.split}"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1, default=float))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


if __name__ == "__main__":
    main()

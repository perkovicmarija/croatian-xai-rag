"""XES on the main experiment with the protocol fixed on 14 Dec 2026 (configs/experiments.yaml,
`decision`): every combiner is fitted ONCE on the train questions, frozen, and scored on the
validation questions; no pooled cross-validated AURC (the leave-one-question-out bias,
thesis/notes/2026-12-14-xes-ablation-loqo-bias.md). The test split is never read.

Per generator, on the pooled controlled validation contexts (same pool as the pilot: every
scenario except E2E, without document-error cases and without answered items that have no
corpus-supported fact):
* raw single signals (nothing fitted; direction fixed in advance, as in xes_ablation.py);
* baselines A0 (generator's own abstention phrase), A1 (always answer), A2/A3/A4, A5 (fitted);
* fitted combiners: M1-M6 (XES = M6), compact variants, M6 without one signal group, C = 0.1;
* bootstrap 95 % CIs over validation questions for the AURC difference to A3 and to XES;
* natural and synthetic contexts separately (S2 synthetic and S4 are synthetic), and E2E apart;
* the abstention threshold tau of the frozen (train-only) model is chosen on validation: the
  score quantile giving the pre-specified 80 % coverage (configs/experiments.yaml,
  target_coverage) on the pooled validation contexts; it is frozen with the model for the test
  (Marija, 16 Dec 2026: no refit on train + validation). The train-quantile tau is kept as a
  diagnostic.
The fitted pipelines are exported as plain numbers (imputer medians, scaler, coefficients) for
the test run and the simulator.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF $WORK/venvs/pilot/bin/python \
      scripts/main/xes_main.py --run main-v1 --judged judged_astra_v3
Output: results/<area>/<run>/xes_main_<judged>.{json,md}, xes_frozen_<judged>/<model>.json
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from xes_ablation import DIRECTION, GROUPS

from croer.decision.features import FEATURE_SETS, SINGLE, features
from croer.evaluation.selective import aurc, selective_accuracy
from croer.paths import PROCESSED_DIR, RESULTS_DIR, SPLITS_DIR
from croer.provenance import git_hash

THRESHOLD = 0.5  # label of record: Astra v3 `correct` >= 0.5 (fixed before the pilot results)
LABEL = "correct"
COVERAGE = 0.8
N_BOOT = 2000
SEED = 42
M6 = FEATURE_SETS["M6"]
COMPACT = {
    "u group": GROUPS["u"],
    "u_support + c": ["u_support", *GROUPS["c"]],
    "u_support + s": ["u_support", *GROUPS["s"]],
    "u_support + a": ["u_support", *GROUPS["a"]],
    "u_support + c + s": ["u_support", *GROUPS["c"], *GROUPS["s"]],
    "u_support + c + t": ["u_support", *GROUPS["c"], *GROUPS["t"]],
}
FIT_POOL = "labelled"
SYNTHETIC_SCEN = {"S4"}  # S2 is synthetic per context (`synthetic` flag)


def make_pipe(C: float = 1.0):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                         StandardScaler(), LogisticRegression(C=C, max_iter=5000))


def export(pipe, cols: list[str], C: float) -> dict:
    imp, sc, lr = pipe.steps[0][1], pipe.steps[1][1], pipe.steps[2][1]
    return {"features": cols, "C": C, "impute_median": imp.statistics_.tolist(),
            "scale_mean": sc.mean_.tolist(), "scale_scale": sc.scale_.tolist(),
            "coef": lr.coef_[0].tolist(), "intercept": float(lr.intercept_[0])}


def boot_ci(s: np.ndarray, ref: np.ndarray, y: np.ndarray, gq: np.ndarray,
            rng: np.random.Generator) -> tuple[float, float]:
    qs = np.array(sorted(set(gq)))
    idx = {q: np.where(gq == q)[0] for q in qs}
    d = []
    for _ in range(N_BOOT):
        rows = np.concatenate([idx[q] for q in rng.choice(qs, len(qs), replace=True)])
        d.append(aurc(s[rows], y[rows]) - aurc(ref[rows], y[rows]))
    lo, hi = np.percentile(d, [2.5, 97.5])
    return float(lo), float(hi)


def load_split(path: Path | None) -> dict[str, str]:
    p = path or SPLITS_DIR / "splits.json"
    q = json.loads(p.read_text())
    q = q.get("questions", q)
    return {k: (v if isinstance(v, str) else v.get("split")) for k, v in q.items()}


def rows_for(recs: list[dict], scen: dict[str, dict], rel) -> list[dict]:
    out = []
    for r in recs:
        if r["record"] != "context":
            continue
        s = scen[r["scenario_id"]]
        j = r.get("judge") or {}
        corr = j.get(LABEL) if j.get("judged") else None
        out.append({"qid": r["question_id"], "scenario": s["scenario"], "s": s,
                    "abstain": bool(r["abstain"]), "correct": corr,
                    "z": features(r, s, rel(r["question_id"], s["passages"]))})
    return out


def analyse(name: str, rows: list[dict], split: dict[str, str]) -> tuple[dict, dict, list[str]]:
    g = np.array([x["qid"] for x in rows])
    sp = np.array([split.get(q) for q in g])
    if (sp == "test").any():
        raise SystemExit("test contexts found: the test split is not used here")
    y = np.array([1.0 if (x["correct"] or 0) >= THRESHOLD else 0.0 for x in rows])
    pooled = np.array([x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
                       and x["correct"] is not None for x in rows])
    synth = np.array([bool(x["s"].get("synthetic")) or x["scenario"] in SYNTHETIC_SCEN
                      for x in rows])
    e2e = np.array([x["scenario"] == "E2E" and x["correct"] is not None for x in rows])
    labelled = np.array([x["correct"] is not None and not x["s"].get("excluded_from_pooled")
                         for x in rows])
    # fit: every labelled train context, E2E included (FIT_POOL "all" = every train context,
    # unlabelled as 0, exactly as in xes_frozen_halves.py; only for that check)
    tr = (sp == "train") & (labelled if FIT_POOL == "labelled" else True)
    tr_pooled = pooled & (sp == "train")
    va = pooled & (sp == "validation")
    va_e2e = e2e & (sp == "validation")

    def X(cols):
        return np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in cols]
                         for x in rows], float)

    scores: dict[str, np.ndarray] = {}
    kind: dict[str, str] = {}
    frozen: dict[str, dict] = {}
    scores["A1 always answer"] = np.ones(len(rows))
    scores["A0 generator abstention"] = np.array([0.0 if x["abstain"] else 1.0 for x in rows])
    kind.update(dict.fromkeys(scores, "baseline"))
    for a, col in SINGLE.items():
        scores[f"{a} {col}"] = np.nan_to_num(DIRECTION.get(col, 1) * X([col])[:, 0], nan=-1e9)
        kind[f"{a} {col}"] = "baseline"
    for col in M6:
        if col in SINGLE.values():
            continue
        scores[f"raw {col}"] = np.nan_to_num(DIRECTION[col] * X([col])[:, 0], nan=-1e9)
        kind[f"raw {col}"] = "single"
    fitted = {f"{k} (fitted)": (v, 1.0) for k, v in FEATURE_SETS.items() if k != "M6"}
    fitted["XES (M6)"] = (M6, 1.0)
    fitted["XES (M6), C=0.1"] = (M6, 0.1)
    fitted.update({k: (v, 1.0) for k, v in COMPACT.items()})
    fitted.update({f"XES without {gname}": ([c for c in M6 if c not in gcols], 1.0)
                   for gname, gcols in GROUPS.items()})
    for k, (cols, C) in fitted.items():
        pipe = make_pipe(C)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pipe.fit(X(cols)[tr], y[tr])
        scores[k] = pipe.predict_proba(X(cols))[:, 1]
        kind[k] = "fitted"
        frozen[k] = export(pipe, cols, C)

    rng = np.random.default_rng(SEED)
    a3, xes = scores["A3 u_support"], scores["XES (M6)"]
    res = {"generator": name, "n_contexts": len(rows),
           "n_train_fit": int(tr.sum()), "n_train_pooled": int(tr_pooled.sum()), "n_validation_pooled": int(va.sum()),
           "n_validation_questions": len(set(g[va])),
           "positive_rate_train": float(y[tr_pooled].mean()) if tr_pooled.any() else None,
           "positive_rate_validation": float(y[va].mean()) if va.any() else None,
           "gold_source_validation": dict(Counter(x["s"]["gold_source"] for x, v in zip(rows, va)
                                                  if v)),
           "methods": {}}
    for k, s in scores.items():
        m = {"kind": kind[k], "aurc": aurc(s[va], y[va]),
             "selective@80": selective_accuracy(s[va], y[va], COVERAGE)["accuracy"],
             "aurc_natural": aurc(s[va & ~synth], y[va & ~synth]) if (va & ~synth).any() else None,
             "aurc_synthetic": aurc(s[va & synth], y[va & synth]) if (va & synth).any() else None,
             "aurc_e2e": aurc(s[va_e2e], y[va_e2e]) if va_e2e.any() else None,
             "aurc_train": aurc(s[tr_pooled], y[tr_pooled])}
        if k != "A3 u_support":
            m["diff_vs_A3"] = m["aurc"] - aurc(a3[va], y[va])
            m["ci_vs_A3"] = boot_ci(s[va], a3[va], y[va], g[va], rng)
        if kind[k] == "fitted" and k != "XES (M6)":
            m["diff_vs_XES"] = m["aurc"] - aurc(xes[va], y[va])
            m["ci_vs_XES"] = boot_ci(s[va], xes[va], y[va], g[va], rng)
        res["methods"][k] = m
    # decision threshold, chosen on validation (80 % coverage) for the train-only model, frozen
    # for the test; the train-quantile tau only as a diagnostic
    thresholds = {}
    for k in ("XES (M6)", "A3 u_support", "u_support + c", "u_support + s", "u group"):
        s = scores[k]
        tau_tr = float(np.quantile(s[tr_pooled], 1 - COVERAGE))
        tau = float(np.quantile(s[va], 1 - COVERAGE))
        thresholds[k] = tau
        ans = s >= tau
        per = {}
        for scn in ("S0", "S1", "S2", "S3", "S4", "S5", "E2E"):
            ii = va_scn = (sp == "validation") & np.array([x["scenario"] == scn for x in rows])
            if not va_scn.any():
                continue
            jud = ii & np.array([x["correct"] is not None for x in rows])
            per[scn] = {"n": int(ii.sum()), "abstain_rate": float(1 - ans[ii].mean()),
                        "accuracy_answered": (float(y[jud & ans].mean())
                                              if (jud & ans).any() else None)}
        res.setdefault("threshold", {})[k] = {
            "tau": tau, "tau_from_train_diagnostic": tau_tr,
            "coverage_validation": float(ans[va].mean()),
            "risk_validation": (float(1 - y[va & ans].mean()) if (va & ans).any() else None),
            "by_scenario": per}
    res["random_risk_validation"] = float(1 - y[va].mean()) if va.any() else None
    for k, tau in thresholds.items():
        if k.startswith("A3"):  # raw signal; direction fixed in advance (+1: higher = answer)
            col = k.split()[1]
            frozen[k] = {"features": [col], "raw_signal": True, "direction": DIRECTION[col]}
        frozen[k]["tau"] = tau
    return res, frozen, sorted(set(g[va]))


def fmt(x, nd=3):
    return "–" if x is None else f"{x:.{nd}f}"


def markdown(out: dict) -> str:
    md = [(f"# XES on `{out['run']}` (judge `{out['judged']}`): fit on train, frozen on "
          "validation"), "",
          ("AURC on pooled controlled validation contexts, binary risk (correct < 0.5); lower "
          "is better. Δ and 95 % bootstrap CI over validation questions. Natural and synthetic "
          "contexts separately; E2E apart. Gold evidence of validation questions: "
          "Luna draft (PROVISIONAL until the manual check)."), ""]
    for name, r in out["generators"].items():
        md += [f"## {name}", "",
               (f"Train pooled {r['n_train_pooled']}, validation pooled "
                f"{r['n_validation_pooled']} ({r['n_validation_questions']} questions); "
                f"positive rate train {fmt(r['positive_rate_train'])}, validation "
                f"{fmt(r['positive_rate_validation'])}; random risk "
                f"{fmt(r['random_risk_validation'])}."), "",
               ("| Method | AURC val | Δ vs A3 [95 % CI] | Δ vs XES [95 % CI] | natural | "
               "synthetic | E2E | sel.acc@80 | AURC train |"),
               "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for k, m in sorted(r["methods"].items(), key=lambda kv: kv[1]["aurc"]):
            dv = (f"{m['diff_vs_A3']:+.3f} [{m['ci_vs_A3'][0]:+.3f}, {m['ci_vs_A3'][1]:+.3f}]"
                  if "diff_vs_A3" in m else "–")
            dx = (f"{m['diff_vs_XES']:+.3f} [{m['ci_vs_XES'][0]:+.3f}, "
                  f"{m['ci_vs_XES'][1]:+.3f}]" if "diff_vs_XES" in m else "–")
            md.append(f"| {k} | {fmt(m['aurc'])} | {dv} | {dx} | {fmt(m['aurc_natural'])} | "
                      f"{fmt(m['aurc_synthetic'])} | {fmt(m['aurc_e2e'])} | "
                      f"{fmt(m['selective@80'])} | {fmt(m['aurc_train'])} |")
        md += ["", "Threshold chosen on validation (80 % coverage), frozen for the test:", "",
               "| Method | tau | val coverage | val risk | abstain S0 / S1 / S2 / S3 / S5 |",
               "| --- | --- | --- | --- | --- |"]
        for k, t in r["threshold"].items():
            ab = " / ".join(fmt(t["by_scenario"].get(s, {}).get("abstain_rate"), 2)
                            for s in ("S0", "S1", "S2", "S3", "S5"))
            md.append(f"| {k} | {fmt(t['tau'])} | "
                      f"{fmt(t['coverage_validation'], 2)} | {fmt(t['risk_validation'])} | "
                      f"{ab} |")
        md.append("")
    return "\n".join(md)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="main")
    ap.add_argument("--run", default="main-v1")
    ap.add_argument("--judged", default="judged_astra_v3")
    ap.add_argument("--scenarios", default=None,
                    help="default data/processed/scenarios/<area>/scenarios.jsonl")
    ap.add_argument("--split-file", default=None,
                    help="question -> split override (only for the pilot sanity check)")
    ap.add_argument("--out-suffix", default="")
    ap.add_argument("--fit-pool", default="labelled", choices=["labelled", "all"],
                    help="all = as xes_frozen_halves.py (only for the pilot check)")
    a = ap.parse_args(argv)
    global FIT_POOL
    FIT_POOL = a.fit_pool
    base = RESULTS_DIR / a.area / a.run
    scen_path = Path(a.scenarios or PROCESSED_DIR / "scenarios" / a.area / "scenarios.jsonl")
    scen = {r["scenario_id"]: r for r in
            map(json.loads, scen_path.read_text(encoding="utf-8").splitlines())}
    split = load_split(Path(a.split_file) if a.split_file else None)
    rel = relevance_fn()
    out = {"run": a.run, "area": a.area, "judged": a.judged, "fit_pool": a.fit_pool, "scenarios": str(scen_path),
           "split_file": a.split_file or "data/splits/splits.json", "label": LABEL,
           "threshold": THRESHOLD, "seed": SEED, "n_boot": N_BOOT, "git_hash": git_hash(),
           "generators": {}}
    fdir = base / f"xes_frozen_{a.judged}{a.out_suffix}"
    fdir.mkdir(parents=True, exist_ok=True)
    for path in sorted((base / a.judged).glob("*.jsonl")):
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        res, frozen, _val_q = analyse(path.stem, rows_for(recs, scen, rel), split)
        out["generators"][path.stem] = res
        (fdir / f"{path.stem}.json").write_text(json.dumps(
            {"generator": path.stem, "run": a.run, "judged": a.judged, "fit_on": "train",
             "git_hash": out["git_hash"], "models": frozen}, indent=1))
        print(path.stem, "done", flush=True)
    stem = base / f"xes_main_{a.judged}{a.out_suffix}"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


if __name__ == "__main__":
    main()

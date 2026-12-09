"""Pilot analysis: features, baselines (B0, A1–A5), ablations M1–M6 / XES, oracle; AURC,
selective accuracy at 80% coverage, abstention P/R/F1 per scenario (docs/plan.md §7–8).

Combiners (logistic regression) are evaluated with leave-one-question-out cross-validation on
the pilot questions (all from the train split); nothing here touches validation or test.
Target: the generated answer is correct (judge score 1 against the corpus-supported key facts;
decision 8 Dec 2026). Natural document-error scenarios (a key fact contradicted by the documents,
5.138) are left out of the pooled metrics and reported apart. Items where the generator abstained
cannot be answered (score -inf).

    PYTHONPATH=src $WORK/venvs/pilot/bin/python scripts/pilot/analyze.py --run dryrun
(venv `pilot`: scikit-learn) Output: results/pilot/<run>/analysis.json and analysis.md.
"""

from __future__ import annotations

import argparse
import json
import warnings
from collections import defaultdict

import numpy as np

from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.decision.features import FEATURE_SETS, SINGLE, features
from croer.evaluation.selective import (
    abstention_prf,
    aurc,
    risk_coverage,
    selective_accuracy,
    threshold_at_coverage,
)
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

COVERAGE = 0.8
LABEL = "correct"  # label of record; "correct_facts_only" only as a sensitivity analysis
CURVE_METHODS: set[str] = set()  # --export-curves: methods whose risk-coverage points are kept
CURVE_RISK = "binary"  # risk used for the exported curves
EMB_DEFAULT = RESULTS_DIR / "embeddings" / "bge-m3"


def relevance_fn(emb=None):
    EMB = emb or EMB_DEFAULT
    pid = {x: i for i, x in enumerate(json.loads((EMB / "passage_ids.json").read_text()))}
    qid = {x: i for i, x in enumerate(json.loads((EMB / "question_ids.json").read_text()))}
    pe, qe = np.load(EMB / "passages.npy"), np.load(EMB / "questions.npy")

    def rel(question_id: str, passages: list[dict]) -> list[float]:
        out = []
        for p in passages:
            src = p.get("edited_from") or p["passage_id"]
            out.append(float(pe[pid[src]] @ qe[qid[question_id]]) if src in pid else 0.0)
        return out
    return rel


def loqo_scores(X: np.ndarray, y: np.ndarray, groups: list[str]) -> np.ndarray:
    """Leave-one-question-out logistic regression; median imputation and scaling fitted on the
    training fold only."""
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    out = np.full(len(y), np.nan)
    g = np.asarray(groups)
    for q in sorted(set(groups)):
        te, tr = g == q, g != q
        if len(set(y[tr])) < 2:
            out[te] = float(y[tr].mean()) if tr.any() else 0.5
            continue
        m = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                          StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(X[tr], y[tr])
            out[te] = m.predict_proba(X[te])[:, 1]
    return out


def analyze_model(recs: list[dict], scen: dict[str, dict], rel, threshold: float = 1.0) -> dict:
    ctx = [r for r in recs if r["record"] == "context"]
    b0 = [r for r in recs if r["record"] == "B0"]
    # pilot-v2: the generator always answers, so every item is answerable and XES alone decides;
    # the generator's own abstention (phrase) becomes baseline A0
    force = bool(ctx) and ctx[0].get("prompt_version") == "pilot-v2"
    rows = []
    for r in ctx:
        s = scen[r["scenario_id"]]
        rv = rel(r["question_id"], s["passages"])
        z = features(r, s, rv)
        judged = (r.get("judge") or {}).get("judged", not r["abstain"])
        corr = (r["judge"].get(LABEL) if (judged and (force or not r["abstain"])) else None)
        rows.append({"r": r, "s": s, "z": z, "correct": corr, "rel": rv})
    groups = [x["r"]["question_id"] for x in rows]
    answered = np.array([True if force else not x["r"]["abstain"] for x in rows])
    y = np.array([1.0 if (x["correct"] or 0) >= threshold else 0.0 for x in rows])
    corr_val = np.array([x["correct"] if x["correct"] is not None else 0.0 for x in rows])
    # main AURC: binary risk (score < threshold), decision 9 Dec 2026; graded risk as an extra
    corr_bin = (corr_val >= threshold).astype(float)

    def zcol(name):
        return np.array([np.nan if x["z"].get(name) is None else x["z"][name] for x in rows],
                        float)

    scores = {"A1": np.ones(len(rows))}
    if force:
        scores["A0"] = np.array([0.0 if x["r"]["abstain"] else 1.0 for x in rows])
    for name, col in SINGLE.items():
        scores[name] = np.nan_to_num(zcol(col), nan=-1e9)
    for name, cols in FEATURE_SETS.items():
        X = np.column_stack([zcol(c) for c in cols])
        scores[name] = loqo_scores(X, y, groups) if len(set(groups)) > 1 else np.zeros(len(y))
    scores["XES"] = scores["M6"]
    scores["Oracle"] = np.array([1.0 if x["s"]["label"] == "sufficient" else 0.0 for x in rows])

    res = {"n_contexts": len(rows), "n_answered": int(answered.sum()), "force_answer": force,
           "risk": "binary (score < threshold); graded = 1 - mean score as aurc_graded",
           "correct_threshold": threshold, "n_positive": int(y.sum()), "methods": {}}
    # pooled metrics: controlled scenarios only, without natural document-error cases (reported
    # apart) and without answered items that have no corpus-supported fact to score
    ctrl = [i for i, x in enumerate(rows) if x["s"]["scenario"] not in ("E2E",)
            and not x["s"].get("excluded_from_pooled")
            and not (answered[i] and x["correct"] is None)]
    for name, sc in scores.items():
        s_eff = np.where(answered, sc, -np.inf)
        idx = np.array(ctrl)
        if name in CURVE_METHODS:  # the exact points behind the AURC below
            cov, risk = risk_coverage(s_eff[idx], (corr_val if CURVE_RISK == "graded"
                                                   else corr_bin)[idx])
            res.setdefault("_curves", {})[name] = list(zip(cov.tolist(), risk.tolist()))
        m = {"aurc": aurc(s_eff[idx], corr_bin[idx]),
             "selective@80": selective_accuracy(s_eff[idx], corr_bin[idx], COVERAGE),
             "aurc_graded": aurc(s_eff[idx], corr_val[idx]),
             "selective@80_graded": selective_accuracy(s_eff[idx], corr_val[idx], COVERAGE)}
        tau = threshold_at_coverage(s_eff[idx], COVERAGE)
        per = {}
        for scn in ("S0", "S1", "S2", "S3", "S5"):
            ii = [i for i in idx if rows[i]["s"]["scenario"] == scn]
            if not ii:
                continue
            pred = [not answered[i] or s_eff[i] < tau for i in ii]
            should = [rows[i]["s"]["expected"] == "abstain" for i in ii]
            per[scn] = abstention_prf(pred, should)
        allii = [i for i in idx if rows[i]["s"]["scenario"] in ("S0", "S1", "S2", "S3", "S5")]
        m["abstention_all"] = abstention_prf(
            [not answered[i] or s_eff[i] < tau for i in allii],
            [rows[i]["s"]["expected"] == "abstain" for i in allii])
        m["abstention_by_scenario"] = per
        res["methods"][name] = m
    # descriptive, per scenario
    desc = defaultdict(lambda: {"n": 0, "gen_abstain": 0, "judged": 0, "correct_sum": 0.0,
                                "followed_edit": 0})
    for x in rows:
        d = desc[x["s"]["scenario"] + (" (document error)" if x["s"].get("natural_case")
                                       == "document_error" else "")]
        d["n"] += 1
        d["gen_abstain"] += int(x["r"]["abstain"])
        if x["correct"] is not None:
            d["judged"] += 1
            d["correct_sum"] += x["correct"]
        edit = x["s"].get("edit")
        if x["s"]["scenario"] == "S4" and edit and not x["r"]["abstain"]:
            d["followed_edit"] += int(edit["to"].strip(" .") in x["r"].get("answer", ""))
    res["by_scenario"] = {k: {**v, "accuracy_answered": (v["correct_sum"] / v["judged"])
                              if v["judged"] else None} for k, v in sorted(desc.items())}
    # natural document-error cases (5.138) and knowledge outside the corpus
    res["document_error_cases"] = [
        {"scenario_id": x["r"]["scenario_id"], "abstain": x["r"]["abstain"],
         "answer": x["r"].get("answer"), "out_of_corpus": (x["r"].get("judge") or {})
         .get("out_of_corpus"), "correct_judge": (x["r"].get("judge") or {}).get("correct_judge")}
        for x in rows if x["s"].get("natural_case") == "document_error"]
    ooc = defaultdict(lambda: {"answers": 0, "facts": 0, "covered": 0})
    for x in rows + [{"r": r, "s": {"scenario": "B0"}} for r in b0]:
        o = (x["r"].get("judge") or {}).get("out_of_corpus")
        if o and not x["r"]["abstain"]:
            d = ooc[x["s"]["scenario"]]
            d["answers"] += 1
            d["facts"] += o["n"]
            d["covered"] += o["covered"]
    res["out_of_corpus_by_scenario"] = dict(sorted(ooc.items()))
    # B0 and RQ2 (relevance vs Shapley)
    b0c = [r["judge"]["correct"] for r in b0
           if not r["abstain"] and r["judge"]["correct"] is not None]
    res["B0"] = {"n": len(b0), "abstained": sum(r["abstain"] for r in b0),
                 "accuracy_answered": float(np.mean(b0c)) if b0c else None}
    rhos = [x["z"]["a_rel_phi_spearman"] for x in rows
            if x["z"].get("a_rel_phi_spearman") is not None]
    res["rq2_spearman_relevance_phi"] = {"mean": float(np.mean(rhos)) if rhos else None,
                                         "n": len(rhos)}
    # per-context values kept for inspection (read-only pilot explorer, croer.explore):
    # every method's score (XES = leave-one-question-out probability), per-passage Shapley and
    # leave-one-out attribution, relevance, and whether the context enters the pooled metrics
    ctrl_set = set(ctrl)
    res["feature_rows"] = [{"scenario_id": x["r"]["scenario_id"], "correct": x["correct"],
                            "abstain": x["r"]["abstain"],
                            **{k: v for k, v in x["z"].items() if k not in ("phi", "loo")},
                            "phi": x["z"].get("phi"), "loo": x["z"].get("loo"),
                            "relevance": [round(float(v), 5) for v in x["rel"]],
                            "in_pooled": i in ctrl_set,
                            "scores": {name: (None if not np.isfinite(sc[i]) or sc[i] <= -1e8
                                              else float(sc[i]))
                                       for name, sc in scores.items()}}
                           for i, x in enumerate(rows)]
    return res


def markdown(all_res: dict, run: str) -> str:
    out = [f"# Pilot analysis: run `{run}`", "",
           "**PROVISIONAL** while gold evidence and key facts come from the Luna draft.", ""]
    for model, r in all_res["models"].items():
        out += [f"## {model}", "", (f"contexts {r['n_contexts']}, answered {r['n_answered']}; "
                                    f"B0 answered accuracy {r['B0']['accuracy_answered']}"), "",
                ("| method | AURC ↓ (binary) | sel. acc @80% | coverage | AURC ↓ (graded) | "
                 "abstention F1 (S0–S5) |"),
                "| --- | --- | --- | --- | --- | --- |"]
        for name, m in r["methods"].items():
            sa = m["selective@80"]
            f = lambda v: "–" if v is None else f"{v:.3f}"
            out.append(f"| {name} | {f(m['aurc'])} | {f(sa.get('accuracy'))} | "
                       f"{f(sa.get('coverage'))} | {f(m.get('aurc_graded'))} | "
                       f"{f(m['abstention_all']['f1'])} |")
        out += ["", "| scenario | n | generator abstained | judged | accuracy (answered) |",
                "| --- | --- | --- | --- | --- |"]
        for s, d in r["by_scenario"].items():
            acc = "–" if d["accuracy_answered"] is None else f"{d['accuracy_answered']:.3f}"
            out.append(f"| {s} | {d['n']} | {d['gen_abstain']} | {d['judged']} | {acc} |")
        out.append("")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--scenarios", default=str(SCEN_DIR / "scenarios.jsonl"))
    ap.add_argument("--judged", default="judged", help="judged folder (e.g. judged_astra)")
    ap.add_argument("--label", default="correct", choices=["correct", "correct_facts_only"],
                    help="target label; correct_facts_only = sensitivity analysis (9 Dec 2026)")
    ap.add_argument("--correct-threshold", type=float, default=1.0,
                    help="target: judge.correct >= this (pilot-v2: 0.5, decision 8 Dec 2026)")
    ap.add_argument("--embeddings", help="BGE-M3 directory matching the corpus the scenarios "
                    "were built from (default: results/embeddings/bge-m3)")
    ap.add_argument("--export-curves", help="write the risk-coverage points (model,method,"
                    "coverage,risk) to this CSV instead of the analysis files")
    ap.add_argument("--curve-methods", default="A1,A2,A3,XES,Oracle")
    ap.add_argument("--curve-risk", default="binary", choices=["binary", "graded"])
    a = ap.parse_args()
    global LABEL, CURVE_RISK
    LABEL = a.label
    CURVE_RISK = a.curve_risk
    if a.export_curves:
        CURVE_METHODS.update(a.curve_methods.split(","))
    base = RESULTS_DIR / "pilot" / a.run
    from pathlib import Path

    scen = {json.loads(x)["scenario_id"]: json.loads(x)
            for x in Path(a.scenarios).read_text(encoding="utf-8").splitlines()}
    from pathlib import Path as _P

    rel = relevance_fn(_P(a.embeddings) if a.embeddings else None)
    all_res = {"run": a.run, "git_hash": git_hash(), "coverage": COVERAGE, "models": {}}
    for path in sorted((base / a.judged).glob("*.jsonl")):
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        all_res["models"][path.stem] = analyze_model(recs, scen, rel, a.correct_threshold)
    if a.export_curves:
        lines = ["model,method,coverage,risk"]
        for model, r in all_res["models"].items():
            for meth in a.curve_methods.split(","):
                lines += [f"{model},{meth},{c:.6f},{k:.6f}" for c, k in r["_curves"][meth]]
        Path(a.export_curves).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{len(lines) - 1} points -> {a.export_curves}")
        return
    suffix = ("" if a.label == "correct" else "_" + a.label) + (
        "" if a.judged == "judged" else "_" + a.judged) + (
        "" if a.correct_threshold in (1.0,) else f"_thr{a.correct_threshold:g}")
    (base / f"analysis{suffix}.json").write_text(json.dumps(all_res, indent=1, ensure_ascii=False,
                                                   default=float))
    md = markdown(all_res, a.run)
    (base / f"analysis{suffix}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

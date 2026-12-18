"""Questions that need several sources (thesis task: "questions that require linking several
sources"): descriptive subgroup analysis on train and validation (the test split is refused).

Multi-source question: its gold passages (the S0 context's `gold_passage_ids`: reviewed pilot
annotation for the 30 pilot questions, else the Luna draft with the builder's rule, full before
partial, by retrieval rank, at most 3) come from at least two different documents (`doc_id`; one
version of a document per question, because gold comes from the documents valid on the
reference date). Single-source: gold from one document. Questions without gold are left out.
Sensitivity variant (counts only): multi-source and no gold passage rated "potpuna" (answers the
question alone) in the Luna draft.

Per generator:
* correctness per evidence condition (S0, S1, S2 natural/synthetic, S3, S4, S5, E2E, B0), multi-
  vs single-source, per split: share with Astra v3 `correct` >= 0.5, 95 % cluster-bootstrap
  interval over questions (as rq1_descriptive.py);
* AURC of A3 (u_support), the full XES (M6) and `u_support + s` on the VALIDATION pooled
  controlled contexts (S0-S5, judged, no document-error cases; the pool of final_test_eval.py)
  of each subgroup, with the frozen models (fitted on train, so train AURC would be in-sample for
  M6 and is not reported), random risk, oracle AURC and the difference A3 - M6 with a 95 %
  cluster-bootstrap interval (10,000 replicates, seed [42, generator, subgroup]). Descriptive:
  no test, no decision.

    PYTHONPATH=src python scripts/main/multisource.py
Output: results/main/main-v1/multisource.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import A3, PRIMARY, XES_FULL, cluster_boot, score_frozen
from rq1_descriptive import GROUPS, group_of
from rq2_descriptive import boot_mean, fm, load
from xes_main import THRESHOLD, load_split, rows_for

from croer.evaluation.selective import aurc
from croer.paths import ANNOTATIONS_DIR, PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENERATORS = ("qwen", "gemma", "eurollm")
SPLITS = ("train", "validation")
SUBGROUPS = ("multi", "single")
SEED = 42
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
FROZEN = RUN / "xes_frozen_judged_astra_v3"
SCENARIOS = PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl"
DRAFT = ANNOTATIONS_DIR / "full_evidence_draft_luna.jsonl"


def doc_of(pid: str) -> str:
    return pid.split("#", 1)[0]


def subgroups(scen: list[dict]) -> tuple[dict[str, str], dict]:
    full = {}
    for r in load(DRAFT):
        full[r["question_id"]] = {c["passage_id"] for c in r.get("candidates") or []
                                  if c.get("support") == "potpuna"}
    sub, stats = {}, {"multi": 0, "single": 0, "no_gold": 0, "multi_without_full": 0,
                      "n_docs": {}, "gold_source": {}}
    for s in scen:
        if s["scenario"] != "S0":
            continue
        q, gold = s["question_id"], s.get("gold_passage_ids") or []
        if s.get("status") != "ok" or not gold:
            stats["no_gold"] += 1
            continue
        n = len({doc_of(p) for p in gold})
        sub[q] = "multi" if n >= 2 else "single"
        stats[sub[q]] += 1
        stats["n_docs"][str(n)] = stats["n_docs"].get(str(n), 0) + 1
        key = f"{sub[q]} {s.get('gold_source')}"
        stats["gold_source"][key] = stats["gold_source"].get(key, 0) + 1
        if n >= 2 and not (set(gold) & full.get(q, set())):
            stats["multi_without_full"] += 1
    return sub, stats


def main() -> None:
    split = load_split(None)
    scen_list = load(SCENARIOS)
    scen = {s["scenario_id"]: s for s in scen_list}
    sub, stats = subgroups(scen_list)
    by_split = {sp: {g: sum(1 for q, v in sub.items() if v == g and split.get(q) == sp)
                     for g in SUBGROUPS} for sp in SPLITS}
    rel = relevance_fn()
    out = {"run": str(RUN.relative_to(RESULTS_DIR.parent)), "judged": JUDGED,
           "frozen": str(FROZEN.relative_to(RESULTS_DIR.parent)), "label_threshold": THRESHOLD,
           "seed": SEED, "git_hash": git_hash(), "descriptive": True,
           "definition": "gold passages of S0 from >= 2 different doc_id",
           "questions": stats, "questions_by_split": by_split, "generators": {}}
    for gi, g in enumerate(GENERATORS):
        recs = load(RUN / JUDGED / f"{g}.jsonl")
        if any(split.get(r["question_id"]) == "test" for r in recs):
            raise SystemExit("test answers found: train and validation only")
        acc = {sp: {k: {} for k in SUBGROUPS} for sp in SPLITS}
        rows = []
        for r in recs:
            if r.get("record") not in ("context", "B0") or r["question_id"] not in sub:
                continue
            if r.get("record") == "context" and scen[r["scenario_id"]].get("excluded_from_pooled"):
                continue
            j = r.get("judge") or {}
            if not j.get("judged") or j.get("correct") is None:
                continue
            rows.append({"qid": r["question_id"], "split": split.get(r["question_id"]),
                         "sub": sub[r["question_id"]], "group": group_of(r, scen),
                         "ok": float(j["correct"] >= THRESHOLD)})
        for si, sp in enumerate(SPLITS):
            for ui, u in enumerate(SUBGROUPS):
                for ki, grp in enumerate(GROUPS):
                    x = [r for r in rows if r["split"] == sp and r["sub"] == u
                         and r["group"] == grp]
                    if x:
                        acc[sp][u][grp] = boot_mean([r["ok"] for r in x], [r["qid"] for r in x],
                                                    [SEED, gi, si, ui, ki])
        # AURC on validation pooled controlled contexts, per subgroup
        frozen = json.loads((FROZEN / f"{g}.json").read_text())["models"]
        crow = [x for x in rows_for(recs, scen, rel)
                if split.get(x["qid"]) == "validation" and x["qid"] in sub
                and x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
                and x["correct"] is not None]
        au = {}
        for ui, u in enumerate(SUBGROUPS):
            x = [r for r in crow if sub[r["qid"]] == u]
            y = np.array([1.0 if r["correct"] >= THRESHOLD else 0.0 for r in x])
            q = np.array([r["qid"] for r in x])
            sc = {k: score_frozen(frozen[k], x) for k in PRIMARY}
            d = cluster_boot(sc[XES_FULL], sc[A3], y, q, np.random.default_rng([SEED, gi, ui]))
            lo, hi = np.percentile(d, [2.5, 97.5])
            au[u] = {"n": len(x), "n_questions": len(set(q)), "positive_rate": float(y.mean()),
                     "random_risk": float(1 - y.mean()), "oracle_aurc": aurc(y.copy(), y),
                     "aurc": {k: aurc(sc[k], y) for k in PRIMARY},
                     "a3_minus_m6": aurc(sc[A3], y) - aurc(sc[XES_FULL], y),
                     "ci_a3_minus_m6": [float(-hi), float(-lo)]}
        out["generators"][g] = {"correct": acc, "aurc_validation": au}
        print(g, "done", flush=True)
    stem = RUN / "multisource"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


def markdown(out: dict) -> str:
    st = out["questions"]
    md = ["# Multi-source questions (descriptive)", "",
          (f"Run `{out['run']}`, judged `{out['judged']}`, git `{out['git_hash']}`. Multi-source "
           "= the S0 gold passages come from at least two different documents. Questions: "
           f"multi {st['multi']}, single {st['single']}, without gold {st['no_gold']} (train + "
           f"validation); by split {out['questions_by_split']}; documents per question "
           f"{st['n_docs']}; gold source {st['gold_source']}; multi-source without any gold "
           f"passage rated 'potpuna' in the Luna draft: {st['multi_without_full']}."), "",
          "## Correct (judge correct >= 0.5), 95 % cluster-bootstrap interval", ""]
    for sp in SPLITS:
        md += [f"### {sp}", "", "| Generator | Condition | multi-source | single-source |",
               "| --- | --- | --- | --- |"]
        for g, r in out["generators"].items():
            for grp in GROUPS:
                a, b = r["correct"][sp]["multi"].get(grp), r["correct"][sp]["single"].get(grp)
                if a or b:
                    na = f" (n {a['n']})" if a else ""
                    nb = f" (n {b['n']})" if b else ""
                    md.append(f"| {g} | {grp} | {fm(a)}{na} | {fm(b)}{nb} |")
        md.append("")
    md += ["## AURC, validation, pooled controlled contexts S0–S5 (frozen models)", "",
           ("| Generator | Subgroup | n (questions) | positive rate | random | oracle | "
            + " | ".join(PRIMARY) + " | A3 − M6 [95 % CI] |"),
           "| --- | --- | --- | --- | --- | --- | " + " | ".join("---" for _ in PRIMARY)
           + " | --- |"]
    for g, r in out["generators"].items():
        for u, x in r["aurc_validation"].items():
            lo, hi = x["ci_a3_minus_m6"]
            md.append(f"| {g} | {u} | {x['n']} ({x['n_questions']}) | {x['positive_rate']:.3f} "
                      f"| {x['random_risk']:.3f} | {x['oracle_aurc']:.3f} | "
                      + " | ".join(f"{x['aurc'][k]:.3f}" for k in PRIMARY)
                      + f" | {x['a3_minus_m6']:+.3f} [{lo:+.3f}, {hi:+.3f}] |")
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()

"""Sensitivity analysis (EXPLORATORY, NOT PRE-REGISTERED): the main comparisons under a stricter
correctness label.

The label of record is Astra v3 `correct` >= 0.5 (complete or partly complete answers count as
correct; docs/decisions.md). Here an answer counts as correct only if `correct` == 1 (every key
fact covered). Everything else is as in final_test_eval.py: the same frozen models (fitted on
train with the label of record; nothing is refitted for the strict label), the same pool (pooled
controlled contexts S0-S5, judged, no document-error cases), AURC with binary risk, and the
differences AURC(A3) - AURC(method) with two-sided 95 % cluster-bootstrap intervals over questions
(10,000 replicates, seed [42, generator, method index, 2 + label index]). No tests, no decisions;
the pre-registered results (final_eval_*.json) are not touched. The label-of-record columns are
recomputed here and must equal final_eval_<split>.json (checked, the script stops otherwise).

The test split needs --confirm-test and the valid final-test lock (as final_test_eval.py); it uses
only the stored test judgements, no new model or judge calls.

    PYTHONPATH=src python scripts/main/sensitivity_strict.py --split validation
    PYTHONPATH=src python scripts/main/sensitivity_strict.py --split test --run main-v1-test \
        --scenarios data/processed/scenarios/main_test/scenarios.jsonl --confirm-test
Output: results/main/<run>/sensitivity_strict_<split>.{json,md}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import (
    A3,
    GENERATORS,
    PRIMARY,
    SEED,
    check_lock,
    cluster_boot,
    method_idx,
    prereg_section,
    score_frozen,
)
from xes_main import load_split, rows_for

from croer.evaluation.selective import aurc
from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

LABELS = {"record (correct >= 0.5)": 0.5, "strict (correct = 1)": 1.0}


def evaluate(gi: int, rows: list[dict], split: dict[str, str], want: str, frozen: dict) -> dict:
    sel = [x for x in rows if x["scenario"] != "E2E" and split.get(x["qid"]) == want
           and not x["s"].get("excluded_from_pooled") and x["correct"] is not None]
    g = np.array([x["qid"] for x in sel])
    scores = {k: score_frozen(frozen[k], sel) for k in PRIMARY}
    res = {"n": len(sel), "n_questions": len(set(g)), "labels": {}}
    for li, (lab, thr) in enumerate(LABELS.items()):
        y = np.array([1.0 if x["correct"] >= thr else 0.0 for x in sel])
        r = {"threshold": thr, "positive_rate": float(y.mean()), "n_positive": int(y.sum()),
             "random_risk": float(1 - y.mean()), "oracle_aurc": aurc(y.copy(), y),
             "aurc": {k: aurc(scores[k], y) for k in PRIMARY}, "a3_minus": {}}
        for k in PRIMARY[1:]:
            rng = np.random.default_rng([SEED, gi, method_idx(k), 2 + li])
            d = cluster_boot(scores[k], scores[A3], y, g, rng)  # AURC(method) - AURC(A3)
            lo, hi = np.percentile(d, [2.5, 97.5])
            r["a3_minus"][k] = {"diff": r["aurc"][A3] - r["aurc"][k],
                                "ci": [float(-hi), float(-lo)]}
        res["labels"][lab] = r
    return res


def markdown(out: dict) -> str:
    md = [(f"# Sensitivity: strict correctness label, {out['split']} split "
          "(EXPLORATORY, NOT PRE-REGISTERED)"), "",
          ("Pooled controlled contexts S0–S5, frozen models (fitted with the label of record, "
           "not refitted). AURC, lower is better. A3 − method < 0: A3 ranks better. 95 % "
           "cluster-bootstrap intervals over questions, for reading only. No tests, no decisions; "
           "the pre-registered results are unchanged."), "",
          "| Generator | Label | n (questions) | correct share | random | oracle | "
          + " | ".join(PRIMARY) + " | A3 − M6 [95 % CI] | A3 − (u_support + s) [95 % CI] |",
          "| --- | --- | --- | --- | --- | --- | " + " | ".join("---" for _ in PRIMARY)
          + " | --- | --- |"]
    for gname, r in out["generators"].items():
        for lab, x in r["labels"].items():
            cis = [f"{x['a3_minus'][k]['diff']:+.3f} [{x['a3_minus'][k]['ci'][0]:+.3f}, "
                   f"{x['a3_minus'][k]['ci'][1]:+.3f}]" for k in PRIMARY[1:]]
            md.append(f"| {gname} | {lab} | {r['n']} ({r['n_questions']}) | "
                      f"{x['positive_rate']:.3f} ({x['n_positive']}) | {x['random_risk']:.3f} | "
                      f"{x['oracle_aurc']:.3f} | "
                      + " | ".join(f"{x['aurc'][k]:.3f}" for k in PRIMARY) + " | "
                      + " | ".join(cis) + " |")
    return "\n".join(md) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["validation", "test"])
    ap.add_argument("--run", default="main-v1")
    ap.add_argument("--judged", default="judged_astra_v3")
    ap.add_argument("--frozen", default=str(RESULTS_DIR / "main" / "main-v1" /
                                            "xes_frozen_judged_astra_v3"))
    ap.add_argument("--scenarios", default=str(PROCESSED_DIR / "scenarios" / "main" /
                                                "scenarios.jsonl"))
    ap.add_argument("--confirm-test", action="store_true")
    a = ap.parse_args()
    if a.split == "test":
        if not a.confirm_test:
            raise SystemExit("refusing the test split without --confirm-test")
        check_lock(prereg_section())
    base = RESULTS_DIR / "main" / a.run
    ref = json.loads((base / f"final_eval_{a.split}.json").read_text())
    scen = {r["scenario_id"]: r for r in map(
        json.loads, Path(a.scenarios).read_text(encoding="utf-8").splitlines())}
    split, rel = load_split(None), relevance_fn()
    out = {"split": a.split, "run": a.run, "judged": a.judged, "frozen": a.frozen,
           "exploratory": True, "preregistered": False, "labels": LABELS,
           "bootstrap_seed": "[42, generator index, method index, 2 + label index]",
           "git_hash": git_hash(), "generators": {}}
    for gi, gname in enumerate(GENERATORS):
        frozen = json.loads((Path(a.frozen) / f"{gname}.json").read_text())["models"]
        recs = [json.loads(x) for x in (base / a.judged / f"{gname}.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        r = evaluate(gi, rows_for(recs, scen, rel), split, a.split, frozen)
        rec = r["labels"]["record (correct >= 0.5)"]["aurc"]
        for k in PRIMARY:  # the label of record must reproduce the pre-registered evaluation
            want = ref["generators"][gname]["methods"][k]["aurc"]
            if abs(rec[k] - want) > 1e-12:
                raise SystemExit(f"{gname} {k}: {rec[k]} != final_eval {want}")
        out["generators"][gname] = r
        print(gname, "done", flush=True)
    stem = base / f"sensitivity_strict_{a.split}"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


if __name__ == "__main__":
    main()

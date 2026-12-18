"""AURC on the end-to-end retrieval contexts (E2E), computed after the main test pass.

The final-test pre-registration (docs/decisions.md, "PRE-REGISTRATION: final test", item 3)
excludes E2E from the primary pool and says it is "reported apart", but final_test_eval.py did
not output it. This script computes it afterwards from the EXISTING judged answers (no new model
or judge calls), with the same frozen models and thresholds, the same label (Astra v3 `correct`
>= 0.5) and the same pool rules (judged, no document-error cases), restricted to E2E. It is
descriptive and POST HOC: no test, no decision, nothing else of the pre-registered result changes
(final_eval_test.{json,md} are not touched). Bootstrap intervals of the differences against A3 are
given for reading only (10,000 replicates over questions, seed [42, generator, method, 1]).

The test split needs --confirm-test and a valid final-test lock (as final_test_eval.py).
On validation the result must equal the E2E column of xes_main_judged_astra_v3.md.

    PYTHONPATH=src python scripts/main/e2e_eval.py --split validation
    PYTHONPATH=src python scripts/main/e2e_eval.py --split test --run main-v1-test \
        --scenarios data/processed/scenarios/main_test/scenarios.jsonl --confirm-test
Output: results/main/<run>/e2e_eval_<split>.{json,md}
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
    THRESHOLD,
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


def evaluate(gi: int, rows: list[dict], split: dict[str, str], want: str, frozen: dict) -> dict:
    sel = [x for x in rows if x["scenario"] == "E2E" and split.get(x["qid"]) == want
           and not x["s"].get("excluded_from_pooled") and x["correct"] is not None]
    y = np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in sel])
    g = np.array([x["qid"] for x in sel])
    res = {"n": len(sel), "n_questions": len(set(g)), "positive_rate": float(y.mean()),
           "random_risk": float(1 - y.mean()), "oracle_aurc": aurc(y.copy(), y), "methods": {}}
    scores = {k: score_frozen(frozen[k], sel) for k in PRIMARY}
    for k in PRIMARY:
        s = scores[k]
        ans = s >= frozen[k]["tau"]
        m = {"aurc": aurc(s, y), "tau": frozen[k]["tau"], "coverage_at_tau": float(ans.mean()),
             "risk_at_tau": float(1 - y[ans].mean()) if ans.any() else None}
        if k != A3:
            rng = np.random.default_rng([SEED, gi, method_idx(k), 1])
            d = cluster_boot(s, scores[A3], y, g, rng)  # AURC(method) - AURC(A3)
            lo, hi = (float(v) for v in np.percentile(d, [2.5, 97.5]))
            m.update(a3_minus_method=-(m["aurc"] - aurc(scores[A3], y)),
                     ci_a3_minus_method=[-hi, -lo])
        res["methods"][k] = m
    return res


def markdown(out: dict) -> str:
    md = [f"# E2E contexts, {out['split']} split (POST HOC, descriptive)", "",
          ("End-to-end retrieval contexts (RRF top 5 among the valid documents), frozen models "
           "and thresholds from validation, label Astra v3 correct >= 0.5. Computed after the "
           "main pass from the existing judged answers (no new calls); not part of the "
           "pre-registered tests. 95 % cluster-bootstrap intervals for reading only."), "",
          "| Generator | n (questions) | positive rate | random | oracle | "
          + " | ".join(PRIMARY) + " | A3 − M6 [95 % CI] | A3 − (u_support + s) [95 % CI] |",
          "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in PRIMARY)
          + " | --- | --- |"]
    for gname, r in out["generators"].items():
        cis = []
        for k in PRIMARY[1:]:
            m = r["methods"][k]
            lo, hi = m["ci_a3_minus_method"]
            cis.append(f"{m['a3_minus_method']:+.3f} [{lo:+.3f}, {hi:+.3f}]")
        md.append(f"| {gname} | {r['n']} ({r['n_questions']}) | {r['positive_rate']:.3f} | "
                  f"{r['random_risk']:.3f} | {r['oracle_aurc']:.3f} | "
                  + " | ".join(f"{r['methods'][k]['aurc']:.3f}" for k in PRIMARY) + " | "
                  + " | ".join(cis) + " |")
    md += ["", "| Generator | Method | tau | coverage at tau | risk at tau |",
           "| --- | --- | --- | --- | --- |"]
    for gname, r in out["generators"].items():
        for k, m in r["methods"].items():
            rk = "–" if m["risk_at_tau"] is None else f"{m['risk_at_tau']:.3f}"
            md.append(f"| {gname} | {k} | {m['tau']:.6f} | {m['coverage_at_tau']:.3f} | {rk} |")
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
    scen = {r["scenario_id"]: r for r in map(
        json.loads, Path(a.scenarios).read_text(encoding="utf-8").splitlines())}
    split, rel = load_split(None), relevance_fn()
    out = {"split": a.split, "run": a.run, "judged": a.judged, "frozen": a.frozen,
           "post_hoc": True, "descriptive": True, "label_threshold": THRESHOLD,
           "bootstrap_seed": "[42, generator index, method index, 1]", "git_hash": git_hash(),
           "generators": {}}
    for gi, gname in enumerate(GENERATORS):
        frozen = json.loads((Path(a.frozen) / f"{gname}.json").read_text())["models"]
        recs = [json.loads(x) for x in (base / a.judged / f"{gname}.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        out["generators"][gname] = evaluate(gi, rows_for(recs, scen, rel), split, a.split,
                                            frozen)
        print(gname, "done", flush=True)
    stem = base / f"e2e_eval_{a.split}"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


if __name__ == "__main__":
    main()

"""Results by version status of the documents valid on the question date (descriptive, train +
validation; the test split is refused; no model or judge calls).

For KI answers dated before the 2nd amendment (11 May 2022) the valid documents are no longer
published and were reconstructed from the amendment markup (`valid_version_status`
"reconstructed_probable"); later KI answers have an exactly known version ("exact"). Only KI has
both, so the comparison is made within KI (questions without a date are left out); the Tranzicija
calls (all "exact") are listed as a reference only, because they differ from KI in more than the
version status.

Per generator and subgroup:
* correctness per evidence condition (S0 ... E2E, B0), train + validation pooled: share with
  Astra v3 `correct` >= 0.5, 95 % cluster-bootstrap interval over questions (as rq1_descriptive);
* AURC of A3 (u_support; no fitting) on the pooled controlled contexts S0–S5 of train +
  validation, and of A3, XES (M6) and u_support + s on validation only (frozen models fitted on
  train, so their train AURC would be in-sample), with random risk and oracle AURC.
Descriptive: no tests, no decisions.

    PYTHONPATH=src python scripts/main/version_status.py
Output: results/main/main-v1/version_status.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from final_test_eval import A3, PRIMARY, score_frozen
from rq1_descriptive import GROUPS, group_of
from rq2_descriptive import boot_mean, fm, load
from xes_main import THRESHOLD, load_split, rows_for

from croer.evaluation.selective import aurc
from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENERATORS = ("qwen", "gemma", "eurollm")
SUBGROUPS = ("KI exact", "KI reconstructed", "Tranzicija (reference)")
SEED = 42
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
FROZEN = RUN / "xes_frozen_judged_astra_v3"
SCENARIOS = PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl"


def subgroup_map() -> dict[str, str]:
    out = {}
    for r in load(PROCESSED_DIR / "eval.jsonl"):
        q, st = r["question_id"], r.get("valid_version_status")
        if q.startswith("npoo_ki:"):
            if st == "exact":
                out[q] = "KI exact"
            elif st and st.startswith("reconstructed"):
                out[q] = "KI reconstructed"
        elif st == "exact":
            out[q] = "Tranzicija (reference)"
    return out


def aurc_block(rows: list[dict], frozen: dict, keys: tuple[str, ...]) -> dict:
    y = np.array([1.0 if r["correct"] >= THRESHOLD else 0.0 for r in rows])
    sc = {k: score_frozen(frozen[k], rows) for k in keys}
    return {"n": len(rows), "n_questions": len({r["qid"] for r in rows}),
            "positive_rate": float(y.mean()), "random_risk": float(1 - y.mean()),
            "oracle_aurc": aurc(y.copy(), y), "aurc": {k: aurc(sc[k], y) for k in keys}}


def main() -> None:
    split = load_split(None)
    sub = subgroup_map()
    scen_list = load(SCENARIOS)
    scen = {s["scenario_id"]: s for s in scen_list}
    qs = {s["question_id"] for s in scen_list}
    counts = {u: {sp: sum(1 for q, v in sub.items() if v == u and split.get(q) == sp and q in qs)
                  for sp in ("train", "validation")} for u in SUBGROUPS}
    rel = relevance_fn()
    out = {"run": str(RUN.relative_to(RESULTS_DIR.parent)), "judged": JUDGED,
           "frozen": str(FROZEN.relative_to(RESULTS_DIR.parent)), "label_threshold": THRESHOLD,
           "seed": SEED, "git_hash": git_hash(), "descriptive": True,
           "definition": "eval.jsonl valid_version_status; KI exact vs KI reconstructed_probable",
           "questions": counts, "generators": {}}
    for gi, g in enumerate(GENERATORS):
        recs = load(RUN / JUDGED / f"{g}.jsonl")
        if any(split.get(r["question_id"]) == "test" for r in recs):
            raise SystemExit("test answers found: train and validation only")
        rows = []
        for r in recs:
            if r.get("record") not in ("context", "B0") or r["question_id"] not in sub:
                continue
            if r.get("record") == "context" and scen[r["scenario_id"]].get("excluded_from_pooled"):
                continue
            j = r.get("judge") or {}
            if not j.get("judged") or j.get("correct") is None:
                continue
            rows.append({"qid": r["question_id"], "sub": sub[r["question_id"]],
                         "group": group_of(r, scen), "ok": float(j["correct"] >= THRESHOLD)})
        acc = {u: {} for u in SUBGROUPS}
        for ui, u in enumerate(SUBGROUPS):
            for ki, grp in enumerate(GROUPS):
                x = [r for r in rows if r["sub"] == u and r["group"] == grp]
                if x:
                    acc[u][grp] = boot_mean([r["ok"] for r in x], [r["qid"] for r in x],
                                            [SEED, gi, ui, ki])
        frozen = json.loads((FROZEN / f"{g}.json").read_text())["models"]
        crow = [x for x in rows_for(recs, scen, rel)
                if x["qid"] in sub and x["scenario"] != "E2E"
                and not x["s"].get("excluded_from_pooled") and x["correct"] is not None]
        au = {}
        for u in SUBGROUPS:
            both = [r for r in crow if sub[r["qid"]] == u]
            val = [r for r in both if split.get(r["qid"]) == "validation"]
            au[u] = {"a3_train_validation": aurc_block(both, frozen, (A3,)),
                     "validation": aurc_block(val, frozen, PRIMARY)}
        out["generators"][g] = {"correct": acc, "aurc": au}
        print(g, "done", flush=True)
    stem = RUN / "version_status"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


def markdown(out: dict) -> str:
    md = ["# Results by version status (descriptive, train + validation)", "",
          (f"Run `{out['run']}`, judged `{out['judged']}`, git `{out['git_hash']}`. Questions "
           f"(train / validation): {out['questions']}. KI exact vs KI reconstructed is the "
           "comparison; Tranzicija is a reference only (another call)."), "",
          "## Correct (judge correct >= 0.5), train + validation, 95 % cluster-bootstrap interval",
          "", "| Generator | Condition | " + " | ".join(SUBGROUPS) + " |",
          "| --- | --- | " + " | ".join("---" for _ in SUBGROUPS) + " |"]
    for g, r in out["generators"].items():
        for grp in GROUPS:
            cells = [r["correct"][u].get(grp) for u in SUBGROUPS]
            if any(cells):
                md.append(f"| {g} | {grp} | " + " | ".join(
                    f"{fm(c)} (n {c['n']})" if c else "–" for c in cells) + " |")
    md += ["", "## AURC, pooled controlled contexts S0–S5", "",
           ("| Generator | Subgroup | A3, train + val: n (q) | correct | random | oracle | A3 | "
            "val: n (q) | correct | random | " + " | ".join(PRIMARY) + " |"),
           "| --- " * (10 + len(PRIMARY)) + "|"]
    for g, r in out["generators"].items():
        for u, x in r["aurc"].items():
            a, v = x["a3_train_validation"], x["validation"]
            md.append(f"| {g} | {u} | {a['n']} ({a['n_questions']}) | {a['positive_rate']:.3f} | "
                      f"{a['random_risk']:.3f} | {a['oracle_aurc']:.3f} | {a['aurc'][A3]:.3f} | "
                      f"{v['n']} ({v['n_questions']}) | {v['positive_rate']:.3f} | "
                      f"{v['random_risk']:.3f} | "
                      + " | ".join(f"{v['aurc'][k]:.3f}" for k in PRIMARY) + " |")
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()

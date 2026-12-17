"""RQ1 (descriptive): how often do the generators answer correctly, and how often do they flag
bad evidence themselves, per evidence condition?

Per generator, split (train, validation; the test split is refused) and condition (S0, S1,
S2 natural, S2 synthetic, S3, S4, S5, E2E, B0 = no retrieval):
* correct: share of answers with the judge's `correct` >= 0.5 (Astra v3, the label of record);
* score: mean `correct` (0, 0.5 or 1);
* flagged: share of answers that state missing or insufficient information themselves: the
  record's `abstain`, i.e. an abstention phrase in the answer text ("nema dovoljno", "ne sadrži",
  "ne mogu odgovoriti", ...; `croer.generation.parsing._ABSTAIN_RE`). Prompt pilot-v2 asks the
  generator always to answer and to state missing, conflicting or outdated information inside
  the answer; it has no abstention field;
* correct | not flagged and correct | flagged.
Every answer is judged, flagged or not.
95 % intervals: cluster bootstrap over questions (10,000 replicates). Descriptive only.

    PYTHONPATH=src python scripts/main/rq1_descriptive.py
Output: results/main/main-v1/rq1_descriptive.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rq2_descriptive import boot_mean, fm, load
from xes_main import THRESHOLD, load_split

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

GENERATORS = ("qwen", "gemma", "eurollm")
SPLITS = ("train", "validation")
GROUPS = ("S0", "S1", "S2 natural", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
SEED = 42
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
SCENARIOS = PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl"


def group_of(r: dict, scen: dict) -> str:
    if r.get("record") == "B0":
        return "B0"
    s = scen[r["scenario_id"]]
    if s["scenario"] == "S2":
        return "S2 synthetic" if s.get("synthetic") else "S2 natural"
    return s["scenario"]


def main() -> None:
    split = load_split(None)
    scen = {s["scenario_id"]: s for s in load(SCENARIOS)}
    out = {"run": str(RUN.relative_to(RESULTS_DIR.parent)), "judged": JUDGED,
           "label_threshold": THRESHOLD, "seed": SEED, "git_hash": git_hash(),
           "descriptive": True, "generators": {}}
    for gi, g in enumerate(GENERATORS):
        rows, skipped = [], {"unjudged": 0, "document_error": 0}
        for r in load(RUN / JUDGED / f"{g}.jsonl"):
            if r.get("record") not in ("context", "B0"):
                continue
            sp = split.get(r["question_id"])
            if sp == "test":
                raise SystemExit("test answers found: RQ1 here uses train and validation only")
            if r.get("record") == "context" and scen[r["scenario_id"]].get("excluded_from_pooled"):
                skipped["document_error"] += 1
                continue
            j = r.get("judge") or {}
            if not j.get("judged") or j.get("correct") is None:
                skipped["unjudged"] += 1
                continue
            rows.append({"qid": r["question_id"], "split": sp, "group": group_of(r, scen),
                         "correct": float(j["correct"]), "flag": bool(r.get("abstain"))})
        res = {"skipped": skipped}
        for si, sp in enumerate(SPLITS):
            res[sp] = {}
            for ki, grp in enumerate(GROUPS):
                x = [r for r in rows if r["split"] == sp and r["group"] == grp]
                if not x:
                    continue
                q = [r["qid"] for r in x]
                seed = [SEED, gi, si, ki]
                ok = [float(r["correct"] >= THRESHOLD) for r in x]
                nf = [r for r in x if not r["flag"]]
                fl = [r for r in x if r["flag"]]
                res[sp][grp] = {
                    "n": len(x), "n_questions": len(set(q)),
                    "correct": boot_mean(ok, q, seed + [0]),
                    "score": boot_mean([r["correct"] for r in x], q, seed + [1]),
                    "flagged": boot_mean([float(r["flag"]) for r in x], q, seed + [2]),
                    "correct_not_flagged": boot_mean(
                        [float(r["correct"] >= THRESHOLD) for r in nf], [r["qid"] for r in nf],
                        seed + [3]),
                    "correct_flagged": boot_mean(
                        [float(r["correct"] >= THRESHOLD) for r in fl], [r["qid"] for r in fl],
                        seed + [4])}
        out["generators"][g] = res
    stem = RUN / "rq1_descriptive"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


def markdown(out: dict) -> str:
    md = ["# RQ1 (descriptive): correctness and self-flagged abstention per evidence condition",
          "", (f"Run `{out['run']}`, judged `{out['judged']}`, git `{out['git_hash']}`. Train "
               "and validation only. correct = share with judge `correct` >= "
               f"{out['label_threshold']}; flagged = share of answers that "
               "contain an abstention phrase (the generator states missing information). 95 % cluster-bootstrap intervals by question. Descriptive."), ""]
    for sp in SPLITS:
        md += [f"## {sp}", "", ("| Generator | Condition | n | correct | flagged | "
               "correct if not flagged | correct if flagged |"),
               "| --- | --- | --- | --- | --- | --- | --- |"]
        for g, res in out["generators"].items():
            for grp, x in res[sp].items():
                md.append(f"| {g} | {grp} | {x['n']} | {fm(x['correct'])} | {fm(x['flagged'])} "
                          f"| {fm(x['correct_not_flagged'])} | {fm(x['correct_flagged'])} |")
        md.append("")
    md += ["Skipped (both splits): " + "; ".join(
        f"{g} {res['skipped']}" for g, res in out["generators"].items()), ""]
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()

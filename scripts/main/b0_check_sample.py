"""Sample of no-retrieval (B0) answers that the judge marked correct, for a manual check.

EuroLLM B0 is judged correct for 0.160 of the validation questions, close to its full-evidence
S0 (0.177; results/main/main-v1/rq1_descriptive.md). Before anything is concluded, Marija checks a
random sample by hand. This script only exports; it judges nothing and changes nothing.

Per sampled answer: the question and its reference date, the official answer exactly as the
judge saw it (croer.evaluation.judge.reference_text, amendments included), the key facts with
the judge's status per fact (numbered as in the judge prompt), the judge's overall rating,
wrong claims and reasoning, the generator's answer and the passages it claims to cite (B0 has no
passages: the prompt is built with an empty document list), plus empty columns for the check.

Sample: validation B0 records of the generator with judge `correct` >= 0.5 (the RQ1 rule),
30 drawn at random (numpy default_rng(42), without replacement), sorted by question id.

    PYTHONPATH=src python scripts/main/b0_check_sample.py [--generator eurollm] [--n 30]
Output: data/annotations/b0_check_<generator>.csv (semicolon-separated, UTF-8 with BOM so that
Excel with Croatian settings opens it directly) and a .meta.json with the provenance.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xes_main import THRESHOLD, load_split

from croer.evaluation.judge import reference_text
from croer.paths import ANNOTATIONS_DIR, PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
FACTS = ANNOTATIONS_DIR / "full_evidence_draft_luna.jsonl"
REVIEWED = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
SEED = 42


def load(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--generator", default="eurollm")
    ap.add_argument("--n", type=int, default=30)
    a = ap.parse_args()
    split = load_split(None)
    qs = {q["question_id"]: q for q in load(PROCESSED_DIR / "eval.jsonl")}
    # the judge's fact list: Luna draft, overridden by the reviewed pilot annotation
    facts = {r["question_id"]: r["key_facts"] for r in load(FACTS)}
    facts.update({r["question_id"]: r["key_facts"] for r in load(REVIEWED)})
    pool = []
    for r in load(RUN / JUDGED / f"{a.generator}.jsonl"):
        if r.get("record") != "B0" or split.get(r["question_id"]) != "validation":
            continue
        j = r.get("judge") or {}
        if j.get("judged") and j.get("correct") is not None and j["correct"] >= THRESHOLD:
            pool.append(r)
    pool.sort(key=lambda r: r["question_id"])
    rng = np.random.default_rng(SEED)
    pick = sorted(rng.choice(len(pool), size=min(a.n, len(pool)), replace=False).tolist())
    sample = [pool[i] for i in pick]
    out = ANNOTATIONS_DIR / f"b0_check_{a.generator}.csv"
    if out.exists():
        raise SystemExit(f"{out} exists: not overwriting a check file (move it first)")
    cols = ["no", "question_id", "as_of_date", "question", "official_answer",
            "key_facts_with_judge_status", "judge_rating", "judge_correct", "key_facts_source",
            "judge_wrong_claims", "judge_reasoning", "generator_answer", "cited_by_generator",
            "check_correct (da/djelomicno/ne)", "check_how_known (opce/specificno/ne znam)",
            "check_note"]
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        for n, r in enumerate(sample, 1):
            q, j = qs[r["question_id"]], r["judge"]
            v = j.get("verdict") or {}
            status = {c.get("br"): c.get("status") for c in v.get("cinjenice") or []}
            fl = facts.get(r["question_id"], [])
            ftxt = "\n".join(f"{i}. [{status.get(i, '?')}] ({x.get('vrsta', '?')}) "
                             f"{x.get('cinjenica', '')}" for i, x in enumerate(fl, 1))
            w.writerow([n, r["question_id"], q.get("as_of_date"), " ".join(q["question"].split()),
                        reference_text(q), ftxt, v.get("ocjena"), j.get("correct"),
                        j.get("key_facts_source"),
                        "\n".join(map(str, v.get("krive_tvrdnje") or [])),
                        v.get("obrazlozenje"), r.get("answer"),
                        ", ".join(r.get("cited") or []), "", "", ""])
    meta = {"generator": a.generator, "run": str(RUN.relative_to(RESULTS_DIR.parent)),
            "judged": JUDGED, "split": "validation", "rule": f"B0, judge correct >= {THRESHOLD}",
            "pool": len(pool), "n": len(sample), "seed": SEED,
            "question_ids": [r["question_id"] for r in sample], "git_hash": git_hash()}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1))
    print(f"{out}: {len(sample)} of {len(pool)}")


if __name__ == "__main__":
    main()

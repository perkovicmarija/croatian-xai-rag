"""Recompute judge.correct and judge.out_of_corpus from the stored verdicts with the current
croer.evaluation.judge.corpus_scores (no judge calls). Used after the fixes of 9 Dec 2026: `correct` is
correct_from_facts for every question (supported facts + wrong claims); the judge's own overall
verdict is kept as correct_judge.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/rescore_judged.py pilot-v1-c2 pilot-v2
"""

import json
import sys

from croer.evaluation import judge as J
from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR


def main(runs: list[str]) -> None:
    facts = {r["question_id"]: r["key_facts"] for r in map(json.loads, (
        ANNOTATIONS_DIR / "pilot_evidence.jsonl").read_text(encoding="utf-8").splitlines())}
    for run in runs:
        for folder in sorted((RESULTS_DIR / "pilot" / run).glob("judged*")):
            for path in sorted(folder.glob("*.jsonl")):
                recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
                changed = 0
                for r in recs:
                    j = r.get("judge") or {}
                    if not j.get("verdict"):
                        continue
                    cs = J.corpus_scores(j["verdict"], facts.get(r["question_id"], []))
                    if cs["correct_corpus"] != j.get("correct"):
                        changed += 1
                    j["correct"], j["out_of_corpus"] = cs["correct_corpus"], cs["out_of_corpus"]
                    j["correct_judge"] = J.correctness(j["verdict"])
                    j["correct_facts_only"] = cs["correct_facts_only"]  # sensitivity only
                    j["correct_rule"] = "correct_from_facts 2026-12-09 (one rule for all questions)"
                path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs),
                                encoding="utf-8")
                print(f"{run}/{folder.name}/{path.name}: {changed} correct values changed")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Statistics of the reviewed pilot annotations (data/annotations/pilot_evidence.jsonl and the
review decisions): fact decisions, gold passages per question, questions without evidence, and
gold passages that were not among the draft candidates.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/review_stats.py
Output: results/pilot/review_stats.json (+ summary on stdout).
"""

from __future__ import annotations

import json
from collections import Counter

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR


def load(name):
    return [json.loads(x) for x in (ANNOTATIONS_DIR / name).read_text(encoding="utf-8")
            .splitlines()]


def main() -> None:
    fin = load("pilot_evidence.jsonl")
    dec = {r["question_id"]: r for r in load("pilot_review_decisions.jsonl")}
    draft = {r["question_id"]: r for r in load("pilot_evidence_draft.jsonl")}
    facts = Counter(v["decision"] for d in dec.values() for v in d["facts"].values())
    facts["added"] = sum(f["origin"] == "added" for r in fin for f in r["key_facts"])
    n_gold = {r["question_id"]: len(r["gold_passage_ids"]) for r in fin}
    not_cand, by_label = [], Counter()
    for r in fin:
        sup = {c["passage_id"]: c["support"] for c in r["candidates"]}
        for p, src in r["gold_sources"].items():
            by_label[sup.get(p, "not_candidate")] += 1
            if p not in sup:
                not_cand.append({"question_id": r["question_id"], "passage_id": p,
                                 "source": src})
    out = {
        "questions": len(fin),
        "draft_facts": sum(len(d["key_facts"]) for d in draft.values()),
        "fact_decisions": dict(facts),
        "final_facts": sum(len(r["key_facts"]) for r in fin),
        "gold_total": sum(n_gold.values()),
        "gold_per_question": n_gold,
        "gold_per_question_hist": dict(sorted(Counter(n_gold.values()).items())),
        "no_evidence": [r["question_id"] for r in fin if r["no_evidence"]],
        "gold_by_source": dict(Counter(s for r in fin for s in r["gold_sources"].values())),
        "gold_by_draft_label": dict(by_label),
        "gold_not_candidates": not_cand,
    }
    path = RESULTS_DIR / "pilot" / "review_stats.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "gold_per_question"},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

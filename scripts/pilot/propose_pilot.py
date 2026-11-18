"""Propose the 30 pilot questions (NOT frozen; Marija approves the list first).

Pool: KI, train split, external_only = false, answer date present, not withdrawn, at least one
reference to a call document, one question per topic. At most 5 questions are chosen on purpose
as natural amendment cases (labelled `natural_case`); the rest are drawn at random (seed 42) from
the questions whose valid documentation version is in the corpus (valid_version_status = exact),
proportionally to the categories.

Output: data/interim/pilot_proposal.tsv and .json.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/propose_pilot.py
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict

from croer.paths import DATA_DIR, PROCESSED_DIR, SPLITS_DIR

N = 30
SEED = 42
# chosen on purpose (max 5), each from a different topic, with the reason
NATURAL = {
    "npoo_ki:5.87": "answer cites 'DOH (pozicija 4.3.1.)', struck in the 2nd amendment "
                    "(replaced by Obrazac P-PPI)",
    "npoo_ki:5.153": "deadline: UzP says 30.06.2023, the call was suspended 29.06.2022 and "
                     "closed 27.09.2022 (notices)",
    "npoo_ki:1.4": "official answer amended later (09.05.2022)",
    "npoo_ki:4.2": "official answer amended later (02.05.2022)",
    "npoo_ki:5.28": "official answer amended later (13.05.2022)",
}


def main() -> None:
    split = json.loads((SPLITS_DIR / "splits.json").read_text(encoding="utf-8"))["questions"]
    items = [json.loads(x) for x in (PROCESSED_DIR / "eval.jsonl").read_text(encoding="utf-8")
             .splitlines()]
    pool = [e for e in items if e["call"] == "npoo_ki" and split[e["question_id"]] == "train"
            and not e["external_only"] and e["as_of_date"] and not e["withdrawn"]
            and set(e["doc_refs"]) - {"none"}]
    by_id = {e["question_id"]: e for e in pool}
    chosen = [{**by_id[q], "natural_case": why} for q, why in NATURAL.items()]
    assert len(chosen) <= 5 and len({c["topic_id"] for c in chosen}) == len(chosen)
    used_topics = {c["topic_id"] for c in chosen}
    rng = random.Random(SEED)
    exact = [e for e in pool if e["valid_version_status"] == "exact"
             and e["topic_id"] not in used_topics and e["question_id"] not in NATURAL]
    # one question per topic
    per_topic = defaultdict(list)
    for e in sorted(exact, key=lambda e: e["question_id"]):
        per_topic[e["topic_id"]].append(e)
    candidates = [rng.choice(v) for _, v in sorted(per_topic.items())]
    need = N - len(chosen)
    cats = Counter(e["category_name"] for e in candidates)
    quota = {c: max(1, round(need * n / len(candidates))) for c, n in cats.items()}
    while sum(quota.values()) > need:
        quota[max(quota, key=quota.get)] -= 1
    while sum(quota.values()) < need:
        quota[max(cats, key=lambda c: cats[c] - quota[c])] += 1
    for cat, k in sorted(quota.items()):
        group = sorted([e for e in candidates if e["category_name"] == cat],
                       key=lambda e: e["question_id"])
        chosen += [{**e, "natural_case": ""} for e in rng.sample(group, min(k, len(group)))]
    chosen.sort(key=lambda e: [int(x) for x in e["item_no"].split(".")])
    out = DATA_DIR / "interim" / "pilot_proposal"
    header = ("question_id", "category", "as_of_date", "valid_version_status", "doc_refs",
              "natural_case", "question")
    rows = ["\t".join(header)]
    for e in chosen:
        rows.append("\t".join([e["question_id"], e["category_name"], e["as_of_date"],
                               e["valid_version_status"], ",".join(e["doc_refs"]),
                               e["natural_case"],
                               " ".join(e["question"].split())[:200]]))
    out.with_suffix(".tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(
        {"seed": SEED, "pool_size": len(pool), "exact_candidates": len(candidates),
         "quota": quota, "questions": [e["question_id"] for e in chosen],
         "natural_cases": NATURAL}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"pool {len(pool)}, exact candidates (one per topic) {len(candidates)}, quota {quota}")
    print(f"proposal: {len(chosen)} questions -> {out}.tsv")


if __name__ == "__main__":
    main()

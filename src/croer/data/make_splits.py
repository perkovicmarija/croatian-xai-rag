"""Generate the train/validation/test split ONCE (frozen afterwards; decisions 17 and 18 Nov 2026).

* Groups are topics (`topic_id`). Similar questions of Tranzicija 2022 and Tranzicija 2024 are
  merged into one topic first, so a question and its near-copy in the other call never fall into
  different splits. Similarity as in the duplicate detection (SequenceMatcher ratio on normalised
  questions), threshold CROSS_CALL_THRESHOLD = the review threshold 0.60: no cross-call pair
  reaches the automatic 0.90 (highest 0.704), while the three pairs above 0.60 are the same
  topic (e.g. "kupnja viličara" / "nabava električnog viličara"); merging too much only costs
  split balance, merging too little leaks.
* KI is split on its own (stratified by category); Tranzicija 2022 and 2024 are split together
  (stratified by call and category). Fractions 0.6/0.2/0.2, seed 42 (`split_by_group`).
* Output data/splits/splits.json; refuses to overwrite an existing file.

    PYTHONPATH=src python -m croer.data.make_splits
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from collections import Counter
from pathlib import Path

from croer.data.splits import DEFAULT_FRACTIONS, split_by_group
from croer.ingestion.qa_duplicates import REVIEW_THRESHOLD, normalize_question, similar_pairs
from croer.paths import PROCESSED_DIR, SPLITS_DIR
from croer.provenance import git_hash

SEED = 42
CROSS_CALL_THRESHOLD = REVIEW_THRESHOLD
TRANZICIJA = ("npoo_tranzicija_2022", "npoo_tranzicija_2024")


def cross_call_topics(items: list[dict]) -> tuple[dict[str, str], list[dict]]:
    """Map question_id -> merged topic id for Tranzicija 2022+2024; list of merges."""
    parent: dict[str, str] = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    tr = [q for q in items if q["call"] in TRANZICIJA]
    topic = {q["question_id"]: f"{q['call']}:{q['topic_id']}" for q in tr}
    pairs = similar_pairs([normalize_question(q["question"]) for q in tr],
                          min_ratio=CROSS_CALL_THRESHOLD)
    merges = []
    for p in pairs:
        a, b = tr[p.a], tr[p.b]
        if a["call"] == b["call"]:
            continue  # within-call duplicates are already in one topic
        ta, tb = find(topic[a["question_id"]]), find(topic[b["question_id"]])
        if ta != tb:
            parent[max(ta, tb)] = min(ta, tb)
            merges.append({"a": a["question_id"], "b": b["question_id"],
                           "ratio": round(p.ratio, 3)})
    return {qid: find(t) for qid, t in topic.items()}, merges


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--eval", type=Path, default=PROCESSED_DIR / "eval.jsonl")
    ap.add_argument("--out", type=Path, default=SPLITS_DIR / "splits.json")
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists: the split is frozen and is never regenerated")
    items = [json.loads(x) for x in args.eval.read_text(encoding="utf-8").splitlines()]
    merged_topic, merges = cross_call_topics(items)
    for q in items:
        q["split_group"] = merged_topic.get(q["question_id"], f"{q['call']}:{q['topic_id']}")
    ki = [q for q in items if q["call"] == "npoo_ki"]
    tr = [q for q in items if q["call"] in TRANZICIJA]
    g_ki = split_by_group(ki, DEFAULT_FRACTIONS, seed=SEED, group_key="split_group",
                          stratify=lambda q: q["category_name"] or "")
    g_tr = split_by_group(tr, DEFAULT_FRACTIONS, seed=SEED, group_key="split_group",
                          stratify=lambda q: f"{q['call']}|{q['category_name'] or ''}")
    groups = {**g_ki, **g_tr}
    questions = {q["question_id"]: groups[q["split_group"]] for q in items}
    counts = Counter((q["call"], questions[q["question_id"]]) for q in items)
    out = {
        "created_at": dt.date.today().isoformat(), "git_hash": git_hash(), "seed": SEED,
        "fractions": DEFAULT_FRACTIONS, "group_key": "topic_id (+ cross-call merges)",
        "stratify": {"npoo_ki": "category", "tranzicija_2022+2024": "call + category"},
        "cross_call_similarity_threshold": CROSS_CALL_THRESHOLD,
        "cross_call_merges": merges,
        "question_groups": {q["question_id"]: q["split_group"] for q in items},
        "questions": questions,
        "counts": {f"{c}:{s}": n for (c, s), n in sorted(counts.items())},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"cross-call topic merges: {len(merges)}")
    for k, v in out["counts"].items():
        print(k, v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

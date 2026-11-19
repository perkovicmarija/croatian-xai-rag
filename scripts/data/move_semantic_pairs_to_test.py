"""One-off change of the frozen split (Marija, 19 Nov 2026).

The 5 Tranzicija 2022/2024 question pairs with BGE-M3 cosine >= 0.85 that ended up in different
splits (data/processed/analysis/cross_call_semantic_pairs.jsonl, same_split = false) are moved to
test and merged into one topic group per pair. Nothing else in the split changes. The change is
recorded in splits.json under "manual_changes"; running the script again does nothing.

    python3 scripts/data/move_semantic_pairs_to_test.py
"""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "data" / "splits" / "splits.json"
PAIRS = ROOT / "data" / "processed" / "analysis" / "cross_call_semantic_pairs.jsonl"
CHANGE_ID = "2026-11-19-semantic-pairs-to-test"


def main() -> None:
    s = json.loads(SPLITS.read_text(encoding="utf-8"))
    if any(c["id"] == CHANGE_ID for c in s.get("manual_changes", [])):
        print("already applied")
        return
    pairs = [json.loads(x) for x in PAIRS.read_text(encoding="utf-8").splitlines()]
    pairs = [p for p in pairs if not p["same_split"]]
    assert len(pairs) == 5, len(pairs)
    moved = []
    for p in pairs:
        a, b = p["q2022"], p["q2024"]
        group = s["question_groups"][a]  # keep the 2022 group id, as the earlier merges do
        for q in (a, b):
            # each question is alone in its topic group, so moving it moves the whole group
            assert sum(g == s["question_groups"][q] for g in s["question_groups"].values()) == 1
            moved.append({"question_id": q, "from": s["questions"][q], "to": "test",
                          "group_from": s["question_groups"][q], "group_to": group})
            s["questions"][q] = "test"
            s["question_groups"][q] = group
    s["counts"] = dict(sorted(Counter(f"{q.split(':')[0]}:{v}"
                                      for q, v in s["questions"].items()).items()))
    s.setdefault("manual_changes", []).append({
        "id": CHANGE_ID, "date": "2026-11-19", "by": "Marija Perković",
        "reason": "near-duplicate questions across Tranzicija 2022/2024 (BGE-M3 cosine >= 0.85) "
                  "in different splits; both moved to test and merged into one topic",
        "pairs": [{"q2022": p["q2022"], "q2024": p["q2024"], "cosine": p["cosine"]}
                  for p in pairs],
        "moves": moved})
    SPLITS.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for m in moved:
        print(m["question_id"], m["from"], "->", m["to"])
    print(s["counts"])


if __name__ == "__main__":
    main()

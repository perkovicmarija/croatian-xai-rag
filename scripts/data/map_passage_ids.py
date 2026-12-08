"""Map passage ids of an earlier corpus build to the current one (passage ids are positional, so
a rebuild that changes text shifts them). Per old passage, within the same document: the new
passage with identical text ("exact"), else the one with the highest token Jaccard ("fuzzy",
with the score), else none. Used after the P1/P3 rebuild of 8 Dec 2026.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/data/map_passage_ids.py \
        --old data/processed/archive/corpus-2026-11-18/corpus.jsonl \
        --out data/annotations/passage_id_map_corpus-2026-12-08.jsonl
Only passages whose id or text changed are written.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from croer.paths import CORPUS_PATH
from croer.retrieval.bm25 import tokenize


def load(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines()]


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def build_map(old: list[dict], new: list[dict]) -> list[dict]:
    by_doc = defaultdict(list)
    for p in new:
        by_doc[p["doc_id"]].append(p)
    new_by_id = {p["passage_id"]: p for p in new}
    out = []
    for o in old:
        same = new_by_id.get(o["passage_id"])
        if same is not None and same["text"] == o["text"]:
            continue  # unchanged
        cands = by_doc.get(o["doc_id"], [])
        exact = [p for p in cands if p["text"] == o["text"]]
        if exact:
            best = min(exact, key=lambda p: abs(int(p["passage_id"].split("#")[1])
                                                - int(o["passage_id"].split("#")[1])))
            out.append({"old": o["passage_id"], "new": best["passage_id"], "method": "exact",
                        "score": 1.0})
            continue
        to = set(tokenize(o["text"]))
        scored = sorted(((jaccard(to, set(tokenize(p["text"]))), p["passage_id"]) for p in cands),
                        reverse=True)
        if scored and scored[0][0] > 0:
            out.append({"old": o["passage_id"], "new": scored[0][1], "method": "fuzzy",
                        "score": round(scored[0][0], 3)})
        else:
            out.append({"old": o["passage_id"], "new": None, "method": "none", "score": 0.0})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", default=str(CORPUS_PATH))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m = build_map(load(a.old), load(a.new))
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in m),
                           encoding="utf-8")
    from collections import Counter
    print(len(m), "changed passages", dict(Counter(r["method"] for r in m)), "->", a.out)


if __name__ == "__main__":
    main()

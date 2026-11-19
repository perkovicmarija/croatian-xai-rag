"""Recall@5 of the retrieval methods on the 30 pilot questions. Gold: the reviewed annotation
(data/annotations/pilot_evidence.jsonl, `gold_passage_ids`, made by scripts/pilot/finalize_review.py)
when it exists; otherwise the DRAFT (PROVISIONAL): a passage is relevant when Luna rated it full
or partial support (data/annotations/pilot_evidence_draft.jsonl).

Bias: the judged pool is the union of the top-20 raw BM25 and top-20 BGE-M3 passages, so a
passage found only by another method is unjudged and counted as not relevant; the number of
unjudged passages in each method's top-5 is reported.

    PYTHONPATH=src python scripts/pilot/retrieval_eval.py
Output: results/retrieval/pilot_recall.json (reviewed) or pilot_recall_draft.json (+ table).
"""

from __future__ import annotations

import json
import sys

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR
from croer.provenance import git_hash
from croer.retrieval.hybrid import METHODS, HybridRetriever

K = 5
RELEVANT = {"potpuna", "djelomicna"}
REVIEWED = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
OUT_DRAFT = RESULTS_DIR / "retrieval" / "pilot_recall_draft.json"
OUT_REVIEWED = RESULTS_DIR / "retrieval" / "pilot_recall.json"


def main() -> None:
    reviewed = REVIEWED.exists()
    src = REVIEWED if reviewed else ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl"
    draft = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines()]
    out_path = OUT_REVIEWED if reviewed else OUT_DRAFT
    ret = HybridRetriever()
    methods = [m for m in METHODS if m != "rrf_rerank" or ret.rerank_scores]
    per_q, agg = [], {m: {"recall": [], "recall_capped": [], "hit": [], "mrr": [],
                          "unjudged": 0} for m in methods}
    for d in draft:
        qid = d["question_id"]
        if reviewed:
            gold = set(d["gold_passage_ids"])
        else:
            gold = {c["passage_id"] for c in d["candidates"] if c["support"] in RELEVANT}
        judged = {c["passage_id"] for c in d["candidates"]} | gold
        row = {"question_id": qid, "n_gold": len(gold)}
        if not gold:
            per_q.append(row)
            continue
        for m in methods:
            ranked = [r["passage_id"] for r in ret.rank(qid, m)]
            top = ranked[:K]
            hits = len(gold & set(top))
            first = next((i + 1 for i, p in enumerate(ranked) if p in gold), None)
            a = agg[m]
            a["recall"].append(hits / len(gold))
            a["recall_capped"].append(hits / min(K, len(gold)))
            a["hit"].append(float(hits > 0))
            a["mrr"].append(1 / first if first else 0.0)
            a["unjudged"] += sum(p not in judged for p in top)
            row[m] = {"hits": hits, "first_relevant_rank": first}
        per_q.append(row)
    n = len(agg[methods[0]]["recall"])
    summary = {m: {"recall@5": sum(a["recall"]) / n, "recall@5_capped": sum(a["recall_capped"]) / n,
                   "hit@5": sum(a["hit"]) / n, "mrr": sum(a["mrr"]) / n,
                   "unjudged_in_top5": a["unjudged"]} for m, a in agg.items()}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"status": "reviewed" if reviewed else
                                    "PROVISIONAL (draft evidence, not reviewed)",
                                    "gold_source": str(src),
                               "relevant": sorted(RELEVANT), "k": K,
                               "questions_with_gold": n, "questions": len(draft),
                               "provenance": ret.provenance(), "git_hash": git_hash(),
                               "summary": summary, "per_question": per_q},
                              ensure_ascii=False, indent=1))
    print(f"{'reviewed' if reviewed else 'PROVISIONAL'}: {n} of {len(draft)} questions have gold")
    print(f"{'method':12} recall@5  capped  hit@5   MRR  unjudged")
    for m, s in summary.items():
        print(f"{m:12} {s['recall@5']:.3f}    {s['recall@5_capped']:.3f}   {s['hit@5']:.3f}  "
              f"{s['mrr']:.3f}  {s['unjudged_in_top5']}")


if __name__ == "__main__":
    main()
    sys.exit(0)

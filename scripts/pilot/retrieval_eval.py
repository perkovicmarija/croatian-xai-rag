"""Recall@k (k = 1, 3, 5, 10, 20) of the retrieval methods on the 30 pilot questions. Gold: the reviewed annotation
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
KS = (1, 3, 5, 10, 20)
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
    per_q = []
    agg = {m: {**{f"recall@{k}": [] for k in KS}, **{f"hit@{k}": [] for k in KS},
               "recall@5_capped": [], "mrr": [], "unjudged_in_top5": 0} for m in methods}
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
            first = next((i + 1 for i, p in enumerate(ranked) if p in gold), None)
            a = agg[m]
            for k in KS:
                hits = len(gold & set(ranked[:k]))
                a[f"recall@{k}"].append(hits / len(gold))
                a[f"hit@{k}"].append(float(hits > 0))
            a["recall@5_capped"].append(len(gold & set(ranked[:K])) / min(K, len(gold)))
            a["mrr"].append(1 / first if first else 0.0)
            a["unjudged_in_top5"] += sum(p not in judged for p in ranked[:K])
            row[m] = {"hits@5": len(gold & set(ranked[:K])), "first_relevant_rank": first,
                      "gold_ranks": sorted(ranked.index(g) + 1 for g in gold if g in ranked)}
        per_q.append(row)
    n = len(agg[methods[0]]["mrr"])
    summary = {m: {k: (v if isinstance(v, int) else sum(v) / n) for k, v in a.items()}
               for m, a in agg.items()}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"status": "reviewed" if reviewed else
                                    "PROVISIONAL (draft evidence, not reviewed)",
                                    "gold_source": str(src), "relevant": sorted(RELEVANT),
                                    "ks": KS, "questions_with_gold": n, "questions": len(draft),
                                    "provenance": ret.provenance(), "git_hash": git_hash(),
                                    "summary": summary, "per_question": per_q},
                                   ensure_ascii=False, indent=1))
    print(f"{'reviewed' if reviewed else 'PROVISIONAL'}: {n} of {len(draft)} questions have gold")
    head = "method       " + " ".join(f"R@{k:<4}" for k in KS) + " R@5cap hit@5  MRR"
    print(head)
    for m, s in summary.items():
        print(f"{m:12} " + " ".join(f"{s[f'recall@{k}']:.3f}" for k in KS)
              + f"  {s['recall@5_capped']:.3f}  {s['hit@5']:.3f} {s['mrr']:.3f}")


if __name__ == "__main__":
    main()
    sys.exit(0)

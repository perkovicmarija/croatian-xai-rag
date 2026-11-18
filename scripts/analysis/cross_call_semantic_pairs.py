"""Pairs of similar questions between Tranzicija 2022 and Tranzicija 2024 by semantic similarity
(BGE-M3 cosine), for analysis only ("the same question in 2022 and 2024"); the frozen split is not
touched (decision 18 Nov 2026).

For every Tranzicija 2024 question: its nearest Tranzicija 2022 question; kept when cosine >=
THRESHOLD, also mutual nearest neighbours are marked. Output:
data/processed/analysis/cross_call_semantic_pairs.jsonl (not in git) and a summary on stdout.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/analysis/cross_call_semantic_pairs.py
"""

from __future__ import annotations

import json

import numpy as np

from croer.paths import EVAL_PATH, PROCESSED_DIR, RESULTS_DIR, SPLITS_DIR

THRESHOLD = 0.85
EMB = RESULTS_DIR / "embeddings" / "bge-m3"


def main() -> None:
    qids = json.loads((EMB / "question_ids.json").read_text())
    qe = np.load(EMB / "questions.npy")
    ev = {q["question_id"]: q for q in map(json.loads, EVAL_PATH.read_text(encoding="utf-8")
                                            .splitlines())}
    split = json.loads((SPLITS_DIR / "splits.json").read_text(encoding="utf-8"))["questions"]
    a = [i for i, q in enumerate(qids) if q.startswith("npoo_tranzicija_2022:")]
    b = [i for i, q in enumerate(qids) if q.startswith("npoo_tranzicija_2024:")]
    sim = qe[b] @ qe[a].T
    nn_b = sim.argmax(1)
    nn_a = sim.argmax(0)
    out = []
    for jb, ia in enumerate(nn_b):
        s = float(sim[jb, ia])
        if s < THRESHOLD:
            continue
        q24, q22 = qids[b[jb]], qids[a[ia]]
        out.append({"q2024": q24, "q2022": q22, "cosine": round(s, 4),
                    "mutual": bool(nn_a[ia] == jb),
                    "same_split": split[q24] == split[q22],
                    "answer_dates": [ev[q22]["as_of_date"], ev[q24]["as_of_date"]],
                    "question_2022": " ".join(ev[q22]["question"].split())[:300],
                    "question_2024": " ".join(ev[q24]["question"].split())[:300]})
    out.sort(key=lambda r: -r["cosine"])
    path = PROCESSED_DIR / "analysis" / "cross_call_semantic_pairs.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n",
                    encoding="utf-8")
    hist = {t: int((sim.max(1) >= t).sum()) for t in (0.80, 0.85, 0.90, 0.95)}
    print(f"T2024 questions: {len(b)}; nearest T2022 cosine >= t: {hist}")
    print(f"pairs >= {THRESHOLD}: {len(out)} (mutual {sum(r['mutual'] for r in out)}, "
          f"in different splits {sum(not r['same_split'] for r in out)}) -> {path}")
    for r in out[:5]:
        print(r["cosine"], "|", r["question_2022"][:90], "||", r["question_2024"][:90])


if __name__ == "__main__":
    main()

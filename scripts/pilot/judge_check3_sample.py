"""Independent judge-check sample (round 3, Marija, 9 Dec 2026): 40 pilot answers that are NOT
among the 150 of judge_check_sample.jsonl, rated by M.P. alone: no proposals, the v3 judge
rules, the round-2 display (croer.review.judge_app with --round 3).

Candidates: pilot-v1-c2 answers the generator did not abstain on and every pilot-v2 answer,
excluding the 150 items already rated and questions without a supported key fact. Selection,
seed 42: 14 / 13 / 13 answers for Qwen / Gemma / EuroLLM, alternating the runs, round-robin over
scenarios (S0–S5, E2E, B0), at most 2 items per question in the whole sample. Random order.
Model, run and scenario are in the key file only.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_check3_sample.py
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, EVAL_PATH, RESULTS_DIR

SAMPLE = ANNOTATIONS_DIR / "judge_check3_sample.jsonl"
KEY = ANNOTATIONS_DIR / "judge_check3_key.jsonl"
PER_MODEL = {"qwen": 14, "gemma": 13, "eurollm": 13}
RUNS = ("pilot-v1-c2", "pilot-v2")
SEED = 42


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def main() -> None:
    if SAMPLE.exists():
        raise SystemExit(f"{SAMPLE} exists: the sample is frozen")
    rng = random.Random(SEED)
    taken = {(k["run"], k["model"], k["scenario_id"])
             for k in load(ANNOTATIONS_DIR / "judge_check_key.jsonl")}
    ev = {q["question_id"]: q for q in load(EVAL_PATH)}
    ann = {r["question_id"]: r for r in load(ANNOTATIONS_DIR / "pilot_evidence.jsonl")}
    has_support = {q for q, a in ann.items()
                   if any(f.get("corpus_support", "supported") == "supported"
                          for f in a["key_facts"])}
    passages = {p["passage_id"]: p for p in load(CORPUS_PATH)}
    per_q = defaultdict(int)
    items, keys = [], []
    for model, n in PER_MODEL.items():
        pools = {run: defaultdict(list) for run in RUNS}
        for run in RUNS:
            recs = [r for r in load(RESULTS_DIR / "pilot" / run / f"{model}.jsonl")
                    if r.get("answer") and (run == "pilot-v2" or not r["abstain"])
                    and (run, model, r["scenario_id"]) not in taken
                    and r["question_id"] in has_support]
            rng.shuffle(recs)
            for r in recs:
                pools[run][r["scenario"]].append(r)
        scenarios = sorted({sc for run in RUNS for sc in pools[run]})
        chosen, turn = [], 0
        while len(chosen) < n and any(any(p.values()) for p in pools.values()):
            sc = scenarios[turn % len(scenarios)]
            first = RUNS[(turn // len(scenarios) + turn) % 2]  # alternate runs
            turn += 1
            for run in (first, *[x for x in RUNS if x != first]):
                pool = pools[run][sc]
                while pool and per_q[pool[0]["question_id"]] >= 2:
                    pool.pop(0)
                if pool:
                    r = pool.pop(0)
                    chosen.append((run, r))
                    per_q[r["question_id"]] += 1
                    break
        for run, r in chosen:
            q, a = ev[r["question_id"]], ann[r["question_id"]]
            iid = hashlib.sha256(f"r3|{run}|{model}|{r['scenario_id']}".encode()).hexdigest()[:10]
            items.append({
                "item_id": iid, "question_id": r["question_id"], "as_of_date": q["as_of_date"],
                "question": q["question"], "answer_date": q.get("answer_date"),
                "official_answer": q["answer"], "answer_amendments": q["answer_amendments"],
                "key_facts": [{"br": i + 1, "vrsta": f.get("vrsta"), "cinjenica": f["cinjenica"],
                               "corpus_support": f.get("corpus_support", "supported")}
                              for i, f in enumerate(a["key_facts"])],
                "gold_passages": [{"passage_id": pid, "doc_id": passages[pid]["doc_id"],
                                   "page": passages[pid].get("page"),
                                   "section": passages[pid].get("section"),
                                   "text": passages[pid]["text"]}
                                  for pid in a["gold_passage_ids"] if pid in passages],
                "system_answer": r["answer"]})
            keys.append({"item_id": iid, "run": run, "model": model,
                         "scenario_id": r["scenario_id"]})
    order = list(range(len(items)))
    rng.shuffle(order)
    SAMPLE.write_text("".join(json.dumps(items[i], ensure_ascii=False) + "\n" for i in order),
                      encoding="utf-8")
    KEY.write_text("".join(json.dumps(keys[i], ensure_ascii=False) + "\n" for i in order),
                   encoding="utf-8")
    print(len(items), "items ->", SAMPLE)


if __name__ == "__main__":
    main()

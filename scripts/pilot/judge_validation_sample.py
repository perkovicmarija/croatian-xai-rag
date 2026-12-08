"""Sample of pilot answers for the manual check of the LLM judge (plan §8: 150 answers, judge vs
human agreement). Run once; the sample is frozen in data/annotations/.

From run pilot-v1-c2 (judge answer-judge-v1): every judged answer (contexts and B0) is a
candidate. Per model about 50 items, stratified by Luna's overall score (all "tocno", the rest
split evenly between "djelomicno" and "netocno"), at most 2 items per question and model (3 where needed to reach 50), all
scenarios represented; seed 42. The 5.153 S0 answers that Luna judged are always included
(Marija, 8 Dec 2026: the judge marked correct answers there as contradictions).

The sample file holds only what the rater needs (question, official answer, key facts, answer);
model, scenario and Luna's verdict are NOT in it, so the review app cannot show them. The link
to the run is kept in a separate key file used only by scripts/pilot/judge_agreement.py.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_validation_sample.py
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict

from croer.paths import ANNOTATIONS_DIR, EVAL_PATH, RESULTS_DIR

RUN = "pilot-v1-c2"
PER_MODEL = 50
SEED = 42
MUST = {"npoo_ki:5.153|S0"}
SAMPLE = ANNOTATIONS_DIR / "judge_validation_sample.jsonl"
KEY = ANNOTATIONS_DIR / "judge_validation_key.jsonl"


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def main() -> None:
    if SAMPLE.exists():
        raise SystemExit(f"{SAMPLE} exists: the sample is frozen")
    ev = {q["question_id"]: q for q in load(EVAL_PATH)}
    facts = {r["question_id"]: r["key_facts"] for r in load(ANNOTATIONS_DIR /
                                                           "pilot_evidence.jsonl")}
    rng = random.Random(SEED)
    items, keys = [], []
    for model in ("qwen", "gemma", "eurollm"):
        recs = [r for r in load(RESULTS_DIR / "pilot" / RUN / "judged" / f"{model}.jsonl")
                if (r.get("judge") or {}).get("judged") and (r["judge"].get("verdict") or {})
                .get("ocjena") in ("tocno", "djelomicno", "netocno") and r.get("answer")]
        rng.shuffle(recs)
        recs.sort(key=lambda r: r["scenario_id"] not in MUST)  # stable: must-haves first
        by = defaultdict(list)
        for r in recs:
            by[r["judge"]["verdict"]["ocjena"]].append(r)
        want = {"tocno": len(by["tocno"])}
        rest = PER_MODEL - want["tocno"]
        want["djelomicno"] = min(len(by["djelomicno"]), rest // 2)
        want["netocno"] = rest - want["djelomicno"]
        chosen, per_q = [], defaultdict(int)
        # first the must-haves, then round-robin over scenarios within each stratum
        for r in recs:
            if r["scenario_id"] in MUST:
                chosen.append(r)
                per_q[r["question_id"]] += 1
        # cap of 2 items per question and model first; where a stratum stays short, 3
        for cap in (2, 3):
            for stratum, n in want.items():
                have = sum(1 for r in chosen if r["judge"]["verdict"]["ocjena"] == stratum)
                pool = defaultdict(list)
                for r in by[stratum]:
                    if r not in chosen:
                        pool[r["scenario"]].append(r)
                while have < n and any(pool.values()):
                    for sc in sorted(pool):
                        if have >= n or not pool[sc]:
                            continue
                        r = pool[sc].pop(0)
                        if per_q[r["question_id"]] >= cap:
                            continue
                        chosen.append(r)
                        per_q[r["question_id"]] += 1
                        have += 1
        # a stratum without enough items (few "tocno") is topped up from the others
        for r in by["djelomicno"] + by["netocno"]:
            if len(chosen) >= PER_MODEL:
                break
            if r not in chosen and per_q[r["question_id"]] < 3:
                chosen.append(r)
                per_q[r["question_id"]] += 1
        for r in chosen:
            q = ev[r["question_id"]]
            iid = hashlib.sha256(f"{model}|{r['scenario_id']}".encode()).hexdigest()[:10]
            items.append({"item_id": iid, "question_id": r["question_id"],
                          "as_of_date": q["as_of_date"], "question": q["question"],
                          "answer_date": q.get("answer_date"), "official_answer": q["answer"],
                          "answer_amendments": q["answer_amendments"],
                          "key_facts": [{"br": i + 1, "vrsta": f.get("vrsta"),
                                         "cinjenica": f["cinjenica"]}
                                        for i, f in enumerate(facts.get(r["question_id"], []))],
                          "system_answer": r["answer"]})
            keys.append({"item_id": iid, "run": RUN, "model": model,
                         "scenario_id": r["scenario_id"], "judge_prompt_version":
                             r["judge"].get("prompt_version")})
    order = list(range(len(items)))
    rng.shuffle(order)  # mix models and scenarios in the rating order
    SAMPLE.write_text("".join(json.dumps(items[i], ensure_ascii=False) + "\n" for i in order),
                      encoding="utf-8")
    KEY.write_text("".join(json.dumps(keys[i], ensure_ascii=False) + "\n" for i in order),
                   encoding="utf-8")
    print(len(items), "items ->", SAMPLE)


if __name__ == "__main__":
    main()

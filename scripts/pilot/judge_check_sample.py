"""Frozen sample for the blind manual judge check (Marija, 8 Dec 2026; plan §8: 150 answers).

Candidates: answers the judge actually scored, from
* pilot-v1-c2 ("say if you don't know"): answers the generator did not abstain on, judged by
  gpt-6.2-astra (`judged_astra/`);
* pilot-v2 ("always answer"): every answer, judged by gpt-6.2-astra (`judged/`).

Selection, seed 42:
* 50 per model (Qwen3.5-9B, Gemma 4 12B-it, EuroLLM-9B), 25 per run within a model;
* within a model and run, round-robin over scenarios (S0–S5, E2E, B0), each scenario cycling
  over Astra's overall verdicts (tocno / djelomicno / netocno) so verdicts are mixed;
* at most 2 items per question, model and run;
* always the 5.153 S0 answers Astra judged (both runs).
Order: shuffled (seed 42), so models, runs and scenarios are mixed.

The sample file has only what the rater sees: the question, the official answers, the key facts
(with their corpus support; the app shows only the supported ones), the gold passages (hidden
behind "prikaži") and the system answer. Model, run, scenario and every judge's verdict are in
the key file, which the review app never reads.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_check_sample.py
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, EVAL_PATH, RESULTS_DIR

SAMPLE = ANNOTATIONS_DIR / "judge_check_sample.jsonl"
KEY = ANNOTATIONS_DIR / "judge_check_key.jsonl"
RUNS = {"pilot-v1-c2": "judged_astra", "pilot-v2": "judged"}
MODELS = ("qwen", "gemma", "eurollm")
PER_RUN = 25
SEED = 42
MUST = "npoo_ki:5.153|S0"
VERDICTS = ("tocno", "djelomicno", "netocno")


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def candidates(run: str, folder: str, model: str) -> list[dict]:
    out = []
    for r in load(RESULTS_DIR / "pilot" / run / folder / f"{model}.jsonl"):
        j = r.get("judge") or {}
        v = j.get("verdict") or {}
        if j.get("judged") and v.get("ocjena") in VERDICTS and r.get("answer"):
            out.append(r)
    return out


def pick(recs: list[dict], n: int, rng: random.Random) -> list[dict]:
    recs = list(recs)
    rng.shuffle(recs)
    chosen = [r for r in recs if r["scenario_id"] == MUST]
    per_q = defaultdict(int)
    for r in chosen:
        per_q[r["question_id"]] += 1
    pools = defaultdict(lambda: defaultdict(list))  # scenario -> verdict -> records
    for r in recs:
        if r["scenario_id"] != MUST:
            pools[r["scenario"]][r["judge"]["verdict"]["ocjena"]].append(r)
    turn = defaultdict(int)  # per scenario, which verdict comes next
    while len(chosen) < n and any(any(v.values()) for v in pools.values()):
        for sc in sorted(pools):
            if len(chosen) >= n:
                break
            for _ in range(len(VERDICTS)):
                verdict = VERDICTS[turn[sc] % len(VERDICTS)]
                turn[sc] += 1
                pool = pools[sc][verdict]
                while pool and per_q[pool[0]["question_id"]] >= 2:
                    pool.pop(0)
                if pool:
                    r = pool.pop(0)
                    chosen.append(r)
                    per_q[r["question_id"]] += 1
                    break
    return chosen[:n] if len(chosen) > n else chosen


def main() -> None:
    if SAMPLE.exists():
        raise SystemExit(f"{SAMPLE} exists: the sample is frozen")
    rng = random.Random(SEED)
    ev = {q["question_id"]: q for q in load(EVAL_PATH)}
    ann = {r["question_id"]: r for r in load(ANNOTATIONS_DIR / "pilot_evidence.jsonl")}
    passages = {p["passage_id"]: p for p in load(CORPUS_PATH)}
    items, keys = [], []
    for model in MODELS:
        for run, folder in RUNS.items():
            for r in pick(candidates(run, folder, model), PER_RUN, rng):
                q, a = ev[r["question_id"]], ann[r["question_id"]]
                iid = hashlib.sha256(f"{run}|{model}|{r['scenario_id']}".encode()).hexdigest()[:10]
                items.append({
                    "item_id": iid, "question_id": r["question_id"],
                    "as_of_date": q["as_of_date"], "question": q["question"],
                    "answer_date": q.get("answer_date"), "official_answer": q["answer"],
                    "answer_amendments": q["answer_amendments"],
                    "key_facts": [{"br": i + 1, "vrsta": f.get("vrsta"),
                                   "cinjenica": f["cinjenica"],
                                   "corpus_support": f.get("corpus_support", "supported")}
                                  for i, f in enumerate(a["key_facts"])],
                    "gold_passages": [{"passage_id": pid, "doc_id": passages[pid]["doc_id"],
                                       "page": passages[pid].get("page"),
                                       "section": passages[pid].get("section"),
                                       "text": passages[pid]["text"]}
                                      for pid in a["gold_passage_ids"] if pid in passages],
                    "system_answer": r["answer"]})
                keys.append({"item_id": iid, "run": run, "judged_folder": folder,
                             "model": model, "scenario_id": r["scenario_id"],
                             "astra_verdict": r["judge"]["verdict"]["ocjena"]})
    order = list(range(len(items)))
    rng.shuffle(order)
    SAMPLE.write_text("".join(json.dumps(items[i], ensure_ascii=False) + "\n" for i in order),
                      encoding="utf-8")
    KEY.write_text("".join(json.dumps(keys[i], ensure_ascii=False) + "\n" for i in order),
                   encoding="utf-8")
    print(len(items), "items ->", SAMPLE)


if __name__ == "__main__":
    main()

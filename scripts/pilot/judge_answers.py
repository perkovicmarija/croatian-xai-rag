"""Judge the generated pilot answers (login node, container Python; network). Default judge:
gpt-6.2-astra, reasoning medium (decision 8 Dec 2026); earlier runs used gpt-6-luna.
Abstained answers (by the generator's own flag) are not judged for correctness.
`judge.correct` is completeness against the corpus-supported key facts (decision 8 Dec 2026);
`correct_judge` is the judge's overall score against all facts; `out_of_corpus` tracks the
unsupported / contradicted facts.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/judge_answers.py --run dryrun
Output: results/pilot/<run>/judged/<model>.jsonl (records + "judge" field).

Main experiment (`--area main`): key facts from the reviewed pilot annotation where it exists,
else from `--facts` (the Luna full-set draft); `--estimate` counts the items and prices them from
the pilot's measured cost per item without any call; a real run needs `--confirmed` (Marija's OK
on the estimate) and stops before a network call once `--budget-usd` is spent. A malformed JSON
verdict is asked again (`repeat` = 1..MAX_REPEATS, a new cache entry, identical request).
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from croer.azure import AzureChat, message_text
from croer.azure.core import RetryPolicy
from croer.evaluation import judge as J
from croer.generation.parsing import parse_answer
from croer.paths import ANNOTATIONS_DIR, EVAL_PATH, PROJECT_ROOT, RESULTS_DIR

WORKERS = 2
MAX_REPEATS = 3


def parse_json(text: str):
    import re
    t = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    for cand in (t, (re.search(r"\{.*\}", t, re.DOTALL) or [None])[0]):
        if cand:
            try:
                return json.loads(cand)
            except json.JSONDecodeError:
                pass
    return None


def key_facts(draft=None) -> tuple[dict[str, list[dict]], dict[str, str]]:
    """question_id -> key facts, and question_id -> source (reviewed | draft). Pilot: the
    reviewed pilot annotation (else the pilot draft). Main (`draft` given): the draft file,
    overridden by the reviewed pilot annotation for the questions it covers."""
    def read(path):
        return {r["question_id"]: r["key_facts"] for r in
                map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    rev = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
    facts, src = {}, {}
    if draft is not None:
        facts = read(draft)
        src = dict.fromkeys(facts, "draft")
    elif not rev.exists():
        facts = read(ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl")
        src = dict.fromkeys(facts, "draft")
    if rev.exists():
        r = read(rev)
        facts.update(r)
        src.update(dict.fromkeys(r, "reviewed"))
    return facts, src


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", default="judged", help="output folder under the run (e.g. judged_v2)")
    ap.add_argument("--judge", default="judge_astra",
                    choices=["judge", "judge_sol", "judge_astra"],
                    help="deployment role in configs/azure.yaml; default gpt-6.2-astra (Marija, "
                         "8 Dec 2026); judge = gpt-6-luna")
    ap.add_argument("--reasoning", default=None, choices=["low", "medium", "high"],
                    help="reasoning effort for judges that cannot turn it off (Sol, Astra)")
    ap.add_argument("--prompt", default="v2", choices=["v2", "v3"],
                    help="judge prompt: answer-judge-v2 (of record so far) or answer-judge-v3")
    ap.add_argument("--only-sample", action="store_true",
                    help="judge only the items of the judge-check sample")
    ap.add_argument("--sample-key", default="judge_check_key.jsonl",
                    help="key file of the sample under data/annotations (round 3: "
                         "judge_check3_key.jsonl)")
    ap.add_argument("--area", default="pilot", choices=["pilot", "main"])
    ap.add_argument("--test", action="store_true",
                    help="judge a test-only run (refused without the pre-registration lock)")
    ap.add_argument("--facts", default=None,
                    help="draft key facts for questions without a reviewed annotation (main)")
    ap.add_argument("--only", nargs="+", default=None,
                    help="judge only these generator files (e.g. qwen27); others untouched")
    ap.add_argument("--estimate", action="store_true",
                    help="count the items and price them; no call is made")
    ap.add_argument("--confirmed", action="store_true",
                    help="main: run only after Marija's OK on the estimate")
    ap.add_argument("--budget-usd", type=float, default=None,
                    help="hard stop: no network call once this much is spent in this run")
    a = ap.parse_args()
    base = RESULTS_DIR / a.area / a.run
    if a.test and not (PROJECT_ROOT / "configs" /
                       "final_test_preregistration.sha256").exists():
        ap.error("--test needs the committed pre-registration lock")
    if a.area == "main" and not a.facts:
        ap.error("--area main needs --facts")
    if a.area == "main" and not (a.estimate or (a.confirmed and a.budget_usd)):
        ap.error("--area main runs only with --confirmed and --budget-usd (or --estimate)")
    qs = {json.loads(x)["question_id"]: json.loads(x)
          for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    from pathlib import Path

    facts, fact_src = key_facts(Path(a.facts) if a.facts else None)
    if a.estimate:
        estimate(base, a)
        return
    chat = AzureChat(deployment=a.judge)
    params = dict(J.PARAMS)
    if a.judge != "judge":  # Sol/Astra: no temperature 0, reasoning always on
        params.pop("temperature", None)
        params["reasoning_effort"] = a.reasoning or "medium"
        params["max_completion_tokens"] = 6000  # room for reasoning tokens
    sample = None
    if a.only_sample:
        sample = {(k["model"], k["scenario_id"]) for k in map(json.loads, (
            ANNOTATIONS_DIR / a.sample_key).read_text(encoding="utf-8")
            .splitlines()) if k["run"] == a.run}
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    (base / a.out).mkdir(exist_ok=True)
    import threading

    spent = {"usd": 0.0, "n": 0}
    lock = threading.Lock()
    repeats = MAX_REPEATS if a.area == "main" else 0  # pilot results stay as they were
    data = {}
    for path in generator_files(base, a.only):
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        for r in recs:  # re-derive with the current parser (abstention rule of 19 Nov)
            r.update(parse_answer(r["raw"].get("text", "")))
        # pilot-v2 ("always answer"): every answer is judged, abstention is XES's decision;
        # pilot-v1: answers the generator abstained on are not judged
        todo = [r for r in recs if r.get("answer")
                and (not r["abstain"] or r.get("prompt_version") == "pilot-v2")
                and (sample is None or (path.stem, r["scenario_id"]) in sample)]
        data[path] = (recs, todo)
    items = [(path.stem, r) for path, (_, todo) in data.items() for r in todo]
    if a.area == "main":
        items = main_order(items, allow_test=a.test)

    def ask(item):
        r = item[1]
        q = qs[r["question_id"]]
        build = J.judge_messages_v3 if a.prompt == "v3" else J.judge_messages
        msgs = build(q, facts.get(r["question_id"], []), r["answer"])
        for rep in (None, *range(1, repeats + 1)):
            with lock:
                over = a.budget_usd is not None and spent["usd"] >= a.budget_usd
            if over:  # budget reached: only answers already in the cache are returned
                rec = chat.complete(msgs, repeat=rep, cache_only=True, **params)
                if rec is None:
                    return None, None
            else:
                rec = chat.complete(msgs, repeat=rep, **params)
            if not rec.get("cached"):
                with lock:
                    spent["usd"] += (rec.get("usage") or {}).get("cost_usd") or 0
                    spent["n"] += 1
                    if spent["n"] % 500 == 0:
                        print(f"{spent['n']} network calls, {spent['usd']:.2f} USD", flush=True)
            v = parse_json(message_text(rec))
            if v is not None:
                break
        return v, rec["key"]

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        res = dict(zip([(m, r["scenario_id"]) for m, r in items], pool.map(ask, items)))
    for path, (recs, todo) in data.items():
        for r in recs:
            f = facts.get(r["question_id"], [])
            v, key = res.get((path.stem, r["scenario_id"]), (None, None))
            cs = J.corpus_scores(v, f)
            r["judge"] = {"verdict": v, "cache_key": key,
                          # primary target: completeness against corpus-supported facts
                          "correct": cs["correct_corpus"], "correct_judge": J.correctness(v),
                          "correct_facts_only": cs["correct_facts_only"],
                          "out_of_corpus": cs["out_of_corpus"],
                          "wrong_claims": (len(v.get("krive_tvrdnje") or [])
                                           if v and "krive_tvrdnje" in v else None),
                          "numeric_fact_match": J.numeric_fact_match(f, r.get("answer", "")),
                          "key_facts_source": fact_src.get(r["question_id"]),
                          "model": chat.dep_cfg["model"],
                          "model_version": chat.dep_cfg["model_version"],
                          "prompt_version": (J.PROMPT_VERSION_V3 if a.prompt == "v3"
                                             else J.PROMPT_VERSION), "params": params,
                          # False: not asked (budget reached before this item)
                          "judged": key is not None}
        (base / a.out / path.name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
        n_done = sum(res.get((path.stem, r["scenario_id"]), (None, None))[1] is not None
                     for r in todo)
        print(path.name, f"{n_done}/{len(todo)} judged", chat.stats, f"{spent['usd']:.2f} USD",
              flush=True)


def main_order(items: list[tuple[str, dict]], allow_test: bool = False
               ) -> list[tuple[str, dict]]:
    """Judging order of the main run, so that a run stopped by the budget leaves a usable set:
    1. every validation item (contexts and B0; the frozen evaluation needs all of them),
    2. train contexts, question by question in a random order (seed 42), all generators of a
       question together (a stop leaves a random subset of train questions, equal for every
       generator), 3. train B0 (not needed to fit XES). Test items are refused unless
    allow_test (after the pre-registration lock): then the run must hold test items only, ordered
    like validation."""
    import random

    from croer.paths import SPLITS_DIR

    sq = json.loads((SPLITS_DIR / "splits.json").read_text())["questions"]
    split = {k: (v if isinstance(v, str) else v.get("split")) for k, v in sq.items()}
    n_test = sum(split.get(r["question_id"]) == "test" for _, r in items)
    if n_test and not allow_test:
        raise SystemExit("test items in the run: the test split is judged only at the end")
    if allow_test and n_test != len(items):
        raise SystemExit("--test: the run must contain test items only")
    qids = sorted({r["question_id"] for _, r in items})
    rank = {q: i for i, q in enumerate(random.Random(42).sample(qids, len(qids)))}

    def key(it):
        m, r = it
        sp = split.get(r["question_id"])
        tier = 0 if sp in ("validation", "test") else (2 if r["scenario"] == "B0" else 1)
        return (tier, rank[r["question_id"]], r["scenario_id"], m)
    return sorted(items, key=key)


def generator_files(base, only=None) -> list:
    """<model>.jsonl files of a run (those with a <model>.meta.json), not other result files;
    `only`: restrict to these model stems."""
    return [p for p in sorted(base.glob("*.jsonl")) if p.with_suffix(".meta.json").exists()
            and (not only or p.stem in only)]


# measured on pilot-v2 with judge prompt v3, 599 items per judge (cache/azure/usage.jsonl)
PILOT_COST_PER_ITEM = {"judge_astra": 0.01883, "judge_sol": 0.00512}
PILOT_SECONDS_PER_ITEM = {"judge_astra": 4.8, "judge_sol": 3.9}


def estimate(base, a) -> None:
    """Items to judge per generator file and their price from the pilot's cost per item."""
    out = {"run": str(base), "judge": a.judge, "prompt": a.prompt, "files": {}}
    n_all = 0
    for path in generator_files(base, a.only):
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        n = sum(1 for r in recs if parse_answer(r["raw"].get("text", "")).get("answer"))
        b0 = sum(1 for r in recs if r["scenario"] == "B0"
                 and parse_answer(r["raw"].get("text", "")).get("answer"))
        out["files"][path.stem] = {"items": n, "B0": b0, "contexts": n - b0}
        n_all += n
    c, s = PILOT_COST_PER_ITEM.get(a.judge), PILOT_SECONDS_PER_ITEM.get(a.judge)
    out.update(items=n_all, usd_per_item=c, usd=round(n_all * c, 2) if c else None,
               hours_at_workers=round(n_all * s / WORKERS / 3600, 1) if s else None,
               workers=WORKERS)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

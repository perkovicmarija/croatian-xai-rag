"""Claim-level groundedness of the pilot answers in the passages the generator saw
(groundedness-v1; login node, container Python; network). Judge: gpt-6.2-astra, reasoning
medium, the same settings as the correctness judge. Context records only (B0 has no passages).
An outcome we report, never an input to XES (Marija, 9 Dec 2026).

    # cost estimate only, no API calls:
    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/groundedness.py --run pilot-v2 --estimate
    # print one prompt:
    ... scripts/pilot/groundedness.py --run pilot-v2 --show-prompt
    # run:
    ... scripts/pilot/groundedness.py --run pilot-v2
Output: results/pilot/<run>/grounded/<model>.jsonl (context records + "grounded" field).
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

import yaml
from judge_answers import parse_json  # sibling script (scripts/pilot is on sys.path)

from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.evaluation import groundedness as G
from croer.generation.parsing import parse_answer
from croer.paths import CONFIGS_DIR, EVAL_PATH, RESULTS_DIR

WORKERS = 2
PARAMS = {"seed": 42, "reasoning_effort": "medium", "max_completion_tokens": 8000}


def load(run: str, only=None):
    base = RESULTS_DIR / "pilot" / run
    qs = {json.loads(x)["question_id"]: json.loads(x)
          for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    scen = {json.loads(x)["scenario_id"]: json.loads(x)
            for x in (SCEN_DIR / "scenarios.jsonl").read_text(encoding="utf-8").splitlines()}
    files = {}
    # generator outputs only (<model>.jsonl with a .meta.json), not other result files
    for path in [p for p in sorted(base.glob("*.jsonl")) if p.with_suffix(".meta.json").exists()
                 and (not only or p.stem in only)]:
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        for r in recs:
            r.update(parse_answer(r["raw"].get("text", "")))
            if r.get("record") == "context":
                s = scen[r["scenario_id"]]
                # the passages must be exactly the ones the generator saw
                assert [p["passage_id"] for p in s["passages"]] == r["passage_ids"], \
                    r["scenario_id"]
        files[path] = recs
    return base, qs, scen, files


def messages(r, qs, scen):
    q = qs[r["question_id"]]
    return G.grounded_messages(q["question"], q["as_of_date"],
                               scen[r["scenario_id"]]["passages"], r["answer"])


def todo_of(recs):
    return [r for r in recs if r.get("record") == "context" and r.get("answer")]


def estimate(files, qs, scen, out_tokens: tuple[int, int]) -> None:
    import tiktoken  # o200k_base: the GPT tokenizer family; an estimate, not the bill
    enc = tiktoken.get_encoding("o200k_base")
    cfg = yaml.safe_load((CONFIGS_DIR / "azure.yaml").read_text(encoding="utf-8"))
    price = next(d["price_per_1m_tokens"] for d in cfg["openai"]["deployments"].values()
                 if "astra" in str(d.get("model")))
    toks = [sum(len(enc.encode(m["content"])) + 4 for m in messages(r, qs, scen))
            for recs in files.values() for r in todo_of(recs)]
    n, tin = len(toks), sum(toks)
    print(f"calls {n}; input tokens total {tin}, mean {tin / n:.0f}, max {max(toks)}")
    for o in out_tokens:
        usd = tin * price["input"] / 1e6 + n * o * price["output"] / 1e6
        print(f"  output {o} tokens/call -> {usd:.2f} USD")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", default="grounded")
    ap.add_argument("--estimate", action="store_true", help="token and cost estimate, no calls")
    ap.add_argument("--budget-usd", type=float, default=None,
                    help="hard stop: no network call once this much is spent in this run")
    ap.add_argument("--only", nargs="+", default=None,
                    help="check only these generator files (e.g. qwen27); others untouched")
    ap.add_argument("--show-prompt", action="store_true", help="print the first prompt, no calls")
    a = ap.parse_args()
    base, qs, scen, files = load(a.run, a.only)
    if a.show_prompt:
        r = todo_of(next(iter(files.values())))[0]
        for m in messages(r, qs, scen):
            print(f"--- {m['role']} ---\n{m['content']}\n")
        return
    if a.estimate:
        estimate(files, qs, scen, (400, 700, 1000))
        return

    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    chat = AzureChat(deployment="judge_astra")
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    (base / a.out).mkdir(exist_ok=True)
    import threading

    spent = {"usd": 0.0}
    lock = threading.Lock()
    for path, recs in files.items():
        todo = todo_of(recs)

        def ask(r):
            with lock:
                over = a.budget_usd is not None and spent["usd"] >= a.budget_usd
            rec = chat.complete(messages(r, qs, scen), cache_only=over, **PARAMS)
            if rec is None:  # budget reached and not cached: not checked
                return None, None
            if not rec.get("cached"):
                with lock:
                    spent["usd"] += (rec.get("usage") or {}).get("cost_usd") or 0
            return parse_json(message_text(rec)), rec["key"]

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            res = dict(zip([r["scenario_id"] for r in todo], pool.map(ask, todo)))
        out = []
        for r in todo:
            v, key = res[r["scenario_id"]]
            if key is None:
                continue
            claims = G.normalise(v, len(r["passage_ids"]))
            r["grounded"] = {"claims": claims, **G.summary(claims), "raw_verdict": v,
                             "cache_key": key, "model": chat.dep_cfg["model"],
                             "model_version": chat.dep_cfg["model_version"],
                             "prompt_version": G.PROMPT_VERSION, "params": PARAMS}
            out.append(r)
        (base / a.out / path.name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
        print(path.name, f"{len(out)}/{len(todo)} checked", chat.stats, f"{spent['usd']:.2f} USD",
              flush=True)


if __name__ == "__main__":
    main()

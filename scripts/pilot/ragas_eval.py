"""RAGAS metrics on the pilot answers, as an off-the-shelf comparison for our judge and our
groundedness check (Marija, 21 Dec 2026, after the supervisor suggested RAGAS).

ragas 0.4.4, unchanged English prompts, through `croer.evaluation.ragas_llm` (Azure cache, usage
log). Two metrics:
  faithfulness         answer statements supported by the passages the generator saw
                       (context records only); compare with our groundedness check
  factual_correctness  claims of the answer vs the official answer, both directions
                       (precision, recall, F1); compare with our judge and the manual ratings
Reference = the official answer, or its latest amendment when it was amended (the rule our judge
follows). Contexts = the passage texts exactly as in the scenario (order kept).

Login node, container Python of the ragas venv (network; Azure only):
    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src:$PWD/scripts/pilot $SIF \
        $WORK/venvs/ragas/bin/python scripts/pilot/ragas_eval.py --estimate
    ... scripts/pilot/ragas_eval.py --budget-usd 5
Runs: pilot-v2, every answer; pilot-v1-c2, only the answers in the manual judge-check samples.
Output: results/pilot/<run>/ragas_<judge>/<model>.jsonl (+ meta.json)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math

from croer.azure import AzureChat
from croer.azure.core import RetryPolicy
from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.evaluation.ragas_llm import BudgetSpent, make_llm
from croer.generation.parsing import parse_answer
from croer.paths import ANNOTATIONS_DIR, EVAL_PATH, PROJECT_ROOT, RESULTS_DIR
from croer.provenance import git_hash

SAMPLE_KEYS = ("judge_check_key.jsonl", "judge_check3_key.jsonl")
LUNA = {"reasoning_effort": "none", "temperature": 0, "seed": 42,
        "max_completion_tokens": 4000, "response_format": {"type": "json_object"}}
REASONING = {"reasoning_effort": "medium", "seed": 42, "max_completion_tokens": 12000,
             "response_format": {"type": "json_object"}}


def lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def reference(q: dict) -> str:
    ams = q.get("answer_amendments") or []
    text = ams[-1]["text"] if ams else q["answer"]
    return " ".join(text.split())


def sample_items() -> set[tuple[str, str, str]]:
    return {(k["run"], k["model"], k["scenario_id"]) for f in SAMPLE_KEYS
            for k in lines(ANNOTATIONS_DIR / f)}


def load_items(runs: list[str]) -> list[dict]:
    qs = {q["question_id"]: q for q in lines(EVAL_PATH)}
    scen = {s["scenario_id"]: s for s in lines(SCEN_DIR / "scenarios.jsonl")}
    sample = sample_items()
    items = []
    for run in runs:
        base = RESULTS_DIR / "pilot" / run
        for path in sorted(p for p in base.glob("*.jsonl") if p.with_suffix(".meta.json").exists()):
            for r in lines(path):
                r.update(parse_answer(r["raw"].get("text", "")))
                if not r.get("answer"):
                    continue
                if run != "pilot-v2" and (run, path.stem, r["scenario_id"]) not in sample:
                    continue
                q = qs[r["question_id"]]
                ctx = None
                if r.get("record") == "context":
                    ps = scen[r["scenario_id"]]["passages"]
                    assert [p["passage_id"] for p in ps] == r["passage_ids"], r["scenario_id"]
                    ctx = [" ".join(p["text"].split()) for p in ps]
                items.append({"run": run, "model": path.stem, "scenario_id": r["scenario_id"],
                              "question_id": r["question_id"], "scenario": r["scenario"],
                              "record": r.get("record"), "question": " ".join(q["question"].split()),
                              "answer": r["answer"], "reference": reference(q), "contexts": ctx,
                              "in_sample": (run, path.stem, r["scenario_id"]) in sample})
    return items


def verdicts(step: dict) -> list[dict]:
    return step["value"]["statements"]


async def score_item(it: dict, chat, params: dict, budget: dict) -> dict:
    from ragas.metrics.collections import FactualCorrectness, Faithfulness

    out = {k: it[k] for k in ("run", "model", "scenario_id", "question_id", "scenario",
                              "record", "in_sample")}
    if it["contexts"]:
        trace: list = []
        m = Faithfulness(llm=make_llm(chat, params, trace, budget=budget))
        try:
            v = (await m.ascore(user_input=it["question"], response=it["answer"],
                                retrieved_contexts=it["contexts"])).value
            out["faithfulness"] = None if math.isnan(v) else v
            out["faith_statements"] = trace[0]["value"]["statements"] if trace else []
            out["faith_verdicts"] = verdicts(trace[1]) if len(trace) > 1 else []
        except BudgetSpent:
            raise
        except Exception as e:  # noqa: BLE001
            out["faith_error"] = str(e)[:300]
    trace = []
    m = FactualCorrectness(llm=make_llm(chat, params, trace, budget=budget), mode="f1")
    try:
        out["fc_f1"] = (await m.ascore(response=it["answer"], reference=it["reference"])).value
        # trace: claims(answer), verdicts vs reference, claims(reference), verdicts vs answer
        resp = [bool(s["verdict"]) for s in verdicts(trace[1])] if len(trace) > 1 else []
        ref = [bool(s["verdict"]) for s in verdicts(trace[3])] if len(trace) > 3 else []
        tp, fp, fn = sum(resp), len(resp) - sum(resp), len(ref) - sum(ref)
        out["fc_precision"] = tp / (tp + fp) if tp + fp else None
        out["fc_recall"] = tp / (tp + fn) if tp + fn else None
        out["fc_answer_claims"] = verdicts(trace[1]) if len(trace) > 1 else []
        out["fc_reference_claims"] = verdicts(trace[3]) if len(trace) > 3 else []
    except BudgetSpent:
        raise
    except Exception as e:  # noqa: BLE001
        out["fc_error"] = str(e)[:300]
    return out


def estimate(items: list[dict], judge: str) -> None:
    import tiktoken
    import yaml

    enc = tiktoken.get_encoding("o200k_base")
    cfg = yaml.safe_load((PROJECT_ROOT / "configs" / "azure.yaml").read_text(encoding="utf-8"))
    price = cfg["openai"]["deployments"][judge]["price_per_1m_tokens"]
    overhead = 900  # instructions, schema and few-shot example of a ragas prompt (approx.)
    n_calls, tin, tout = 0, 0, 0
    for it in items:
        a, r = len(enc.encode(it["answer"])), len(enc.encode(it["reference"]))
        if it["contexts"]:
            c = len(enc.encode("\n".join(it["contexts"])))
            n_calls += 2
            tin += 2 * overhead + a + c + a
            tout += 2 * a
        n_calls += 4
        tin += 4 * overhead + 2 * a + 2 * r + a + r
        tout += 3 * (a + r)
    usd = (tin * price["input"] + tout * price["output"]) / 1e6
    print(f"items {len(items)}; calls about {n_calls}; input about {tin} tokens, output about "
          f"{tout} (+ reasoning, if any); about {usd:.2f} USD with {judge}")


async def run_all(items, chat, params, budget, workers):
    sem = asyncio.Semaphore(workers)
    done = {"n": 0}

    async def one(it):
        async with sem:
            res = await score_item(it, chat, params, budget)
            done["n"] += 1
            if done["n"] % 50 == 0:
                print(f"  {done['n']}/{len(items)}  spent {budget['spent']:.2f} USD", flush=True)
            return res

    return await asyncio.gather(*(one(it) for it in items))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--judge", default="judge", help="deployment role in configs/azure.yaml "
                    "(judge = gpt-6-luna, judge_astra, judge_sol)")
    ap.add_argument("--runs", nargs="+", default=["pilot-v2", "pilot-v1-c2"])
    ap.add_argument("--only-sample", action="store_true",
                    help="only the answers in the manual judge-check samples")
    ap.add_argument("--limit", type=int, default=None, help="first N items (a smoke test)")
    ap.add_argument("--estimate", action="store_true", help="count and price; no call")
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    items = load_items(a.runs)
    if a.only_sample:
        items = [it for it in items if it["in_sample"]]
    if a.limit:
        items = items[:a.limit]
    if a.estimate:
        estimate(items, a.judge)
        return
    if a.budget_usd is None:
        ap.error("a run needs --budget-usd")
    import ragas

    chat = AzureChat(deployment=a.judge)
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    params = dict(LUNA if a.judge == "judge" else REASONING)
    budget = {"limit": a.budget_usd, "spent": 0.0}
    tag = {"judge": "luna", "judge_astra": "astra", "judge_sol": "sol"}.get(a.judge, a.judge)
    results = asyncio.run(run_all(items, chat, params, budget, a.workers))
    by_out: dict = {}
    for it, res in zip(items, results):
        by_out.setdefault((it["run"], it["model"]), []).append(res)
    meta = {"ragas_version": ragas.__version__, "judge_role": a.judge,
            "judge_model": chat.dep_cfg["model"], "judge_model_version":
            chat.dep_cfg["model_version"], "params": params, "git_hash": git_hash(),
            "metrics": {"faithfulness": "ragas.metrics.collections.Faithfulness",
                        "factual_correctness": "FactualCorrectness(mode='f1', atomicity='low', "
                                               "coverage='low')"},
            "reference": "official answer, or its latest amendment",
            "spent_usd_this_run": round(budget["spent"], 4), "stats": chat.stats}
    for (run, model), rows in sorted(by_out.items()):
        d = RESULTS_DIR / "pilot" / run / f"ragas_{tag}"
        d.mkdir(exist_ok=True)
        (d / f"{model}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
        errs = sum(1 for r in rows if "faith_error" in r or "fc_error" in r)
        print(f"{run}/{model}: {len(rows)} rows, {errs} with an error -> {d}")
    print(f"spent this run: {budget['spent']:.2f} USD; {chat.stats}")


if __name__ == "__main__":
    main()

"""Astra draft of the evidence annotation for ALL questions (train, validation, test; decision
M.P., 14 Dec 2026, docs/decisions.md). Annotating test questions is not looking at results;
generation and judging on test still wait.

Same prompts and settings as the Astra draft of the pilot comparison
(scripts/pilot/draft_compare.py): key facts (evidence-draft-v1; key-facts-amended-v1 for amended
answers) and support of every candidate against the valid answer, gpt-6.2-astra, reasoning
medium, seed 42, every call cached. Candidate pool v2 per question: question BM25 top-20 +
question BGE-M3 top-20 + BM25 top-20 on the valid official answer, among the documents valid on
the answer date.

Steps:
1. candidates (dev venv, CPU)  -> data/interim/full_candidates_v2.jsonl
2. estimate (dev venv): exact prompt sizes of every call, tokens calibrated on the pilot Astra
   calls (prompt tokens per character; mean completion tokens per call type), provisional prices
   from configs/azure.yaml -> results/annotation/full_draft_estimate.json. NOTHING is sent.
3. draft (container Python, login node, network): ONLY after Marija's OK. Decision 14 Dec 2026:
   Luna, top 20, budget 15 USD (the run stops at the budget)
   -> data/annotations/full_evidence_draft_{luna,astra}.jsonl
4. sample (dev venv): 100 random questions for Marija's check, proportional to call x split
   -> data/annotations/full_draft_check_sample.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))

from draft_compare import LUNA_PARAMS, REASONING_PARAMS, valid_answer
from evidence_draft import TOP_K, candidates_for, load_jsonl, parse_json

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, DATA_DIR, EVAL_PATH, PROJECT_ROOT, RESULTS_DIR

CANDS = DATA_DIR / "interim" / "full_candidates_v2.jsonl"
DRAFTS = {"astra": ANNOTATIONS_DIR / "full_evidence_draft_astra.jsonl",
          "luna": ANNOTATIONS_DIR / "full_evidence_draft_luna.jsonl"}
DEPLOY = {"astra": "judge_astra", "luna": "judge"}
PARAMS = {"astra": REASONING_PARAMS, "luna": LUNA_PARAMS}
MAX_REPEATS = 3  # a malformed JSON answer is asked again up to 3 more times (Marija, 14 Dec)
EST = RESULTS_DIR / "annotation" / "full_draft_estimate.json"
SAMPLE = ANNOTATIONS_DIR / "full_draft_check_sample.json"
SPLITS = DATA_DIR / "splits" / "splits.json"
PILOT_DRAFT = ANNOTATIONS_DIR / "pilot_evidence_draft_astra.jsonl"
WORKERS = 2


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8")


def questions() -> list[dict]:
    return load_jsonl(EVAL_PATH)


def split_of() -> dict[str, str]:
    """question_id -> train | validation | test (frozen split, data/splits/splits.json)."""
    q = json.loads(SPLITS.read_text())["questions"]
    return {k: (v if isinstance(v, str) else v.get("split")) for k, v in q.items()}


# ---------------------------------------------------------------- 1. candidates
def candidates() -> None:
    from croer.retrieval.bm25 import bm25_scores

    passages = load_jsonl(CORPUS_PATH)
    by_doc: dict[str, list[dict]] = {}
    for p in passages:
        by_doc.setdefault(p["doc_id"], []).append(p)
    rows = []
    for n, q in enumerate(questions(), 1):
        base = candidates_for(q)
        sub = [p for d in q["valid_doc_ids"] for p in by_doc.get(d, [])]
        sc = bm25_scores(valid_answer(q), [" > ".join(p["section"]) + "\n" + p["text"]
                                           for p in sub]) if sub else []
        order = sorted(range(len(sub)), key=lambda i: (-sc[i], sub[i]["passage_id"]))
        r_ans = {sub[i]["passage_id"]: r + 1 for r, i in enumerate(order[:TOP_K]) if sc[i] > 0}
        by_id = {p["passage_id"]: p for p in sub}
        cands = {c["passage_id"]: c for c in base["candidates"]}
        for pid in r_ans:
            cands.setdefault(pid, {"passage_id": pid, "rank_bm25": None, "rank_dense": None,
                                   "doc_id": by_id[pid]["doc_id"], "page": by_id[pid]["page"],
                                   "section": by_id[pid]["section"]})
        out = []
        for pid, c in cands.items():
            c = {**c, "rank_answer_bm25": r_ans.get(pid)}
            c["found_by"] = [k for k, f in (("question_bm25", "rank_bm25"),
                                            ("question_dense", "rank_dense"),
                                            ("answer_bm25", "rank_answer_bm25")) if c.get(f)]
            out.append(c)
        out.sort(key=lambda c: (min(c["rank_bm25"] or 99, c["rank_dense"] or 99,
                                    c["rank_answer_bm25"] or 99), c["passage_id"]))
        rows.append({"question_id": q["question_id"], "as_of_date": q["as_of_date"],
                     "n_valid_passages": len(sub), "embedding": base["embedding"],
                     "candidates": out})
        if n % 100 == 0:
            print(n, "questions", flush=True)
    write_jsonl(CANDS, rows)
    print("->", CANDS, len(rows), "questions,", sum(len(r["candidates"]) for r in rows),
          "candidates")


# ---------------------------------------------------------------- prompts of every call
def jobs() -> list[tuple[str, str, str | None, str]]:
    from croer.annotation import prompts as P

    passages = {p["passage_id"]: p for p in load_jsonl(CORPUS_PATH)}
    cands = {r["question_id"]: r for r in load_jsonl(CANDS)}
    out = []
    for q in questions():
        qt, a = " ".join(q["question"].split()), " ".join((q["answer"] or "").split())
        am = q.get("answer_amendments") or []
        if am:
            amend = "\n".join(f"Izmjena {x.get('item_no')} ({x.get('date') or '?'}): "
                              + " ".join((x.get("text") or "").split()) for x in am)
            out.append(("facts", q["question_id"], None, P.KEY_FACTS_AMENDED.format(
                question=qt, answer=a, amendments=amend)))
        else:
            out.append(("facts", q["question_id"], None, P.KEY_FACTS.format(question=qt,
                                                                            answer=a)))
        for c in cands[q["question_id"]]["candidates"]:
            p = passages[c["passage_id"]]
            src = f"{p['doc_id']}, str. {p['page'] or '-'}, {' > '.join(p['section'][-2:])}"
            out.append(("support", q["question_id"], c["passage_id"], P.SUPPORT.format(
                question=qt, answer=valid_answer(q), source=src, passage=p["text"])))
    return out


# ---------------------------------------------------------------- 2. estimate
def estimate() -> None:
    import yaml

    from croer.annotation import prompts as P

    sys_len = len(P.SYSTEM)
    cache = PROJECT_ROOT / "cache" / "azure" / "openai.chat"
    calib = {"facts": [], "support": []}  # (chars, prompt_tokens, completion_tokens)
    for d in load_jsonl(PILOT_DRAFT):
        for kind, keys in (("facts", [d["key_facts_cache_key"]]),
                           ("support", [c["judge_cache_key"] for c in d["candidates"]])):
            for k in keys:
                r = json.loads((cache / k[:2] / f"{k}.json").read_text())
                chars = sum(len(m["content"]) for m in r["spec"]["messages"])
                u = r["usage"]
                calib[kind].append((chars, u["prompt_tokens"], u["completion_tokens"]))
    tok_per_char = (sum(x[1] for v in calib.values() for x in v)
                    / sum(x[0] for v in calib.values() for x in v))
    comp = {k: sum(x[2] for x in v) / len(v) for k, v in calib.items()}
    comp_p95 = {k: sorted(x[2] for x in v)[int(0.95 * len(v))] for k, v in calib.items()}
    cfg = yaml.safe_load((PROJECT_ROOT / "configs" / "azure.yaml").read_text())
    price = cfg["openai"]["deployments"]["judge_astra"]["price_per_1m_tokens"]
    split = split_of()
    qcall = {q["question_id"]: q["call"] for q in questions()}
    agg: dict = {}
    for kind, qid, _, user in jobs():
        key = (qcall[qid], split.get(qid, "?"), kind)
        a = agg.setdefault(key, {"calls": 0, "chars": 0})
        a["calls"] += 1
        a["chars"] += len(user) + sys_len
    rows, tot = [], {"calls": 0, "prompt_tokens": 0.0, "completion_tokens": 0.0, "usd": 0.0}
    for (call, sp, kind), a in sorted(agg.items()):
        pt = a["chars"] * tok_per_char
        ct = a["calls"] * comp[kind]
        usd = (pt * price["input"] + ct * price["output"]) / 1e6
        rows.append({"call": call, "split": sp, "kind": kind, "calls": a["calls"],
                     "prompt_tokens": round(pt), "completion_tokens": round(ct),
                     "usd": round(usd, 2)})
        tot["calls"] += a["calls"]
        tot["prompt_tokens"] += pt
        tot["completion_tokens"] += ct
        tot["usd"] += usd
    by_kind = {k: round(sum(r["usd"] for r in rows if r["kind"] == k), 2)
               for k in ("facts", "support")}
    pilot_sec = json.loads((RESULTS_DIR / "draft_compare" / "run_astra.json").read_text())
    sec_per_call = pilot_sec["wall_seconds"] / pilot_sec["calls"]
    out = {"price_per_1m_tokens": price, "price_note": "provisional (configs/azure.yaml)",
           "calibration": {"pilot_calls": {k: len(v) for k, v in calib.items()},
                           "prompt_tokens_per_char": tok_per_char,
                           "mean_completion_tokens": comp,
                           "p95_completion_tokens": comp_p95},
           "total": {k: (round(v, 2) if k == "usd" else round(v)) for k, v in tot.items()},
           "usd_by_kind": by_kind,
           "wall_hours_at_pilot_rate": round(tot["calls"] * sec_per_call / 3600, 1),
           "workers": WORKERS, "pilot_cache_hits_possible": "pilot calls with identical prompts "
           "are cache hits (not subtracted here)", "rows": rows}
    EST.parent.mkdir(parents=True, exist_ok=True)
    EST.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    for r in rows:
        print(r)


# ---------------------------------------------------------------- 3. draft (needs Marija's OK)
def draft(model: str, confirmed: bool, budget_usd: float) -> None:
    """Decision 14 Dec 2026: Luna, top 20, budget 15 USD. Every candidate's rating is stored.
    A malformed JSON answer is asked again with `repeat` = 1..MAX_REPEATS (a new cache entry; the
    request sent is identical). The run stops before a network call once the cost of the network
    calls made in this run reaches the budget (cache hits cost nothing)."""
    import threading

    if not confirmed:
        sys.exit("refusing: run with --confirmed only after Marija's OK on the cost estimate")
    from croer.annotation import prompts as P
    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    from croer.provenance import git_hash

    chat = AzureChat(deployment=DEPLOY[model])
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    params = PARAMS[model]
    js = jobs()
    print(f"{model}: {len(js)} calls, budget {budget_usd} USD", flush=True)
    spent = {"usd": 0.0, "n": 0}
    lock = threading.Lock()

    class BudgetExceeded(RuntimeError):
        pass

    def call(user: str, repeat: int | None):
        with lock:
            if spent["usd"] >= budget_usd:
                raise BudgetExceeded(f"budget {budget_usd} USD reached")
        rec = chat.complete([{"role": "system", "content": P.SYSTEM},
                             {"role": "user", "content": user}], repeat=repeat, **params)
        if not rec.get("cached"):
            with lock:
                spent["usd"] += (rec.get("usage") or {}).get("cost_usd") or 0
                spent["n"] += 1
                if spent["n"] % 1000 == 0:
                    print(f"{spent['n']} network calls, {spent['usd']:.2f} USD", flush=True)
        return rec

    def ask(j):
        tries = []
        for rep in (None, *range(1, MAX_REPEATS + 1)):
            rec = call(j[3], rep)
            text = message_text(rec)
            parsed = parse_json(text)
            tries.append(rec["key"])
            if parsed is not None:
                break
        return {"parsed": parsed, "raw": text, "key": rec["key"], "attempts": len(tries),
                "keys": tries}

    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        res = list(pool.map(ask, js))
    by_q: dict[str, dict] = {}
    for (kind, qid, pid, _), r in zip(js, res):
        d = by_q.setdefault(qid, {"facts": None, "support": {}})
        if kind == "facts":
            d["facts"] = r
        else:
            d["support"][pid] = r
    cands = {r["question_id"]: r for r in load_jsonl(CANDS)}
    gh, split = git_hash(), split_of()
    lines = []
    for q in questions():
        r = by_q[q["question_id"]]
        lines.append({
            "question_id": q["question_id"], "call": q["call"],
            "split": split.get(q["question_id"]), "status": "draft", "draft_model": model,
            "key_facts": (r["facts"]["parsed"] or {}).get("kljucne_cinjenice", []),
            "key_facts_parse_error": None if r["facts"]["parsed"] else r["facts"]["raw"],
            "key_facts_cache_key": r["facts"]["key"],
            "key_facts_attempts": r["facts"]["attempts"],
            "key_facts_prompt_version": (P.KEY_FACTS_AMENDED_VERSION
                                         if q.get("answer_amendments") else P.PROMPT_VERSION),
            "support_reference": "valid answer (latest amendment if amended)",
            "evidence_rule": "not applied: every candidate's rating is stored; the rule "
                             "(all full+partial, or top 3) is chosen later",
            "candidates": [{**c, "support": (s["parsed"] or {}).get("podrska"),
                            "rationale": (s["parsed"] or {}).get("obrazlozenje"),
                            "parse_error": None if s["parsed"] else s["raw"],
                            "attempts": s["attempts"], "judge_cache_key": s["key"]}
                           for c in cands[q["question_id"]]["candidates"]
                           for s in [r["support"][c["passage_id"]]]],
            "judge": {"model": chat.dep_cfg["model"],
                      "model_version": chat.dep_cfg["model_version"], "params": params,
                      "prompt_version": P.PROMPT_VERSION, "max_repeats": MAX_REPEATS},
            "created_at": time.strftime("%Y-%m-%d"), "git_hash": gh})
    write_jsonl(DRAFTS[model], lines)
    n_err = sum(bool(x["key_facts_parse_error"]) for x in lines) + sum(
        bool(c["parse_error"]) for x in lines for c in x["candidates"])
    run = {"model": model, "calls": len(js), "stats": chat.stats, "network_usd": spent["usd"],
           "budget_usd": budget_usd, "hours": round((time.monotonic() - t0) / 3600, 2),
           "parse_errors_after_repeats": n_err,
           "repeated_calls": sum(r["attempts"] > 1 for r in res)}
    (RESULTS_DIR / "annotation" / f"full_draft_run_{model}.json").write_text(
        json.dumps(run, indent=1))
    print(run, "->", DRAFTS[model])


# ---------------------------------------------------------------- 4. sample for Marija
def sample(n: int = 100) -> None:
    import random

    split = split_of()
    strata: dict[tuple[str, str], list[str]] = {}
    for q in questions():
        strata.setdefault((q["call"], split.get(q["question_id"], "?")), []).append(
            q["question_id"])
    total = sum(len(v) for v in strata.values())
    # largest-remainder allocation proportional to stratum size
    quota = {k: n * len(v) / total for k, v in strata.items()}
    alloc = {k: int(x) for k, x in quota.items()}
    for k in sorted(quota, key=lambda k: -(quota[k] - alloc[k]))[: n - sum(alloc.values())]:
        alloc[k] += 1
    rng = random.Random(42)
    picked = {f"{c}|{s}": sorted(rng.sample(sorted(v), alloc[(c, s)]))
              for (c, s), v in sorted(strata.items())}
    out = {"n": n, "seed": 42, "rule": "proportional to call x split, largest remainder; "
           "Marija checks these, Claude changes nothing in them", "strata": picked}
    SAMPLE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print({k: len(v) for k, v in picked.items()}, "->", SAMPLE)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["candidates", "estimate", "draft", "sample"])
    ap.add_argument("--model", choices=sorted(DRAFTS), default="luna")
    ap.add_argument("--confirmed", action="store_true")
    ap.add_argument("--budget-usd", type=float, default=15.0)
    a = ap.parse_args()
    if a.step == "draft":
        draft(a.model, a.confirmed, a.budget_usd)
    else:
        {"candidates": candidates, "estimate": estimate, "sample": sample}[a.step]()

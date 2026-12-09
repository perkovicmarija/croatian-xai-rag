"""Which model drafts the evidence annotation: Luna or Astra? (Marija, 9 Dec 2026)

Both models get the SAME draft prompts as the original Luna draft (croer.annotation.prompts,
evidence-draft-v1 + key-facts-amended-v1) on the 30 pilot questions; the original Luna draft
(data/annotations/pilot_evidence_draft.jsonl) is never touched.

Steps:
1. candidates (dev venv): per question on the current corpus, the union of
   question BM25 top-20, question BGE-M3 top-20 (as in the original draft) and NEW: BM25 top-20 on
   the text of the valid official answer (latest amendment), as the review app's "answer match".
   Every candidate records which search found it (`found_by`) and whether it was in the original
   Luna pool (mapped to the current corpus). -> data/interim/pilot_candidates_v2.jsonl
2. draft --model luna|astra (container Python, login node, network; every call cached):
   key facts (KEY_FACTS; for amended answers KEY_FACTS_AMENDED, as refresh_amended_facts.py) and
   support of every candidate against the valid answer.
   -> data/annotations/pilot_evidence_draft_{luna_pool2,astra}.jsonl
   Luna: reasoning none, temperature 0, seed 42 (same params as the original draft).
   Astra cannot turn reasoning off and has no temperature: reasoning medium, seed 42 (as the judge).
3. match (container Python): gpt-6.2-sol maps each draft fact onto the reviewed gold facts
   (FACT_MATCH, fact-match-v1) and flags facts from the superseded answer.
   -> results/draft_compare/fact_match_{luna,astra}.jsonl
4. report (dev venv): one table -> thesis/notes/2026-12-09-draft-luna-vs-astra.md (table part)
   and results/draft_compare/summary.json

    PYTHONPATH=src $DEV scripts/pilot/draft_compare.py candidates
    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/draft_compare.py draft --model astra
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evidence_draft import DRAFT, TOP_K, candidates_for, load_jsonl, parse_json, pilot_questions

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, DATA_DIR, PROJECT_ROOT, RESULTS_DIR

CANDS2 = DATA_DIR / "interim" / "pilot_candidates_v2.jsonl"
OUT = RESULTS_DIR / "draft_compare"
GOLD = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
ID_MAP = ANNOTATIONS_DIR / "passage_id_map_corpus-2026-12-08.jsonl"
DRAFTS = {"luna": ANNOTATIONS_DIR / "pilot_evidence_draft_luna_pool2.jsonl",
          "astra": ANNOTATIONS_DIR / "pilot_evidence_draft_astra.jsonl"}
DEPLOYMENT = {"luna": "judge", "astra": "judge_astra"}
LUNA_PARAMS = {"reasoning_effort": "none", "temperature": 0, "seed": 42,
               "max_completion_tokens": 400}
REASONING_PARAMS = {"reasoning_effort": "medium", "seed": 42, "max_completion_tokens": 6000}
WORKERS = 2  # Luna hit HTTP 429 with 4 (19 Nov)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8")


def valid_answer(q: dict) -> str:
    am = q.get("answer_amendments") or []
    return " ".join(((am[-1].get("text") if am else q.get("answer")) or "").split())


def id_map() -> dict[str, str]:
    return {r["old"]: r["new"] for r in load_jsonl(ID_MAP) if r.get("new")}


# ---------------------------------------------------------------- 1. candidates
def candidates() -> None:
    from croer.retrieval.bm25 import bm25_scores

    passages = load_jsonl(CORPUS_PATH)
    m = id_map()
    luna_pool = {d["question_id"]: {m.get(c["passage_id"], c["passage_id"])
                                    for c in d["candidates"]} for d in load_jsonl(DRAFT)}
    rows = []
    for q in pilot_questions():
        base = candidates_for(q)  # question BM25 + question BGE-M3, current corpus
        valid = set(q["valid_doc_ids"])
        sub = [p for p in passages if p["doc_id"] in valid]
        sc = bm25_scores(valid_answer(q), [" > ".join(p["section"]) + "\n" + p["text"]
                                           for p in sub])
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
            c["in_original_luna_pool"] = pid in luna_pool.get(q["question_id"], set())
            out.append(c)
        out.sort(key=lambda c: (min(c["rank_bm25"] or 99, c["rank_dense"] or 99,
                                    c["rank_answer_bm25"] or 99), c["passage_id"]))
        print(q["question_id"], len(out), "candidates,",
              sum(c["found_by"] == ["answer_bm25"] for c in out), "only via the answer")
        rows.append({"question_id": q["question_id"], "as_of_date": q["as_of_date"],
                     "n_valid_passages": len(sub), "embedding": base["embedding"],
                     "answer_query": "valid official answer (latest amendment), BM25 surface",
                     "candidates": out})
    write_jsonl(CANDS2, rows)
    print("->", CANDS2, sum(len(r["candidates"]) for r in rows), "candidates")


# ---------------------------------------------------------------- 2. draft
def draft(model: str) -> None:
    from croer.annotation import prompts as P
    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    from croer.provenance import git_hash

    chat = AzureChat(deployment=DEPLOYMENT[model])
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    params = LUNA_PARAMS if model == "luna" else REASONING_PARAMS
    passages = {p["passage_id"]: p for p in load_jsonl(CORPUS_PATH)}
    cands = {r["question_id"]: r for r in load_jsonl(CANDS2)}
    qs = pilot_questions()

    def ask(user: str) -> dict:
        rec = chat.complete([{"role": "system", "content": P.SYSTEM},
                             {"role": "user", "content": user}], **params)
        text = message_text(rec)
        return {"parsed": parse_json(text), "raw": text, "key": rec["key"],
                "usage": rec.get("usage") or {}, "seconds": rec.get("seconds"),
                "cached": rec.get("cached")}

    jobs = []
    for q in qs:
        qt, a = " ".join(q["question"].split()), " ".join((q["answer"] or "").split())
        am = q.get("answer_amendments") or []
        if am:
            amend = "\n".join(f"Izmjena {x.get('item_no')} ({x.get('date') or '?'}): "
                              + " ".join((x.get("text") or "").split()) for x in am)
            jobs.append(("facts", q["question_id"], None, P.KEY_FACTS_AMENDED.format(
                question=qt, answer=a, amendments=amend)))
        else:
            jobs.append(("facts", q["question_id"], None, P.KEY_FACTS.format(question=qt,
                                                                             answer=a)))
        for c in cands[q["question_id"]]["candidates"]:
            p = passages[c["passage_id"]]
            src = f"{p['doc_id']}, str. {p['page'] or '-'}, {' > '.join(p['section'][-2:])}"
            jobs.append(("support", q["question_id"], c["passage_id"], P.SUPPORT.format(
                question=qt, answer=valid_answer(q), source=src, passage=p["text"])))
    print(f"{model}: {len(jobs)} calls", flush=True)
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        res = list(pool.map(lambda j: ask(j[3]), jobs))
    wall = round(time.monotonic() - t0, 1)
    by_q = {q["question_id"]: {"facts": None, "support": {}} for q in qs}
    for (kind, qid, pid, _), r in zip(jobs, res):
        if kind == "facts":
            by_q[qid]["facts"] = r
        else:
            by_q[qid]["support"][pid] = r
    gh = git_hash()
    lines = []
    for q in qs:
        r = by_q[q["question_id"]]
        calls = [r["facts"], *r["support"].values()]
        out = []
        for c in cands[q["question_id"]]["candidates"]:
            s = r["support"][c["passage_id"]]
            out.append({**c, "support": (s["parsed"] or {}).get("podrska"),
                        "rationale": (s["parsed"] or {}).get("obrazlozenje"),
                        "parse_error": None if s["parsed"] else s["raw"],
                        "judge_cache_key": s["key"]})
        lines.append({
            "question_id": q["question_id"], "status": "draft", "draft_model": model,
            "key_facts": (r["facts"]["parsed"] or {}).get("kljucne_cinjenice", []),
            "key_facts_parse_error": None if r["facts"]["parsed"] else r["facts"]["raw"],
            "key_facts_cache_key": r["facts"]["key"],
            "key_facts_prompt_version": (P.KEY_FACTS_AMENDED_VERSION
                                         if q.get("answer_amendments") else P.PROMPT_VERSION),
            "support_reference": "valid answer (latest amendment if amended)",
            "candidates": out,
            "cost": {"calls": len(calls),
                     "prompt_tokens": sum(x["usage"].get("prompt_tokens") or 0 for x in calls),
                     "completion_tokens": sum(x["usage"].get("completion_tokens") or 0
                                              for x in calls),
                     "reasoning_tokens": sum(x["usage"].get("reasoning_tokens") or 0
                                             for x in calls),
                     "usd": round(sum(x["usage"].get("cost_usd") or 0 for x in calls), 4),
                     "call_seconds": round(sum(x["seconds"] or 0 for x in calls), 1)},
            "judge": {"model": chat.dep_cfg["model"],
                      "model_version": chat.dep_cfg["model_version"], "params": params,
                      "prompt_version": P.PROMPT_VERSION},
            "candidates_file": str(CANDS2.relative_to(PROJECT_ROOT)),
            "created_at": time.strftime("%Y-%m-%d"), "git_hash": gh})
    write_jsonl(DRAFTS[model], lines)
    print("stats", chat.stats, "wall seconds", wall, "->", DRAFTS[model])
    (OUT / f"run_{model}.json").parent.mkdir(parents=True, exist_ok=True)
    (OUT / f"run_{model}.json").write_text(json.dumps(
        {"model": model, "wall_seconds": wall, "workers": WORKERS, "stats": chat.stats,
         "calls": len(jobs)}, indent=1))


# ---------------------------------------------------------------- 3. match facts
def fact_sets() -> dict[str, dict[str, list[dict]]]:
    """Draft facts per model: original Luna draft (unchanged file), Luna pool2, Astra."""
    sets = {"luna_original": {d["question_id"]: d["key_facts"] for d in load_jsonl(DRAFT)}}
    for m, path in DRAFTS.items():
        if path.exists():
            sets[m] = {d["question_id"]: d["key_facts"] for d in load_jsonl(path)}
    return sets


def match() -> None:
    from croer.annotation import prompts as P
    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy

    chat = AzureChat(deployment="judge_sol")
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    qs = {q["question_id"]: q for q in pilot_questions()}
    gold = {g["question_id"]: g for g in load_jsonl(GOLD)}

    def one(args):
        name, qid, pred = args
        q, g = qs[qid], gold[qid]
        am = "\n".join(f"Izmjena {x.get('item_no')} ({x.get('date') or '?'}): "
                       + " ".join((x.get("text") or "").split())
                       for x in q.get("answer_amendments") or [])
        num = lambda fs: "\n".join(f"{i + 1}. {f['cinjenica']}" for i, f in enumerate(fs))
        user = P.FACT_MATCH.format(question=" ".join(q["question"].split()),
                                   answer=" ".join((q["answer"] or "").split()),
                                   amendments=am, gold=num(g["key_facts"]), pred=num(pred))
        rec = chat.complete([{"role": "system", "content": P.SYSTEM},
                             {"role": "user", "content": user}], **REASONING_PARAMS)
        parsed = parse_json(message_text(rec))
        return {"draft": name, "question_id": qid, "pred": [f["cinjenica"] for f in pred],
                "gold": [f["cinjenica"] for f in g["key_facts"]],
                "match": (parsed or {}).get("usporedba"),
                "parse_error": None if parsed else message_text(rec), "cache_key": rec["key"],
                "matcher": {"model": chat.dep_cfg["model"], "params": REASONING_PARAMS,
                            "prompt_version": P.FACT_MATCH_VERSION}}

    for name, facts in fact_sets().items():
        jobs = [(name, qid, facts[qid]) for qid in qs if facts.get(qid)]
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            rows = list(pool.map(one, jobs))
        write_jsonl(OUT / f"fact_match_{name}.jsonl", rows)
        print(name, len(rows), "questions; parse errors",
              sum(r["parse_error"] is not None for r in rows), "stats", chat.stats)


# ---------------------------------------------------------------- 4. report
RELEVANT = {"potpuna", "djelomicna"}
FULL_SET = 1348  # questions in eval.jsonl (all three calls)


def _cost_from_cache(keys: list[str]) -> dict:
    cache = PROJECT_ROOT / "cache" / "azure" / "openai.chat"
    tot = {"calls": 0, "usd": 0.0, "call_seconds": 0.0}
    for k in keys:
        p = cache / k[:2] / f"{k}.json"
        if not p.exists():
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        tot["calls"] += 1
        tot["usd"] += (r.get("usage") or {}).get("cost_usd") or 0
        tot["call_seconds"] += r.get("seconds") or 0
    return tot


def report() -> None:
    gold = {g["question_id"]: g for g in load_jsonl(GOLD)}
    m = id_map()
    orig = load_jsonl(DRAFT)
    drafts = {"luna_original": [{**d, "candidates": [
        {**c, "passage_id": m.get(c["passage_id"], c["passage_id"])} for c in d["candidates"]]}
        for d in orig]}
    for name, path in DRAFTS.items():
        if path.exists():
            drafts[name] = load_jsonl(path)
    summary = {}
    for name, ds in drafts.items():
        row: dict = {}
        # facts
        fm = OUT / f"fact_match_{name if name != 'luna' else 'luna'}.jsonl"
        if fm.exists():
            hit = extra = old = pred_n = gold_n = parse_err = 0
            for r in load_jsonl(fm):
                gold_n += len(r["gold"])
                pred_n += len(r["pred"])
                if r["match"] is None:
                    parse_err += 1
                    continue
                matched = {x.get("zlatna") for x in r["match"] if x.get("zlatna")}
                hit += len(matched & set(range(1, len(r["gold"]) + 1)))
                old += sum(bool(x.get("stari_odgovor")) for x in r["match"])
                extra += sum(not x.get("zlatna") and not x.get("stari_odgovor")
                             for x in r["match"])
            row.update(gold_facts=gold_n, pred_facts=pred_n, facts_hit=hit, facts_extra=extra,
                       facts_old_answer=old, fact_match_parse_errors=parse_err)
        # evidence
        g_all = tp_rel = tp_full = n_rel = n_full = in_pool = 0
        by_src = {"question_bm25": 0, "question_dense": 0, "answer_bm25": 0}
        only_answer_tp = 0
        for d in ds:
            gp = set(gold[d["question_id"]]["gold_passage_ids"])
            pool = {c["passage_id"] for c in d["candidates"]}
            rel = {c["passage_id"] for c in d["candidates"] if c.get("support") in RELEVANT}
            full = {c["passage_id"] for c in d["candidates"] if c.get("support") == "potpuna"}
            g_all += len(gp)
            in_pool += len(gp & pool)
            tp_rel += len(gp & rel)
            tp_full += len(gp & full)
            n_rel += len(rel)
            n_full += len(full)
            for c in d["candidates"]:
                if c.get("support") in RELEVANT:
                    for s in c.get("found_by") or []:
                        by_src[s] += 1
                    if c.get("found_by") == ["answer_bm25"] and c["passage_id"] in gp:
                        only_answer_tp += 1
        row.update(gold_passages=g_all, gold_in_pool=in_pool, pool_size=sum(
            len(d["candidates"]) for d in ds), proposed_relevant=n_rel, proposed_full=n_full,
            precision_relevant=tp_rel / n_rel if n_rel else None,
            recall_relevant=tp_rel / g_all, precision_full=tp_full / n_full if n_full else None,
            recall_full=tp_full / g_all, proposed_by_source=by_src,
            gold_hits_only_via_answer=only_answer_tp)
        # cost and time, split into fact extraction and candidate rating (from the cache
        # records: usage and seconds of the call that produced each record)
        fkeys = [k for d in ds for k in (d.get("key_facts_cache_key"),
                                         d.get("key_facts_superseded_cache_key")) if k]
        skeys = [c["judge_cache_key"] for d in ds for c in d["candidates"]
                 if c.get("judge_cache_key")]
        cf, cs = _cost_from_cache(fkeys), _cost_from_cache(skeys)
        nq = len(ds)
        run = OUT / f"run_{name}.json"
        wall = json.loads(run.read_text())["wall_seconds"] if run.exists() else None
        row.update(calls_facts=cf["calls"], calls_support=cs["calls"],
                   usd_facts_per_question=cf["usd"] / nq,
                   usd_support_per_question=cs["usd"] / nq,
                   usd_per_candidate=cs["usd"] / cs["calls"] if cs["calls"] else None,
                   candidates_per_question=len(skeys) / nq,
                   call_seconds_per_question=(cf["call_seconds"] + cs["call_seconds"]) / nq,
                   wall_seconds_per_question=wall / nq if wall else None,
                   full_set_usd_facts=cf["usd"] / nq * FULL_SET,
                   full_set_usd_support=cs["usd"] / nq * FULL_SET)
        summary[name] = row
    OUT.mkdir(parents=True, exist_ok=True)
    if "astra" in summary and "luna" in summary:
        summary["combination_astra_facts_luna_support"] = {
            "full_set_usd_facts": summary["astra"]["full_set_usd_facts"],
            "full_set_usd_support": summary["luna"]["full_set_usd_support"]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary, indent=1, ensure_ascii=False))


CHECK = ANNOTATIONS_DIR / "draft_compare_fact_match_check.md"


def _hits(r: dict) -> set[int]:
    return {x.get("zlatna") for x in (r["match"] or []) if x.get("zlatna")}


def checkfile() -> None:
    """Short file for Marija to check Sol's matchings: 20 random matchings (seed 42, Luna and
    Astra pooled) and every question where Luna and Astra differ (gold facts hit, facts from the
    old answer or extra facts)."""
    import random

    fm = {m: {r["question_id"]: r for r in load_jsonl(OUT / f"fact_match_{m}.jsonl")}
          for m in ("luna", "astra")}
    pool = [(m, qid, i) for m in fm for qid, r in sorted(fm[m].items())
            for i in range(len(r["match"] or []))]
    sample = sorted(random.Random(42).sample(pool, min(20, len(pool))))

    def lbl(x):
        z = x.get("zlatna")
        old = " · **iz starog odgovora**" if x.get("stari_odgovor") else ""
        return (f"→ zlatna {z}" if z else "→ nema zlatne (višak)") + old

    out = ["# Provjera Solinih sparivanja činjenica (Luna i Astra prema zlatnim)", "",
           ("Generirano: `scripts/pilot/draft_compare.py checkfile`. Za svako sparivanje upiši "
           "[x] ako je točno, inače ispravak. Sol (gpt-6.2-sol, reasoning medium, prompt "
           "`fact-match-v1`) je iz iste obitelji kao Astra."), "",
           "## A. 20 nasumičnih sparivanja (seed 42)", ""]
    for n, (m, qid, i) in enumerate(sample, 1):
        r = fm[m][qid]
        x = r["match"][i]
        k = (x.get("predlozena") or i + 1) - 1
        z = x.get("zlatna")
        out += [f"**A{n}. {qid} · {m}** · {lbl(x)}",
                f"- predložena: {r['pred'][k] if k < len(r['pred']) else '?'}",
                f"- zlatna: {r['gold'][z - 1] if z and z <= len(r['gold']) else '–'}",
                "- [ ] točno · ispravak: ", ""]
    diff = [qid for qid in sorted(fm["luna"]) if qid in fm["astra"] and (
        _hits(fm["luna"][qid]) != _hits(fm["astra"][qid])
        or sum(bool(x.get("stari_odgovor")) for x in fm["luna"][qid]["match"] or [])
        != sum(bool(x.get("stari_odgovor")) for x in fm["astra"][qid]["match"] or []))]
    out += [f"## B. Pitanja gdje se Luna i Astra razlikuju ({len(diff)})", "",
            ("Razlika = drukčiji skup pogođenih zlatnih činjenica ili drukčiji broj činjenica "
            "iz starog odgovora."), ""]
    for qid in diff:
        g = fm["luna"][qid]["gold"]
        out += [f"### {qid}", "", "Zlatne:"] + [f"{j}. {t}" for j, t in enumerate(g, 1)] + [""]
        for m in ("luna", "astra"):
            r = fm[m][qid]
            out.append(f"**{m}** (pogađa zlatne {sorted(_hits(r)) or '–'}):")
            for j, t in enumerate(r["pred"], 1):
                x = next((y for y in r["match"] or [] if y.get("predlozena") == j), {})
                out.append(f"- {j}. {t} {lbl(x)} · [ ] točno")
            out.append("")
    CHECK.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("->", CHECK, len(sample), "random,", len(diff), "differing questions")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["candidates", "draft", "match", "report", "checkfile"])
    ap.add_argument("--model", choices=list(DRAFTS))
    a = ap.parse_args()
    if a.step == "draft":
        if not a.model:
            ap.error("draft needs --model")
        draft(a.model)
    else:
        {"candidates": candidates, "match": match, "report": report,
         "checkfile": checkfile}[a.step]()

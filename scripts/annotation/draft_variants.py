"""Cost and quality of draft-annotation variants, from existing data only (no model call;
Marija, 14 Dec 2026): model per task (Astra / Luna for key facts and for candidate rating) and
pool size (top-k per search: question BM25, question BGE-M3, BM25 on the official answer; k = 20,
15, 10).

Quality on the pilot (30 questions) against Marija's reviewed annotations
(data/annotations/pilot_evidence.jsonl), from the pilot drafts on pool v2 and Sol's fact
matching (results/draft_compare/fact_match_*.jsonl). A smaller pool is simulated by keeping the
candidates with a rank <= k in at least one search (ranks are stored with every candidate), so
the support labels are the same calls.

Two rules turn candidate ratings into a proposed evidence set:
- "all": every candidate rated full or partial support (what the draft proposes today);
- "top3": candidates sorted by rating (full before partial), then by best retrieval rank, first 3
  (mirrors the cap of 3 gold passages in the pilot annotation).
Cost for the full set (1,348 questions): exact prompt lengths of every call, tokens calibrated on
the pilot calls of the same model, provisional prices from configs/azure.yaml.

    PYTHONPATH=src $DEV scripts/annotation/draft_variants.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))

from evidence_draft import load_jsonl
from full_draft import CANDS, jobs

from croer.paths import ANNOTATIONS_DIR, PROJECT_ROOT, RESULTS_DIR

GOLD = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
DRAFTS = {"astra": ANNOTATIONS_DIR / "pilot_evidence_draft_astra.jsonl",
          "luna": ANNOTATIONS_DIR / "pilot_evidence_draft_luna_pool2.jsonl"}
DEPLOY = {"astra": "judge_astra", "luna": "judge"}
CACHE = PROJECT_ROOT / "cache" / "azure" / "openai.chat"
OUT = RESULTS_DIR / "annotation" / "draft_variants.json"
RELEVANT = {"potpuna", "djelomicna"}
KS = (20, 15, 10)


def best_rank(c: dict) -> int:
    return min(c.get("rank_bm25") or 99, c.get("rank_dense") or 99,
               c.get("rank_answer_bm25") or 99)


def calibrate(model: str) -> dict:
    """prompt tokens per character and mean completion tokens per call type, pilot calls."""
    chars = toks = 0
    comp = {"facts": [], "support": []}
    for d in load_jsonl(DRAFTS[model]):
        for kind, keys in (("facts", [d["key_facts_cache_key"]]),
                           ("support", [c["judge_cache_key"] for c in d["candidates"]])):
            for k in keys:
                r = json.loads((CACHE / k[:2] / f"{k}.json").read_text())
                chars += sum(len(m["content"]) for m in r["spec"]["messages"])
                toks += r["usage"]["prompt_tokens"]
                comp[kind].append(r["usage"]["completion_tokens"])
    return {"tok_per_char": toks / chars,
            "completion": {k: sum(v) / len(v) for k, v in comp.items()}}


def costs() -> dict:
    from croer.annotation import prompts as P

    cfg = yaml.safe_load((PROJECT_ROOT / "configs" / "azure.yaml").read_text())
    cal = {m: calibrate(m) for m in DRAFTS}
    price = {m: cfg["openai"]["deployments"][DEPLOY[m]]["price_per_1m_tokens"] for m in DRAFTS}
    cands = {r["question_id"]: {c["passage_id"]: best_rank(c) for c in r["candidates"]}
             for r in load_jsonl(CANDS)}
    chars = {"facts": 0, **{k: 0 for k in KS}}
    calls = {"facts": 0, **{k: 0 for k in KS}}
    for kind, qid, pid, user in jobs():
        n = len(user) + len(P.SYSTEM)
        if kind == "facts":
            chars["facts"] += n
            calls["facts"] += 1
            continue
        for k in KS:
            if cands[qid][pid] <= k:
                chars[k] += n
                calls[k] += 1
    out = {"calibration": cal, "price": price, "calls": calls, "usd": {}}
    for m in DRAFTS:
        c, p = cal[m], price[m]

        def usd(kind_chars, n_calls, kind, c=c, p=p):
            return (kind_chars * c["tok_per_char"] * p["input"]
                    + n_calls * c["completion"][kind] * p["output"]) / 1e6
        out["usd"][m] = {"facts": usd(chars["facts"], calls["facts"], "facts"),
                         **{f"support_top{k}": usd(chars[k], calls[k], "support") for k in KS}}
    return out


def quality() -> dict:
    gold = {g["question_id"]: set(g["gold_passage_ids"]) for g in load_jsonl(GOLD)}
    n_gold = sum(len(v) for v in gold.values())
    out = {"n_gold": n_gold, "facts": {}, "pool": {}, "evidence": {}}
    for m in DRAFTS:
        hit = tot = 0
        for r in load_jsonl(RESULTS_DIR / "draft_compare" / f"fact_match_{m}.jsonl"):
            hit += len({x.get("zlatna") for x in r["match"] or [] if x.get("zlatna")})
        tot = sum(len(g["key_facts"]) for g in load_jsonl(GOLD))
        out["facts"][m] = {"hit": hit, "gold": tot}
    drafts = {m: load_jsonl(p) for m, p in DRAFTS.items()}
    for k in KS:
        d0 = drafts["astra"]
        out["pool"][k] = {
            "gold_in_pool": sum(len(gold[d["question_id"]] & {c["passage_id"] for c in
                                                              d["candidates"]
                                                              if best_rank(c) <= k})
                                for d in d0),
            "pool_size": sum(sum(best_rank(c) <= k for c in d["candidates"]) for d in d0)}
        for m, ds in drafts.items():
            for rule in ("all", "top3"):
                tp = prop = 0
                for d in ds:
                    cs = [c for c in d["candidates"] if best_rank(c) <= k
                          and c.get("support") in RELEVANT]
                    if rule == "top3":
                        cs = sorted(cs, key=lambda c: (c["support"] != "potpuna", best_rank(c),
                                                       c["passage_id"]))[:3]
                    ids = {c["passage_id"] for c in cs}
                    tp += len(ids & gold[d["question_id"]])
                    prop += len(ids)
                out["evidence"][f"{m}|top{k}|{rule}"] = {
                    "tp": tp, "proposed": prop, "recall": tp / n_gold,
                    "precision": tp / prop if prop else None}
    return out


def main() -> None:
    res = {"costs": costs(), "quality": quality()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()

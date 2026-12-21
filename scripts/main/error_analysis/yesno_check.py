# Kept as run on 17 Dec 2026 so that the outputs stay identical (style rules exempted in pyproject.toml).
"""Read-only check of the DA/NE readout: tokenizer ids, vocabulary tokens matched by the prefix
rule of croer.generation.runner.yes_no_prob, and P(DA)+P(NE) mass from the LLM cache for the
validation contradiction and support calls (keys rebuilt exactly as Backend._run). No model."""
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

from croer.generation import prompts as P
from croer.generation.cache import LLMCache, cache_key
from croer.generation.runner import TOP_LOGPROBS

ROOT = Path(__file__).resolve().parents[3]
MODELS = {"qwen": ("Qwen/Qwen3.5-9B", {"enable_thinking": False}),
          "gemma": ("google/gemma-4-12B-it", {"enable_thinking": False}),
          "eurollm": ("utter-project/EuroLLM-9B-Instruct-2512", {})}
PARAMS = {"temperature": 0.0, "max_tokens": 1, "logprobs": TOP_LOGPROBS}
VARIANTS = ["DA", "NE", "Da", "Ne", "da", "ne", " DA", " NE", " Da", " Ne", " da", " ne"]

q = json.loads((ROOT / "data/splits/splits.json").read_text())
q = q.get("questions", q)
split = {k: (v if isinstance(v, str) else v.get("split")) for k, v in q.items()}
scen = {json.loads(l)["scenario_id"]: json.loads(l)
        for l in open(ROOT / "data/processed/scenarios/main/scenarios.jsonl")}
questions = {json.loads(l)["question_id"]: json.loads(l)
             for l in open(ROOT / "data/processed/eval.jsonl")}


def render(tok, kw, messages):
    try:
        ids = tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, **kw)
    except Exception:
        sys_ = " ".join(m["content"] for m in messages if m["role"] == "system")
        rest = [dict(m) for m in messages if m["role"] != "system"]
        rest[0]["content"] = sys_ + "\n\n" + rest[0]["content"]
        ids = tok.apply_chat_template(rest, add_generation_prompt=True, tokenize=True, **kw)
    if hasattr(ids, "keys"):
        ids = ids["input_ids"]
    ids = list(ids)
    if ids and isinstance(ids[0], list):
        ids = ids[0]
    return [int(i) for i in ids]


out = {}
for g, (hf, kw) in MODELS.items():
    recs = [json.loads(l) for l in open(ROOT / f"results/main/main-v1/judged_astra_v3/{g}.jsonl")]
    rev = next(r["revision"] for r in recs if r.get("revision"))
    tok = AutoTokenizer.from_pretrained(hf, revision=rev, local_files_only=True)
    res = {"revision": rev, "variants": {}}
    for v in VARIANTS:
        ids = tok(v, add_special_tokens=False)["input_ids"]
        res["variants"][repr(v)] = {"ids": ids, "pieces": [tok.decode([i]) for i in ids],
                                    "single_token": len(ids) == 1}
    # vocabulary tokens counted by the prefix rule
    da, ne = [], []
    for i in range(len(tok)):
        t = tok.decode([i]).strip().upper()
        if t.startswith("DA"):
            da.append((i, tok.decode([i])))
        elif t.startswith("NE"):
            ne.append((i, tok.decode([i])))
    res["prefix_rule_vocab"] = {"DA_n": len(da), "NE_n": len(ne),
                                "DA_examples": da[:25], "NE_examples": ne[:25]}
    # generation prompt tail (what the first generated token follows)
    demo = render(tok, kw, [{"role": "user", "content": "X"}])
    res["generation_prompt_tail"] = tok.decode(demo[-8:])
    cache = LLMCache(hf)
    mass = defaultdict(list)
    match = defaultdict(lambda: [0, 0])
    for r in recs:
        if r.get("record") != "context":
            continue
        s = scen.get(r["scenario_id"])
        if s is None or split.get(s["question_id"]) != "validation" or s["status"] != "ok":
            continue
        qq = questions[s["question_id"]]
        jobs = []
        for a, b in itertools.combinations(range(len(s["passages"])), 2):
            jobs.append(("contradiction", P.contradiction_messages(s["passages"][a], s["passages"][b]),
                         (r.get("contradiction") or {}).get(f"{a}-{b}")))
        jobs.append(("support", P.support_messages(qq["question"], qq["as_of_date"], s["passages"],
                                                   r.get("answer") or ""), r.get("support")))
        for kind, msgs, rec_p in jobs:
            k = cache_key(model=hf, revision=rev, kind=kind, prompt=render(tok, kw, msgs),
                          params=PARAMS)
            v = cache.data.get(k)
            match[kind][1] += 1
            if v is None or "p_yes" not in v:
                continue
            match[kind][0] += 1
            mass[kind].append(v["p_yes"] + v["p_no"])
            if rec_p is not None and v.get("p") is not None and abs(v["p"] - rec_p) > 1e-9:
                match[kind + "_p_mismatch"][0] += 1
    res["mass"] = {k: {"n": len(v), "mean": float(np.mean(v)),
                       "pct_5_25_50": [float(x) for x in np.percentile(v, [5, 25, 50])],
                       "share_below_0.5": float(np.mean(np.array(v) < 0.5)),
                       "share_zero": float(np.mean(np.array(v) == 0))}
                   for k, v in mass.items() if v}
    res["cache_found"] = {k: v for k, v in match.items()}
    out[g] = res
    print(json.dumps({g: res}, ensure_ascii=False, indent=1), flush=True)
json.dump(out, open(ROOT / "results/main/main-v1/error_analysis/yesno_check.json", "w"),
          ensure_ascii=False, indent=1)

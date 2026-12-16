"""Pilot generation with one local model (vLLM, GPU job scripts/supek/pilot_generate.pbs).

For every scenario context (S0–S5, E2E) and model:
1. answer (JSON {odgovor, citirani_id, suzdrzavanje}; temperature 0; token log-probs kept);
2. sufficiency f(S) = P(DA) / (P(DA) + P(NE)) for ALL 2^k subsets of the k passages (k = 5:
   32 calls; f(full) = feature s, f(empty) = parametric knowledge; exact Shapley over f);
3. contradiction for every passage pair (LLM as NLI judge, provisional until an NLI model is
   validated; decision 19 Nov 2026): c = max P(DA);
4. support of the generated answer by the context (verifier, baseline A3);
5. log-probability of the generated answer under the full context, the empty context and every
   leave-one-out context (GASP-style features, baseline A5).
Per question also the no-retrieval answer (baseline B0).

Every call is cached (croer.generation.cache): rerunning with the same inputs costs nothing.
Output: results/pilot/<run>/<model_key>.jsonl (one record per scenario context + B0 records).

    python -m croer.generation.runner --model qwen --run dryrun [--questions ...]
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import time
from pathlib import Path

import yaml

from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.generation import prompts as P
from croer.generation.cache import LLMCache, cache_key
from croer.generation.parsing import parse_answer
from croer.paths import CONFIGS_DIR, EVAL_PATH, RESULTS_DIR
from croer.provenance import git_hash
from croer.xai.shapley import all_masks

ANSWER_MAX_TOKENS = 256
TOP_LOGPROBS = 20


def yes_no_prob(top: dict) -> dict:
    """P(DA)/(P(DA)+P(NE)) from the first token's top log-probs ({token: logprob})."""
    p_yes = p_no = 0.0
    for tok, lp in top.items():
        t = (tok or "").strip().upper()
        if t.startswith("DA"):
            p_yes += math.exp(lp)
        elif t.startswith("NE"):
            p_no += math.exp(lp)
    return {"p": p_yes / (p_yes + p_no) if p_yes + p_no > 0 else None,
            "p_yes": p_yes, "p_no": p_no}


class Backend:
    """vLLM model with cached calls. Only constructed inside the GPU job."""

    def __init__(self, model_key: str, cfg: dict, max_model_len: int | None = None):
        from huggingface_hub import hf_hub_download
        from vllm import LLM

        g = cfg["generators"][model_key]
        s = cfg["serving"]
        self.key, self.hf_id = model_key, g["hf_id"]
        self.kw = g.get("chat_template_kwargs") or {}
        # pinned revision (configs/models.yaml) for models downloaded at a fixed commit, whose
        # cache has no refs/main; None = the default branch as before
        rev = g.get("revision")
        path = os.path.dirname(hf_hub_download(self.hf_id, "config.json", revision=rev,
                                               local_files_only=True))
        self.revision = path.rstrip("/").split("/")[-1]
        self.max_model_len = max_model_len or g.get("max_model_len", s["max_model_len"])
        self.llm = LLM(model=self.hf_id, revision=rev, tokenizer_revision=rev, dtype=s["dtype"], max_model_len=self.max_model_len,
                       gpu_memory_utilization=s["gpu_memory_utilization"],
                       enable_prefix_caching=s["enable_prefix_caching"],
                       tensor_parallel_size=g.get("tensor_parallel_size", 1),
                       seed=cfg["sampling"]["seed"])
        self.tok = self.llm.get_tokenizer()
        self.seed = cfg["sampling"]["seed"]
        self.cache = LLMCache(self.hf_id)
        self.n_calls = 0
        self.max_tokens = ANSWER_MAX_TOKENS

    def render(self, messages: list[dict]) -> list[int]:
        try:
            ids = self.tok.apply_chat_template(messages, add_generation_prompt=True,
                                               tokenize=True, **self.kw)
        except Exception:  # noqa: BLE001 - template without a system role: merge it into the user turn
            sys_ = " ".join(m["content"] for m in messages if m["role"] == "system")
            rest = [dict(m) for m in messages if m["role"] != "system"]
            rest[0]["content"] = sys_ + "\n\n" + rest[0]["content"]
            ids = self.tok.apply_chat_template(rest, add_generation_prompt=True,
                                               tokenize=True, **self.kw)
        if hasattr(ids, "keys"):  # BatchEncoding (transformers 5) is not a dict subclass
            ids = ids["input_ids"]
        ids = list(ids)
        if ids and isinstance(ids[0], list):  # batched form [[...]]
            ids = ids[0]
        if not all(isinstance(i, int) for i in ids):
            raise TypeError(f"chat template returned non-integer token ids: {ids[:5]}")
        return ids

    def _run(self, kind: str, prompts: list[list[int]], params: dict, parse) -> list[dict]:
        from vllm import SamplingParams

        keys = [cache_key(model=self.hf_id, revision=self.revision, kind=kind, prompt=p,
                          params=params) for p in prompts]
        have = self.cache.get_many(keys)
        # a prompt cached as too long for a smaller window is retried when it fits this one
        for k, p in zip(keys, prompts):
            if (have.get(k) or {}).get("error") == "prompt too long" and \
                    len(p) + params.get("max_tokens", 1) <= self.max_model_len:
                del have[k]
        todo = sorted({k: p for k, p in zip(keys, prompts) if k not in have}.items())
        if todo:
            too_long = [k for k, p in todo if len(p) + params.get("max_tokens", 1)
                        > self.max_model_len]
            new = {k: {"error": "prompt too long"} for k in too_long}
            run = [(k, p) for k, p in todo if k not in too_long]
            if run:
                sp = SamplingParams(seed=self.seed, **params)
                outs = self.llm.generate([{"prompt_token_ids": p} for _, p in run], sp,
                                         use_tqdm=False)
                new.update({k: parse(o, p) for (k, p), o in zip(run, outs)})
            self.cache.put_many(new)
            have.update(new)
            self.n_calls += len(todo)
        return [have[k] for k in keys]

    def generate(self, msgs: list[list[dict]]) -> list[dict]:
        def parse(o, _p):
            c = o.outputs[0]
            lps = [lp[t].logprob for t, lp in zip(c.token_ids, c.logprobs or [])]
            return {"text": c.text, "n_tokens": len(c.token_ids),
                    "mean_logprob": sum(lps) / len(lps) if lps else None,
                    "min_logprob": min(lps) if lps else None,
                    "finish_reason": c.finish_reason}
        return self._run("generate", [self.render(m) for m in msgs],
                         {"temperature": 0.0, "max_tokens": self.max_tokens, "logprobs": 1},
                         parse)

    def yes_prob(self, msgs: list[list[dict]], kind: str) -> list[dict]:
        def parse(o, _p):
            top = o.outputs[0].logprobs[0] if o.outputs[0].logprobs else {}
            return yes_no_prob({lp.decoded_token: lp.logprob for lp in top.values()})
        return self._run(kind, [self.render(m) for m in msgs],
                         {"temperature": 0.0, "max_tokens": 1, "logprobs": TOP_LOGPROBS}, parse)

    def answer_logprob(self, items: list[tuple[list[dict], str]]) -> list[dict]:
        """Sum / mean log-prob of `answer` tokens appended after the generation prompt."""
        prompts, starts = [], []
        for msgs, answer in items:
            pre = self.render(msgs)
            ans = self.tok(answer, add_special_tokens=False)["input_ids"]
            prompts.append(pre + list(ans))
            starts.append(len(pre))
        start_of = {}
        for p, s in zip(prompts, starts):
            start_of[tuple(p)] = s

        def parse(o, p):
            s = start_of[tuple(p)]
            lps = [o.prompt_logprobs[j][p[j]].logprob for j in range(s, len(p))
                   if o.prompt_logprobs[j] is not None]
            return {"sum": sum(lps), "mean": sum(lps) / len(lps) if lps else None,
                    "n": len(lps)}
        return self._run("answer_logprob", prompts,
                         {"temperature": 0.0, "max_tokens": 1, "prompt_logprobs": 0}, parse)


def subset(passages: list[dict], mask: int) -> list[dict]:
    return [p for i, p in enumerate(passages) if mask >> i & 1]


def run_model(be: Backend, scenarios: list[dict], questions: dict[str, dict], out: Path,
              run: str, prompt_version: str = P.PROMPT_VERSION,
              max_tokens: int = ANSWER_MAX_TOKENS) -> None:
    t0 = time.time()
    ok = [s for s in scenarios if s["status"] == "ok"]
    qids = sorted({s["question_id"] for s in scenarios})
    meta = {"model_key": be.key, "model": be.hf_id, "revision": be.revision, "run": run,
            "prompt_version": prompt_version, "git_hash": git_hash(),
            "params": {"temperature": 0.0, "max_tokens": max_tokens, "seed": be.seed,
                       "chat_template_kwargs": be.kw, "max_model_len": be.max_model_len}}

    def qa(s):
        q = questions[s["question_id"]]
        return q["question"], q["as_of_date"]

    # B0: no retrieval
    be.max_tokens = max_tokens
    b0 = be.generate([P.answer_messages(questions[q]["question"], questions[q]["as_of_date"], [],
                                        prompt_version) for q in qids])
    # 1. answers
    ans = be.generate([P.answer_messages(*qa(s), s["passages"], prompt_version) for s in ok])
    parsed = [parse_answer(a.get("text", "")) for a in ans]
    # 2. sufficiency over all subsets
    suff_jobs = [(i, m) for i, s in enumerate(ok) for m in all_masks(len(s["passages"]))]
    suff = be.yes_prob([P.sufficiency_messages(*qa(ok[i]), subset(ok[i]["passages"], m))
                        for i, m in suff_jobs], "sufficiency")
    # 3. contradiction over pairs
    pair_jobs = [(i, a, b) for i, s in enumerate(ok)
                 for a, b in itertools.combinations(range(len(s["passages"])), 2)]
    contra = be.yes_prob([P.contradiction_messages(ok[i]["passages"][a], ok[i]["passages"][b])
                          for i, a, b in pair_jobs], "contradiction")
    # 4. support of the answer
    sup = be.yes_prob([P.support_messages(*qa(s), s["passages"], parsed[i]["answer"])
                       for i, s in enumerate(ok)], "support")
    # 5. answer log-prob: full, empty, leave-one-out
    lp_jobs = []
    for i, s in enumerate(ok):
        k = len(s["passages"])
        full = (1 << k) - 1
        for name, m in [("full", full), ("empty", 0)] + [(f"loo{j}", full & ~(1 << j))
                                                          for j in range(k)]:
            lp_jobs.append((i, name, m))
    lps = be.answer_logprob([(P.answer_messages(*qa(ok[i]), subset(ok[i]["passages"], m),
                                                prompt_version),
                              ans[i].get("text", "")) for i, _, m in lp_jobs])

    recs = []
    for q, a in zip(qids, b0):
        recs.append({**meta, "record": "B0", "question_id": q, "scenario": "B0",
                     "scenario_id": f"{q}|B0", "raw": a, **parse_answer(a.get("text", ""))})
    by_i: dict[int, dict] = {i: {"f": {}, "contradiction": {}, "answer_logprob": {}}
                             for i in range(len(ok))}
    for (i, m), r in zip(suff_jobs, suff):
        by_i[i]["f"][str(m)] = r.get("p")
    for (i, a, b), r in zip(pair_jobs, contra):
        by_i[i]["contradiction"][f"{a}-{b}"] = r.get("p")
    for (i, name, _), r in zip(lp_jobs, lps):
        by_i[i]["answer_logprob"][name] = r
    for i, s in enumerate(ok):
        tags = {f"D{j + 1}": p["passage_id"] for j, p in enumerate(s["passages"])}
        recs.append({**meta, "record": "context", "question_id": s["question_id"],
                     "scenario": s["scenario"], "scenario_id": s["scenario_id"],
                     "label": s["label"], "expected": s["expected"], "natural": s["natural"],
                     "synthetic": s["synthetic"], "gold_source": s["gold_source"],
                     "passage_ids": [p["passage_id"] for p in s["passages"]],
                     "raw": ans[i], **parsed[i],
                     "cited_passage_ids": [tags[c] for c in parsed[i]["cited"] if c in tags],
                     "support": sup[i].get("p"), **by_i[i]})
    meta["seconds"] = round(time.time() - t0, 1)
    meta["calls_new"], meta["cache_hits"] = be.n_calls, be.cache.hits
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{be.key}.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    (out / f"{be.key}.meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(json.dumps(meta, ensure_ascii=False))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="key in configs/models.yaml")
    ap.add_argument("--run", required=True)
    ap.add_argument("--scenarios", default=str(SCEN_DIR / "scenarios.jsonl"))
    ap.add_argument("--questions", nargs="*", default=None, help="subset (dry run)")
    ap.add_argument("--prompt-version", default=P.PROMPT_VERSION, choices=sorted(P.ANSWER_PROMPTS))
    ap.add_argument("--max-tokens", type=int, default=ANSWER_MAX_TOKENS)
    ap.add_argument("--area", default="pilot", help="results/<area>/<run> (pilot | main)")
    ap.add_argument("--max-model-len", type=int, default=None,
                    help="override the context window of configs/models.yaml (e.g. Gemma 8192 "
                         "for the prompts too long for 4096)")
    ap.add_argument("--chunk", type=int, default=0,
                    help="questions per chunk (0 = one pass, as in the pilot)")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load((CONFIGS_DIR / "models.yaml").read_text())
    scen = [json.loads(x) for x in Path(a.scenarios).read_text(encoding="utf-8").splitlines()]
    if a.questions:
        scen = [s for s in scen if s["question_id"] in set(a.questions)]
    questions = {json.loads(x)["question_id"]: json.loads(x)
                 for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    be = Backend(a.model, cfg, max_model_len=a.max_model_len)
    out = RESULTS_DIR / a.area / a.run
    if not a.chunk:
        run_model(be, scen, questions, out, a.run, a.prompt_version, a.max_tokens)
        return
    run_chunked(be, scen, questions, out, a.run, a.prompt_version, a.max_tokens, a.chunk)


def run_chunked(be: Backend, scen: list[dict], questions: dict[str, dict], out: Path, run: str,
                prompt_version: str, max_tokens: int, chunk: int) -> None:
    """run_model over chunks of `chunk` questions (bounded memory; a job stopped by walltime
    resumes at the first unfinished chunk, and every finished call is in the cache anyway).
    Chunk outputs go to <out>/chunks/<model>/NNN/; the merged file is <out>/<model>.jsonl."""
    qids = sorted({s["question_id"] for s in scen})
    parts = [qids[i:i + chunk] for i in range(0, len(qids), chunk)]
    root = out / "chunks" / be.key
    metas = []
    for n, part in enumerate(parts):
        d = root / f"{n:03d}"
        done = d / f"{be.key}.meta.json"
        if not done.exists():
            keep = set(part)
            be.n_calls, be.cache.hits = 0, 0
            run_model(be, [s for s in scen if s["question_id"] in keep], questions, d, run,
                      prompt_version, max_tokens)
            print(f"chunk {n + 1}/{len(parts)} done", flush=True)
        metas.append(json.loads(done.read_text()))
    out.mkdir(parents=True, exist_ok=True)
    with (out / f"{be.key}.jsonl").open("w", encoding="utf-8") as f:
        for n in range(len(parts)):
            f.write((root / f"{n:03d}" / f"{be.key}.jsonl").read_text(encoding="utf-8"))
    meta = {k: v for k, v in metas[-1].items() if k not in ("seconds", "calls_new",
                                                            "cache_hits")}
    meta.update(chunks=len(parts), chunk_size=chunk, questions=len(qids),
                git_hashes=sorted({m["git_hash"] for m in metas}),
                seconds=round(sum(m["seconds"] for m in metas), 1),
                calls_new=sum(m["calls_new"] for m in metas),
                cache_hits=sum(m["cache_hits"] for m in metas))
    (out / f"{be.key}.meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()

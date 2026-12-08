"""HyDE on the pilot (Marija's idea, 8 Dec 2026): the generator first writes a hypothetical answer
passage without any context, and retrieval then searches with that text instead of (or besides)
the question. Motivation: 21 of the 87 gold passages were found only through the official
answer's wording, not the question's.

Steps (all LLM calls cached; temperature 0, seed 42):
  generate  GPU job: one hypothetical passage per pilot question and model
            -> results/hyde/<model>.jsonl
  encode    GPU job: BGE-M3 vectors and CLASSLA lemmas of the hypotheses
            -> results/hyde/<model>_emb.npy, <model>_lemmas.jsonl
  eval      login node: R@k / hit@k / MRR against the reviewed gold, next to the hybrid
            -> results/hyde/eval.json (+ table)

    qsub scripts/supek/hyde.pbs
    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/hyde.py eval
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from croer.paths import ANNOTATIONS_DIR, CONFIGS_DIR, EVAL_PATH, RESULTS_DIR, SPLITS_DIR

OUT = RESULTS_DIR / "hyde"
PROMPT_VERSION = "hyde-v1"
SYSTEM = ("Ti si stručnjak za natječaje Nacionalnog plana oporavka i otpornosti i pišeš tekst "
          "natječajne dokumentacije.")
USER = """Pitanje prijavitelja (datum {date}):
{question}

Napiši jedan kratak odlomak (3 do 5 rečenica) kakav bi se mogao nalaziti u natječajnoj
dokumentaciji (Upute za prijavitelje, prilozi, obrasci) i koji odgovara na ovo pitanje. Piši u
stilu dokumentacije, bez uvoda i bez obraćanja prijavitelju. Ako ne znaš točan odgovor, napiši
najvjerojatniji sadržaj takvog odlomka."""
KS = (1, 3, 5, 10, 20)
MODELS = ("qwen", "gemma", "eurollm")


def pilot_questions() -> list[dict]:
    ids = json.loads((SPLITS_DIR / "pilot.json").read_text())["questions"]
    ev = {json.loads(x)["question_id"]: json.loads(x)
          for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    return [ev[i] for i in ids]


def generate(model: str) -> None:
    import yaml

    from croer.generation.runner import Backend

    cfg = yaml.safe_load((CONFIGS_DIR / "models.yaml").read_text())
    be = Backend(model, cfg)
    qs = pilot_questions()
    msgs = [[{"role": "system", "content": SYSTEM},
             {"role": "user", "content": USER.format(date=q["as_of_date"],
                                                     question=" ".join(q["question"].split()))}]
            for q in qs]
    outs = be.generate(msgs)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / f"{model}.jsonl").open("w", encoding="utf-8") as fh:
        for q, o in zip(qs, outs):
            fh.write(json.dumps({"question_id": q["question_id"], "text": o.get("text", ""),
                                 "finish_reason": o.get("finish_reason"), "model": be.hf_id,
                                 "revision": be.revision, "prompt_version": PROMPT_VERSION},
                                ensure_ascii=False) + "\n")
    print(model, len(qs), "hypotheses; new calls", be.n_calls, flush=True)


def _hyp(model: str) -> list[dict]:
    return [json.loads(x) for x in (OUT / f"{model}.jsonl").read_text(encoding="utf-8")
            .splitlines()]


def _clean(text: str) -> str:
    """Strip a markdown fence or JSON wrapper some models add."""
    t = text.strip().strip("`").strip()
    return " ".join(t.split())


def encode() -> None:
    import os

    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoModel, AutoTokenizer

    from croer.retrieval.embed import MODEL
    from croer.retrieval.embed import encode as enc
    from croer.retrieval.lemmatize import pipeline

    path = os.path.dirname(hf_hub_download(MODEL, "config.json", local_files_only=True))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(path)
    dtype = torch.float16 if device == "cuda" else torch.float32
    m = AutoModel.from_pretrained(path, torch_dtype=dtype).to(device).eval()
    nlp = pipeline()
    for model in MODELS:
        if not (OUT / f"{model}.jsonl").exists():
            continue
        hy = _hyp(model)
        np.save(OUT / f"{model}_emb.npy", enc([_clean(h["text"]) for h in hy], tok, m, device))
        with (OUT / f"{model}_lemmas.jsonl").open("w", encoding="utf-8") as fh:
            for h in hy:
                doc = nlp(_clean(h["text"]) or ".")
                toks = [[w.lemma, w.upos] for s in doc.sentences for w in s.words]
                fh.write(json.dumps({"id": h["question_id"], "tokens": toks},
                                    ensure_ascii=False) + "\n")
        print(model, "encoded", len(hy), flush=True)


def evaluate() -> None:
    from croer.provenance import git_hash
    from croer.retrieval.bm25 import bm25_scores_tokens
    from croer.retrieval.hybrid import HybridRetriever, lemma_tokens, rrf

    ret = HybridRetriever()
    gold = {json.loads(x)["question_id"]: set(json.loads(x)["gold_passage_ids"])
            for x in (ANNOTATIONS_DIR / "pilot_evidence.jsonl").read_text(encoding="utf-8")
            .splitlines()}
    lp, _, _ = ret.lemmas
    pidx, _, pe, _, _ = ret.emb
    res, per_q = {}, {}

    def order(pids, sc):
        return [pids[i] for i in sorted(range(len(pids)), key=lambda i: (-sc[i], pids[i]))]

    for model in MODELS:
        if not (OUT / f"{model}_emb.npy").exists():
            continue
        he = np.load(OUT / f"{model}_emb.npy")
        hl = {json.loads(x)["id"]: lemma_tokens(json.loads(x)["tokens"])
              for x in (OUT / f"{model}_lemmas.jsonl").read_text(encoding="utf-8").splitlines()}
        hid = {h["question_id"]: i for i, h in enumerate(_hyp(model))}
        for qid, g in gold.items():
            if not g:
                continue
            pids = ret.valid_passages(qid)
            q_rank = {m: [r["passage_id"] for r in ret.rank(qid, m)]
                      for m in ("rrf", "bm25_lemma", "dense")}
            h_dense = order(pids, pe[[pidx[p] for p in pids]] @ he[hid[qid]])
            h_bm25 = order(pids, bm25_scores_tokens(hl[qid], [lp[p] for p in pids]))
            ranks = {
                "rrf (question)": q_rank["rrf"],
                f"hyde-{model} dense": h_dense,
                f"hyde-{model} bm25": h_bm25,
                f"hyde-{model} rrf": [p for p, _ in rrf([h_bm25, h_dense])],
                f"question+hyde-{model} rrf": [p for p, _ in rrf(
                    [q_rank["bm25_lemma"], q_rank["dense"], h_bm25, h_dense])],
            }
            for name, rk in ranks.items():
                d = res.setdefault(name, {**{f"recall@{k}": [] for k in KS},
                                          **{f"hit@{k}": [] for k in KS}, "mrr": []})
                if name == "rrf (question)" and len(d["mrr"]) >= len([x for x in gold.values()
                                                                    if x]):
                    continue
                for k in KS:
                    h = len(g & set(rk[:k]))
                    d[f"recall@{k}"].append(h / len(g))
                    d[f"hit@{k}"].append(float(h > 0))
                first = next((i + 1 for i, p in enumerate(rk) if p in g), None)
                d["mrr"].append(1 / first if first else 0.0)
                per_q.setdefault(qid, {})[name] = first
    summary = {n: {k: sum(v) / len(v) for k, v in d.items()} for n, d in res.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "eval.json").write_text(json.dumps({
        "prompt_version": PROMPT_VERSION, "git_hash": git_hash(), "n_questions": len(
            [g for g in gold.values() if g]), "provenance": ret.provenance(),
        "summary": summary, "first_gold_rank": per_q}, indent=1, ensure_ascii=False))
    print("method                        " + " ".join(f"R@{k:<4}" for k in KS) + " hit@5  MRR")
    for n, s in summary.items():
        print(f"{n:29} " + " ".join(f"{s[f'recall@{k}']:.3f}" for k in KS)
              + f"  {s['hit@5']:.3f} {s['mrr']:.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["generate", "encode", "eval"])
    ap.add_argument("--model", choices=MODELS)
    a = ap.parse_args()
    if a.step == "generate":
        generate(a.model)
    elif a.step == "encode":
        encode()
    else:
        evaluate()
    sys.exit(0)

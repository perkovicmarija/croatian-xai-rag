"""CLASSLA lemmatisation (Croatian standard model, hr500k) of all corpus passages and questions,
for BM25. CPU job (scripts/supek/lemmatize.pbs); offline; venv `pilot` (docs/supek.md).

Text lemmatised: the same text as embedded (heading path + newline + passage text; question
text). Every token is kept as [lemma, upos]; filtering (stop words, punctuation) happens at
retrieval time (croer.retrieval.hybrid), so the filter can change without rerunning this job.
Output (results/lemmas/classla-hr/, not in git): passages.jsonl, questions.jsonl
({"id": ..., "tokens": [[lemma, upos], ...]}), meta.json.

    python -m croer.retrieval.lemmatize [--limit N]
"""

from __future__ import annotations

import argparse
import json
import os
import time

from croer.paths import CORPUS_PATH, EVAL_PATH, RESULTS_DIR
from croer.provenance import git_hash
from croer.retrieval.embed import passage_text

OUT = RESULTS_DIR / "lemmas" / "classla-hr"
CLASSLA_DIR = os.environ.get("CLASSLA_RESOURCES_DIR",
                             os.path.expandvars("${WORK}/classla_resources"))


def pipeline():
    # CLASSLA's model files (official CLARIN.SI downloads) are full pickles; torch >= 2.6 loads
    # with weights_only=True by default and rejects them
    os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
    import classla

    d = f"{CLASSLA_DIR}/hr"
    # explicit model paths: with download_method=None (compute nodes are offline) CLASSLA does
    # not resolve the pretrained vectors on its own
    return classla.Pipeline("hr", dir=CLASSLA_DIR, processors="tokenize,pos,lemma",
                            use_gpu=False, download_method=None, logging_level="WARN",
                            pos_model_path=f"{d}/pos/standard.pt",
                            pos_pretrain_path=f"{d}/pretrain/standard.pt",
                            lemma_model_path=f"{d}/lemma/standard.pt")


def lemmatise(nlp, items: list[tuple[str, str]], out_path, label: str) -> None:
    done = set()
    if out_path.exists():  # resume after a walltime kill
        done = {json.loads(x)["id"] for x in out_path.read_text(encoding="utf-8").splitlines()}
    t0 = time.time()
    with out_path.open("a", encoding="utf-8") as fh:
        for i, (iid, text) in enumerate(items):
            if iid in done:
                continue
            doc = nlp(text)
            toks = [[w.lemma, w.upos] for s in doc.sentences for w in s.words]
            fh.write(json.dumps({"id": iid, "tokens": toks}, ensure_ascii=False) + "\n")
            if i % 200 == 0:
                fh.flush()
                print(f"{label} {i}/{len(items)} {time.time() - t0:.0f}s", flush=True)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="first N items only (test)")
    a = ap.parse_args(argv)
    t0 = time.time()
    passages = [json.loads(x) for x in CORPUS_PATH.read_text(encoding="utf-8").splitlines()]
    questions = [json.loads(x) for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()]
    OUT.mkdir(parents=True, exist_ok=True)
    nlp = pipeline()
    qs = [(q["question_id"], " ".join(q["question"].split())) for q in questions][:a.limit]
    ps = [(p["passage_id"], passage_text(p)) for p in passages][:a.limit]
    lemmatise(nlp, qs, OUT / "questions.jsonl", "questions")
    lemmatise(nlp, ps, OUT / "passages.jsonl", "passages")
    import classla

    meta = {"tool": "classla", "version": classla.__version__, "model": "hr standard (hr500k)",
            "processors": "tokenize,pos,lemma", "resources": CLASSLA_DIR,
            "git_hash": git_hash(), "passages": len(ps), "questions": len(qs),
            "seconds": round(time.time() - t0, 1)}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    print(meta)


if __name__ == "__main__":
    main()

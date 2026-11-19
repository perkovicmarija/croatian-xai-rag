"""Cross-encoder scores (BAAI/bge-reranker-v2-m3) for the RRF top-N of the given questions.
Job (scripts/supek/rerank.pbs; GPU if available, else CPU); offline. Scores are appended to
results/rerank/bge-reranker-v2-m3/scores.jsonl; pairs already scored are skipped.

    python -m croer.retrieval.rerank --pilot          # the 30 pilot questions
    python -m croer.retrieval.rerank --questions a b
"""

from __future__ import annotations

import argparse
import json
import os
import time

from croer.paths import SPLITS_DIR
from croer.provenance import git_hash
from croer.retrieval.embed import passage_text
from croer.retrieval.hybrid import RERANK_PATH, HybridRetriever

MODEL = "BAAI/bge-reranker-v2-m3"
MAX_LENGTH = 1024
BATCH = 16


def main(argv: list[str] | None = None) -> None:
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--questions", nargs="*", default=[])
    ap.add_argument("--top-n", type=int, default=20)
    a = ap.parse_args(argv)
    qids = list(a.questions)
    if a.pilot:
        qids += json.loads((SPLITS_DIR / "pilot.json").read_text())["questions"]
    ret = HybridRetriever(rerank_top_n=a.top_n)
    done = set(ret.rerank_scores)
    pairs = [(q, r["passage_id"]) for q in qids for r in ret.retrieve(q, a.top_n, "rrf")]
    todo = [x for x in pairs if x not in done]
    print(f"{len(pairs)} pairs, {len(todo)} to score", flush=True)
    if not todo:
        return
    t0 = time.time()
    path = os.path.dirname(hf_hub_download(MODEL, "config.json", local_files_only=True))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForSequenceClassification.from_pretrained(
        path, torch_dtype=torch.float16 if device == "cuda" else torch.float32).to(device).eval()
    RERANK_PATH.parent.mkdir(parents=True, exist_ok=True)
    gh = git_hash()
    with RERANK_PATH.open("a", encoding="utf-8") as fh:
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            enc = tok([[" ".join(ret.questions[q]["question"].split()),
                        passage_text(ret.passages[p])] for q, p in chunk],
                      padding=True, truncation=True, max_length=MAX_LENGTH,
                      return_tensors="pt").to(device)
            with torch.no_grad():
                logits = model(**enc).logits.view(-1).float().cpu().tolist()
            for (q, p), s in zip(chunk, logits):
                fh.write(json.dumps({"question_id": q, "passage_id": p, "score": s,
                                     "model": MODEL, "revision": path.rstrip("/").split("/")[-1],
                                     "max_length": MAX_LENGTH, "git_hash": gh}) + "\n")
            fh.flush()
            print(f"  {i + len(chunk)}/{len(todo)} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()

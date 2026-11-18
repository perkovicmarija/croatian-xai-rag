"""Dense embeddings with BGE-M3 (dense vector = normalised [CLS] state) for corpus passages and
questions. GPU job (scripts/supek/embed_bge_m3.pbs); offline (HF_HUB_OFFLINE=1).

Passage text embedded: heading path + newline + passage text. Questions: the question text.
Output (results/embeddings/bge-m3/, not in git): passages.npy, passage_ids.json, questions.npy,
question_ids.json, meta.json (model, revision, max_length, git hash, counts, seconds).

    python -m croer.retrieval.embed
"""

from __future__ import annotations

import json
import time

import numpy as np

from croer.paths import CORPUS_PATH, EVAL_PATH, RESULTS_DIR
from croer.provenance import git_hash

MODEL = "BAAI/bge-m3"
MAX_LENGTH = 1024
BATCH = 64
OUT = RESULTS_DIR / "embeddings" / "bge-m3"
# both the GPU and the CPU job write here; the first to finish is used, the other is cancelled


def passage_text(p: dict) -> str:
    head = " > ".join(p.get("section") or [])
    return f"{head}\n{p['text']}" if head else p["text"]


def encode(texts: list[str], tok, model, device) -> np.ndarray:
    import torch

    out = []
    order = np.argsort([-len(t) for t in texts])  # long first: fewer padding tokens per batch
    for i in range(0, len(texts), BATCH):
        idx = order[i:i + BATCH]
        enc = tok([texts[j] for j in idx], padding=True, truncation=True,
                  max_length=MAX_LENGTH, return_tensors="pt").to(device)
        with torch.no_grad():
            h = model(**enc).last_hidden_state[:, 0]
        h = torch.nn.functional.normalize(h.float(), dim=-1)
        out.append((idx, h.cpu().numpy()))
        if (i // BATCH) % 10 == 0:
            print(f"  {min(i + BATCH, len(texts))}/{len(texts)}", flush=True)
    emb = np.zeros((len(texts), out[0][1].shape[1]), dtype=np.float32)
    for idx, h in out:
        emb[idx] = h
    return emb


def main() -> None:
    import os

    import torch
    from huggingface_hub import hf_hub_download
    from transformers import AutoModel, AutoTokenizer

    t0 = time.time()
    # only the files needed for the dense vectors are downloaded, so take the snapshot folder of
    # one of them instead of requiring the full repository
    path = os.path.dirname(hf_hub_download(MODEL, "config.json", local_files_only=True))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(path)
    dtype = torch.float16 if device == "cuda" else torch.float32  # fp16 is slow on CPU
    model = AutoModel.from_pretrained(path, torch_dtype=dtype).to(device).eval()
    passages = [json.loads(x) for x in CORPUS_PATH.read_text(encoding="utf-8").splitlines()]
    questions = [json.loads(x) for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()]
    pe = encode([passage_text(p) for p in passages], tok, model, device)
    qe = encode([" ".join(q["question"].split()) for q in questions], tok, model, device)
    OUT.mkdir(parents=True, exist_ok=True)
    np.save(OUT / "passages.npy", pe)
    np.save(OUT / "questions.npy", qe)
    (OUT / "passage_ids.json").write_text(json.dumps([p["passage_id"] for p in passages]))
    (OUT / "question_ids.json").write_text(json.dumps([q["question_id"] for q in questions]))
    meta = {"model": MODEL, "revision": path.rstrip("/").split("/")[-1], "max_length": MAX_LENGTH,
            "pooling": "cls, l2-normalised", "dtype": str(dtype), "device": device,
            "git_hash": git_hash(), "passages": len(passages), "questions": len(questions),
            "seconds": round(time.time() - t0, 1)}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    print(meta)


if __name__ == "__main__":
    main()

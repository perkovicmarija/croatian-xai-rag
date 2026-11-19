"""Hybrid retrieval for one question: BM25 over CLASSLA lemmas + BGE-M3 dense, fused with RRF,
searched only among the documents valid on the answer date (`valid_doc_ids`); optional
cross-encoder reranking of the fused top-N (scores precomputed by croer.retrieval.rerank).

Methods (configs/retrieval.yaml):
* bm25_raw   - BM25 over surface word forms (croer.retrieval.bm25.tokenize);
* bm25_lemma - BM25 over CLASSLA lemmas of content words;
* dense      - cosine of BGE-M3 vectors;
* rrf        - RRF (k=60) of bm25_lemma and dense (main);
* rrf_raw    - RRF of bm25_raw and dense (comparison);
* rrf_rerank - rrf top-N reordered by bge-reranker-v2-m3.
BM25 IDF is computed over the valid passages of the question (the searchable collection).
"""

from __future__ import annotations

import json
from functools import cached_property

import numpy as np

from croer.paths import CORPUS_PATH, EVAL_PATH, RESULTS_DIR
from croer.retrieval.bm25 import STOP, bm25_scores_tokens, tokenize
from croer.retrieval.embed import passage_text

EMB_DIR = RESULTS_DIR / "embeddings" / "bge-m3"
LEMMA_DIR = RESULTS_DIR / "lemmas" / "classla-hr"
RERANK_PATH = RESULTS_DIR / "rerank" / "bge-reranker-v2-m3" / "scores.jsonl"
# function words and punctuation are not indexed; numbers are (deadlines, amounts, articles)
DROP_UPOS = {"PUNCT", "ADP", "CCONJ", "SCONJ", "PART", "AUX", "DET", "PRON", "INTJ"}
STOP_LEMMAS = STOP | {"poštovan", "lijep", "pozdrav", "hvala", "moliti", "unaprijed", "biti",
                      "imati", "htjeti", "moći"}
RRF_K = 60
METHODS = ("bm25_raw", "bm25_lemma", "dense", "rrf", "rrf_raw", "rrf_rerank")


def lemma_tokens(tokens: list[list[str]]) -> list[str]:
    out = []
    for lemma, upos in tokens:
        w = (lemma or "").casefold()
        if upos in DROP_UPOS or w in STOP_LEMMAS or not any(c.isalnum() for c in w):
            continue
        out.append(w)
    return out


def rrf(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Reciprocal rank fusion of ranked id lists (best first); ties broken by id for
    determinism."""
    score: dict[str, float] = {}
    for ranking in rankings:
        for r, pid in enumerate(ranking, start=1):
            score[pid] = score.get(pid, 0.0) + 1.0 / (k + r)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


def _load_jsonl(path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


class HybridRetriever:
    def __init__(self, rerank_top_n: int = 20):
        self.rerank_top_n = rerank_top_n

    @cached_property
    def passages(self) -> dict[str, dict]:
        return {p["passage_id"]: p for p in _load_jsonl(CORPUS_PATH)}

    @cached_property
    def questions(self) -> dict[str, dict]:
        return {q["question_id"]: q for q in _load_jsonl(EVAL_PATH)}

    @cached_property
    def emb(self):
        pid = {x: i for i, x in enumerate(json.loads((EMB_DIR / "passage_ids.json").read_text()))}
        qid = {x: i for i, x in enumerate(json.loads((EMB_DIR / "question_ids.json").read_text()))}
        meta = json.loads((EMB_DIR / "meta.json").read_text())
        return pid, qid, np.load(EMB_DIR / "passages.npy"), np.load(EMB_DIR / "questions.npy"), meta

    @cached_property
    def lemmas(self) -> tuple[dict[str, list[str]], dict[str, list[str]], dict]:
        if not (LEMMA_DIR / "meta.json").exists():
            raise FileNotFoundError(f"{LEMMA_DIR} incomplete: run scripts/supek/lemmatize.pbs")
        p = {r["id"]: lemma_tokens(r["tokens"]) for r in _load_jsonl(LEMMA_DIR / "passages.jsonl")}
        q = {r["id"]: lemma_tokens(r["tokens"]) for r in _load_jsonl(LEMMA_DIR / "questions.jsonl")}
        return p, q, json.loads((LEMMA_DIR / "meta.json").read_text())

    @cached_property
    def rerank_scores(self) -> dict[tuple[str, str], float]:
        if not RERANK_PATH.exists():
            return {}
        return {(r["question_id"], r["passage_id"]): r["score"] for r in _load_jsonl(RERANK_PATH)}

    def valid_passages(self, question_id: str) -> list[str]:
        valid = set(self.questions[question_id]["valid_doc_ids"])
        return sorted(pid for pid, p in self.passages.items() if p["doc_id"] in valid)

    def scores(self, question_id: str, pids: list[str]) -> dict[str, np.ndarray]:
        q = self.questions[question_id]
        out = {}
        out["bm25_raw"] = np.array(bm25_scores_tokens(
            tokenize(q["question"]), [tokenize(passage_text(self.passages[p])) for p in pids]))
        lp, lq, _ = self.lemmas
        out["bm25_lemma"] = np.array(bm25_scores_tokens(lq[question_id], [lp[p] for p in pids]))
        pidx, qidx, pe, qe, _ = self.emb
        out["dense"] = pe[[pidx[p] for p in pids]] @ qe[qidx[question_id]]
        return out

    def rank(self, question_id: str, method: str = "rrf") -> list[dict]:
        """All valid passages of the question, best first, with every component's rank/score."""
        pids = self.valid_passages(question_id)
        sc = self.scores(question_id, pids)
        # stable order: score desc, then passage id
        order = {m: [pids[i] for i in sorted(range(len(pids)), key=lambda i: (-v[i], pids[i]))]
                 for m, v in sc.items()}
        ranks = {m: {pid: r for r, pid in enumerate(o, start=1)} for m, o in order.items()}
        fused = {"rrf": rrf([order["bm25_lemma"], order["dense"]]),
                 "rrf_raw": rrf([order["bm25_raw"], order["dense"]])}
        idx = {p: i for i, p in enumerate(pids)}
        if method in ("bm25_raw", "bm25_lemma", "dense"):
            final = [(p, float(sc[method][idx[p]])) for p in order[method]]
        elif method in fused:
            final = fused[method]
        elif method == "rrf_rerank":
            top = [p for p, _ in fused["rrf"][: self.rerank_top_n]]
            missing = [p for p in top if (question_id, p) not in self.rerank_scores]
            if missing:
                raise KeyError(f"{question_id}: {len(missing)} reranker scores missing "
                               "(run croer.retrieval.rerank)")
            head = sorted(top, key=lambda p: (-self.rerank_scores[(question_id, p)], p))
            final = [(p, self.rerank_scores[(question_id, p)]) for p in head]
            final += [(p, s) for p, s in fused["rrf"][self.rerank_top_n:]]
        else:
            raise ValueError(method)
        return [{"passage_id": p, "score": float(s), "rank": r,
                 "rank_bm25_lemma": ranks["bm25_lemma"][p], "rank_bm25_raw": ranks["bm25_raw"][p],
                 "rank_dense": ranks["dense"][p],
                 "bm25_lemma": float(sc["bm25_lemma"][idx[p]]),
                 "dense": float(sc["dense"][idx[p]])}
                for r, (p, s) in enumerate(final, start=1)]

    def retrieve(self, question_id: str, k: int = 5, method: str = "rrf") -> list[dict]:
        return self.rank(question_id, method)[:k]

    def provenance(self) -> dict:
        _, _, meta = self.lemmas
        return {"embedding": {k: self.emb[4][k] for k in ("model", "revision")},
                "lemmas": {k: meta[k] for k in ("tool", "version", "model")}, "rrf_k": RRF_K,
                "rerank_top_n": self.rerank_top_n}

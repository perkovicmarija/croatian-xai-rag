"""Evidence annotation DRAFT for the 30 frozen pilot questions.

1. candidates: per question, the union of the top-20 BM25 and the top-20 BGE-M3 passages among
   the documents valid on the answer date (valid_doc_ids);
2. judge (gpt-6-luna, reasoning_effort="none", temperature=0, seed=42; every call cached):
   - key facts extracted from the official answer (rok, iznos, da_ne, uvjet, dokument, ostalo);
   - for every candidate: does it support the official answer fully, partly or not?
3. writes data/annotations/pilot_evidence_draft.jsonl (status "draft"; Marija reviews it in the
   review app, docs/review_app.md, and scripts/pilot/finalize_review.py makes the final
   annotations). Amended answers: scripts/pilot/refresh_amended_facts.py.

Steps run where their resources are: `candidates` in the dev venv (needs the embeddings from
scripts/supek/embed_bge_m3.pbs), `judge` with the container's Python on the login node (network).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/evidence_draft.py candidates
    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/evidence_draft.py judge
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, DATA_DIR, EVAL_PATH, RESULTS_DIR, SPLITS_DIR

TOP_K = 20
WORKERS = 2
CANDIDATES = DATA_DIR / "interim" / "pilot_candidates.jsonl"
DRAFT = ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl"
EMB = RESULTS_DIR / "embeddings" / "bge-m3"
PARAMS = {"reasoning_effort": "none", "temperature": 0, "seed": 42,
          "max_completion_tokens": 400}


def load_jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def pilot_questions() -> list[dict]:
    ids = json.loads((SPLITS_DIR / "pilot.json").read_text(encoding="utf-8"))["questions"]
    ev = {q["question_id"]: q for q in load_jsonl(EVAL_PATH)}
    return [ev[i] for i in ids]


def candidates() -> None:
    out = [candidates_for(q) for q in pilot_questions()]
    CANDIDATES.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n",
                          encoding="utf-8")


@functools.cache
def _resources():
    import numpy as np

    passages = load_jsonl(CORPUS_PATH)
    pid_index = {pid: i for i, pid in enumerate(json.loads((EMB / "passage_ids.json")
                                                          .read_text()))}
    qid_index = {qid: i for i, qid in enumerate(json.loads((EMB / "question_ids.json")
                                                          .read_text()))}
    pe, qe = np.load(EMB / "passages.npy"), np.load(EMB / "questions.npy")
    meta = json.loads((EMB / "meta.json").read_text())
    return passages, pid_index, qid_index, pe, qe, meta


def candidates_for(q: dict) -> dict:
    """Union of the top-20 BM25 and top-20 BGE-M3 passages among the question's valid_doc_ids."""
    import numpy as np

    from croer.retrieval.bm25 import bm25_scores

    passages, pid_index, qid_index, pe, qe, meta = _resources()
    valid = set(q["valid_doc_ids"])
    sub = [p for p in passages if p["doc_id"] in valid]
    texts = [" > ".join(p["section"]) + "\n" + p["text"] for p in sub]
    bm = bm25_scores(q["question"], texts)
    dense = pe[[pid_index[p["passage_id"]] for p in sub]] @ qe[qid_index[q["question_id"]]]
    r_bm = {sub[i]["passage_id"]: r + 1 for r, i in
            enumerate(sorted(range(len(sub)), key=lambda i: -bm[i])[:TOP_K])}
    r_de = {sub[i]["passage_id"]: r + 1 for r, i in
            enumerate(np.argsort(-dense)[:TOP_K].tolist())}
    union = sorted(set(r_bm) | set(r_de),
                   key=lambda pid: (min(r_bm.get(pid, 99), r_de.get(pid, 99)), pid))
    by_id = {p["passage_id"]: p for p in sub}
    print(q["question_id"], len(sub), "valid passages ->", len(union), "candidates")
    return {"question_id": q["question_id"], "n_valid_passages": len(sub),
            "as_of_date": q["as_of_date"],
            "embedding": {"model": meta["model"], "revision": meta["revision"]},
            "candidates": [{"passage_id": pid, "rank_bm25": r_bm.get(pid),
                            "rank_dense": r_de.get(pid), "doc_id": by_id[pid]["doc_id"],
                            "page": by_id[pid]["page"], "section": by_id[pid]["section"]}
                           for pid in union]}


def parse_json(text: str) -> dict | None:
    t = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, flags=re.DOTALL)
        try:
            return json.loads(m.group(0)) if m else None
        except json.JSONDecodeError:
            return None


def judge() -> None:
    from croer.annotation import prompts as P
    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    from croer.provenance import git_hash

    chat = AzureChat()
    # 4 parallel workers hit the deployment's request-rate limit (HTTP 429, 19 Nov 2026)
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    passages = {p["passage_id"]: p for p in load_jsonl(CORPUS_PATH)}
    cands = {r["question_id"]: r for r in load_jsonl(CANDIDATES)}
    qs = pilot_questions()

    def ask(user: str) -> tuple[dict | None, str, str]:
        rec = chat.complete([{"role": "system", "content": P.SYSTEM},
                             {"role": "user", "content": user}], **PARAMS)
        text = message_text(rec)
        return parse_json(text), text, rec["key"]

    jobs = []
    for q in qs:
        a = " ".join((q["answer"] or "").split())
        jobs.append(("facts", q["question_id"], None,
                     P.KEY_FACTS.format(question=" ".join(q["question"].split()), answer=a)))
        for c in cands[q["question_id"]]["candidates"]:
            p = passages[c["passage_id"]]
            src = f"{p['doc_id']}, str. {p['page'] or '-'}, {' > '.join(p['section'][-2:])}"
            jobs.append(("support", q["question_id"], c["passage_id"],
                         P.SUPPORT.format(question=" ".join(q["question"].split()), answer=a,
                                          source=src, passage=p["text"])))
    print(f"{len(jobs)} judge calls", flush=True)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(lambda j: (j, ask(j[3])), jobs))
    by_q: dict[str, dict] = {q["question_id"]: {"facts": None, "support": {}} for q in qs}
    for (kind, qid, pid, _), (parsed, raw, key) in results:
        if kind == "facts":
            by_q[qid]["facts"] = {"parsed": parsed, "raw": None if parsed else raw, "key": key}
        else:
            by_q[qid]["support"][pid] = {"parsed": parsed, "raw": None if parsed else raw,
                                         "key": key}
    gh = git_hash()
    lines = []
    for q in qs:
        r = by_q[q["question_id"]]
        facts = (r["facts"]["parsed"] or {}).get("kljucne_cinjenice", [])
        cand_out = []
        for c in cands[q["question_id"]]["candidates"]:
            s = r["support"][c["passage_id"]]
            cand_out.append({**c, "support": (s["parsed"] or {}).get("podrska"),
                             "rationale": (s["parsed"] or {}).get("obrazlozenje"),
                             "parse_error": s["raw"], "judge_cache_key": s["key"]})
        lines.append({"question_id": q["question_id"], "status": "draft",
                      "valid_version_status": q["valid_version_status"],
                      "key_facts": facts, "key_facts_parse_error": r["facts"]["raw"],
                      "key_facts_cache_key": r["facts"]["key"], "candidates": cand_out,
                      "judge": {"model": chat.dep_cfg["model"],
                                "model_version": chat.dep_cfg["model_version"],
                                "params": PARAMS, "prompt_version": P.PROMPT_VERSION},
                      "created_at": "2026-11-18", "git_hash": gh})
    DRAFT.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n",
                     encoding="utf-8")
    print("stats", chat.stats, "->", DRAFT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["candidates", "judge"])
    a = ap.parse_args()
    {"candidates": candidates, "judge": judge}[a.step]()
    sys.exit(0)

"""Simulator plumbing used by the explorer page (login node, no GPU, no scikit-learn).

- File queue on Lustre between the app (login node) and the GPU worker (PBS job), so no network
  between nodes is needed: requests in results/simulator/queue/<model>/<id>.json, results in
  results/simulator/out/<id>/, worker state in results/simulator/workers/<model>.json.
- Worker control: qsub / qdel of scripts/supek/simulator_worker.pbs.
- Scoring: the XES features of croer.decision.features and the pilot XES folds exported by
  scripts/pilot/export_xes_folds.py (a question of the pilot is scored by the model fitted
  without it, exactly as in the pilot analysis).
Generation settings are those of pilot-v2 (the generator always answers; XES decides).
"""

from __future__ import annotations

import json
import subprocess
import time
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np

from croer.decision.features import FEATURE_SETS, features
from croer.paths import PROJECT_ROOT, RESULTS_DIR

SIM = RESULTS_DIR / "simulator"
QUEUE, OUT, WORKERS = SIM / "queue", SIM / "out", SIM / "workers"
XES_MODELS = SIM / "xes_models.json"
EMB = RESULTS_DIR / "embeddings" / "bge-m3"
PBS_SCRIPT = PROJECT_ROOT / "scripts" / "supek" / "simulator_worker.pbs"
PROMPT_VERSION = "pilot-v2"
MAX_TOKENS = 512  # as pilot-v2
MAX_PASSAGES = 6  # Shapley needs 2^k sufficiency calls
COLS = FEATURE_SETS["M6"]


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)  # atomic on the same file system: the worker never reads half a file


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------- queue
def submit(model: str, question_id: str, as_of_date: str, passages: list[dict],
           label: str = "") -> str:
    rid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    _write(QUEUE / model / f"{rid}.json", {
        "id": rid, "model": model, "question_id": question_id, "as_of_date": as_of_date,
        "passages": passages, "label": label, "prompt_version": PROMPT_VERSION,
        "max_tokens": MAX_TOKENS, "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return rid


def status(rid: str, model: str) -> str:
    if (OUT / rid / "error.json").exists():
        return "error"
    if (OUT / rid / f"{model}.jsonl").exists() and (OUT / rid / "done.json").exists():
        return "done"
    if (QUEUE / model / f"{rid}.json").exists():
        return "queued"
    return "running" if (OUT / rid / "request.json").exists() else "unknown"


def result(rid: str, model: str) -> tuple[dict | None, dict | None]:
    """(context record, request) of a finished request."""
    req = _read(OUT / rid / "request.json")
    path = OUT / rid / f"{model}.jsonl"
    if not path.exists():
        return None, req
    recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    return next((r for r in recs if r["record"] == "context"), None), req


def error(rid: str) -> dict | None:
    return _read(OUT / rid / "error.json")


def history(limit: int = 30) -> list[dict]:
    reqs = [r for r in (_read(p / "request.json") for p in OUT.glob("*")) if r]
    return sorted(reqs, key=lambda r: r["id"], reverse=True)[:limit]


# ---------------------------------------------------------------- worker control
def worker_state(model: str) -> dict:
    """{'state': none|queued|starting|ready|busy|stopped, 'job_id': ...} from the state file
    and qstat (a job that is gone from qstat is not running, whatever its file says)."""
    s = _read(WORKERS / f"{model}.json") or {"state": "none"}
    jid = s.get("job_id")
    if jid and s.get("state") not in ("stopped", "none"):
        q = subprocess.run(["qstat", "-f", jid], check=False, capture_output=True, text=True)
        if q.returncode != 0:
            return {**s, "state": "stopped", "note": "job no longer in qstat"}
        if "job_state = Q" in q.stdout:
            return {**s, "state": "queued"}
    return s


def start_worker(model: str, walltime: str = "02:00:00") -> str:
    r = subprocess.run(["qsub", "-l", f"walltime={walltime}", "-v", f"MODEL={model}",
                        str(PBS_SCRIPT)], check=False, capture_output=True, text=True,
                       cwd=str(PROJECT_ROOT))
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    jid = r.stdout.strip()
    _write(WORKERS / f"{model}.json", {"state": "queued", "job_id": jid, "model": model,
                                       "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return jid


def stop_worker(model: str) -> None:
    (WORKERS / f"{model}.stop").parent.mkdir(parents=True, exist_ok=True)
    (WORKERS / f"{model}.stop").touch()
    s = _read(WORKERS / f"{model}.json") or {}
    if s.get("job_id"):
        subprocess.run(["qdel", s["job_id"]], check=False, capture_output=True, text=True)
    _write(WORKERS / f"{model}.json", {**s, "state": "stopped",
                                       "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})


# ---------------------------------------------------------------- scoring
@lru_cache(maxsize=1)
def _emb():
    pid = {x: i for i, x in enumerate(json.loads((EMB / "passage_ids.json").read_text()))}
    qid = {x: i for i, x in enumerate(json.loads((EMB / "question_ids.json").read_text()))}
    return pid, qid, np.load(EMB / "passages.npy", mmap_mode="r"), np.load(EMB / "questions.npy")


def relevance(question_id: str, passages: list[dict]) -> list[float]:
    """BGE-M3 cosine, as the pilot analysis; an edited passage uses its source's vector."""
    pid, qid, pe, qe = _emb()
    out = []
    for p in passages:
        src = p.get("edited_from") or p["passage_id"]
        out.append(float(np.asarray(pe[pid[src]]) @ qe[qid[question_id]]) if src in pid
                   else 0.0)
    return out


@lru_cache(maxsize=1)
def xes_models() -> dict:
    return json.loads(XES_MODELS.read_text())


def xes(model: str, question_id: str, z: dict) -> dict:
    """XES probability and per-feature contribution (coefficient x standardised value, in
    log-odds) from the fold that left this question out (pilot) or the all-question model."""
    M = xes_models()
    m = M["models"][model]
    p = m["folds"].get(question_id) or m["all"]
    x = np.array([np.nan if z.get(c) is None else z[c] for c in COLS], float)
    imputed = np.isnan(x)
    x = np.where(imputed, p["median"], x)
    zs = (x - np.array(p["mean"])) / np.array(p["scale"])
    contrib = zs * np.array(p["coef"])
    logit = float(contrib.sum() + p["intercept"])
    return {"prob": 1 / (1 + np.exp(-logit)), "logit": logit, "intercept": p["intercept"],
            "fold": "left-out" if question_id in m["folds"] else "all",
            "n_train": p["n_train"], "n_positive": p["n_positive"],
            "features": [{"name": c, "value": None if imputed[i] else float(x[i]),
                          "imputed": bool(imputed[i]), "std": float(zs[i]),
                          "coef": float(p["coef"][i]), "contribution": float(contrib[i])}
                         for i, c in enumerate(COLS)]}


def score(model: str, rec: dict, question_id: str, as_of_date: str,
          passages: list[dict]) -> dict:
    scen = {"passages": passages, "as_of_date": as_of_date}
    rel = relevance(question_id, passages)
    z = features(rec, scen, rel)
    return {"z": z, "relevance": rel, "xes": xes(model, question_id, z),
            "A2": z.get("s"), "A3": z.get("u_support"), "A4": z.get("u_mean_logprob")}


def same_context(a: list[dict], b: list[dict]) -> bool:
    key = lambda ps: [(p["passage_id"], p.get("text")) for p in ps]
    return key(a) == key(b)


# ---------------------------------------------------------------- judge (only on a click)
def judge_answer(question: dict, facts: list[dict], answer: str) -> dict:
    """Astra v3, the judge of record, with the same settings as scripts/pilot/judge_answers.py
    (reasoning medium; cached, so judging the same answer twice costs nothing)."""
    import re

    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    from croer.evaluation import judge as J

    chat = AzureChat(deployment="judge_astra")
    chat.policy = RetryPolicy(max_attempts=6, base_delay=5.0, max_delay=60.0)
    params = dict(J.PARAMS)
    params.pop("temperature", None)
    params["reasoning_effort"] = "medium"
    params["max_completion_tokens"] = 6000
    rec = chat.complete(J.judge_messages_v3(question, facts, answer), **params)
    text = message_text(rec)
    t = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    verdict = None
    for cand in (t, (re.search(r"\{.*\}", t, re.DOTALL) or [None])[0]):
        if cand:
            try:
                verdict = json.loads(cand)
                break
            except json.JSONDecodeError:
                pass
    cs = J.corpus_scores(verdict, facts)
    return {"verdict": verdict, "correct": cs["correct_corpus"],
            "wrong_claims": len((verdict or {}).get("krive_tvrdnje") or []),
            "cost_usd": (rec.get("usage") or {}).get("cost_usd"), "cached": rec.get("cached"),
            "model": chat.dep_cfg["model"], "prompt_version": J.PROMPT_VERSION_V3}

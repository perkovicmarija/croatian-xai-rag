"""Simulator plumbing (croer.simulator.core): file queue, XES arithmetic, context identity."""

from __future__ import annotations

import json
import math

import pytest

from croer.simulator import core as C


@pytest.fixture
def sim_dirs(tmp_path, monkeypatch):
    for name in ("QUEUE", "OUT", "WORKERS"):
        monkeypatch.setattr(C, name, tmp_path / name.lower())
    return tmp_path


def test_queue_roundtrip(sim_dirs):
    rid = C.submit("qwen", "npoo_ki:1.1", "2022-05-01", [{"passage_id": "a", "text": "x"}])
    assert C.status(rid, "qwen") == "queued"
    req = json.loads((C.QUEUE / "qwen" / f"{rid}.json").read_text())
    assert req["prompt_version"] == "pilot-v2" and req["max_tokens"] == 512
    # what the worker does
    (C.QUEUE / "qwen" / f"{rid}.json").unlink()
    C._write(C.OUT / rid / "request.json", req)
    assert C.status(rid, "qwen") == "running"
    (C.OUT / rid / "qwen.jsonl").write_text(json.dumps({"record": "B0"}) + "\n" + json.dumps(
        {"record": "context", "answer": "da"}) + "\n")
    C._write(C.OUT / rid / "done.json", {"seconds": 1})
    assert C.status(rid, "qwen") == "done"
    rec, r = C.result(rid, "qwen")
    assert rec["answer"] == "da" and r["id"] == rid
    assert [h["id"] for h in C.history()] == [rid]


def test_xes_matches_logistic_formula(monkeypatch):
    n = len(C.COLS)
    p = {"median": [0.0] * n, "mean": [1.0] * n, "scale": [2.0] * n, "coef": [0.5] * n,
         "intercept": -1.0, "n_train": 10, "n_positive": 3}
    monkeypatch.setattr(C, "xes_models", lambda: {"models": {"qwen": {"folds": {"q1": p},
                                                                      "all": p}}})
    z = {c: 3.0 for c in C.COLS}
    z[C.COLS[0]] = None  # imputed with the median 0
    out = C.xes("qwen", "q1", z)
    logit = -1.0 + 0.5 * ((0 - 1) / 2) + (n - 1) * 0.5 * ((3 - 1) / 2)
    assert out["prob"] == pytest.approx(1 / (1 + math.exp(-logit)))
    assert out["fold"] == "left-out" and out["features"][0]["imputed"]
    assert C.xes("qwen", "other", z)["fold"] == "all"


def test_same_context_needs_same_ids_and_texts():
    a = [{"passage_id": "p1", "text": "8 mjeseci"}]
    assert C.same_context(a, [dict(a[0])])
    assert not C.same_context(a, [{"passage_id": "p1", "text": "16 mjeseci"}])
    assert not C.same_context(a, [])

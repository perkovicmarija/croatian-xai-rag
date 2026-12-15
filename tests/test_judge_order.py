import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("judge_answers",
                                              ROOT / "scripts/pilot/judge_answers.py")
JA = importlib.util.module_from_spec(spec)
spec.loader.exec_module(JA)


def _items():
    out = []
    for q in ("a:1", "a:2", "a:3", "a:4"):
        for sc in ("S0", "B0"):
            for m in ("gemma", "qwen"):
                out.append((m, {"question_id": q, "scenario": sc, "scenario_id": f"{q}|{sc}"}))
    return out


def test_main_order_validation_first_then_train_by_question(tmp_path, monkeypatch):
    (tmp_path / "splits.json").write_text(json.dumps({"questions": {
        "a:1": "train", "a:2": "validation", "a:3": "train", "a:4": "train"}}))
    import croer.paths
    monkeypatch.setattr(croer.paths, "SPLITS_DIR", tmp_path)
    order = JA.main_order(_items())
    tiers = [("val" if r["question_id"] == "a:2" else "B0" if r["scenario"] == "B0" else "ctx")
             for _, r in order]
    assert tiers == ["val"] * 4 + ["ctx"] * 6 + ["B0"] * 6
    ctx = [(m, r["question_id"]) for m, r in order[4:10]]
    # every generator of a question together, so a budget stop cuts whole questions
    assert [q for _, q in ctx][::2] == [q for _, q in ctx][1::2]


def test_main_order_refuses_test(tmp_path, monkeypatch):
    (tmp_path / "splits.json").write_text(json.dumps({"questions": {
        "a:1": "test", "a:2": "validation", "a:3": "train", "a:4": "train"}}))
    import croer.paths
    monkeypatch.setattr(croer.paths, "SPLITS_DIR", tmp_path)
    with pytest.raises(SystemExit):
        JA.main_order(_items())

"""Amended answers: as_of_date is the date of the latest amendment and valid_doc_ids are computed
for that date (decision 19 Nov 2026). Checks the generated data/processed/eval.jsonl."""

import json

import pytest

from croer.data.eval_set import load_docs, valid_docs
from croer.paths import EVAL_PATH, PROCESSED_DIR

pytestmark = pytest.mark.skipif(not EVAL_PATH.exists(), reason="eval set not built")


def _eval():
    return [json.loads(x) for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()]


def test_as_of_date_is_latest_amendment():
    docs = load_docs(PROCESSED_DIR / "corpus_docs.jsonl")
    n = 0
    for q in _eval():
        am = q["answer_amendments"]
        if not am or q["withdrawn"] or not q["answer_date"]:
            assert q["as_of_date"] == q["answer_date"] or q["withdrawn"]
            continue
        if am[-1].get("date"):
            n += 1
            assert q["as_of_date"] == max(am[-1]["date"], q["answer_date"])
            assert q["as_of_date_source"] == "latest_amendment"
        else:
            assert q["as_of_date"] == q["answer_date"]
        assert q["valid_doc_ids"] == valid_docs(docs[q["call"]], q["as_of_date"])[0]
    assert n > 0


def test_ki_528_uses_second_amendment():
    q = next(x for x in _eval() if x["question_id"] == "npoo_ki:5.28")
    assert q["answer_date"] == "2022-05-04" and q["as_of_date"] == "2022-05-13"
    assert "npoo_ki_uzp_amend2" in q["valid_doc_ids"]
    assert not any("reconstructed" in d for d in q["valid_doc_ids"])

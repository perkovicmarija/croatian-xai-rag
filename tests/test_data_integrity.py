"""Checks on the real project data (data rules in docs/data_sources.md).

Tests on processed files are skipped until those files exist; once
data/processed/corpus.jsonl and eval.jsonl are created they run automatically.
"""

import json

import pytest

from croer.data import manifest
from croer.data.checks import (
    check_no_gold_answer_in_corpus,
    check_qa_answers_only_in_conflict_split,
    check_splits_disjoint,
    read_jsonl,
)
from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, EVAL_PATH, RAW_MANIFEST, SPLITS_DIR

SPLITS_PATH = SPLITS_DIR / "splits.json"
QUOTES_REVIEWED = ANNOTATIONS_DIR / "answer_quotes_reviewed.json"

needs_corpus = pytest.mark.skipif(not CORPUS_PATH.exists(), reason="corpus.jsonl not built yet")
needs_eval = pytest.mark.skipif(not EVAL_PATH.exists(), reason="eval.jsonl not built yet")


@pytest.mark.skipif(not RAW_MANIFEST.exists(), reason="raw manifest not created yet")
def test_raw_data_unchanged():
    """Files in data/raw/ must match the committed checksum manifest exactly.

    Raw PDFs are not in git (Marija downloads them by hand), so files listed in the
    manifest but absent from this checkout are skipped, not failed; changed files and
    files missing from the manifest always fail.
    """
    problems = manifest.diff(manifest.read_manifest(), manifest.scan())
    missing = [p for p in problems if p.startswith("missing: ")]
    hard = [p for p in problems if not p.startswith("missing: ")]
    assert not hard, "data/raw/ differs from manifest:\n" + "\n".join(hard)
    if missing:
        pytest.skip("raw files not placed yet:\n" + "\n".join(missing))


@needs_corpus
def test_no_official_answers_in_corpus():
    problems = check_qa_answers_only_in_conflict_split(read_jsonl(CORPUS_PATH))
    assert not problems, "\n".join(problems)


def _eval_items():
    """eval.jsonl in the shape the checks expect (qid, gold_answer, split, topic group)."""
    split = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    return [{**q, "qid": q["question_id"], "gold_answer": q["answer"],
             "split": split["questions"].get(q["question_id"]),
             "topic_id": split["question_groups"].get(q["question_id"])}
            for q in read_jsonl(EVAL_PATH)]


needs_split = pytest.mark.skipif(not SPLITS_PATH.exists(), reason="split not generated yet")


@needs_corpus
@needs_eval
@needs_split
def test_no_gold_answer_leakage():
    """Answers found verbatim in the corpus must be reviewed quotes of official text."""
    reviewed = json.loads(QUOTES_REVIEWED.read_text(encoding="utf-8"))["questions"]
    problems = check_no_gold_answer_in_corpus(read_jsonl(CORPUS_PATH), _eval_items())
    unreviewed = [p for p in problems if p.split(": gold_answer found in ")[0] not in reviewed]
    assert not unreviewed, "\n".join(unreviewed)


@needs_eval
@needs_split
def test_splits_are_disjoint():
    problems = check_splits_disjoint(_eval_items())
    assert not problems, "\n".join(problems)

"""Unit tests for the integrity checks, on small synthetic records."""

from croer.data.checks import (
    check_no_gold_answer_in_corpus,
    check_qa_answers_only_in_conflict_split,
    check_splits_disjoint,
)

ANSWER = (
    "Ispitivanje i certificiranje proizvoda ili procesa ne navodi se kao prihvatljiv "
    "trošak niti u jednoj kategoriji financiranja."
)


def test_qa_answer_in_regular_corpus_is_flagged():
    corpus = [
        {"doc_id": "uzp", "doc_type": "guidelines", "split": "corpus"},
        {"doc_id": "qa_old", "doc_type": "qa_answer", "split": "conflict_injection"},
        {"doc_id": "qa_leak", "doc_type": "qa_answer", "split": "corpus"},
    ]
    problems = check_qa_answers_only_in_conflict_split(corpus)
    assert len(problems) == 1 and "qa_leak" in problems[0]


def test_gold_answer_verbatim_in_corpus_is_flagged():
    corpus = [
        {"doc_id": "clean", "split": "corpus", "text": "Upute za prijavitelje ..."},
        {"doc_id": "leaky", "split": "corpus", "text": "Uvod.  " + ANSWER.upper() + " Kraj."},
        {"doc_id": "injected", "split": "conflict_injection", "text": ANSWER},
    ]
    eval_items = [{"qid": "ki_4.2", "gold_answer": ANSWER}]
    problems = check_no_gold_answer_in_corpus(corpus, eval_items)
    assert problems == ["ki_4.2: gold_answer found in leaky"]


def test_short_answers_are_not_checked_for_leakage():
    corpus = [{"doc_id": "d", "split": "corpus", "text": "Ne. Da."}]
    assert check_no_gold_answer_in_corpus(corpus, [{"qid": "q", "gold_answer": "Ne."}]) == []


def test_dev_test_overlap_is_flagged():
    items = [
        {
            "qid": "a",
            "question": "Pitanje A?",
            "split": "train",
            "source": {"doc": "P&O KI", "code": "13mrKpl7"},
        },
        {
            "qid": "b",
            "question": "Parafraza pitanja A?",
            "split": "test",
            "source": {"doc": "P&O KI", "code": "13mrKpl7"},
        },
        {"qid": "c", "question": "Pitanje C?", "split": "test"},
    ]
    problems = check_splits_disjoint(items)
    assert problems == ["source item in both train and test: P&O KI#13mrKpl7"]


def test_clean_split_passes():
    items = [
        {"qid": "a", "question": "A?", "split": "train"},
        {"qid": "b", "question": "B?", "split": "validation"},
        {"qid": "c", "question": "C?", "split": "test"},
    ]
    assert check_splits_disjoint(items) == []


def test_old_dev_split_name_is_rejected():
    assert check_splits_disjoint([{"qid": "a", "split": "dev"}]) == ["a: invalid split 'dev'"]

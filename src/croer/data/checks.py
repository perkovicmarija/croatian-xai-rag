"""Integrity checks for corpus.jsonl and eval.jsonl (data rules and schemas: docs/schemas.md).

Every check returns a list of human-readable violations; an empty list means OK.
The same functions are used by the test suite and can be called from pipelines.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable
from pathlib import Path
from typing import Any

Record = dict[str, Any]

# Only answers at least this long are checked for verbatim leakage; very short
# answers ("Da.", "Ne.") would match almost any document.
MIN_LEAK_CHARS = 40


def read_jsonl(path: Path) -> list[Record]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize(text: str) -> str:
    """Lowercase, NFC, collapse whitespace; used for substring comparisons."""
    text = unicodedata.normalize("NFC", text).lower()
    return re.sub(r"\s+", " ", text).strip()


def check_qa_answers_only_in_conflict_split(corpus: Iterable[Record]) -> list[str]:
    """Official Q&A answers may enter the corpus only as split == 'conflict_injection'."""
    return [
        f"{d.get('doc_id')}: doc_type=qa_answer but split={d.get('split')!r}"
        for d in corpus
        if d.get("doc_type") == "qa_answer" and d.get("split") != "conflict_injection"
    ]


def check_no_gold_answer_in_corpus(
    corpus: Iterable[Record], eval_items: Iterable[Record]
) -> list[str]:
    """No gold answer may appear verbatim in a regular ('corpus' split) document."""
    texts = [
        (d.get("doc_id"), normalize(d.get("text", "")))
        for d in corpus
        if d.get("split", "corpus") == "corpus"
    ]
    problems = []
    for q in eval_items:
        answer = normalize(q.get("gold_answer") or "")
        if len(answer) < MIN_LEAK_CHARS:
            continue
        for doc_id, text in texts:
            if answer in text:
                problems.append(f"{q.get('qid')}: gold_answer found in {doc_id}")
    return problems


SPLITS = ("train", "validation", "test")


def check_splits_disjoint(eval_items: Iterable[Record]) -> list[str]:
    """No two splits may share qids, questions, source items, dup_groups or topic_ids."""
    items = list(eval_items)
    problems = []
    for q in items:
        if q.get("split") not in SPLITS:
            problems.append(f"{q.get('qid')}: invalid split {q.get('split')!r}")

    def keys(split: str, key_fn) -> set:
        return {k for q in items if q.get("split") == split and (k := key_fn(q))}

    key_fns = {
        "qid": lambda q: q.get("qid"),
        "question": lambda q: normalize(q.get("question") or "") or None,
        "source item": lambda q: _source_key(q),
        "dup_group": lambda q: q.get("dup_group"),
        "topic_id": lambda q: q.get("topic_id"),
    }
    for name, fn in key_fns.items():
        for n, a in enumerate(SPLITS):
            for b in SPLITS[n + 1 :]:
                shared = keys(a, fn) & keys(b, fn)
                problems += [f"{name} in both {a} and {b}: {k}" for k in sorted(map(str, shared))]
    return problems


def _source_key(q: Record) -> str | None:
    """Paraphrases of the same official Q&A item must stay in the same split."""
    src = q.get("source") or {}
    if src.get("code"):
        return f"{src.get('doc')}#{src['code']}"
    return None

"""Duplicate and paraphrase detection for official Q&A questions.

Two signals, no heavy models:
* character-trigram Jaccard on normalized text: cheap pre-filter over all pairs;
* difflib SequenceMatcher ratio: computed only for pairs that pass the pre-filter.

Pairs with ratio >= AUTO_THRESHOLD are treated as the same question and share a
``dup_group``. Pairs between REVIEW_THRESHOLD and AUTO_THRESHOLD are written out
for manual review. Manual decisions live in data/annotations/qa_manual_fixes.jsonl
("link_duplicates" / "unlink_duplicates") and override the automatic grouping.

Splits are made per topic (``topic_id``, which always covers whole dup_groups), never
per question, so that a question and its repeat cannot end up in different splits.
"""

from __future__ import annotations

import csv
import difflib
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

AUTO_THRESHOLD = 0.90
REVIEW_THRESHOLD = 0.60
# Trigram-Jaccard pre-filter. On NPOO KI the lowest Jaccard among pairs with
# ratio >= 0.6 is 0.395; 0.35 finds the same 37 pairs as no pre-filter, 5x faster.
PREFILTER_JACCARD = 0.35

_GREETING_START = re.compile(r"^(poštovan[ia]|poštovanje|dobar dan|lijep pozdrav)\b\s*")
_GREETING_END = re.compile(r"\s*\b(s poštovanjem|lijep pozdrav|lp|hvala)\b.*$")


def normalize_question(text: str) -> str:
    """Lowercase, NFC, drop punctuation and leading/trailing greetings."""
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = _GREETING_START.sub("", text)
    return _GREETING_END.sub("", text).strip()


def _trigrams(text: str) -> set[str]:
    return {text[i : i + 3] for i in range(max(len(text) - 2, 1))}


@dataclass(frozen=True)
class SimilarPair:
    a: int  # index into the input list
    b: int
    ratio: float
    jaccard: float


def similar_pairs(texts: Sequence[str], min_ratio: float = REVIEW_THRESHOLD) -> list[SimilarPair]:
    """All pairs with SequenceMatcher ratio >= min_ratio (texts already normalized)."""
    grams = [_trigrams(t) for t in texts]
    out = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            inter = len(grams[i] & grams[j])
            jac = inter / (len(grams[i]) + len(grams[j]) - inter or 1)
            if jac < PREFILTER_JACCARD:
                continue
            sm = difflib.SequenceMatcher(None, texts[i], texts[j], autojunk=False)
            if sm.quick_ratio() < min_ratio:
                continue
            ratio = sm.ratio()
            if ratio >= min_ratio:
                out.append(SimilarPair(i, j, round(ratio, 4), round(jac, 4)))
    return sorted(out, key=lambda p: -p.ratio)


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def assign_groups(
    codes: Sequence[str],
    pairs: Iterable[SimilarPair],
    links: Iterable[Sequence[str]] = (),
    unlinks: Iterable[Sequence[str]] = (),
    auto_threshold: float = AUTO_THRESHOLD,
) -> list[str]:
    """Return a dup_group id per question ("dg_" + code of the first member).

    ``codes`` must be in document order; links/unlinks are lists of codes.
    """
    index = {c: i for i, c in enumerate(codes)}
    blocked = {frozenset(u) for u in unlinks}
    uf = _UnionFind(len(codes))
    for p in pairs:
        if p.ratio >= auto_threshold and frozenset((codes[p.a], codes[p.b])) not in blocked:
            uf.union(p.a, p.b)
    for group in links:
        members = [index[c] for c in group]
        for m in members[1:]:
            uf.union(members[0], m)
    return [f"dg_{codes[uf.find(i)]}" for i in range(len(codes))]


def write_review_csv(
    path: Path,
    pairs: Iterable[SimilarPair],
    item_nos: Sequence[str],
    codes: Sequence[str],
    groups: Sequence[str],
    questions: Sequence[str],
) -> int:
    """Write candidate pairs for manual review (UTF-8 with BOM so Excel shows č/ć/š)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(
            ["ratio", "trigram_jaccard", "same_group_now", "item_no_a", "code_a",
             "item_no_b", "code_b", "question_a", "question_b"]
        )  # fmt: skip
        for p in pairs:
            w.writerow(
                [p.ratio, p.jaccard, groups[p.a] == groups[p.b], item_nos[p.a], codes[p.a],
                 item_nos[p.b], codes[p.b], questions[p.a], questions[p.b]]
            )  # fmt: skip
            n += 1
    return n

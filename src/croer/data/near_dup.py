"""Near-duplicates of gold passages (decision 8 Dec 2026): passages that repeat a gold passage's
content elsewhere in the documentation, e.g. the same sentence in the UzP and its Glossary, the
same instruction ("do m+3") on every sheet of Obrazac 5, or a UzP rule repeated in the Annex 3
checklist. Removing only the gold passages would leave the evidence in the context, so scenarios
that must not contain the evidence (S1, and the fillers of S3/S4) drop these too.

A passage is a near-duplicate of a gold passage when
* it contains a near-identical sentence (token-set Jaccard >= SENT_JACCARD, sentence of at least
  MIN_SENT_TOKENS content tokens) of the gold passage, unless that sentence is boilerplate
  repeated in more than MAX_SENT_FREQ passages of the call (e.g. the parsed Glossary header); or
* its whole token set is near-identical to the gold passage's (Jaccard >= PASSAGE_JACCARD).
Deliberately conservative: removing an extra filler cannot make an insufficient context
sufficient, a missed duplicate can.
"""

from __future__ import annotations

import re
from collections import defaultdict
from functools import cached_property

from croer.retrieval.bm25 import tokenize

SENT_JACCARD = 0.8
PASSAGE_JACCARD = 0.8
MIN_SENT_TOKENS = 8
MAX_SENT_FREQ = 20
_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+|\s+[·•]\s+|\s+\|\s+")


def sentences(text: str) -> list[frozenset[str]]:
    out = []
    for s in _SPLIT.split(text or ""):
        toks = tokenize(s)
        if len(toks) >= MIN_SENT_TOKENS:
            out.append(frozenset(toks))
    return out


def jaccard(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


class NearDuplicates:
    def __init__(self, passages: dict[str, dict]):
        self.passages = passages

    @cached_property
    def sents(self) -> dict[str, list[frozenset[str]]]:
        return {pid: sentences(p.get("text", "")) for pid, p in self.passages.items()}

    @cached_property
    def tokens(self) -> dict[str, frozenset[str]]:
        return {pid: frozenset(tokenize(p.get("text", ""))) for pid, p in self.passages.items()}

    @cached_property
    def _index(self) -> dict[str, set[str]]:
        inv: dict[str, set[str]] = defaultdict(set)
        for pid, ss in self.sents.items():
            for s in ss:
                for t in s:
                    inv[t].add(pid)
        return inv

    def has_sentence(self, pid: str, s: frozenset) -> bool:
        return any(jaccard(s, t) >= SENT_JACCARD for t in self.sents.get(pid, ()))

    def frequency(self, s: frozenset, call: str | None) -> int:
        """Passages of the call containing a near-identical sentence (candidates share the
        sentence's rarest tokens)."""
        toks = sorted(s, key=lambda t: len(self._index[t]))[:3]
        cand = set.intersection(*(self._index[t] for t in toks)) if toks else set()
        return sum(1 for pid in cand if (call is None or self.passages[pid].get("call") == call)
                   and self.has_sentence(pid, s))

    def of(self, gold: list[str], pool: list[str]) -> dict[str, list[str]]:
        """{pool passage: [gold passages it duplicates]} for the pool passages that are
        near-duplicates of any gold passage."""
        gs = []
        for g in gold:
            call = self.passages[g].get("call")
            gs += [(g, s) for s in self.sents.get(g, []) if self.frequency(s, call) <= MAX_SENT_FREQ]
        out: dict[str, list[str]] = {}
        for pid in pool:
            if pid in gold:
                continue
            why = {g for g, s in gs if self.has_sentence(pid, s)}
            why |= {g for g in gold if jaccard(self.tokens[pid], self.tokens[g]) >= PASSAGE_JACCARD}
            if why:
                out[pid] = sorted(why)
        return out

"""Okapi BM25 over a small passage subset (no external package; Croatian without lemmatisation)."""

from __future__ import annotations

import math
import re
from collections import Counter

TOKEN = re.compile(r"\w+", re.UNICODE)
STOP = {"i", "u", "na", "je", "se", "za", "od", "da", "s", "su", "o", "a", "li", "ili", "do",
        "koji", "koja", "koje", "što", "te", "to", "po", "pri", "kao", "ne", "biti", "će",
        "poštovani", "molim", "hvala", "lijep", "pozdrav"}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.casefold()) if len(t) > 1 and t not in STOP]


def bm25_scores(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    return bm25_scores_tokens(tokenize(query), [tokenize(d) for d in docs], k1, b)


def bm25_scores_tokens(q: list[str], toks: list[list[str]], k1: float = 1.5,
                       b: float = 0.75) -> list[float]:
    """BM25 of one tokenised query against tokenised documents (IDF over these documents)."""
    n = len(toks)
    avg = sum(len(t) for t in toks) / max(n, 1)
    df = Counter(w for t in toks for w in set(t))
    scores = []
    for t in toks:
        tf = Counter(t)
        s = 0.0
        for w in q:
            if w not in tf:
                continue
            idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
            s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / max(avg, 1)))
        scores.append(s)
    return scores

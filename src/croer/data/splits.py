"""Train/validation/test split by group (configs/experiments.yaml, ``splits``).

Whole topics (``topic_id`` by default) are assigned to one split, so a question, its
repeats and questions about the same rule or correction never end up in different
splits. All scenarios S0-S5 of a question inherit the question's split. Groups are
stratified by a key (e.g. category) and shuffled with a fixed seed for reproducibility.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from typing import Any

Record = dict[str, Any]

DEFAULT_FRACTIONS: dict[str, float] = {"train": 0.6, "validation": 0.2, "test": 0.2}


def split_by_group(
    items: Sequence[Record],
    fractions: Mapping[str, float] = DEFAULT_FRACTIONS,
    seed: int = 42,
    group_key: str = "topic_id",
    stratify: Callable[[Record], str] | None = None,
) -> dict[str, str]:
    """Return {group_id: split_name}.

    Within each stratum, groups are shuffled and filled greedily: each group goes to the
    split whose share of *questions* is furthest below its target fraction. A group's
    stratum is the stratum of its first member. Fractions must sum to 1.
    """
    if not fractions or any(f <= 0 for f in fractions.values()):
        raise ValueError("fractions must be positive")
    if abs(sum(fractions.values()) - 1.0) > 1e-9:
        raise ValueError("fractions must sum to 1")
    members: dict[str, list[Record]] = defaultdict(list)
    for it in items:
        if not it.get(group_key):
            raise ValueError(f"item without {group_key}: {it.get('qid') or it.get('code')}")
        members[it[group_key]].append(it)

    strata: dict[str, list[str]] = defaultdict(list)
    for gid, ms in members.items():
        strata[stratify(ms[0]) if stratify else ""].append(gid)

    names = list(fractions)
    rng = random.Random(seed)
    assignment: dict[str, str] = {}
    for stratum in sorted(strata):
        gids = sorted(strata[stratum])
        rng.shuffle(gids)
        counts = dict.fromkeys(names, 0)
        for gid in gids:
            total = sum(counts.values()) + len(members[gid])
            # largest deficit against the target after adding this group; ties keep order
            target = max(names, key=lambda s: fractions[s] * total - counts[s])
            assignment[gid] = target
            counts[target] += len(members[gid])
    return assignment

"""The frozen split: never regenerated, no topic in two splits."""

import json
from collections import defaultdict

import pytest

from croer.data import make_splits
from croer.paths import SPLITS_DIR

SPLITS = SPLITS_DIR / "splits.json"


def test_generator_refuses_to_overwrite(tmp_path):
    out = tmp_path / "splits.json"
    out.write_text("{}")
    with pytest.raises(SystemExit):
        make_splits.main(["--out", str(out)])


@pytest.mark.skipif(not SPLITS.exists(), reason="split not generated")
def test_no_group_in_two_splits():
    s = json.loads(SPLITS.read_text(encoding="utf-8"))
    by = defaultdict(set)
    for qid, grp in s["question_groups"].items():
        by[grp].add(s["questions"][qid])
    assert all(len(v) == 1 for v in by.values())
    assert set(s["questions"].values()) == {"train", "validation", "test"}


@pytest.mark.skipif(not SPLITS.exists(), reason="split not generated")
def test_semantic_pairs_in_test():
    """Manual change of 19 Nov 2026: 5 near-duplicate T2022/T2024 pairs, both in test."""
    s = json.loads(SPLITS.read_text(encoding="utf-8"))
    change = [c for c in s.get("manual_changes", [])
              if c["id"] == "2026-11-19-semantic-pairs-to-test"]
    assert len(change) == 1 and len(change[0]["pairs"]) == 5
    for p in change[0]["pairs"]:
        assert s["questions"][p["q2022"]] == s["questions"][p["q2024"]] == "test"
        assert s["question_groups"][p["q2022"]] == s["question_groups"][p["q2024"]]

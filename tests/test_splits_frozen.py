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

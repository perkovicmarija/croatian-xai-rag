"""Manual table fixes in data/annotations/table_fixes/ are complete and point to known PDFs."""

import json

import pytest

from croer.data.manifest import read_manifest
from croer.paths import ANNOTATIONS_DIR

FIXES = sorted((ANNOTATIONS_DIR / "table_fixes").glob("*.json"))
REQUIRED = {"fix_id", "doc_id", "source_file", "sha256", "page", "table_bbox", "header_rows", "method",
            "verified_by", "cells"}


@pytest.mark.parametrize("path", FIXES, ids=[p.stem for p in FIXES])
def test_table_fix_is_complete(path):
    fix = json.loads(path.read_text(encoding="utf-8"))
    assert REQUIRED <= fix.keys()
    assert fix["fix_id"] == path.stem
    assert fix["method"] == "prepisano sa slike"
    manifest = {e.path: e.sha256 for e in read_manifest()}
    assert manifest[fix["source_file"]] == fix["sha256"]
    occupied = set()
    for c in fix["cells"]:
        for r in range(c["row"], c["row"] + c["row_span"]):
            for k in range(c["col"], c["col"] + c["col_span"]):
                assert (r, k) not in occupied, f"overlapping cells at {(r, k)}"
                occupied.add((r, k))

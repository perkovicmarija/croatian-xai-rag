"""Draft a manual table fix from the page itself (helper for data/annotations/table_fixes/).

The draft is a starting point for a manual fix, never applied as it is: rows and columns come from
the ruled lines drawn in the PDF (cells merged where no separating line is drawn), cell text from
the PDF text layer inside each cell box (exact characters, struck text included; the pipeline
marks struck and highlighted text again from the page). The draft is then compared with the page
image (source.png) and corrected by hand before it is copied to data/annotations/table_fixes/.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/table_fix_draft.py \
        npoo_ki npoo_ki_annex5_amend2 7 [--table 0]

Output: data/interim/table_fix_drafts/<doc_id>_p<page>_t<k>.json and .md (rendered table).
"""

from __future__ import annotations

import argparse
import hashlib
import json

import pymupdf

from croer.ingestion import pdf_layout as L
from croer.paths import DATA_DIR, PROCESSED_DIR, RAW_DIR

OUT = DATA_DIR / "interim" / "table_fix_drafts"
COVER = 0.5  # share of a grid edge a drawn line must cover to separate two cells


def _covers(segs, lo, hi) -> float:
    return L._merged_length([(max(a, lo), min(b, hi)) for a, b in segs if b > lo and a < hi]) / \
        max(hi - lo, 0.1)


def draft(call: str, doc_id: str, page_no: int, k: int = 0) -> dict:
    blocks = [json.loads(x) for x in (PROCESSED_DIR / call / "layout" / doc_id / "blocks.jsonl")
              .read_text(encoding="utf-8").splitlines()]
    tables = [b for b in blocks if b["type"] == "table" and b["page"] == page_no]
    tb = tables[k]
    pdf = RAW_DIR / tb["source_file"]
    page = pymupdf.open(pdf)[page_no - 1]
    chars = L.page_chars(page)
    thin, yellow = L.page_segments(page)
    L.mark_chars(chars, thin, yellow)
    x0, y0, x1, y1 = tb["bbox"]
    pad = 4.0
    inside = [s for s in thin if s.x0 >= x0 - pad and s.x1 <= x1 + pad and s.y0 >= y0 - pad
              and s.y1 <= y1 + pad and not s.strike]
    hs = [s for s in inside if s.horizontal and s.x1 - s.x0 >= min(L.RULE_MIN_LENGTH,
                                                                   0.2 * (x1 - x0))
          and not L.is_underline(s, chars)]
    vs = [s for s in inside if s.vertical]
    ys = L._cluster([(s.y0 + s.y1) / 2 for s in hs])
    xs = L._cluster([(s.x0 + s.x1) / 2 for s in vs])
    body = [c for c in L.chars_in(chars, (x0, y0, x1, y1), pad=0) if not c.c.isspace()]
    # a table crossing a page has no drawn top/bottom line: use the table box there
    if body and ys and min(c.cy for c in body) < ys[0]:
        ys = [y0] + ys
    if body and ys and max(c.cy for c in body) > ys[-1]:
        ys = ys + [y1]
    if body and xs and min(c.cx for c in body) < xs[0]:
        xs = [x0] + xs
    if body and xs and max(c.cx for c in body) > xs[-1]:
        xs = xs + [x1]
    nr, nc = len(ys) - 1, len(xs) - 1
    tol = L.RULE_CLUSTER_TOL + 1

    def vsep(i, j):  # line between (i, j) and (i, j+1)
        segs = [(s.y0, s.y1) for s in vs if abs((s.x0 + s.x1) / 2 - xs[j + 1]) <= tol]
        return _covers(segs, ys[i], ys[i + 1]) >= COVER

    # separators: every thin line counts, also short ones (a narrow "Br." column)
    hs_all = [s for s in inside if s.horizontal and not L.is_underline(s, chars)]

    def hsep(i, j):  # line between (i, j) and (i+1, j)
        segs = [(s.x0, s.x1) for s in hs_all if abs((s.y0 + s.y1) / 2 - ys[i + 1]) <= tol]
        return _covers(segs, xs[j], xs[j + 1]) >= COVER

    # rectangular cells only: horizontal runs inside a row (no vertical line between), then
    # identical runs of consecutive rows merged where no line separates them anywhere
    runs = []
    for i in range(nr):
        j = 0
        while j < nc:
            j1 = j
            while j1 + 1 < nc and not vsep(i, j1):
                j1 += 1
            runs.append([i, i, j, j1])
            j = j1 + 1
    merged_runs = []
    for r in runs:
        prev = next((m for m in merged_runs if m[1] == r[0] - 1 and m[2] == r[2]
                     and m[3] == r[3]), None)
        if prev is not None and not any(hsep(prev[1], j) for j in range(r[2], r[3] + 1)):
            prev[1] = r[0]
        else:
            merged_runs.append(r)
    cells = []
    for r0, r1, c0, c1 in merged_runs:
        box = (xs[c0], ys[r0], xs[c1 + 1], ys[r1 + 1])
        text = L.text_layer_lines(L.chars_in(chars, box, pad=0))
        cells.append({"row": r0, "col": c0, "row_span": r1 - r0 + 1, "col_span": c1 - c0 + 1,
                      "text": text, "box": [round(v, 1) for v in box]})
    cells.sort(key=lambda c: (c["row"], c["col"]))
    return {
        "fix_id": f"{doc_id}_p{page_no}_t{k}",
        "doc_id": doc_id,
        "source_file": tb["source_file"],
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "page": page_no,
        "table_index_on_page": k,
        "table_bbox": tb["bbox"],
        "method": "prepisano sa slike",
        "method_detail": "draft: rows and columns from the ruled lines of the PDF, cell text "
                         "from the PDF text layer inside each cell box; checked against the page "
                         "image and corrected by hand",
        "verified_by": "",
        "cells": cells,
        "notes": "",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("call")
    ap.add_argument("doc_id")
    ap.add_argument("page", type=int)
    ap.add_argument("--table", type=int, default=0)
    a = ap.parse_args()
    d = draft(a.call, a.doc_id, a.page, a.table)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{d['fix_id']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    md = L.render_table([{**c, "raw_text": c["text"]} for c in d["cells"]], "raw_text")
    (OUT / f"{d['fix_id']}.md").write_text(md + "\n", encoding="utf-8")
    nr = max(c["row"] + c["row_span"] for c in d["cells"])
    nc = max(c["col"] + c["col_span"] for c in d["cells"])
    print(d["fix_id"], f"{nr}x{nc}", len(d["cells"]), "cells")


if __name__ == "__main__":
    main()

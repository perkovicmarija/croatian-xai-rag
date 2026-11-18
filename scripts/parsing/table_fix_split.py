"""Manual correction of a table-fix draft: split a cell that spans two rows into two cells at the
line where `marker` starts (used where a separating line was not detected).

    PYTHONPATH=src ... scripts/parsing/table_fix_split.py <draft.json> <row> <col> "<marker text>"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

from croer.ingestion import pdf_layout as L
from croer.paths import RAW_DIR


def split(path: Path, row: int, col: int, marker: str) -> None:
    d = json.loads(path.read_text(encoding="utf-8"))
    cell = next(c for c in d["cells"] if c["row"] == row and c["col"] == col)
    if cell["row_span"] < 2 or marker not in cell["text"].replace("\n", " "):
        sys.exit(f"cannot split r{row} c{col}: span {cell['row_span']}, marker found: "
                 f"{marker in cell['text'].replace(chr(10), ' ')}")
    page = pymupdf.open(RAW_DIR / d["source_file"])[d["page"] - 1]
    x0, y0, x1, y1 = cell["box"]
    hit = [r for r in page.search_for(marker.split()[0]) if x0 - 2 <= r.x0 <= x1
           and y0 <= r.y0 <= y1]
    first_word_hits = [r for r in hit if marker in page.get_textbox(
        pymupdf.Rect(r.x0 - 1, r.y0 - 1, x1, r.y1 + 30)).replace("\n", " ")]
    y_split = (first_word_hits or hit)[0].y0 - 1
    chars = L.page_chars(page)
    top = (x0, y0, x1, y_split)
    bottom = (x0, y_split, x1, y1)
    cell.update({"row_span": 1, "box": [round(v, 1) for v in top],
                 "text": L.text_layer_lines(L.chars_in(chars, top, pad=0))})
    d["cells"].append({"row": row + 1, "col": col, "row_span": 1, "col_span": cell["col_span"],
                       "text": L.text_layer_lines(L.chars_in(chars, bottom, pad=0)),
                       "box": [round(v, 1) for v in bottom]})
    d["cells"].sort(key=lambda c: (c["row"], c["col"]))
    note = (f"manual: split r{row} c{col} into two rows at \"{marker}\" (separating line not "
            f"detected; checked against the page image)")
    d["notes"] = (d["notes"] + "; " if d["notes"] else "") + note
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(note)


if __name__ == "__main__":
    split(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])

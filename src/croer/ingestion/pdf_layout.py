"""Layout parser for call PDFs: Docling for text, structure and tables; PyMuPDF for amendment
markup; Azure Document Intelligence only as a fallback for tables that fail an automatic check.

Decision 2026-11-18 (docs/decisions.md). Pipeline per PDF:

1. Docling (CPU job, ``scripts/parsing/run_docling.py``) writes the document JSON.
2. PyMuPDF reads every character with its box and marks it
   * **struck**: a thin horizontal segment (filled rectangle or line) crosses the middle of the
     letter height (between 0.1 and 0.5 of the font size above the baseline), covers at least half
     of the character's width, and at least ``STRIKE_MIN_COVERAGE`` of the segment's length lies
     over characters. The last rule rejects separator lines that merely cross text, such as the
     footnote line on page 4 of the Tranzicija 2024 Prilog 3 (2nd amendment), which runs far past
     the end of the text;
   * **highlighted**: the character centre lies inside a yellow filled rectangle.
3. Each Docling text block and table cell is aligned with the PyMuPDF characters inside its box
   (difflib on whitespace-free, normalised strings) and the marks are carried over. The valid
   text (``text``) drops struck runs and keeps highlighted ones; the struck runs go to
   ``deleted_text``, the highlighted runs to ``added_text``. ``raw_text`` is Docling's text.
4. Heading levels come from the chapter numbering ("5.2.1." -> 3), not from the font.
   Unnumbered headings get the level below the last numbered heading (``level_source``).
5. Table check: the ruling lines of the PDF give a grid; the number of non-empty grid rows and
   columns must equal Docling's, and Docling's cells must contain at least
   ``TABLE_MIN_WORD_RECALL`` of the words inside the table box. A table that fails is taken from
   Azure DI (prebuilt-layout, same page, cached) when Azure's table passes the same check; the
   record says which source was used, and every fallback is logged.

Run (login node, dev venv; Azure misses are fetched through the container):
    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python -m croer.ingestion.pdf_layout \
        --docling-json <docling.json> --pdf <file.pdf> --out-dir <dir>
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import itertools
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from croer.paths import ANNOTATIONS_DIR, PROJECT_ROOT, RAW_DIR

STRIKE_MAX_THICKNESS = 2.5  # pt; strike rules seen: 0.6 pt; footnote separator 1.5 pt
STRIKE_BAND = (0.10, 0.50)  # (baseline - y) / font size
STRIKE_MIN_COVERAGE = 0.80  # share of the segment's length that lies over characters
STRIKE_MIN_CHAR_OVERLAP = 0.5
STRIKE_MAX_WORD_GAP = 1.5
STRIKE_MAX_TAIL = 1.5
TEXT_LAYER_GAP = 0.12  # x font size: a wider gap between two letters is a word space
TEXT_LAYER_GAP_WITH_SPACES = 0.6  # lines that carry space characters: only tab-like gaps  # x font size; a strike may run this far past the struck text  # x font size; larger gaps are not word spaces  # share of a character's width the segment must cover
YELLOW_TOL = 0.15
RULE_MAX_THICKNESS = 2.5
RULE_CLUSTER_TOL = 2.0
UNDERLINE_MIN_COVERAGE = 0.7
RULE_MIN_LENGTH = 40.0  # pt; shorter horizontal segments are not row rules
TABLE_MIN_WORD_RECALL = 0.95
TABLE_MIN_CELL_ORDER = 0.97  # min share of a cell's characters aligned in PDF order
ORDER_MIN_CHARS = 20
CONTINUATION_MIN_BOTTOM = 0.75  # share of page height the previous table must reach
ORDER_MIN_MISSING = 3  # characters; fewer missing (clipped first letters) is not a disorder
CELL_PAD = 4.0  # pt around a cell box; Docling cell boxes can clip the first letter of a line
DROP_LABELS = {"page_header", "page_footer"}

NORMALISE = str.maketrans({
    "\u2013": "-", "\u2014": "-", "\u2010": "-", "\u2011": "-", "\u2019": "'", "\u2018": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00a0": " ", "\u2022": "\u00b7",
    "\uf0b7": "\u00b7",  # Symbol-font bullet
})


# ------------------------------------------------------------------ PyMuPDF characters


@dataclass
class Char:
    c: str
    x0: float
    y0: float
    x1: float
    y1: float
    baseline: float
    size: float
    struck: bool = False
    highlighted: bool = False

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Seg:
    x0: float
    x1: float
    y0: float
    y1: float
    strike: bool = False  # accepted as a strike line: not a table rule

    @property
    def horizontal(self) -> bool:
        return (self.y1 - self.y0) <= RULE_MAX_THICKNESS and (self.x1 - self.x0) > 2

    @property
    def vertical(self) -> bool:
        return (self.x1 - self.x0) <= RULE_MAX_THICKNESS and (self.y1 - self.y0) > 2


def page_chars(page: Any) -> list[Char]:
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for line in b.get("lines", []):
            for s in line["spans"]:
                for c in s["chars"]:
                    x0, y0, x1, y1 = c["bbox"]
                    out.append(Char(c["c"], x0, y0, x1, y1, c["origin"][1], s["size"]))
    return out


def page_segments(page: Any) -> tuple[list[Seg], list[Seg]]:
    """Thin segments (strike/rule candidates) and yellow filled rectangles."""
    thin, yellow = [], []
    for d in page.get_drawings():
        fill = d.get("fill")
        is_yellow = fill is not None and len(fill) >= 3 and fill[0] > 1 - YELLOW_TOL and \
            fill[1] > 1 - YELLOW_TOL - 0.1 and fill[2] < 0.4
        for it in d["items"]:
            if it[0] == "re":
                r = it[1]
                seg = Seg(r.x0, r.x1, r.y0, r.y1)
                if is_yellow and r.width > 2 and r.height > 2:
                    yellow.append(seg)
                elif seg.horizontal or seg.vertical:
                    thin.append(seg)
            elif it[0] == "l":
                a, b = it[1], it[2]
                w = (d.get("width") or 1.0) / 2
                thin.append(Seg(min(a.x, b.x), max(a.x, b.x), min(a.y, b.y) - w,
                                max(a.y, b.y) + w))
    return thin, yellow


def _merged_length(intervals: list[tuple[float, float]]) -> float:
    total, cur = 0.0, None
    for a, b in sorted(intervals):
        if cur is None or a > cur[1]:
            if cur:
                total += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    return total + (cur[1] - cur[0] if cur else 0.0)


def mark_chars(chars: list[Char], thin: list[Seg], yellow: list[Seg]) -> list[dict]:
    """Set struck/highlighted flags; return the accepted strike segments (for the record)."""
    accepted = []
    for s in (s for s in thin if s.horizontal):
        ymid = (s.y0 + s.y1) / 2
        hits = []
        for ch in chars:
            if ch.c.isspace() or ch.size <= 0:
                continue
            overlap = min(ch.x1, s.x1) - max(ch.x0, s.x0)
            if overlap <= 0 or overlap < STRIKE_MIN_CHAR_OVERLAP * max(ch.x1 - ch.x0, 0.1):
                continue
            rel = (ch.baseline - ymid) / ch.size
            if STRIKE_BAND[0] <= rel <= STRIKE_BAND[1]:
                hits.append(ch)
        if not hits:
            continue
        spans = [(max(c.x0, s.x0), min(c.x1, s.x1)) for c in hits]
        # word gaps between struck characters of one line count as covered: justified text
        # has wide spaces that are not drawn as characters
        line = sorted(hits, key=lambda c: c.x0)
        spans += [(a.x1, b.x0) for a, b in itertools.pairwise(line)
                  if abs(a.baseline - b.baseline) < 0.5 * a.size
                  and 0 < b.x0 - a.x1 <= STRIKE_MAX_WORD_GAP * a.size]
        covered = _merged_length(spans)
        # a strike usually runs a little past the struck text (over the following space or
        # tab: "15.", "od " in Tranzicija 2022 UzP amend1 p. 47); that tail does not count
        size = sorted(c.size for c in hits)[len(hits) // 2]
        tail = (s.x1 - s.x0) - (max(c.x1 for c in hits) - min(c.x0 for c in hits))
        allowance = min(max(tail, 0.0), STRIKE_MAX_TAIL * size)
        coverage = covered / max(s.x1 - s.x0 - allowance, 0.1)
        if coverage < STRIKE_MIN_COVERAGE:
            continue
        for ch in hits:
            ch.struck = True
        s.strike = True
        accepted.append({"x0": round(s.x0, 1), "x1": round(s.x1, 1), "y": round(ymid, 1),
                         "coverage": round(coverage, 2),
                         "text": "".join(c.c for c in hits)})
    for ch in chars:
        if any(y.x0 <= ch.cx <= y.x1 and y.y0 <= ch.cy <= y.y1 for y in yellow):
            ch.highlighted = True
    return accepted


def chars_text(chars: list[Char], gap: float = 0.25) -> str:
    """Join characters, adding a space at gaps (> gap x font size) and line changes."""
    gap_ratio = gap
    out, prev = [], None
    for c in chars:
        if prev is not None and not c.c.isspace() and not prev.c.isspace():
            new_line = abs(c.baseline - prev.baseline) > 0.5 * max(c.size, 1)
            gap = c.x0 - prev.x1 > gap_ratio * max(c.size, 1) or c.x1 < prev.x0
            if new_line or gap:
                out.append(" ")
        out.append(c.c)
        prev = c
    return "".join(out)


def chars_in(chars: list[Char], box: tuple[float, float, float, float], pad: float = 1.0):
    x0, y0, x1, y1 = box
    return [c for c in chars if x0 - pad <= c.cx <= x1 + pad and y0 - pad <= c.cy <= y1 + pad]


# ------------------------------------------------------------------ markup transfer


@dataclass
class Marked:
    text: str  # valid text: struck runs removed
    raw_text: str
    deleted_text: list[str] = field(default_factory=list)
    added_text: list[str] = field(default_factory=list)
    match_ratio: float = 0.0
    review: str = ""  # raw text with ~~deleted~~ and <mark>added</mark>, for manual checks


def _norm(s: str) -> str:
    return s.translate(NORMALISE)


def transfer_marks(text: str, chars: list[Char]) -> Marked:
    """Carry PyMuPDF flags over to `text` and build the valid text."""
    src = [c for c in chars if not c.c.isspace()]
    src_s = "".join(_norm(c.c) for c in src)
    tgt_idx = [i for i, ch in enumerate(text) if not ch.isspace()]
    tgt_s = "".join(_norm(text[i]) for i in tgt_idx)
    struck = [False] * len(text)
    hl = [False] * len(text)
    matched = 0
    hit = [False] * len(text)  # character found in the PDF text layer
    if src_s and tgt_s:
        sm = difflib.SequenceMatcher(None, src_s, tgt_s, autojunk=False)
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                ti = tgt_idx[b + k]
                struck[ti] = src[a + k].struck
                hl[ti] = src[a + k].highlighted
                hit[ti] = True
            matched += size
    ratio = matched / len(tgt_s) if tgt_s else 1.0
    # spaces take the flag when both neighbouring non-space characters have it
    for flags in (struck, hl):
        for i, ch in enumerate(text):
            if ch.isspace():
                left = next((flags[j] for j in range(i - 1, -1, -1) if not text[j].isspace()),
                            False)
                right = next((flags[j] for j in range(i + 1, len(text))
                              if not text[j].isspace()), False)
                flags[i] = left and right
    # a hyphen that is not in the PDF text layer and touches a struck run is a strike line
    # read as a character (seen in Azure output: "2023-godini", "u-2023.")
    for i, ch in enumerate(text):
        if ch in "-\u2013" and not hit[i]:
            near = [j for j in (i - 1, i + 1, i - 2, i + 2) if 0 <= j < len(text)]
            if any(struck[j] and not text[j].isspace() for j in near):
                struck[i] = True
    runs = _runs(text, struck)
    added = [text[a:b].strip() for a, b in _runs(text, [h and not s for h, s in zip(hl, struck)])]
    clean, review, pos = [], [], 0
    for a, b in runs:
        clean.append(text[pos:a])
        review.append(_mark_added(text, pos, a, hl))
        review.append(f"~~{text[a:b].strip()}~~ ")
        pos = b
    clean.append(text[pos:])
    review.append(_mark_added(text, pos, len(text), hl))
    return Marked(text=fix_line_break_hyphen(_join(clean)), raw_text=text,
                  deleted_text=[text[a:b].strip() for a, b in runs],
                  added_text=[a for a in added if a], match_ratio=round(ratio, 3),
                  review=re.sub(r"[ \t]+", " ", "".join(review)).strip())


def _runs(text: str, flags: list[bool]) -> list[tuple[int, int]]:
    out, start = [], None
    for i, f in enumerate(flags):
        if f and start is None and not text[i].isspace():
            start = i
        elif not f and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(text)))
    return out


def _mark_added(text: str, a: int, b: int, hl: list[bool]) -> str:
    out, i = [], a
    for ra, rb in _runs(text[a:b], hl[a:b]):
        out.append(text[i:a + ra])
        out.append(f"<mark>{text[a + ra:a + rb]}</mark>")
        i = a + rb
    out.append(text[i:b])
    return "".join(out)


LINE_BREAK_HYPHEN_RE = re.compile(r"(?<![\w.,])([A-Za-z]|\d+)([-+]) (\d+)(?![\w,])")


def fix_line_break_hyphen(text: str) -> str:
    """'n- 1' -> 'n-1', 'm+ 2' -> 'm+2' (a line break after the sign). Only the form
    letter-or-number, sign, number; '2023- godini' or '5 - 9,99 %' are left alone."""
    return LINE_BREAK_HYPHEN_RE.sub(r"\1\2\3", text)


def _join(parts: list[str]) -> str:
    out = ""
    for p in parts:
        if not out:
            out = p
        elif not p.strip():
            out = out.rstrip() + " "
        elif p.lstrip()[:1] in ".,;:)?!" or out.rstrip()[-1:] in "(":
            out = out.rstrip() + p.lstrip()
        else:
            out = out.rstrip() + " " + p.lstrip()
    return re.sub(r"[ \t]+", " ", out).strip()


# ------------------------------------------------------------------ headings

NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?(?=\s|$)")
LETTER_RE = re.compile(r"^\s*([A-ZČĆĐŠŽ]|[a-zčćđšž])\)\s")
ARTICLE_RE = re.compile(r"^\s*Članak\s+(\d+[a-z]?)\.?\s*$", re.IGNORECASE)
# running page headers/footers that Docling sometimes labels as headings or text
RUNNING_RE = re.compile(r"^\s*(\d+\.\s*izmjena\s+poziva|stranica\s+\d+\s+od\s+\d+|\d+)\s*$",
                        re.IGNORECASE)


def heading_level(text: str, last_numbered: int | None) -> tuple[int, str | None, str]:
    """(level, numbering, source) from chapter numbering such as '5.2.1.'.

    Numbered headings: level = number of components. "Članak N." (contracts, general terms):
    one level below the last numbered heading, or 2 when there is none (chapters there are
    unnumbered titles). Lettered ("A)") and unnumbered headings: one level below the last
    numbered heading (1 when there is none).
    """
    m = ARTICLE_RE.match(text)
    if m:
        return (last_numbered or 1) + 1, f"Članak {m.group(1)}", "article"
    m = NUM_RE.match(text)
    if m:
        num = m.group(1)
        return num.count(".") + 1, num, "numbering"
    m = LETTER_RE.match(text)
    if m:
        return (last_numbered or 0) + 1, m.group(1) + ")", "letter_below_numbered"
    return (last_numbered or 0) + 1, None, "unnumbered_below_numbered"


def _toc_key(text: str) -> str:
    return re.sub(r"[^\w]+", " ", _norm(text)).strip().casefold()


def toc_levels(pdf_doc: Any) -> dict[str, int]:
    """Heading title -> level from the document's own table of contents ("Sadržaj"), read
    with guidelines_parser (level from the indentation of the entry). Used for unnumbered
    headings (KI UzP has no heading numbers). Empty when there is no TOC."""
    from croer.ingestion.guidelines_parser import page_lines, parse_toc

    pages = [page_lines(pdf_doc[i])[1] for i in range(min(pdf_doc.page_count, 6))]
    entries, _ = parse_toc(pages)
    return {_toc_key(e.title): e.level for e in entries}


# ------------------------------------------------------------------ tables


def _cluster(values: list[float], tol: float = RULE_CLUSTER_TOL) -> list[float]:
    out: list[list[float]] = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(c) / len(c) for c in out]


def is_underline(s: Seg, chars: list[Char]) -> bool:
    """A horizontal segment just below the baseline of the characters above it, mostly
    covered by them (underlined words are not row rules)."""
    ymid = (s.y0 + s.y1) / 2
    above = [c for c in chars if not c.c.isspace() and c.size > 0
             and -0.05 * c.size <= ymid - c.baseline <= 0.35 * c.size
             and min(c.x1, s.x1) > max(c.x0, s.x0)]
    if not above:
        return False
    covered = _merged_length([(max(c.x0, s.x0), min(c.x1, s.x1)) for c in above])
    return covered / max(s.x1 - s.x0, 0.1) >= UNDERLINE_MIN_COVERAGE


def pdf_grid(box, thin: list[Seg], chars: list[Char]) -> dict:
    """Non-empty rows and columns of the ruled grid inside `box` (None if not ruled)."""
    x0, y0, x1, y1 = box
    pad = 4.0
    inside = [s for s in thin if s.x0 >= x0 - pad and s.x1 <= x1 + pad and s.y0 >= y0 - pad
              and s.y1 <= y1 + pad and not s.strike]
    min_len = min(RULE_MIN_LENGTH, 0.2 * (x1 - x0))  # drops underlines of short words
    ys = _cluster([(s.y0 + s.y1) / 2 for s in inside
                   if s.horizontal and s.x1 - s.x0 >= min_len and not is_underline(s, chars)])
    xs = _cluster([(s.x0 + s.x1) / 2 for s in inside if s.vertical])
    if len(ys) < 2 or len(xs) < 2:
        return {"ruled": False}
    body = [c for c in chars_in(chars, (xs[0], ys[0], xs[-1], ys[-1]), pad=0)
            if not c.c.isspace()]
    rows = sum(1 for a, b in itertools.pairwise(ys) if any(a < c.cy < b for c in body))
    cols = sum(1 for a, b in itertools.pairwise(xs) if any(a < c.cx < b for c in body))
    return {"ruled": True, "grid_rows": len(ys) - 1, "grid_cols": len(xs) - 1,
            "nonempty_rows": rows, "nonempty_cols": cols,
            "box": [round(xs[0], 1), round(ys[0], 1), round(xs[-1], 1), round(ys[-1], 1)]}


def nonempty_shape(cells: list[dict]) -> tuple[int, int]:
    rows, cols = set(), set()
    for c in cells:
        if c["raw_text"].strip():
            rows.update(range(c["row"], c["row"] + c["row_span"]))
            cols.update(range(c["col"], c["col"] + c["col_span"]))
    return len(rows), len(cols)


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", _norm(text))


def check_table(cells: list[dict], grid: dict, region_chars: list[Char],
                page_chars_: list[Char] | None = None) -> dict:
    """Shape vs the ruled grid, word coverage, and text order inside every long cell."""
    from collections import Counter

    ref = Counter(_words(chars_text(region_chars)))
    got = Counter(w for c in cells for w in _words(c["raw_text"]))
    recall = sum((ref & got).values()) / max(sum(ref.values()), 1)
    rows, cols = nonempty_shape(cells)
    res = {"rows": rows, "cols": cols, "word_recall": round(recall, 3), **grid}
    order = 1.0
    if page_chars_ is not None:
        ratios = []
        for c in cells:
            if not c["box"] or len(c["raw_text"].strip()) < ORDER_MIN_CHARS:
                continue
            r = transfer_marks(c["raw_text"], chars_in(page_chars_, c["box"], CELL_PAD)).match_ratio
            missing = (1 - r) * len("".join(c["raw_text"].split()))
            if missing >= ORDER_MIN_MISSING:  # one clipped letter is not a disorder
                ratios.append(r)
        order = min(ratios, default=1.0)
    res["min_cell_order"] = round(order, 3)
    shape_ok = (not grid.get("ruled")) or (rows == grid["nonempty_rows"]
                                           and cols == grid["nonempty_cols"])
    reasons = ([] if shape_ok else ["shape"])
    reasons += [] if recall >= TABLE_MIN_WORD_RECALL else ["word_recall"]
    reasons += [] if order >= TABLE_MIN_CELL_ORDER else ["cell_order"]
    res["passed"] = not reasons
    res["reasons"] = reasons
    return res


def _mark_cells(cells: list[dict], chars: list[Char], table_box) -> None:
    table_chars = chars_in(chars, table_box, pad=2)
    for c in cells:
        m = transfer_marks(c["raw_text"], chars_in(chars, c["box"], pad=CELL_PAD)) if c["box"] \
            else None
        if m is None or (m.match_ratio < 0.6 and c["raw_text"].strip()):
            m = transfer_marks(c["raw_text"], table_chars)
        c.update({"text": m.text, "deleted_text": m.deleted_text, "added_text": m.added_text,
                  "review": m.review})


def docling_cells(table: dict, page_h: float) -> list[dict]:
    out = []
    for c in table["data"]["table_cells"]:
        b = c.get("bbox")
        box = None
        if b:
            if b.get("coord_origin") == "BOTTOMLEFT":
                box = (b["l"], page_h - b["t"], b["r"], page_h - b["b"])
            else:
                box = (b["l"], b["t"], b["r"], b["b"])
        out.append({"row": c["start_row_offset_idx"], "col": c["start_col_offset_idx"],
                    "row_span": c["end_row_offset_idx"] - c["start_row_offset_idx"],
                    "col_span": c["end_col_offset_idx"] - c["start_col_offset_idx"],
                    "header": bool(c.get("column_header")), "raw_text": c["text"],
                    "box": box})
    return out


def azure_cells(az_table: dict) -> list[dict]:
    out = []
    for c in az_table["cells"]:
        box = None
        if c.get("boundingRegions"):
            poly = c["boundingRegions"][0]["polygon"]
            xs, ys = [v * 72 for v in poly[0::2]], [v * 72 for v in poly[1::2]]
            box = (min(xs), min(ys), max(xs), max(ys))
        out.append({"row": c["rowIndex"], "col": c["columnIndex"],
                    "row_span": c.get("rowSpan", 1), "col_span": c.get("columnSpan", 1),
                    "header": c.get("kind") == "columnHeader", "raw_text": c.get("content", ""),
                    "box": box})
    return out


def _overlap(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max((a[2] - a[0]) * (a[3] - a[1]), 1e-6)


class AzureCacheMiss(RuntimeError):
    """Azure fallback needed but not cached, and the network is off (compute node)."""


def azure_page_tables(pdf: Path, page_no: int) -> list[dict]:
    """Azure DI tables on one page: cache first; on a miss, run the call in the container.

    With CROER_AZURE_OFFLINE=1 (PBS jobs: compute nodes have no internet) a miss raises
    AzureCacheMiss; the page is recorded and fetched later from the login node
    (scripts/parsing/parse_call_pdfs.py fetch-azure).
    """
    from croer.azure import AzureLayout

    rec = AzureLayout().cached(pdf, pages=str(page_no))
    if rec is None and os.environ.get("CROER_AZURE_OFFLINE") == "1":
        raise AzureCacheMiss(f"{pdf}:{page_no}")
    try:
        rec = rec or AzureLayout().analyze(pdf, pages=str(page_no))
    except (OSError, ValueError):  # dev venv has no SSL (URLError): send from the container
        sif = "/lustre/scratch/mperkovi2/containers/vllm-0.32.0-cu129.sif"
        code = ("import sys; from pathlib import Path; from croer.azure import AzureLayout; "
                "AzureLayout().analyze(Path(sys.argv[1]), pages=sys.argv[2])")
        subprocess.run(["apptainer", "exec", "-B", "/lustre", "--env",
                        f"PYTHONPATH={PROJECT_ROOT / 'src'}", sif, "python3", "-c", code,
                        str(pdf), str(page_no)], check=True, cwd=PROJECT_ROOT)
        rec = AzureLayout().analyze(pdf, pages=str(page_no))
    res = rec["response"]["analyzeResult"]
    out = []
    for t in res.get("tables", []):
        poly = t["boundingRegions"][0]["polygon"]
        xs, ys = [v * 72 for v in poly[0::2]], [v * 72 for v in poly[1::2]]
        out.append({"box": (min(xs), min(ys), max(xs), max(ys)), "table": t,
                    "api_version": res.get("apiVersion"), "model_id": res.get("modelId"),
                    "cache_key": rec["key"]})
    return out


# ------------------------------------------------------------------ document assembly


def _bbox(prov: dict, page_h: float) -> tuple[float, float, float, float]:
    b = prov["bbox"]
    if b.get("coord_origin") == "BOTTOMLEFT":
        return (b["l"], page_h - b["t"], b["r"], page_h - b["b"])
    return (b["l"], b["t"], b["r"], b["b"])


def _walk(doc: dict, ref: str):
    kind, idx = ref.split("/")[1:3]
    item = doc[kind][int(idx)]
    if kind == "groups":
        for ch in item.get("children", []):
            yield from _walk(doc, ch["$ref"])
    else:
        yield kind, item
        for ch in item.get("children", []):
            yield from _walk(doc, ch["$ref"])


def assemble(pdf: Path, docling_doc: dict, use_azure: bool = True,
             table_fixes: list[dict] | None = None) -> tuple[list[dict], dict]:
    """Blocks in reading order with valid text and markup; plus a page-level summary."""
    import pymupdf

    pdf_doc = pymupdf.open(pdf)
    sha = hashlib.sha256(Path(pdf).read_bytes()).hexdigest()
    fixes = [f for f in (load_table_fixes() if table_fixes is None else table_fixes)
             if f["sha256"] == sha]
    applied: list[str] = []
    cache: dict[int, tuple] = {}

    def page_info(n: int):
        if n not in cache:
            page = pdf_doc[n - 1]
            chars = page_chars(page)
            thin, yellow = page_segments(page)
            strikes = mark_chars(chars, thin, yellow)
            cache[n] = (page, chars, thin, strikes)
        return cache[n]

    blocks, fallbacks, last_numbered, running = [], [], None, []
    seen_article = False
    toc = toc_levels(pdf_doc)
    seen = set()
    for ch in docling_doc["body"]["children"]:
        for kind, item in _walk(docling_doc, ch["$ref"]):
            if item["self_ref"] in seen or not item.get("prov"):
                continue
            seen.add(item["self_ref"])
            label = item.get("label")
            if label in DROP_LABELS or item.get("content_layer") == "furniture":
                continue
            full = f"{item.get('marker', '')} {item.get('text', '')}".strip()
            if kind != "tables" and (RUNNING_RE.match(item.get("text", ""))
                                     or RUNNING_RE.match(full)):
                running.append({"page": item["prov"][0]["page_no"], "text": full})
                continue
            prov = item["prov"][0]
            n = prov["page_no"]
            page, chars, thin, _strikes = page_info(n)
            box = _bbox(prov, page.rect.height)
            rec: dict[str, Any] = {"page": n, "type": label,
                                   "bbox": [round(v, 1) for v in box]}
            if kind == "tables":
                page_fixes = [f for f in fixes if f["page"] == n]
                rec.update(_table_block(pdf, item, page, chars, thin, box, use_azure,
                                        fallbacks, page_fixes))
                if rec["table"].get("manual_fix"):
                    applied.append(rec["table"]["manual_fix"]["fix_id"])
            else:
                region = chars_in(chars, box)
                m = transfer_marks(item.get("text", ""), region)
                rec.update({"text": m.text, "raw_text": m.raw_text,
                            "deleted_text": m.deleted_text, "added_text": m.added_text,
                            "match_ratio": m.match_ratio, "review": m.review})
                if item.get("marker"):
                    rec["marker"] = item["marker"]
                if label in ("section_header", "title"):
                    level, num, src = heading_level(m.text, last_numbered)
                    if src == "article":
                        seen_article = True
                    if src == "numbering" and seen_article and "." in num:
                        # "4.1. Korisnik dostavlja ..." inside an article (Opći uvjeti, Ugovor)
                        # is a numbered paragraph, not a heading (Marija, 18 Nov 2026)
                        rec.update({"type": "text", "heading_demoted": "numbered_paragraph"})
                        blocks.append(rec)
                        continue
                    toc_level = toc.get(_toc_key(m.text))
                    if src not in ("numbering", "article") and toc_level:
                        level, src = toc_level, "toc"
                    if src in ("numbering", "toc"):
                        last_numbered = level
                    rec.update({"level": level, "numbering": num, "level_source": src})
                    if src == "article":
                        rec["article"] = num.split()[-1]
            blocks.append(rec)
    merged = merge_continuation_rows(blocks, {n: cache[n][0].rect.height for n in cache})
    summary = {"pages": sorted(cache), "running_headers_dropped": running,
               "continuation_rows_merged": merged,
               "table_fixes_applied": applied,
               "table_fixes_unmatched": [f["fix_id"] for f in fixes if f["fix_id"] not in applied], "strike_segments": {n: cache[n][3] for n in sorted(cache)},
               "azure_fallbacks": fallbacks}
    return blocks, summary


TABLE_FIXES_DIR = ANNOTATIONS_DIR / "table_fixes"
TABLE_FIX_MIN_OVERLAP = 0.5


def load_table_fixes(directory: Path = TABLE_FIXES_DIR) -> list[dict]:
    """Manual table fixes (data/annotations/table_fixes/*.json), applied like qa_manual_fixes."""
    if not directory.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.json"))]


def fix_cells(fix: dict) -> list[dict]:
    return [{"row": c["row"], "col": c["col"], "row_span": c["row_span"],
             "col_span": c["col_span"], "header": False,
             "raw_text": re.sub(r"\s+", " ", c["text"]).strip(), "box": tuple(c["box"])}
            for c in fix["cells"]]


SEVERITY_ORDER = ("shape", "word_recall", "cell_order")


def severity(check: dict) -> tuple[int, ...]:
    """Failure severity for choosing between two failing tables: the shape of the table matters
    more than word coverage, which matters more than the order inside one cell."""
    return tuple(int(r in check["reasons"]) for r in SEVERITY_ORDER)


def text_layer_lines(chars: list[Char]) -> str:
    """Characters as text, line by line (lines by baseline, top to bottom; left to right)."""
    lines: list[list[Char]] = []
    for c in sorted(chars, key=lambda c: (c.baseline, c.x0)):
        if lines and abs(lines[-1][0].baseline - c.baseline) <= 0.5 * max(c.size, 1):
            lines[-1].append(c)
        else:
            lines.append([c])
    out = []
    for line in lines:
        # drop space characters that lie over a letter of the same line (a stray space a little
        # below the line otherwise splits a word: "i znosa")
        letters = [c for c in line if not c.c.isspace()]
        line = [c for c in line if not c.c.isspace()
                or not any(x.x0 - 0.1 <= c.cx <= x.x1 + 0.1 for x in letters)]
        # a line with real space characters needs no inferred spaces (justified text spreads
        # letters); only lines without spaces get a space at every wider gap
        has_spaces = any(c.c.isspace() for c in line)
        gap = TEXT_LAYER_GAP_WITH_SPACES if has_spaces else TEXT_LAYER_GAP
        text = re.sub(r"\s+", " ", chars_text(sorted(line, key=lambda c: c.x0),
                                              gap=gap)).strip()
        if text:
            out.append(text)
    return "\n".join(out)


def with_text_layer(cells: list[dict], chars: list[Char], pad: float = 1.5) -> list[dict]:
    """Replace each cell's text by the PDF text layer inside its box (keeps Azure's OCR text
    as `ocr_text` for the record)."""
    out = []
    for c in cells:
        if c["box"]:
            text = text_layer_lines(chars_in(chars, c["box"], pad=pad))
            c = {**c, "ocr_text": c["raw_text"], "raw_text": text.replace("\n", " ")}
        out.append(c)
    return out


def _table_block(pdf, item, page, chars, thin, box, use_azure, fallbacks,
                 page_fixes=()) -> dict:
    page_h = page.rect.height
    region = chars_in(chars, box, pad=2)
    grid = pdf_grid(box, thin, chars)
    cells = docling_cells(item, page_h)
    check = check_table(cells, grid, region, chars)
    source, az_info = "docling", None
    fix = next((f for f in page_fixes if min(_overlap(box, f["table_bbox"]),
                                             _overlap(f["table_bbox"], box))
                >= TABLE_FIX_MIN_OVERLAP), None)
    if fix is not None:
        cells = fix_cells(fix)
        f_check = check_table(cells, grid, region, chars)
        _mark_cells(cells, chars, box)
        for c in cells:
            c["box"] = [round(v, 1) for v in c["box"]]
        return {"table": {"source": "manual_fix", "check": f_check, "docling_check": check,
                          "azure": None, "cells": cells, "header_rows": fix.get("header_rows"),
                          "manual_fix": {"fix_id": fix["fix_id"], "method": fix["method"],
                                         "verified_by": fix.get("verified_by", "")}},
                "text": render_table(cells, "text", markers=False),
                "deleted_text": [d for c in cells for d in c["deleted_text"]],
                "added_text": [a for c in cells for a in c["added_text"]]}
    if not check["passed"] and use_azure:
        n = item["prov"][0]["page_no"]
        try:
            az_tables = azure_page_tables(pdf, n)
        except AzureCacheMiss:
            az_tables = None
        best = max(az_tables or [], key=lambda t: _overlap(box, t["box"]), default=None)
        if az_tables is None:
            az_info = {"cache_miss": True}
        if az_tables is not None and best is not None and _overlap(box, best["box"]) > 0.3:
            # Azure gives the structure; the cell text is taken from the PDF text layer inside
            # each cell box, so no OCR errors enter the corpus (Marija, 18 Nov 2026)
            a_cells = with_text_layer(azure_cells(best["table"]), chars)
            a_check = check_table(a_cells, grid, region, chars)
            az_info = {"check": a_check, "api_version": best["api_version"],
                       "model_id": best["model_id"], "cache_key": best["cache_key"],
                       "cell_text": "pdf_text_layer"}
            # use Azure when it passes, or when both fail and Azure's failure is milder
            # (shape > word recall > cell order); on a tie Docling stays
            if a_check["passed"] or severity(a_check) < severity(check):
                cells, source = a_cells, "azure_di"
        fallbacks.append({"page": n, "bbox": [round(v, 1) for v in box],
                          "docling_check": check, "azure": az_info,
                          "used": source})
    _mark_cells(cells, chars, box)
    for c in cells:
        if c["box"]:
            c["box"] = [round(v, 1) for v in c["box"]]
    used_check = az_info["check"] if source == "azure_di" else check
    return {"table": {"source": source, "check": used_check, "docling_check": check,
                      "azure": az_info, "cells": cells},
            "text": render_table(cells, "text", markers=False),
            "deleted_text": [d for c in cells for d in c["deleted_text"]],
            "added_text": [a for c in cells for a in c["added_text"]]}


HEADER_MAX_WORDS_CELL = 25
HEADER_MAX_WORDS_ROW = 50
NUMERIC_CELL_RE = re.compile(r"^[\d.,%\s+-]*\d[\d.,%\s+-]*$")  # "9.599", "66,97", "25 %"


def _nonempty_cols(cells: list[dict]) -> list[int]:
    return sorted({c["col"] for c in cells if c["raw_text"].strip()})


def _ncol(cells: list[dict]) -> int:
    return max(c["col"] + c["col_span"] for c in cells) if cells else 0


def _row_cells(cells: list[dict], r: int) -> list[dict]:
    return [c for c in cells if c["row"] == r]


def own_header_rows(table: dict) -> int:
    """Number of leading header rows of a table on its own page.

    Manual fixes state it (`header_rows`). Otherwise: leading rows that Docling or Azure flag
    as column headers and that look like a header (short cells); a glossary row
    ("TRL | TRL se odnosi na ...") or a continued data row is never a header."""
    if table.get("header_rows") is not None:
        return table["header_rows"]
    cells, n = table["cells"], 0
    nr = max((c["row"] + c["row_span"] for c in cells), default=0)
    while n < nr:
        row = _row_cells(cells, n)
        words = [len(c["raw_text"].split()) for c in row]
        numeric = any(NUMERIC_CELL_RE.match(c["raw_text"].strip()) for c in row)
        filled = [c["raw_text"].strip() for c in row if c["raw_text"].strip()]
        fragment = len(filled) == 1 and filled[0][:1].islower()  # "skladu je sa"
        numeric = numeric or fragment
        if not row or not all(c.get("header") for c in row) or numeric or \
                max(words, default=0) > HEADER_MAX_WORDS_CELL or sum(words) > HEADER_MAX_WORDS_ROW:
            break
        n += 1
    return n


def header_labels(cells: list[dict], n: int) -> tuple[str | None, list[str]]:
    """(caption, column labels) from the first n rows: a row spanning all columns is the table
    caption; other rows give the column labels (several rows joined with " / ")."""
    nc = _ncol(cells)
    caption, labels = [], [[] for _ in range(nc)]
    for r in range(n):
        row = _row_cells(cells, r)
        if len(row) == 1 and row[0]["col_span"] == nc:
            caption.append(row[0]["text"] if "text" in row[0] else row[0]["raw_text"])
            continue
        for c in row:
            t = (c["text"] if "text" in c else c["raw_text"]).strip()
            for k in range(c["col"], c["col"] + c["col_span"]):
                if t and t not in labels[k]:
                    labels[k].append(t)
    return (" ".join(caption) or None), [" / ".join(x) for x in labels]


def _norm_row(cells: list[dict], r: int) -> list[str]:
    return [re.sub(r"\W+", " ", c["raw_text"]).strip().casefold()
            for c in sorted(_row_cells(cells, r), key=lambda c: c["col"])]


USUAL_COLUMN_FILL = 0.8


def _col_units(cells: list[dict], col: int, start: int) -> list[tuple[int, int, bool]]:
    """Units of one column from row `start` on: (first row, last row, has text). A cell spanning
    rows is one unit; a row with no cell in this column (Docling omits empty cells) is an empty
    unit."""
    units, covered = [], set()
    for c in cells:
        if c["col"] <= col < c["col"] + c["col_span"] and c["row"] + c["row_span"] > start:
            r0 = max(c["row"], start)
            units.append((r0, c["row"] + c["row_span"] - 1, bool(c["raw_text"].strip())))
            covered.update(range(r0, c["row"] + c["row_span"]))
    for r in {c["row"] for c in cells if c["row"] >= start} - covered:
        units.append((r, r, False))
    return sorted(units)


def usual_columns(cells: list[dict], start: int) -> set[int]:
    """Columns with text in at least USUAL_COLUMN_FILL of their units after the first unit."""
    out = set()
    for col in range(_ncol(cells)):
        units = _col_units(cells, col, start)[1:]
        if units and sum(u[2] for u in units) >= USUAL_COLUMN_FILL * len(units):
            out.add(col)
    return out


def row_complete(cells: list[dict], row: int, usual: set[int]) -> bool:
    """True when every usual column has text in the unit covering this row."""
    for col in usual:
        unit = next((u for u in _col_units(cells, col, 0) if u[0] <= row <= u[1]), None)
        if unit is None or not unit[2]:
            return False
    return True


def merge_continuation_rows(blocks: list[dict],
                            page_heights: dict[int, float] | None = None) -> list[dict]:
    """Link tables that continue across pages and set every table's header.

    A table continues the previous one when it is the first block of its page, the previous
    block is a table that reaches the bottom of the previous page, and both have the same number
    of columns. Such a table inherits the header of the table where it starts (Marija, 18 Nov):
    its leading rows count as a header only if they repeat that header; otherwise it has no
    header row of its own. The first row after its (repeated) header is a continuation of the
    previous table's last row when its first column is empty and column 0 is normally filled:
    that row is appended to the previous table's last row and dropped.
    Sets table["header_rows"], ["caption"], ["header"] (column labels) and ["header_from_page"].
    Returns the merged continuation rows."""
    merged = []
    i = 0
    while i < len(blocks):
        cur = blocks[i]
        if cur["type"] != "table":
            i += 1
            continue
        t = cur["table"]
        cc = t["cells"]
        prev = next((b for b in reversed(blocks[:i]) if b["type"] not in ("footnote",)), None)
        page_first = all(b["page"] != cur["page"] for b in blocks[:i])
        continues = False
        if prev is not None and prev["type"] == "table" and prev["page"] == cur["page"] - 1 \
                and page_first and cc and prev["table"]["cells"] \
                and len(_nonempty_cols(prev["table"]["cells"])) == len(_nonempty_cols(cc)):
            # same number of non-empty columns (a parser may merge or drop empty columns)
            h = (page_heights or {}).get(prev["page"], 842.0)
            continues = prev["bbox"][3] >= CONTINUATION_MIN_BOTTOM * h if prev.get("bbox") \
                else True
        own = own_header_rows(t)
        if continues:
            pt = prev["table"]
            origin_rows = pt.get("origin_header_rows_text", [])
            k = 0  # leading rows that repeat the origin header
            while k < len(origin_rows) and _norm_row(cc, k) == origin_rows[k]:
                k += 1
            t["header_rows"] = k
            t["header_repeated"] = k > 0
            t["caption"], t["header"] = pt.get("caption"), pt.get("header", [])
            t["header_from_page"] = pt.get("header_from_page", prev["page"])
            t["origin_header_rows_text"] = origin_rows
            # continuation block: rows after the (repeated) header that lack text in a column
            # normally filled in this table, up to the first complete row (one row, or the
            # sub-rows of the continued item)
            col_map = dict(zip(_nonempty_cols(cc), _nonempty_cols(pt["cells"]), strict=False))
            nr = max(c["row"] + c["row_span"] for c in cc)
            usual = usual_columns(cc, k)
            end = k
            while end < nr and not row_complete(cc, end, usual):
                end += 1
            block = [c for c in cc if k <= c["row"] < end]
            if end > k and usual and any(c["raw_text"].strip() for c in block):
                pc = pt["cells"]
                last_row = max(c["row"] + c["row_span"] for c in pc) - 1
                for c in sorted(block, key=lambda c: (c["row"], c["col"])):
                    if not c["raw_text"].strip():
                        continue
                    pcol = col_map.get(c["col"], c["col"])
                    tgt = next((p for p in pc if p["row"] <= last_row < p["row"] + p["row_span"]
                                and p["col"] <= pcol < p["col"] + p["col_span"]), None)
                    if tgt is None:
                        continue
                    for key in ("raw_text", "text", "review"):
                        tgt[key] = (tgt.get(key, "") + " " + c.get(key, "")).strip()
                    tgt["deleted_text"] = tgt.get("deleted_text", []) + c["deleted_text"]
                    tgt["added_text"] = tgt.get("added_text", []) + c["added_text"]
                drop = end - k
                rest = [c for c in cc if not (k <= c["row"] < end)]
                for c in rest:
                    if c["row"] >= end:
                        c["row"] -= drop
                t["cells"] = rest
                t["continuation_row_merged_into_page"] = prev["page"]
                for b in (prev, cur):
                    b["text"] = render_table(b["table"]["cells"], "text", markers=False)
                    b["deleted_text"] = [d for c in b["table"]["cells"] for d in c["deleted_text"]]
                    b["added_text"] = [a for c in b["table"]["cells"] for a in c["added_text"]]
                merged.append({"page": cur["page"], "into_page": prev["page"]})
                if len({c["row"] for c in rest}) <= k:  # nothing but the repeated header left
                    blocks.pop(i)
                    continue
        else:
            t["header_rows"] = own
            t["header_repeated"] = False
            t["caption"], t["header"] = header_labels(cc, own)
            t["header_from_page"] = cur["page"] if own else None
            t["origin_header_rows_text"] = [_norm_row(cc, r) for r in range(own)]
        i += 1
    return merged


def render_table(cells: list[dict], key: str = "text", markers: bool = True) -> str:
    """Markdown table. Spanned positions show ↑ / ← with markers=True (review); empty
    otherwise (valid text, clean.md)."""
    if not cells:
        return ""
    nr = max(c["row"] + c["row_span"] for c in cells)
    nc = max(c["col"] + c["col_span"] for c in cells)
    grid = [[""] * nc for _ in range(nr)]
    for c in cells:
        grid[c["row"]][c["col"]] = c[key].replace("\n", " ").replace("|", "/")
        for r in range(c["row"], c["row"] + c["row_span"]):
            for k in range(c["col"], c["col"] + c["col_span"]):
                if (r, k) != (c["row"], c["col"]):
                    grid[r][k] = ("↑" if k == c["col"] else "←") if markers else ""
    lines = ["| " + " | ".join(r) + " |" for r in grid]
    lines.insert(1, "|" + "---|" * nc)
    return "\n".join(lines)


def render(blocks: list[dict], key: str = "text") -> str:
    """Markdown of the valid text (key='text') or of the review text (key='review')."""
    out, page = [], None
    for b in blocks:
        if b["page"] != page:
            page = b["page"]
            out.append(f"<!-- page {page} -->")
        if b["type"] == "table":
            k = "review" if key == "review" else "text"
            out.append(f"<!-- table source: {b['table']['source']}, check passed: "
                       f"{b['table']['check']['passed']} -->")
            out.append(render_table(b["table"]["cells"], k, markers=key == "review"))
            continue
        text = b.get(key) or b.get("text", "")
        if b["type"] in ("section_header", "title"):
            out.append("#" * min(b["level"], 6) + " " + text)
        elif b["type"] == "list_item":
            out.append(f"- {b.get('marker', '') + ' ' if b.get('marker') else ''}{text}")
        else:
            out.append(text)
    return "\n\n".join(out) + "\n"


def write_outputs(blocks: list[dict], summary: dict, meta: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "blocks.jsonl").open("w", encoding="utf-8") as fh:
        for i, b in enumerate(blocks):
            fh.write(json.dumps({**meta, "order": i, **b}, ensure_ascii=False) + "\n")
    (out_dir / "clean.md").write_text(render(blocks, "text"), encoding="utf-8")
    (out_dir / "review.md").write_text(render(blocks, "review"), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps({**meta, **summary}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docling-json", type=Path, required=True)
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--no-azure", action="store_true")
    args = ap.parse_args(argv)
    doc = json.loads(args.docling_json.read_text(encoding="utf-8"))
    blocks, summary = assemble(args.pdf, doc, use_azure=not args.no_azure)
    rel = args.pdf.resolve().relative_to(RAW_DIR.resolve()).as_posix()
    write_outputs(blocks, summary, {"source_file": rel}, args.out_dir)
    print(f"{rel}: {len(blocks)} blocks, azure fallbacks {len(summary['azure_fallbacks'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

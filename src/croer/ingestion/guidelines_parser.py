"""Parser for "Upute za prijavitelje" (UzP, applicant guidelines) PDFs.

Output: one record per page with
* ``text``: page text without the running header ("2. Izmjena Poziva") and footer
  ("Stranica N od M");
* ``headings``: chapter headings starting on this page (title, level, path, char_start);
* ``section_at_start``: heading path that is active at the top of the page;
* ``highlights``: text marked in yellow (= changes introduced by the amendment),
  with exact character offsets into ``text``.

Headings come from the document's own table of contents ("Sadržaj"); each entry is
located on its stated page among bold lines. Entries that cannot be located are
reported as issues, never guessed. Yellow highlights are filled rectangles drawn
behind the text; a character counts as highlighted when its centre lies inside
one. Green boxes are note frames ("Napomena:", "VAŽNO!"), not changes.

Usage:
    python -m croer.ingestion.guidelines_parser [--pdf PATH] [--doc-id ID] [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from croer.ingestion.sources import (
    NPOO_KI_RETRIEVED_AT,
    NPOO_KI_SOURCE_URL,
    NPOO_KI_SOURCE_URL_NOTE,
)
from croer.paths import PROCESSED_DIR, RAW_DIR

DEFAULT_PDF = (
    RAW_DIR / "npoo_ki" / "guidelines" / "NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf"
)
DEFAULT_DOC_ID = "npoo_ki_uzp_amend2"
DEFAULT_OUT_DIR = PROCESSED_DIR / "npoo_ki"

HEADER_MAX_Y = 55.0  # running header "2. Izmjena Poziva" sits at y ~ 36-48
FOOTER_RE = re.compile(r"^Stranica \d+ od \d+$")
HEADER_RE = re.compile(r"^\d+\. [Ii]zmjena Poziva$")
YELLOW = (1.0, 1.0, 0.0)
COLOR_TOL = 0.05

TOC_TITLE = "Sadržaj"
TOC_ENTRY_RE = re.compile(r"^(?P<title>.*?)\s*\.{3,}\s*(?P<page>\d+)\s*$")
TOC_LEVEL2_MIN_X = 78.0  # level-1 entries start at x ~ 71, level-2 at x ~ 82
HEADING_MAX_X = 80.0
HEADING_MIN_SIZE = 11.5
MAX_HEADING_LINES = 3


# --------------------------------------------------------------------------- layout


@dataclass
class Line:
    text: str
    char_start: int  # offset of the line in page text
    x0: float
    y0: float
    bold: bool  # every non-blank span is bold
    size: float
    highlighted: list[bool]  # per character of ``text``


def _is_yellow(color: tuple[float, ...] | None) -> bool:
    return color is not None and all(
        abs(a - b) <= COLOR_TOL for a, b in zip(color, YELLOW, strict=False)
    )


def yellow_rects(page: Any) -> list[Any]:
    """Yellow filled rectangles below the running header."""
    return [
        d["rect"]
        for d in page.get_drawings()
        if _is_yellow(d.get("fill")) and d["rect"].y1 > HEADER_MAX_Y
    ]


def page_lines(page: Any) -> tuple[str, list[Line]]:
    """Page text (header/footer removed) and its lines with per-char highlight flags."""
    rects = yellow_rects(page)
    lines: list[Line] = []
    parts: list[str] = []
    offset = 0
    for block in page.get_text("rawdict")["blocks"]:
        for raw_line in block.get("lines", []):
            chars, flags = [], []
            spans = [s for s in raw_line["spans"] if s["chars"]]
            for span in spans:
                for ch in span["chars"]:
                    x0, y0, x1, y1 = ch["bbox"]
                    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                    chars.append(ch["c"])
                    flags.append(any(r.x0 <= cx <= r.x1 and r.y0 <= cy <= r.y1 for r in rects))
            text = "".join(chars).replace("\xa0", " ")
            stripped = text.strip()
            if not stripped:
                continue
            x0, y0 = raw_line["bbox"][0], raw_line["bbox"][1]
            if (y0 < HEADER_MAX_Y and HEADER_RE.match(stripped)) or FOOTER_RE.match(stripped):
                continue
            visible = [s for s in spans if "".join(c["c"] for c in s["chars"]).strip()]
            lines.append(
                Line(
                    text=text,
                    char_start=offset,
                    x0=x0,
                    y0=y0,
                    bold=all("Bold" in s["font"] for s in visible),
                    size=max(s["size"] for s in visible),
                    highlighted=flags,
                )
            )
            parts.append(text)
            offset += len(text) + 1  # "\n"
    return "\n".join(parts), lines


def highlight_segments(page_text: str, lines: list[Line]) -> list[dict[str, Any]]:
    """Maximal runs of highlighted characters; runs separated only by whitespace merge."""
    flags = [False] * len(page_text)
    for ln in lines:
        for i, f in enumerate(ln.highlighted):
            flags[ln.char_start + i] = f
    segments: list[list[int]] = []
    for i, f in enumerate(flags):
        if not f or page_text[i].isspace():
            continue
        if segments and page_text[segments[-1][1] : i].strip() == "":
            segments[-1][1] = i + 1
        else:
            segments.append([i, i + 1])
    return [{"char_start": a, "char_end": b, "text": page_text[a:b]} for a, b in segments]


# --------------------------------------------------------------------------- headings


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip().casefold()


@dataclass
class TocEntry:
    title: str
    level: int
    page: int


def parse_toc(pages: list[list[Line]]) -> tuple[list[TocEntry], list[int]]:
    """Read the table of contents; returns entries and the (1-based) TOC page numbers."""
    entries: list[TocEntry] = []
    toc_pages: list[int] = []
    in_toc = False
    pending: list[Line] = []
    for pno, lines in enumerate(pages, 1):
        for ln in lines:
            if norm(ln.text) == norm(TOC_TITLE):
                in_toc = True
                toc_pages.append(pno)
                continue
            if not in_toc:
                continue
            m = TOC_ENTRY_RE.match(ln.text.strip())
            if m:
                first = pending[0] if pending else ln
                title = " ".join([p.text.strip() for p in pending] + [m.group("title")])
                level = 2 if first.x0 >= TOC_LEVEL2_MIN_X else 1
                entries.append(TocEntry(re.sub(r"\s+", " ", title), level, int(m.group("page"))))
                pending = []
                if pno not in toc_pages:
                    toc_pages.append(pno)
            elif ln.bold and toc_pages and pno - toc_pages[-1] <= 1:
                pending.append(ln)  # first line of a two-line entry
            else:
                in_toc = False
        if in_toc and pages[pno - 1] and not any(TOC_ENTRY_RE.match(x.text.strip()) for x in lines):
            in_toc = False
    return entries, toc_pages


@dataclass
class Heading:
    title: str
    level: int
    path: list[str]
    page: int
    char_start: int


def locate_headings(
    entries: list[TocEntry], pages: list[list[Line]], toc_pages: list[int]
) -> tuple[list[Heading], list[dict[str, Any]]]:
    """Find each TOC entry on its stated page (in document order)."""
    headings: list[Heading] = []
    issues: list[dict[str, Any]] = []
    last = (0, -1)  # (page, char_start) of the previous heading: order must increase
    path: list[str] = []
    for e in entries:
        found = None
        for pno in (e.page, e.page + 1):  # tolerate a heading pushed to the next page
            if pno in toc_pages or pno > len(pages):
                continue
            found = _find_on_page(e.title, pages[pno - 1], pno, last)
            if found:
                break
        if not found:
            issues.append(
                {"problem": "heading_not_found", "title": e.title, "toc_page": e.page,
                 "pages": [e.page]}
            )  # fmt: skip
            continue
        pno, char_start = found
        if found[0] != e.page:
            issues.append(
                {"problem": "heading_on_other_page", "title": e.title, "toc_page": e.page,
                 "pages": [pno], "severity": "warning"}
            )  # fmt: skip
        path = [e.title] if e.level == 1 else (path[:1] + [e.title])
        headings.append(Heading(e.title, e.level, list(path), pno, char_start))
        last = (pno, char_start)
    return headings, issues


def _find_on_page(
    title: str, lines: list[Line], pno: int, after: tuple[int, int]
) -> tuple[int, int] | None:
    target = norm(title)
    cands = [
        ln for ln in lines if ln.bold and ln.x0 <= HEADING_MAX_X and ln.size >= HEADING_MIN_SIZE
    ]
    for i, ln in enumerate(cands):
        if (pno, ln.char_start) <= after:
            continue
        joined = ""
        for k in range(i, min(i + MAX_HEADING_LINES, len(cands))):
            joined = norm(joined + " " + cands[k].text)
            if joined == target:
                return pno, ln.char_start
            if not target.startswith(joined):
                break
    return None


# --------------------------------------------------------------------------- pages


@dataclass
class PageRecord:
    doc_id: str
    page: int
    text: str
    section_at_start: list[str]
    headings: list[dict[str, Any]] = field(default_factory=list)
    highlights: list[dict[str, Any]] = field(default_factory=list)
    source_url: str | None = NPOO_KI_SOURCE_URL
    source_url_note: str | None = NPOO_KI_SOURCE_URL_NOTE
    retrieved_at: str = NPOO_KI_RETRIEVED_AT


@dataclass
class GuidelinesResult:
    pages: list[PageRecord]
    toc: list[TocEntry]
    headings: list[Heading]
    issues: list[dict[str, Any]]


def parse_guidelines(
    pdf_path: Path = DEFAULT_PDF, doc_id: str = DEFAULT_DOC_ID
) -> GuidelinesResult:
    import pymupdf

    with pymupdf.open(pdf_path) as doc:
        layout = [page_lines(page) for page in doc]
    texts = [t for t, _ in layout]
    lines = [ls for _, ls in layout]

    toc, toc_pages = parse_toc(lines)
    issues: list[dict[str, Any]] = []
    if not toc:
        issues.append({"problem": "toc_not_found", "pages": []})
    headings, heading_issues = locate_headings(toc, lines, toc_pages)
    issues += heading_issues

    records = []
    current: list[str] = []
    for pno, (text, page_ls) in enumerate(zip(texts, lines, strict=True), 1):
        on_page = [h for h in headings if h.page == pno]
        records.append(
            PageRecord(
                doc_id=doc_id,
                page=pno,
                text=text,
                section_at_start=list(current),
                headings=[
                    {"title": h.title, "level": h.level, "path": h.path, "char_start": h.char_start}
                    for h in on_page
                ],
                highlights=highlight_segments(text, page_ls),
            )
        )
        if on_page:
            current = on_page[-1].path
    return GuidelinesResult(records, toc, headings, issues)


def summary(res: GuidelinesResult) -> str:
    hl = [(p.page, h) for p in res.pages for h in p.highlights]
    errors = [i for i in res.issues if i.get("severity") != "warning"]
    lines = [
        f"Pages: {len(res.pages)}",
        (
            f"TOC entries: {len(res.toc)} (level 1: {sum(e.level == 1 for e in res.toc)}, "
            f"level 2: {sum(e.level == 2 for e in res.toc)})"
        ),
        f"Headings located: {len(res.headings)} / {len(res.toc)}",
        f"Issues: {len(errors)} errors, {len(res.issues) - len(errors)} warnings",
        f"Yellow highlight segments: {len(hl)} on pages {sorted({p for p, _ in hl})}",
    ]
    for pno, h in hl:
        lines.append(f"  p.{pno}: {h['text'][:90]!r}")
    return "\n".join(lines)


def write_jsonl(records: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse an 'Upute za prijavitelje' PDF.")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--doc-id", default=DEFAULT_DOC_ID)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args(argv)

    res = parse_guidelines(args.pdf, args.doc_id)
    write_jsonl([asdict(p) for p in res.pages], args.out_dir / f"{args.doc_id}_pages.jsonl")
    write_jsonl(res.issues, args.out_dir / f"{args.doc_id}_parse_issues.jsonl")
    print(summary(res))
    print(f"Written to {args.out_dir}: {args.doc_id}_pages.jsonl, {args.doc_id}_parse_issues.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())

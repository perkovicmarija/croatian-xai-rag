"""Parsers for call-page notices: notices.txt (copied by hand) and the call page saved as PDF.

Two input formats:
* ``notices.txt`` (KI, 12 Nov 2026): text copied by hand, described below;
* ``poziv_stranica.pdf`` (every call, 17 Nov 2026): the call page saved from the browser as PDF
  (``parse_call_page_pdf``). The same structure, but markers are upper case ("SADRŽAJ:",
  "POSLJEDNJE AŽURIRANJE:", "PRILOZI:"), titles wrap over several lines, and every printed page
  has a header/footer (print date, page title, URL, "n/m") that is removed first.

Every notice becomes its own corpus document (``doc_type = "notice"``, ``split = "corpus"``)
with its publication date as ``valid_from``.

Format of notices.txt:

The file has two parts:
1. the call page itself (status, deadlines, amounts, summary) up to the line "Obavijesti";
2. a list of notices. Each notice is
       <title line>
       Sadržaj:
       <body>
       Posljednje ažuriranje: dd.mm.yy, HH:MM
       [Prilozi:
        <attachment file names>]

Every notice becomes its own document. ``published`` is the date in the title,
e.g. "(26. rujna 2022.)"; when the title has no date, the "Posljednje ažuriranje"
date is used and ``published_source`` says so. Problems (missing date, missing
"Posljednje ažuriranje" line) are reported, not guessed.

The call page (status, deadlines, summary) is a separate document, doc_type "call_page";
its publication date is the "Datum objave" line. It goes into the corpus: it still
shows the outdated deadline "30.06.23", which makes it a test case for outdatedness.

Usage:
    python -m croer.ingestion.notices_parser --call npoo_tranzicija_2024   # call page PDF
    python -m croer.ingestion.notices_parser [--txt PATH] [--out-dir DIR]  # notices.txt (KI)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from croer.ingestion.sources import (
    CALL_PAGE_PDF_RETRIEVED_AT,
    CALLS,
    NPOO_KI_RETRIEVED_AT,
    NPOO_KI_SOURCE_URL,
    NPOO_KI_SOURCE_URL_NOTE,
)
from croer.paths import PROCESSED_DIR, RAW_DIR

DEFAULT_TXT = RAW_DIR / "npoo_ki" / "notices" / "notices.txt"
DEFAULT_OUT_DIR = PROCESSED_DIR / "npoo_ki"
DOC_PREFIX = "npoo_ki_notice"

SECTION_START = "Obavijesti"
CONTENT = "Sadržaj:"
ATTACHMENTS = "Prilozi:"
CALL_PUBLISHED_RE = re.compile(r"^Datum objave:\s*(\d{2}\.\d{2}\.\d{2})", re.MULTILINE)
UPDATED_PREFIX = "Posljednje ažuriranje:"
UPDATED_RE = re.compile(r"^Posljednje ažuriranje:\s*(\d{2}\.\d{2}\.\d{2}),\s*(\d{2}:\d{2})\s*$")

MONTHS = {
    "siječnja": 1, "veljače": 2, "ožujka": 3, "travnja": 4, "svibnja": 5, "lipnja": 6,
    "srpnja": 7, "kolovoza": 8, "rujna": 9, "listopada": 10, "studenoga": 11,
    "studenog": 11, "prosinca": 12,
    # nominative forms, used in some titles ("14. ožujak 2025.")
    "siječanj": 1, "veljača": 2, "ožujak": 3, "travanj": 4, "svibanj": 5, "lipanj": 6,
    "srpanj": 7, "kolovoz": 8, "rujan": 9, "listopad": 10, "studeni": 11, "prosinac": 12,
}  # fmt: skip
TITLE_DATE_RE = re.compile(
    r"\((\d{1,2})\.\s*(" + "|".join(MONTHS) + r"),?\s*(\d{4})\.?(?:\s*godine\.?)?\)",
    re.IGNORECASE,
)
# "OBAVIJEST 12.6.2024. - ..." (numeric date right after the word OBAVIJEST)
TITLE_NUMERIC_DATE_RE = re.compile(r"^OBAVIJEST\s+(\d{1,2})\.(\d{1,2})\.(\d{4})\.?", re.IGNORECASE)

# Call page PDF (browser print): upper-case markers and print header/footer lines.
PDF_CONTENT = "SADRŽAJ:"
PDF_ATTACHMENTS = "PRILOZI:"
PDF_UPDATED_RE = re.compile(
    r"^POSLJEDNJE AŽURIRANJE:\s*(\d{2}\.\d{2}\.\d{2}),\s*(\d{2}:\d{2})\s*$", re.IGNORECASE
)
PRINT_NOISE_RES = [
    re.compile(r"^\d{1,2}\. \d{1,2}\. \d{4}\. \d{1,2}:\d{2}$"),  # print timestamp
    re.compile(r"^Detalji poziva "),  # page title in the print header
    re.compile(r"^https://fondovieu\.gov\.hr/pozivi/\d+$"),  # page URL in the footer
    re.compile(r"^\d+/\d+$"),  # page counter "3/8"
]
PRIVATE_USE_RE = re.compile("[\ue000-\uf8ff]")  # web-font icon glyphs from the page
ATTACHMENT_EXT_RE = re.compile(r"\.(pdf|docx?|xlsx?|zip|pptx?)$", re.IGNORECASE)


@dataclass
class Notice:
    doc_id: str
    doc_type: str
    title: str
    published: str | None
    published_source: str | None  # "title" | "last_updated" | None
    last_updated: str | None  # ISO datetime
    valid_from: str | None
    valid_to: str | None
    text: str
    attachments: list[str] = field(default_factory=list)
    line_start: int = 0  # 1-based line of the title in the (cleaned) input
    source_url: str | None = NPOO_KI_SOURCE_URL
    source_url_note: str | None = NPOO_KI_SOURCE_URL_NOTE
    retrieved_at: str = NPOO_KI_RETRIEVED_AT
    call_code: str | None = CALLS["npoo_ki"]["call_code"]
    version_id: str = "original"  # a notice is never amended; a new notice is a new document
    split: str = "corpus"


def title_date(title: str) -> date | None:
    m = TITLE_DATE_RE.search(title)
    if m:
        return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = TITLE_NUMERIC_DATE_RE.search(title)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def _updated(line: str) -> datetime | None:
    m = UPDATED_RE.match(line.strip())
    return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%d.%m.%y %H:%M") if m else None


@dataclass
class NoticesResult:
    notices: list[Notice]
    call_page: dict[str, Any]
    issues: list[dict[str, Any]]


def parse_notices_text(text: str, doc_prefix: str = DOC_PREFIX) -> NoticesResult:
    lines = text.splitlines()
    issues: list[dict[str, Any]] = []
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == SECTION_START)
    except StopIteration:
        return NoticesResult([], {}, [{"problem": "no_notices_section", "line": None}])

    page_text = "\n".join(lines[:start]).strip()
    m = CALL_PUBLISHED_RE.search(page_text)
    published = datetime.strptime(m.group(1), "%d.%m.%y").date().isoformat() if m else None
    if published is None:
        issues.append({"problem": "call_page_no_publication_date", "line": None})
    call_page = {
        "doc_id": doc_prefix.replace("_notice", "_call_page"),
        "doc_type": "call_page",
        "title": "Stranica poziva (sažetak, status, rokovi)",  # Croatian: corpus-facing
        "published": published,
        "valid_from": published,
        "valid_to": None,
        "note": (
            "Snapshot of the call web page on the retrieval date; status 'Zatvoren' (closed) "
            "reflects the state at retrieval, and the deadline '30.06.23' is outdated (the call "
            "closed on 27 Sep 2022)."
        ),
        "source_url": NPOO_KI_SOURCE_URL,
        "source_url_note": NPOO_KI_SOURCE_URL_NOTE,
        "retrieved_at": NPOO_KI_RETRIEVED_AT,
        "text": page_text,
    }

    # A notice title is the non-empty line right before "Sadržaj:".
    title_idx = [
        i - 1
        for i in range(start + 1, len(lines))
        if lines[i].strip() == CONTENT and i - 1 > start and lines[i - 1].strip()
    ]
    notices: list[Notice] = []
    for n, ti in enumerate(title_idx):
        end = title_idx[n + 1] if n + 1 < len(title_idx) else len(lines)
        notices.append(_parse_one(lines, ti, end, doc_prefix, issues))

    _dedupe_ids(notices)
    return NoticesResult(notices, call_page, issues)


def _parse_one(
    lines: list[str], ti: int, end: int, doc_prefix: str, issues: list[dict[str, Any]]
) -> Notice:
    title = lines[ti].strip()
    body: list[str] = []
    attachments: list[str] = []
    updated: datetime | None = None
    in_attachments = False
    for ln in lines[ti + 2 : end]:
        if (u := _updated(ln)) is not None:
            updated = u
            continue
        if ln.strip() == ATTACHMENTS:
            in_attachments = True
            continue
        if in_attachments:
            if ln.strip():
                attachments.append(ln.strip())
        elif updated is None:
            body.append(ln.rstrip())
        elif ln.strip():
            issues.append(
                {"problem": "text_after_last_updated", "title": title, "line": ti + 1,
                 "text": ln.strip()}
            )  # fmt: skip

    td = title_date(title)
    if updated is None:
        details = "no 'Posljednje ažuriranje' line (file truncated?)"
        while body and not body[-1].strip():
            body.pop()
        tail = body[-1].strip() if body else ""
        if tail and UPDATED_PREFIX.startswith(tail):  # e.g. "Pos" at the end of the file
            body.pop()
            details += f"; dropped truncated last line {tail!r}"
        issues.append(
            {"problem": "missing_last_updated", "title": title, "line": ti + 1, "details": details}
        )
    if td is None and updated is None:
        issues.append({"problem": "no_date", "title": title, "line": ti + 1})
    if td and updated and updated.date() < td:
        issues.append({"problem": "last_updated_before_title_date", "title": title, "line": ti + 1})
    published = td or (updated.date() if updated else None)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()
    return Notice(
        doc_id=f"{doc_prefix}_{published:%Y%m%d}" if published else f"{doc_prefix}_line{ti + 1}",
        doc_type="notice",
        title=title,
        published=published.isoformat() if published else None,
        published_source="title" if td else ("last_updated" if updated else None),
        last_updated=updated.isoformat(timespec="minutes") if updated else None,
        valid_from=published.isoformat() if published else None,
        valid_to=None,
        text=text,
        attachments=attachments,
        line_start=ti + 1,
    )


def _dedupe_ids(notices: list[Notice]) -> None:
    seen: dict[str, int] = {}
    for nt in notices:
        if nt.doc_id in seen:
            seen[nt.doc_id] += 1
            nt.doc_id = f"{nt.doc_id}_{seen[nt.doc_id]}"
        else:
            seen[nt.doc_id] = 1


def parse_notices(path: Path = DEFAULT_TXT) -> NoticesResult:
    return parse_notices_text(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- call page PDF


def clean_print_lines(lines: list[str]) -> list[str]:
    """Drop the browser print header/footer lines; normalise non-breaking spaces."""
    out = []
    for ln in lines:
        ln = PRIVATE_USE_RE.sub("", ln.replace("\xa0", " ")).rstrip()
        if any(r.match(ln.strip()) for r in PRINT_NOISE_RES):
            continue
        out.append(ln)
    return out


def _paragraphs(lines: list[str]) -> str:
    """Re-join visually wrapped lines; blank lines separate paragraphs."""
    paras: list[list[str]] = [[]]
    for ln in lines:
        if ln.strip():
            paras[-1].append(ln.strip())
        elif paras[-1]:
            paras.append([])
    return "\n\n".join(" ".join(p).strip() for p in paras if p)


def _split_attachments(lines: list[str]) -> tuple[list[str], list[str]]:
    """Lines after "PRILOZI:" -> (attachment names, rest). A name may wrap; it ends in an extension."""
    attachments: list[str] = []
    pending: list[str] = []
    consumed = 0
    for k, ln in enumerate(lines):
        if not ln.strip():
            continue
        pending.append(ln.strip())
        if ATTACHMENT_EXT_RE.search(ln.strip()):
            attachments.append(" ".join(pending))
            pending = []
            consumed = k + 1
        elif len(pending) > 3:  # not a wrapped file name: the next title has started
            break
    return attachments, lines[consumed:]


def parse_call_page_lines(
    lines: list[str],
    call: str = "npoo_ki",
    retrieved_at: str = CALL_PAGE_PDF_RETRIEVED_AT,
) -> NoticesResult:
    """Parse the (already extracted) text lines of a call page saved as PDF."""
    info = CALLS[call]
    lines = clean_print_lines(lines)
    issues: list[dict[str, Any]] = []
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == SECTION_START)
    except StopIteration:
        return NoticesResult([], {}, [{"problem": "no_notices_section", "line": None}])

    page_text = _paragraphs(lines[:start])
    m = CALL_PUBLISHED_RE.search("\n".join(ln.strip() for ln in lines[:start]))
    published = datetime.strptime(m.group(1), "%d.%m.%y").date().isoformat() if m else None
    if published is None:
        issues.append({"problem": "call_page_no_publication_date", "line": None})
    call_page = {
        "doc_id": f"{call}_call_page",
        "doc_type": "call_page",
        "call_code": info["call_code"],
        "title": "Stranica poziva (sažetak, status, rokovi)",
        "published": published,
        "valid_from": published,
        "valid_to": None,
        "version_id": "snapshot",
        "note": (
            f"Snapshot of the call web page on {retrieved_at}; status and deadlines reflect the "
            "state at retrieval (the deadline shown may be outdated)."
        ),
        "source_url": info["source_url"],
        "source_url_note": None,
        "retrieved_at": retrieved_at,
        "split": "corpus",
        "text": page_text,
    }

    content_idx = [i for i in range(start + 1, len(lines)) if lines[i].strip() == PDF_CONTENT]
    notices: list[Notice] = []
    cursor = start + 1  # first line that may belong to the next title
    for n, ci in enumerate(content_idx):
        next_ci = content_idx[n + 1] if n + 1 < len(content_idx) else len(lines)
        ui = next(
            (k for k in range(ci + 1, next_ci) if PDF_UPDATED_RE.match(lines[k].strip())), None
        )
        title_lines = [ln.strip() for ln in lines[cursor:ci] if ln.strip()]
        title = " ".join(title_lines)
        if not title:
            issues.append({"problem": "empty_title", "line": ci + 1})
        body_end = ui if ui is not None else next_ci
        attachments: list[str] = []
        cursor = body_end + 1
        if ui is None:
            issues.append({"problem": "missing_last_updated", "title": title, "line": ci + 1})
        elif cursor < len(lines) and lines[cursor].strip() == PDF_ATTACHMENTS:
            attachments, rest = _split_attachments(lines[cursor + 1 : next_ci])
            cursor = next_ci - len(rest)
        updated = None
        if ui is not None:
            um = PDF_UPDATED_RE.match(lines[ui].strip())
            updated = datetime.strptime(f"{um.group(1)} {um.group(2)}", "%d.%m.%y %H:%M")
        td = title_date(title)
        if td and updated and updated.date() < td:
            issues.append({"problem": "last_updated_before_title_date", "title": title})
        pub = td or (updated.date() if updated else None)
        if pub is None:
            issues.append({"problem": "no_date", "title": title, "line": ci + 1})
        notices.append(
            Notice(
                doc_id=f"{call}_notice_{pub:%Y%m%d}" if pub else f"{call}_notice_line{ci + 1}",
                doc_type="notice",
                title=title,
                published=pub.isoformat() if pub else None,
                published_source="title" if td else ("last_updated" if updated else None),
                last_updated=updated.isoformat(timespec="minutes") if updated else None,
                valid_from=pub.isoformat() if pub else None,
                valid_to=None,
                text=_paragraphs(lines[ci + 1 : body_end]),
                attachments=attachments,
                line_start=cursor,
                source_url=info["source_url"],
                source_url_note=None,
                retrieved_at=retrieved_at,
                call_code=info["call_code"],
            )
        )
    # Lines after the last notice are the site footer; nothing to keep.
    _dedupe_ids(notices)
    return NoticesResult(notices, call_page, issues)


def call_page_pdf_path(call: str) -> Path:
    return RAW_DIR / call / "notices" / "poziv_stranica.pdf"


def parse_call_page_pdf(call: str, path: Path | None = None) -> NoticesResult:
    import pymupdf

    with pymupdf.open(path or call_page_pdf_path(call)) as doc:
        lines = [ln for page in doc for ln in page.get_text().splitlines()]
    return parse_call_page_lines(lines, call)


def write_jsonl(records: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def summary(res: NoticesResult) -> str:
    out = [f"Notices: {len(res.notices)}; issues: {len(res.issues)}"]
    for nt in sorted(res.notices, key=lambda n: n.published or ""):
        out.append(
            f"  {nt.published} ({nt.published_source}), updated {nt.last_updated}: {nt.title[:70]}"
        )
    for i in res.issues:
        out.append(f"  ISSUE {i['problem']} (line {i.get('line')}): {i.get('title', '')[:60]}")
    out.append(
        f"Call page: published {res.call_page.get('published')}, "
        f"{len(res.call_page.get('text', ''))} chars"
    )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse notices.txt into one document per notice.")
    parser.add_argument("--txt", type=Path, default=None, help="hand-copied notices.txt")
    parser.add_argument(
        "--call",
        choices=sorted(CALLS),
        default=None,
        help="parse data/raw/<call>/notices/poziv_stranica.pdf",
    )
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.call:
        res = parse_call_page_pdf(args.call)
        args.out_dir = args.out_dir or PROCESSED_DIR / args.call
    else:
        res = parse_notices(args.txt or DEFAULT_TXT)
        args.out_dir = args.out_dir or DEFAULT_OUT_DIR
    write_jsonl([asdict(n) for n in res.notices], args.out_dir / "notices.jsonl")
    write_jsonl([res.call_page], args.out_dir / "call_page.jsonl")
    write_jsonl(res.issues, args.out_dir / "notices_parse_issues.jsonl")
    print(summary(res))
    print(f"Written to {args.out_dir}: notices.jsonl, call_page.jsonl, notices_parse_issues.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())

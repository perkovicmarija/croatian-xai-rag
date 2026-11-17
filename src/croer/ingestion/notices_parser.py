"""Parser for notices.txt: text copied by hand from the call's web page.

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
    python -m croer.ingestion.notices_parser [--txt PATH] [--out-dir DIR]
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
}  # fmt: skip
TITLE_DATE_RE = re.compile(
    r"\((\d{1,2})\.\s*(" + "|".join(MONTHS) + r"),?\s*(\d{4})\.?(?:\s*godine\.?)?\)",
    re.IGNORECASE,
)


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
    line_start: int = 0  # 1-based line of the title in notices.txt
    source_url: str | None = NPOO_KI_SOURCE_URL
    source_url_note: str | None = NPOO_KI_SOURCE_URL_NOTE
    retrieved_at: str = NPOO_KI_RETRIEVED_AT


def title_date(title: str) -> date | None:
    m = TITLE_DATE_RE.search(title)
    if not m:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))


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
    parser.add_argument("--txt", type=Path, default=DEFAULT_TXT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args(argv)

    res = parse_notices(args.txt)
    write_jsonl([asdict(n) for n in res.notices], args.out_dir / "notices.jsonl")
    write_jsonl([res.call_page], args.out_dir / "call_page.jsonl")
    write_jsonl(res.issues, args.out_dir / "notices_parse_issues.jsonl")
    print(summary(res))
    print(f"Written to {args.out_dir}: notices.jsonl, call_page.jsonl, notices_parse_issues.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())

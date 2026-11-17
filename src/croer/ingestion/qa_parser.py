"""Parser for the official "Pitanja i odgovori" (Q&A) PDF of a funding call.

The PDF is laid out as a two-column table: field labels on the left
("Redni broj", "Oznaka", "Pitanje", ...) and values on the right. Plain text
extraction puts list markers ("1.", "2.") out of order, so lines are read with
coordinates, split into label/value columns and ordered by their y position.

Every block that starts with "Redni broj" is validated. Blocks that are
incomplete or out of order are NOT repaired; they are written to the issues
file with page numbers and raw lines for manual review (no guessing). Q&A answers
are evaluation data and must never enter the corpus (docs/data_sources.md, data rules).

Manual corrections (in git) are applied from data/annotations/qa_manual_fixes.jsonl:
    {"action": "set_field", "item_no": "3.53", "code": "289vaJ5V3",
     "field": "answer_date", "value": null, "note": "..."}
    {"action": "link_duplicates", "codes": ["...", "..."], "note": "..."}
    {"action": "unlink_duplicates", "codes": ["...", "..."], "note": "..."}
    {"action": "topic_group", "topic": "tg_...", "codes": ["...", "..."], "note": "..."}
A topic_group fix covers the whole dup_group of every listed code; the topic becomes
the item's ``topic_id`` (the unit of the train/validation/test split).
A set_field fix must name both item_no and code; a fix that matches no block is reported.

Withdrawn answers (Tranzicija 2024): instead of "Datum odgovora" the block has "Datum
povlačenja odgovora" (date the answer was withdrawn). The question is kept with
``withdrawn = True`` and ``withdrawn_date``; ``answer`` holds the withdrawn text, and the
correction usually follows as an addendum. These are natural outdated cases.

An addendum dated "Invalid DateTime" in the source is kept with ``date = None`` and
``date_raw = "Invalid DateTime"`` and reported as a warning (never guessed).

Usage:
    python -m croer.ingestion.qa_parser                                  # KI
    python -m croer.ingestion.qa_parser --call npoo_tranzicija_2024      # another call
    python -m croer.ingestion.qa_parser [--pdf PATH] [--out-dir DIR] [--fixes PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from croer.ingestion import qa_duplicates as dups
from croer.ingestion.sources import (
    CALL_PAGE_PDF_RETRIEVED_AT,
    CALLS,
    NPOO_KI_RETRIEVED_AT,
    NPOO_KI_SOURCE_URL,
    NPOO_KI_SOURCE_URL_NOTE,
)
from croer.paths import ANNOTATIONS_DIR, PROCESSED_DIR, RAW_DIR

DEFAULT_PDF = RAW_DIR / "npoo_ki" / "qa" / "Komercijalizacija_inovacija_pitanja_i_odgovori.pdf"
DEFAULT_FIXES = ANNOTATIONS_DIR / "qa_manual_fixes.jsonl"
DEFAULT_OUT_DIR = PROCESSED_DIR / "npoo_ki"
SOURCE_DOC = "npoo_ki_qa"

# Layout constants measured on the NPOO KI Q&A PDF (labels end left of x=150).
VALUE_COLUMN_X = 150.0
ROW_TOLERANCE = 2.5  # points; lines closer than this in y belong to one row

ITEM_NO = "Redni broj"
CODE = "Oznaka"
QUESTION = "Pitanje"
RECEIVED = "Datum zaprimanja pitanja"
ANSWER = "Odgovor"
ANSWERED = "Datum odgovora"
AMENDMENTS = "Nadopune"
AMENDMENT = "Nadopuna"
AMENDED = "Datum nadopune"
WITHDRAWN = "Datum povlačenja odgovora"
LABELS = {
    ITEM_NO, CODE, QUESTION, RECEIVED, ANSWER, ANSWERED, WITHDRAWN, AMENDMENTS, AMENDMENT, AMENDED,
}  # fmt: skip
INVALID_DATETIME = "Invalid DateTime"

MAIN_FIELDS = [ITEM_NO, CODE, QUESTION, RECEIVED, ANSWER, ANSWERED]
WITHDRAWN_FIELDS = [ITEM_NO, CODE, QUESTION, RECEIVED, ANSWER, WITHDRAWN]
AMENDMENT_FIELDS = [ITEM_NO, AMENDMENT, AMENDED]

CATEGORY_RE = re.compile(r"^(\d+)\. kategorija - (.+) \((\d+)\)$")
FOOTER_RE = re.compile(r"^(\d{2}\.\d{2}\.\d{4}\. \d{2}:\d{2}|PITANJA I ODGOVORI POZIVA\s+\d+/\d+)$")
TITLE_RE = re.compile(r"^NPOO\.\S+ - \S")  # "<call code> - <call name>" on page 1
MAIN_NO_RE = re.compile(r"^(\d+)\.(\d+)\.$")
AMENDMENT_NO_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)\.$")
CODE_RE = re.compile(r"^[A-Za-z0-9]{6,10}$")
DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
NO_PRIOR_OPINION = "bez uvida u konkretnu prijavu"

# A lost combining caron is extracted as NUL ("knjiz\x00nica"). Deterministic fix.
CARON_FIX = {"z\x00": "ž", "c\x00": "č", "s\x00": "š", "Z\x00": "Ž", "C\x00": "Č", "S\x00": "Š"}

# Item fields that a manual fix may set, mapped to the PDF label they replace.
FIXABLE_FIELDS = {
    "question": QUESTION,
    "received_date": RECEIVED,
    "answer": ANSWER,
    "answer_date": ANSWERED,
}


# --------------------------------------------------------------------------- manual fixes


@dataclass
class ManualFixes:
    set_fields: dict[tuple[str, str], list[dict[str, Any]]] = field(default_factory=dict)
    links: list[list[str]] = field(default_factory=list)
    unlinks: list[list[str]] = field(default_factory=list)
    topics: list[tuple[str, list[str]]] = field(default_factory=list)

    def overrides(self, item_no: str | None, code: str | None) -> dict[str, dict[str, Any]]:
        """Fixes for one block, keyed by item field name."""
        key = ((item_no or "").rstrip("."), code or "")
        return {f["field"]: f for f in self.set_fields.get(key, [])}


def load_fixes(path: Path | None) -> ManualFixes:
    fixes = ManualFixes()
    if path is None or not path.exists():
        return fixes
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        action = rec.get("action")
        if action == "set_field":
            if rec.get("field") not in FIXABLE_FIELDS:
                raise ValueError(f"{path}:{n}: field must be one of {sorted(FIXABLE_FIELDS)}")
            key = (str(rec["item_no"]).rstrip("."), rec["code"])
            fixes.set_fields.setdefault(key, []).append(rec)
        elif action in ("link_duplicates", "unlink_duplicates"):
            codes = rec.get("codes") or []
            if len(codes) < 2:
                raise ValueError(f"{path}:{n}: {action} needs at least two codes")
            (fixes.links if action == "link_duplicates" else fixes.unlinks).append(codes)
        elif action == "topic_group":
            topic, codes = rec.get("topic"), rec.get("codes") or []
            if not (isinstance(topic, str) and topic.startswith("tg_")) or len(codes) < 2:
                raise ValueError(f"{path}:{n}: topic_group needs 'topic' (tg_...) and 2+ codes")
            fixes.topics.append((topic, codes))
        else:
            raise ValueError(f"{path}:{n}: unknown action {action!r}")
    return fixes


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class Event:
    """One logical line of the PDF after layout processing."""

    kind: str  # "label" | "value" | "category" | "stray"
    text: str
    page: int  # 1-based


def _clean(text: str) -> str:
    return text.replace("\xa0", " ").rstrip()


def visible_x0(chars: list[dict[str, Any]], default: float) -> float:
    """x of the first visible character of a line.

    Some answers indent list items with non-breaking spaces (Tranzicija 2022, Q&A 1.48: the NACE
    list), so the line box starts left of the value column although the text does not. The
    column is therefore decided by the first non-whitespace character, not by the line box.
    """
    for ch in chars:
        if ch["c"].strip():
            return float(ch["bbox"][0])
    return default


def page_events(page: Any, page_no: int) -> list[Event]:
    """Turn one PyMuPDF page into ordered events (labels, value rows, headings)."""
    raw = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            chars = [ch for span in line["spans"] for ch in span["chars"]]
            text = _clean("".join(ch["c"] for ch in chars))
            if text.strip() and not FOOTER_RE.match(text.strip()):
                raw.append((line["bbox"][1], visible_x0(chars, line["bbox"][0]), text))

    raw.sort()
    rows: list[list[tuple[float, float, str]]] = []
    for item in raw:
        if rows and item[0] - rows[-1][0][0] < ROW_TOLERANCE:
            rows[-1].append(item)
        else:
            rows.append([item])

    events: list[Event] = []
    for row in rows:
        left = [t for _, x, t in sorted(row, key=lambda r: r[1]) if x < VALUE_COLUMN_X]
        right = [t for _, x, t in sorted(row, key=lambda r: r[1]) if x >= VALUE_COLUMN_X]
        for text in left:
            events.append(_classify_left(text.strip(), page_no))
        if right:
            events.append(Event("value", " ".join(t.strip() for t in right), page_no))
    return events


def _classify_left(text: str, page_no: int) -> Event:
    if text in LABELS:
        return Event("label", text, page_no)
    if CATEGORY_RE.match(text):
        return Event("category", text, page_no)
    if TITLE_RE.match(text):
        return Event("title", text, page_no)
    return Event("stray", text, page_no)


def pdf_events(pdf_path: Path) -> list[Event]:
    import pymupdf  # local import: only needed when reading a real PDF

    with pymupdf.open(pdf_path) as doc:
        return [e for i, page in enumerate(doc) for e in page_events(page, i + 1)]


# --------------------------------------------------------------------------- blocks


@dataclass
class Block:
    """Events between two "Redni broj" labels."""

    category_no: int | None
    category_name: str | None
    fields: list[tuple[str, list[Event]]] = field(default_factory=list)
    label_pages: set[int] = field(default_factory=set)

    @property
    def pages(self) -> list[int]:
        return sorted({e.page for _, evs in self.fields for e in evs} | self.label_pages)

    def raw(self) -> list[dict[str, Any]]:
        out = []
        for label, evs in self.fields:
            out.append({"label": label, "lines": [{"page": e.page, "text": e.text} for e in evs]})
        return out


@dataclass
class Category:
    no: int
    name: str
    declared_count: int


def split_blocks(events: list[Event]) -> tuple[list[Block], list[Category], list[dict]]:
    """Group events into blocks; returns blocks, category headers and structural issues."""
    blocks: list[Block] = []
    categories: list[Category] = []
    issues: list[dict] = []
    cat_no: int | None = None
    cat_name: str | None = None
    current: Block | None = None

    title_seen = False
    for ev in events:
        if ev.kind == "category":
            m = CATEGORY_RE.match(ev.text)
            assert m
            cat_no, cat_name = int(m.group(1)), m.group(2)
            categories.append(Category(cat_no, cat_name, int(m.group(3))))
            current = None
        elif ev.kind == "title":
            title_seen = True
        elif title_seen and not categories and ev.kind in ("stray", "value"):
            continue  # the document title wraps onto the next line(s) before the first category
        elif ev.kind == "stray":
            issues.append(_issue(None, "unexpected_text_in_label_column", [ev.page], text=ev.text))
        elif ev.kind == "label" and ev.text == ITEM_NO:
            current = Block(cat_no, cat_name)
            current.fields.append((ITEM_NO, []))
            current.label_pages.add(ev.page)
            blocks.append(current)
        elif current is None:
            issues.append(_issue(None, "text_outside_block", [ev.page], text=ev.text))
        elif ev.kind == "label":
            current.fields.append((ev.text, []))
            current.label_pages.add(ev.page)
        else:
            current.fields[-1][1].append(ev)
    return blocks, categories, issues


# --------------------------------------------------------------------------- items


@dataclass
class Amendment:
    item_no: str
    text: str
    date: str | None
    date_raw: str | None = None  # source value when it is not a valid date ("Invalid DateTime")


@dataclass
class QAItem:
    source_doc: str
    category_no: int
    category_name: str
    item_no: str
    code: str
    question: str
    received_date: str
    answer: str
    answer_date: str | None
    amendments: list[Amendment]
    page_start: int
    page_end: int
    no_prior_opinion: bool
    text_repairs: list[str]
    manual_fixes: list[dict[str, Any]] = field(default_factory=list)
    dup_group: str | None = None
    topic_id: str | None = None
    withdrawn: bool = False
    withdrawn_date: str | None = None
    source_url: str | None = NPOO_KI_SOURCE_URL
    source_url_note: str | None = NPOO_KI_SOURCE_URL_NOTE
    retrieved_at: str = NPOO_KI_RETRIEVED_AT


def _issue(block: Block | None, problem: str, pages: list[int], **details: Any) -> dict:
    rec: dict[str, Any] = {"problem": problem, "pages": pages}
    if block is not None:
        rec["item_no"] = _single(block, ITEM_NO)
        rec["code"] = _single(block, CODE)
        rec["category_no"] = block.category_no
        rec["raw"] = block.raw()
    rec.update(details)
    return rec


def _texts(block: Block, label: str) -> list[str] | None:
    for lab, evs in block.fields:
        if lab == label:
            return [e.text for e in evs]
    return None


def _single(block: Block, label: str) -> str | None:
    vals = _texts(block, label)
    return vals[0].strip() if vals and len(vals) == 1 else None


def _join(lines: list[str]) -> tuple[str, list[str]]:
    text = "\n".join(lines).strip()
    repairs = []
    if "\x00" in text:
        for bad, good in CARON_FIX.items():
            text = text.replace(bad, good)
        repairs.append("nul_caron")
    return text, repairs


def _iso(value: str | None) -> str | None:
    if value is None or not DATE_RE.match(value):
        return None
    return datetime.strptime(value, "%d.%m.%Y").date().isoformat()


def validate_main(block: Block, overridden: frozenset[str] = frozenset()) -> list[str]:
    """Problems with a main (question) block; empty list means clean.

    ``overridden`` holds PDF labels whose value comes from a manual fix; their
    content is not validated because the fix replaces it.
    """
    labels = [lab for lab, _ in block.fields]
    fields = WITHDRAWN_FIELDS if WITHDRAWN in labels else MAIN_FIELDS
    expected = fields + ([AMENDMENTS] if labels[-1:] == [AMENDMENTS] else [])
    problems = []
    if labels != expected:
        problems.append(f"labels {labels} != expected {expected}")
        return problems
    if block.category_no is None:
        problems.append("block before any category header")
    for lab in fields:
        if lab not in overridden and not _texts(block, lab):
            problems.append(f"empty field {lab!r}")
    for lab in (ITEM_NO, CODE, RECEIVED, ANSWERED, WITHDRAWN):
        if lab not in fields:
            continue
        if lab not in overridden and _texts(block, lab) and _single(block, lab) is None:
            problems.append(f"field {lab!r} spans several lines")
    item_no = _single(block, ITEM_NO) or ""
    m = MAIN_NO_RE.match(item_no)
    if not m:
        problems.append(f"bad item number {item_no!r}")
    elif int(m.group(1)) != block.category_no:
        problems.append(f"item {item_no} not in category {block.category_no}")
    if (code := _single(block, CODE)) and not CODE_RE.match(code):
        problems.append(f"bad code {code!r}")
    received, answered = _iso(_single(block, RECEIVED)), _iso(_single(block, ANSWERED))
    if RECEIVED not in overridden and _single(block, RECEIVED) and not received:
        problems.append(f"bad date {_single(block, RECEIVED)!r}")
    if ANSWERED not in overridden and _single(block, ANSWERED) and not answered:
        problems.append(f"bad date {_single(block, ANSWERED)!r}")
    if received and answered and answered < received:
        problems.append("answer date before received date")
    if WITHDRAWN in fields:
        withdrawn = _iso(_single(block, WITHDRAWN))
        if not withdrawn:
            problems.append(f"bad withdrawal date {_single(block, WITHDRAWN)!r}")
        elif received and withdrawn < received:
            problems.append("withdrawal date before received date")
    return problems


def validate_amendment(block: Block, parent_item_no: str | None) -> list[str]:
    labels = [lab for lab, _ in block.fields]
    problems = []
    if labels != AMENDMENT_FIELDS:
        problems.append(f"amendment labels {labels} != expected {AMENDMENT_FIELDS}")
        return problems
    item_no = _single(block, ITEM_NO) or ""
    if parent_item_no is None or not item_no.startswith(parent_item_no):
        problems.append(f"amendment {item_no!r} does not follow its parent ({parent_item_no!r})")
    if not _texts(block, AMENDMENT):
        problems.append("empty amendment text")
    raw_date = _single(block, AMENDED)
    if not _iso(raw_date) and raw_date != INVALID_DATETIME:
        problems.append(f"bad amendment date {raw_date!r}")
    return problems


def _is_amendment(block: Block) -> bool:
    return bool(AMENDMENT_NO_RE.match(_single(block, ITEM_NO) or ""))


def build_items(
    blocks: list[Block], fixes: ManualFixes | None = None
) -> tuple[list[QAItem], list[dict]]:
    """Validate blocks, apply manual fixes, attach amendments, collect issues."""
    fixes = fixes or ManualFixes()
    used: set[tuple[str, str]] = set()
    items: list[QAItem] = []
    issues: list[dict] = []
    i = 0
    while i < len(blocks):
        block = blocks[i]
        if _is_amendment(block):  # amendment without a valid parent right before it
            issues.append(_issue(block, "orphan_amendment", block.pages))
            i += 1
            continue

        ovr = fixes.overrides(_single(block, ITEM_NO), _single(block, CODE))
        if ovr:
            used.add(((_single(block, ITEM_NO) or "").rstrip("."), _single(block, CODE) or ""))
        problems = validate_main(block, frozenset(FIXABLE_FIELDS[f] for f in ovr))
        has_amendments = [lab for lab, _ in block.fields][-1:] == [AMENDMENTS]
        amend_blocks: list[Block] = []
        j = i + 1
        while has_amendments and j < len(blocks) and _is_amendment(blocks[j]):
            amend_blocks.append(blocks[j])
            j += 1
        if has_amendments and not amend_blocks:
            problems.append("'Nadopune' label without amendment blocks")
        parent_no = _single(block, ITEM_NO)
        for ab in amend_blocks:
            problems += validate_amendment(ab, parent_no.rstrip(".") if parent_no else None)

        pages = sorted({p for b in [block, *amend_blocks] for p in b.pages})
        if problems:
            rec = _issue(block, "invalid_block", pages, details=problems)
            if amend_blocks:
                rec["amendments_raw"] = [ab.raw() for ab in amend_blocks]
            issues.append(rec)
        else:
            items.append(_make_item(block, amend_blocks, pages, ovr))
            for ab in amend_blocks:
                if _single(ab, AMENDED) == INVALID_DATETIME:
                    issues.append(
                        {"problem": "amendment_date_invalid", "severity": "warning",
                         "item_no": _single(ab, ITEM_NO), "code": _single(block, CODE),
                         "pages": ab.pages, "details": "kept with date = None"}
                    )  # fmt: skip
        i = j
    for item_no, code in sorted(fixes.set_fields.keys() - used):
        issues.append(
            {
                "problem": "unused_manual_fix",
                "item_no": item_no,
                "code": code,
                "pages": [],
                "details": "no block with this item_no + code",
            }
        )
    return items, issues


def _make_item(
    block: Block,
    amend_blocks: list[Block],
    pages: list[int],
    overrides: dict[str, dict[str, Any]] | None = None,
) -> QAItem:
    question, rep_q = _join(_texts(block, QUESTION) or [])
    answer, rep_a = _join(_texts(block, ANSWER) or [])
    amendments = []
    repairs = rep_q + rep_a
    for ab in amend_blocks:
        text, rep = _join(_texts(ab, AMENDMENT) or [])
        repairs += rep
        raw_date = _single(ab, AMENDED)
        amendments.append(
            Amendment(
                (_single(ab, ITEM_NO) or "").rstrip("."),
                text,
                _iso(raw_date),
                None if _iso(raw_date) else raw_date,
            )
        )
    assert block.category_no is not None and block.category_name is not None
    item = QAItem(
        source_doc=SOURCE_DOC,
        category_no=block.category_no,
        category_name=block.category_name,
        item_no=(_single(block, ITEM_NO) or "").rstrip("."),
        code=_single(block, CODE) or "",
        question=question,
        received_date=_iso(_single(block, RECEIVED)) or "",
        answer=answer,
        answer_date=_iso(_single(block, ANSWERED)),
        amendments=amendments,
        page_start=pages[0],
        page_end=pages[-1],
        no_prior_opinion=NO_PRIOR_OPINION in " ".join(answer.lower().split()),
        text_repairs=sorted(set(repairs)),
        withdrawn=_texts(block, WITHDRAWN) is not None,
        withdrawn_date=_iso(_single(block, WITHDRAWN)),
    )
    for name, fix in (overrides or {}).items():
        setattr(item, name, fix.get("value"))
        item.manual_fixes.append(
            {"field": name, "value": fix.get("value"), "note": fix.get("note")}
        )
    if overrides and "answer" in overrides:
        item.no_prior_opinion = NO_PRIOR_OPINION in " ".join((item.answer or "").lower().split())
    return item


def sequence_issues(items: list[QAItem], issues: list[dict]) -> list[dict]:
    """Report missing/duplicate item numbers per category (over clean + problem blocks)."""
    seen: dict[int, list[int]] = {}
    for it in items:
        seen.setdefault(it.category_no, []).append(int(it.item_no.split(".")[1]))
    for rec in issues:
        m = MAIN_NO_RE.match(rec.get("item_no") or "")
        if m:
            seen.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    out = []
    for cat, nums in sorted(seen.items()):
        dupes = sorted({n for n in nums if nums.count(n) > 1})
        missing = sorted(set(range(1, max(nums) + 1)) - set(nums))
        if dupes or missing:
            out.append(
                {
                    "problem": "item_sequence",
                    "category_no": cat,
                    "missing": missing,
                    "duplicates": dupes,
                    "pages": [],
                }
            )
    return out


# --------------------------------------------------------------------------- main


@dataclass
class ParseResult:
    items: list[QAItem]
    issues: list[dict]
    categories: list[Category]
    n_blocks: int
    similar_pairs: list[dups.SimilarPair] = field(default_factory=list)


def add_dup_groups(
    items: list[QAItem], fixes: ManualFixes
) -> tuple[list[dups.SimilarPair], list[dict]]:
    """Set item.dup_group; return candidate pairs and issues for unknown codes."""
    codes = [it.code for it in items]
    known = set(codes)
    issues = [
        {"problem": "manual_fix_unknown_code", "codes": group, "pages": []}
        for group in fixes.links + fixes.unlinks
        if not set(group) <= known
    ]
    links = [g for g in fixes.links if set(g) <= known]
    unlinks = [g for g in fixes.unlinks if set(g) <= known]
    pairs = dups.similar_pairs([dups.normalize_question(it.question or "") for it in items])
    groups = dups.assign_groups(codes, pairs, links, unlinks)
    for it, group in zip(items, groups, strict=True):
        it.dup_group = group
    return pairs, issues


def add_topic_groups(items: list[QAItem], fixes: ManualFixes) -> list[dict]:
    """Set item.topic_id: a manual topic covers whole dup_groups; default = own dup_group.

    Questions that are not duplicates but concern the same rule or the same correction
    share a topic, and the train/validation/test split is done per topic_id.
    """
    by_code = {it.code: it for it in items}
    topic_of_dup: dict[str, str] = {}
    issues: list[dict] = []
    for topic, codes in fixes.topics:
        unknown = [c for c in codes if c not in by_code]
        if unknown:
            issues.append(
                {
                    "problem": "manual_fix_unknown_code",
                    "topic": topic,
                    "codes": unknown,
                    "pages": [],
                }
            )
        for c in codes:
            if c not in by_code:
                continue
            dg = by_code[c].dup_group or ""
            if topic_of_dup.get(dg, topic) != topic:
                issues.append(
                    {"problem": "topic_conflict", "dup_group": dg, "pages": [],
                     "topics": [topic_of_dup[dg], topic]}
                )  # fmt: skip
                continue
            topic_of_dup[dg] = topic
    for it in items:
        dg = it.dup_group or f"dg_{it.code}"
        it.topic_id = topic_of_dup.get(dg, "tg_" + dg.removeprefix("dg_"))
    return issues


def parse_events(events: list[Event], fixes: ManualFixes | None = None) -> ParseResult:
    fixes = fixes or ManualFixes()
    blocks, categories, issues = split_blocks(events)
    items, block_issues = build_items(blocks, fixes)
    issues += block_issues
    issues += sequence_issues(items, [r for r in block_issues if r["problem"] == "invalid_block"])
    pairs, dup_issues = add_dup_groups(items, fixes)
    issues += dup_issues
    issues += add_topic_groups(items, fixes)
    return ParseResult(items, issues, categories, len(blocks), pairs)


def parse_pdf(pdf_path: Path = DEFAULT_PDF, fixes_path: Path | None = DEFAULT_FIXES) -> ParseResult:
    return parse_events(pdf_events(pdf_path), load_fixes(fixes_path))


def write_jsonl(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def summary(result: ParseResult) -> str:
    n_main_issues = sum(
        1 for r in result.issues if r["problem"] in ("invalid_block", "orphan_amendment")
    )
    n_withdrawn = sum(it.withdrawn for it in result.items)
    n_undated = sum(a.date is None for it in result.items for a in it.amendments)
    n_amend = sum(len(it.amendments) for it in result.items)
    lines = [
        (f"'Redni broj' blocks found: {result.n_blocks} (questions + amendments)"),
        f"Questions parsed cleanly: {len(result.items)} (with {n_amend} amendments attached)",
        f"Blocks with problems:     {n_main_issues}",
        f"Other issues:             {len(result.issues) - n_main_issues}",
        f"Withdrawn answers kept: {n_withdrawn}; addenda without a valid date: {n_undated}",
        f"Items with NUL-caron repair: {sum(1 for it in result.items if it.text_repairs)}",
        (
            f"Answers containing 'Bez uvida u konkretnu prijavu': "
            f"{sum(it.no_prior_opinion for it in result.items)}"
        ),
        f"Manual fixes applied: {sum(len(it.manual_fixes) for it in result.items)}",
        (
            f"dup_groups: {len({it.dup_group for it in result.items})} for {len(result.items)} "
            f"questions; {_n_multi(result.items)} groups have 2+ members"
        ),
        (
            f"topics (topic_id): {len({it.topic_id for it in result.items})}; "
            f"{_n_multi(result.items, 'topic_id')} have 2+ members"
        ),
        (
            f"Similar pairs for review ({dups.REVIEW_THRESHOLD} <= ratio < {dups.AUTO_THRESHOLD}): "
            f"{sum(p.ratio < dups.AUTO_THRESHOLD for p in result.similar_pairs)}; "
            f"auto-grouped pairs (ratio >= {dups.AUTO_THRESHOLD}): "
            f"{sum(p.ratio >= dups.AUTO_THRESHOLD for p in result.similar_pairs)}"
        ),
        "Per category (parsed / declared in header):",
    ]
    for cat in result.categories:
        n = sum(1 for it in result.items if it.category_no == cat.no)
        flag = "" if n == cat.declared_count else "  <-- mismatch"
        lines.append(f"  {cat.no}. {cat.name}: {n} / {cat.declared_count}{flag}")
    return "\n".join(lines)


def _n_multi(items: list[QAItem], attr: str = "dup_group") -> int:
    sizes: dict[str | None, int] = {}
    for it in items:
        key = getattr(it, attr)
        sizes[key] = sizes.get(key, 0) + 1
    return sum(1 for n in sizes.values() if n > 1)


def call_qa_pdf(call: str) -> Path:
    """The single Q&A PDF in data/raw/<call>/qa/."""
    pdfs = sorted((RAW_DIR / call / "qa").glob("*.pdf"))
    if len(pdfs) != 1:
        raise FileNotFoundError(f"expected one Q&A PDF in data/raw/{call}/qa/, found {len(pdfs)}")
    return pdfs[0]


def call_fixes(call: str) -> Path:
    """Manual fixes of a call: KI keeps its original file name, other calls get their own."""
    if call == "npoo_ki":
        return DEFAULT_FIXES
    return ANNOTATIONS_DIR / f"{call}_qa_manual_fixes.jsonl"


def set_provenance(items: list[QAItem], call: str) -> None:
    """Replace the KI defaults with the provenance of another call."""
    if call == "npoo_ki":
        return
    for it in items:
        it.source_doc = f"{call}_qa"
        it.source_url = CALLS[call]["source_url"]
        it.source_url_note = None
        it.retrieved_at = CALL_PAGE_PDF_RETRIEVED_AT


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse the official Q&A PDF.")
    parser.add_argument("--call", choices=sorted(CALLS), default=None, help="defaults: KI")
    parser.add_argument("--pdf", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--fixes", type=Path, default=None)
    args = parser.parse_args(argv)
    call = args.call or "npoo_ki"
    pdf = args.pdf or (DEFAULT_PDF if call == "npoo_ki" else call_qa_pdf(call))
    args.out_dir = args.out_dir or PROCESSED_DIR / call
    fixes = args.fixes or call_fixes(call)

    result = parse_pdf(pdf, fixes)
    items = result.items
    set_provenance(items, call)
    write_jsonl([asdict(it) for it in items], args.out_dir / "qa_items.jsonl")
    write_jsonl(result.issues, args.out_dir / "qa_parse_issues.jsonl")
    dups.write_review_csv(
        args.out_dir / "qa_similar_pairs.csv",
        result.similar_pairs,
        [it.item_no for it in items],
        [it.code for it in items],
        [it.dup_group or "" for it in items],
        [it.question or "" for it in items],
    )
    print(summary(result))
    print(f"Written to {args.out_dir}: qa_items.jsonl, qa_parse_issues.jsonl, qa_similar_pairs.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())

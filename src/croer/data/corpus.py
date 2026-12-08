"""Build the retrieval corpus: passages from the call documents of the three NPOO calls.

Sources (data/processed/<call>/):
* layout/<doc_id>/blocks.jsonl  guidelines (UzP) and annexes, parsed by croer.ingestion.pdf_layout
* forms.jsonl                    forms and .docx/.xlsx annexes (croer.ingestion.forms_parser)
* notices.jsonl, call_page.jsonl dated notices and the call page snapshot

Legal acts (data/raw/legal) are not included yet. Official Q&A answers never enter the corpus.

Passages (decisions 18 Nov 2026):
* text blocks follow the document structure: the heading path is kept with every passage; a
  block shorter than MIN_WORDS is merged with the following blocks of the same section; a block
  longer than MAX_WORDS is split at sentence ends;
* a table of up to MAX_WORDS words is one passage (whole table); a larger table gives one passage
  per row, each with the column labels (inherited from the page where the table starts) and the
  caption; rows are written "label: value; label: value" (glossary-like tables without labels:
  "term: definition");
* notices and the call page are documents of their own; forms are one document per file.

Every passage: passage_id, doc_id, call, call_code, doc_type, version_id, valid_from, valid_to,
source_url, source_file, page, section (heading path), kind, text (valid text, struck text
removed), deleted_text, added_text, n_words, synthetic=false, split="corpus".

    PYTHONPATH=src python -m croer.data.corpus
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from croer.ingestion.sources import CALLS
from croer.paths import PROCESSED_DIR

MIN_WORDS = 30
MAX_WORDS = 300
HEADING_TYPES = {"section_header", "title"}
TEXT_TYPES = {"text", "list_item", "caption", "footnote", "code", "formula"}
SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+(?=[A-ZČĆĐŠŽ0-9•·\-–(])")

DOC_FIELDS = ("doc_id", "call", "call_code", "doc_type", "version_id", "valid_from", "valid_to",
              "source_url", "source_file")


def n_words(text: str) -> int:
    return len(text.split())


def split_long(text: str, max_words: int = MAX_WORDS) -> list[str]:
    """Split at sentence ends into chunks of at most max_words (a single longer sentence is cut
    at max_words)."""
    if n_words(text) <= max_words:
        return [text]
    chunks, cur = [], []
    for sent in SENTENCE_END.split(text):
        words = sent.split()
        while len(words) > max_words:
            if cur:
                chunks.append(" ".join(cur))
                cur = []
            chunks.append(" ".join(words[:max_words]))
            words = words[max_words:]
        if cur and len(cur) + len(words) > max_words:
            chunks.append(" ".join(cur))
            cur = []
        cur += words
    if cur:
        chunks.append(" ".join(cur))
    return chunks


# ------------------------------------------------------------------ tables


def _grid(cells: list[dict], key: str = "text") -> tuple[int, int, dict]:
    nr = max(c["row"] + c["row_span"] for c in cells)
    nc = max(c["col"] + c["col_span"] for c in cells)
    pos = {}
    for c in cells:
        pos[(c["row"], c["col"])] = (c.get(key) or "").replace("\n", " ").strip()
    return nr, nc, pos


def header_is_data(header: list[str] | None, nc: int) -> bool:
    """A two-column "term: definition" table (Glossary, key-value tables) has no column labels;
    its first row was taken as the header (P3, decision 8 Dec 2026). Recognised by the second
    header cell being a definition, not a label: more than 8 words, ending with a full stop or
    containing a digit. Real column labels in these documents never do."""
    if nc != 2 or not header or len(header) != 2:
        return False
    second = (header[1] or "").strip()
    return len(second.split()) > 8 and (second.endswith(".") or bool(re.search(r"\d", second)))


def table_rows_text(table: dict) -> tuple[str | None, list[str]]:
    """(caption, one text line per body row) using the table's column labels."""
    cells = table["cells"]
    if not cells:
        return table.get("caption"), []
    nr, nc, pos = _grid(cells)
    labels = (table.get("header") or [""] * nc) + [""] * nc
    labels = labels[:nc]
    start = table.get("header_rows") or 0
    if header_is_data(table.get("header"), nc):
        # the "header" is the table's first data row (own: header_rows 1) or inherited from
        # the page where the table starts (header_rows 0): no labels, keep every row
        labels = [""] * nc
        start = 0 if start <= 1 else start
    rows = []
    for r in range(start, nr):
        vals = [(k, pos[(r, k)]) for k in range(nc) if pos.get((r, k))]
        if not vals:
            continue
        if any(labels[k] for k, _ in vals):
            parts = [f"{labels[k]}: {v}" if labels[k] else v for k, v in vals]
            rows.append("; ".join(parts))
        elif len(vals) == 2:
            rows.append(f"{vals[0][1]}: {vals[1][1]}")  # glossary: term: definition
        else:
            rows.append(" | ".join(v for _, v in vals))
    return table.get("caption"), rows


def table_passages(block: dict) -> list[dict]:
    caption, rows = table_rows_text(block["table"])
    head = f"{caption}\n" if caption else ""
    whole = head + "\n".join(rows)
    if not rows:
        return []
    if n_words(whole) <= MAX_WORDS:
        return [{"kind": "table", "text": whole, "deleted_text": block["deleted_text"],
                 "added_text": block["added_text"], "table_rows": [0, len(rows) - 1]}]
    out = []
    for i, row in enumerate(rows):
        for part in split_long(head + row):
            out.append({"kind": "table_row", "text": part, "table_rows": [i, i],
                        "deleted_text": [d for d in block["deleted_text"] if d in row],
                        "added_text": [a for a in block["added_text"] if a in row]})
    return out


# ------------------------------------------------------------------ layout documents


def layout_passages(blocks: list[dict]) -> list[dict]:
    """Passages from the blocks of one parsed PDF, in reading order."""
    path: list[tuple[int, str]] = []  # (level, heading text)
    out: list[dict] = []
    pending: dict | None = None  # short text waiting to be merged with the next block

    def section() -> list[str]:
        return [h for _, h in path]

    def flush():
        nonlocal pending
        if pending:
            last = out[-1] if out else None
            if (n_words(pending["text"]) < MIN_WORDS and last is not None
                    and last["kind"] == "text" and last["section"] == pending["section"]
                    and n_words(last["text"]) + n_words(pending["text"]) <= MAX_WORDS):
                # short block at the end of a section: append to the previous passage
                last["text"] += "\n" + pending["text"]
                last["deleted_text"] += pending["deleted_text"]
                last["added_text"] += pending["added_text"]
            else:
                for part in split_long(pending["text"]):
                    out.append({**pending, "text": part})
            pending = None

    for b in blocks:
        if b["type"] in HEADING_TYPES:
            flush()
            level = b.get("level") or 1
            path[:] = [p for p in path if p[0] < level] + [(level, b["text"])]
            continue
        if b["type"] == "table":
            intro = None
            if pending and pending["section"] == section() and \
                    n_words(pending["text"]) < MIN_WORDS:
                intro, pending = pending, None  # short lead-in text becomes the table's intro
            flush()
            for j, p in enumerate(table_passages(b)):
                if intro and j == 0 and n_words(intro["text"]) + n_words(p["text"]) <= MAX_WORDS:
                    p = {**p, "text": intro["text"] + "\n" + p["text"],
                         "deleted_text": intro["deleted_text"] + p["deleted_text"],
                         "added_text": intro["added_text"] + p["added_text"]}
                    intro = None
                out.append({**p, "page": b["page"], "section": section()})
            if intro:
                pending = intro
                flush()
            continue
        if b["type"] not in TEXT_TYPES or not (b.get("text") or "").strip():
            continue
        text = b["text"]
        if b["type"] == "list_item" and b.get("marker"):
            text = f"{b['marker']} {text}"
        if pending and pending["section"] == section():
            pending["text"] += "\n" + text
            pending["deleted_text"] += b["deleted_text"]
            pending["added_text"] += b["added_text"]
        else:
            flush()
            pending = {"kind": "text", "text": text, "page": b["page"], "section": section(),
                       "deleted_text": list(b["deleted_text"]),
                       "added_text": list(b["added_text"])}
        if n_words(pending["text"]) >= MIN_WORDS:
            flush()
    flush()
    return out


# ------------------------------------------------------------------ forms, notices


def form_passages(rec: dict) -> list[dict]:
    out: list[dict] = []
    path: list[tuple[int, str]] = []
    pending = None
    for b in rec["blocks"]:
        if b["type"] == "heading":
            if pending:
                out.extend({**pending, "text": t} for t in split_long(pending["text"]))
                pending = None
            lvl = b.get("level") or 1
            path[:] = [p for p in path if p[0] < lvl] + [(lvl, b["text"])]
            continue
        if b["type"] == "paragraph":
            text, kind = b["text"], "text"
        elif b["type"] == "table":
            text = "\n".join(" | ".join(c.replace("\n", " ") for c in r if c.strip())
                             for r in b["rows"] if any(c.strip() for c in r))
            kind = "table"
        elif b["type"] == "sheet":
            rows: dict[int, list[str]] = {}
            for c in b["cells"]:
                rows.setdefault(c["row"], []).append(c["value"])
            text = f"List: {b['name']}\n" + "\n".join(" | ".join(v) for _, v in sorted(rows.items()))
            kind = "sheet"
        else:
            continue
        sec = [h for _, h in path]
        if pending and pending["section"] == sec and kind == "text" and pending["kind"] == "text":
            pending["text"] += "\n" + text
        else:
            if pending:
                out.extend({**pending, "text": t} for t in split_long(pending["text"]))
            pending = {"kind": kind, "text": text, "page": None, "section": sec}
        if n_words(pending["text"]) >= MIN_WORDS or kind != "text":
            out.extend({**pending, "text": t} for t in split_long(pending["text"]))
            pending = None
    if pending:
        out.extend({**pending, "text": t} for t in split_long(pending["text"]))
    # markup of forms is per file; keep it on every passage whose text contains it
    for p in out:
        p["deleted_text"] = [d for d in rec["markup"]["struck"] if d and d in p["text"]]
        p["added_text"] = [a for a in rec["markup"]["highlighted"] if a and a in p["text"]]
        p["text"] = re.sub(r"~~(.*?)~~", "", p["text"])
        p["text"] = re.sub(r"</?mark>", "", p["text"])
        p["text"] = re.sub(r"[ \t]+", " ", p["text"]).strip()
    return [p for p in out if p["text"]]


def simple_passages(rec: dict, kind: str) -> list[dict]:
    return [{"kind": kind, "text": t, "page": None, "section": [rec.get("title") or ""],
             "deleted_text": [], "added_text": []} for t in split_long(rec["text"])]


# The call page was saved after the call closed but is valid from publication. Its dynamic
# fields describe the state on the download date (status, number of Q&A, current file names),
# which was not true earlier, so they are removed (P1, decision 8 Dec 2026). The status history
# is in the dated notices.
_CALL_PAGE_DYNAMIC = [
    ("back_link", re.compile(r"^\s*POVRATAK NA LISTU POZIVA\s*")),
    ("version", re.compile(r"\s*Verzija poziva:\s*\d+")),
    ("status", re.compile(r"\s*Status:\s*[A-ZČĆŽŠĐ]+")),
    ("qa_count", re.compile(r"\s*Pitanja i odgovori \(\d+\)\s*Pretplati se\s*Pogledaj sve")),
    ("file_list", re.compile(r"\s*\bObrasci\s+Obrazac\b.*\Z", re.DOTALL)),
]


def call_page_static(text: str) -> tuple[str, list[str]]:
    """The call-page text without its dynamic fields, and the names of the fields removed."""
    removed = []
    for name, rx in _CALL_PAGE_DYNAMIC:
        text, n = rx.subn(" " if name != "file_list" else "", text, count=1)
        if n:
            removed.append(name)
    return re.sub(r"[ \t]+", " ", text).strip(), removed


# ------------------------------------------------------------------ reconstruction (KI)

# KI: the documents valid before the 2nd amendment (11.05.2022) are no longer published. The
# 2nd amendment marks its changes (struck = old text, highlighted = new text), so the earlier
# wording is reconstructed by restoring struck and dropping highlighted text (decision 18 Nov
# 2026). Confidence per document family (thesis/notes/2026-11-18-reconstruction.md):
#   exact     changed only by the 2nd amendment (Prilozi 3, 4, 5): markup = diff to the 1st
#   unchanged no markup and not listed as changed in either amendment notice
#   probable  changed by both amendments (UzP, Prilog 6): markup is most likely relative to the
#             1st amendment, which cannot be proven without that document
RECONSTRUCT = {"call": "npoo_ki", "from_version": "amend2", "version": "amend1_reconstructed",
               "valid_from": "2022-04-20", "valid_to": "2022-05-11"}
PROBABLE_FAMILIES = {"npoo_ki_uzp", "npoo_ki_annex6"}


def reconstruct_text(review: str) -> str:
    """Text before the amendment from a review string (~~struck~~, <mark>added</mark>)."""
    t = re.sub(r"<mark>.*?</mark>", " ", review, flags=re.DOTALL)
    t = re.sub(r"~~(.*?)~~", r"\1", t, flags=re.DOTALL)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" +([.,;:)])", r"\1", t)
    t = re.sub(r"\( +", "(", t)
    return t.strip()


def reconstruct_blocks(blocks: list[dict]) -> list[dict]:
    out = []
    for b in blocks:
        b = json.loads(json.dumps(b))
        if b["type"] == "table":
            for c in b["table"]["cells"]:
                c["text"] = reconstruct_text(c.get("review") or c.get("text") or "")
                c["deleted_text"], c["added_text"] = [], []
        elif b.get("review") is not None:
            b["text"] = reconstruct_text(b["review"])
        b["deleted_text"], b["added_text"] = [], []
        out.append(b)
    return out


def reconstruct_form(rec: dict) -> dict:
    rec = json.loads(json.dumps(rec))
    for b in rec["blocks"]:
        if b["type"] in ("paragraph", "heading"):
            b["text"] = reconstruct_text(b["text"])
        elif b["type"] == "table":
            b["rows"] = [[reconstruct_text(c) for c in r] for r in b["rows"]]
    rec["markup"] = {"struck": [], "highlighted": []}
    return rec


def _reconstructed_meta(meta: dict, has_markup: bool) -> dict:
    fam = meta["doc_id"][: -(len(meta["version_id"]) + 1)]
    conf = "probable" if fam in PROBABLE_FAMILIES else ("exact" if has_markup else "unchanged")
    return {**meta, "doc_id": f"{fam}_{RECONSTRUCT['version']}",
            "version_id": RECONSTRUCT["version"], "valid_from": RECONSTRUCT["valid_from"],
            "valid_to": RECONSTRUCT["valid_to"], "reconstructed_from_markup": True,
            "reconstructed_from": meta["doc_id"], "reconstruction_confidence": conf}


# ------------------------------------------------------------------ build


def _with_meta(doc: dict, passages: list[dict]) -> list[dict]:
    out = []
    for i, p in enumerate(passages):
        rec = {"passage_id": f"{doc['doc_id']}#{i:04d}", **{k: doc.get(k) for k in DOC_FIELDS},
               "page": p.get("page"), "section": p.get("section") or [], "kind": p["kind"],
               "text": p["text"], "deleted_text": p.get("deleted_text", []),
               "added_text": p.get("added_text", []), "n_words": n_words(p["text"]),
               "synthetic": False, "split": "corpus"}
        if "table_rows" in p:
            rec["table_rows"] = p["table_rows"]
        if doc.get("reconstructed_from_markup"):
            rec["reconstructed_from_markup"] = True
            rec["reconstruction_confidence"] = doc["reconstruction_confidence"]
        out.append(rec)
    return out


def build_call(call: str) -> tuple[list[dict], list[dict]]:
    base = PROCESSED_DIR / call
    docs, passages = [], []
    for d in sorted((base / "layout").iterdir()):
        blocks = [json.loads(x) for x in (d / "blocks.jsonl").read_text(encoding="utf-8")
                  .splitlines()]
        if not blocks:
            continue
        meta = {k: blocks[0].get(k) for k in DOC_FIELDS}
        docs.append({**meta, "source": "layout", "pages": len({b["page"] for b in blocks})})
        passages += _with_meta(meta, layout_passages(blocks))
        if call == RECONSTRUCT["call"] and meta["version_id"] == RECONSTRUCT["from_version"]:
            marked = any(b.get("deleted_text") or b.get("added_text") for b in blocks)
            rmeta = _reconstructed_meta(meta, marked)
            docs.append({**rmeta, "source": "layout"})
            passages += _with_meta(rmeta, layout_passages(reconstruct_blocks(blocks)))
    for line in (base / "forms.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        meta = {k: rec.get(k) for k in DOC_FIELDS}
        docs.append({**meta, "source": "forms"})
        passages += _with_meta(meta, form_passages(rec))
        if call == RECONSTRUCT["call"] and meta["version_id"] == RECONSTRUCT["from_version"]:
            marked = bool(rec["markup"]["struck"])  # form highlights are the amendment label
            rmeta = _reconstructed_meta(meta, marked)
            docs.append({**rmeta, "source": "forms"})
            passages += _with_meta(rmeta, form_passages(reconstruct_form(rec)))
    for name, kind in (("notices.jsonl", "notice"), ("call_page.jsonl", "call_page")):
        f = base / name
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            meta = {**{k: rec.get(k) for k in DOC_FIELDS}, "call": call,
                    "call_code": rec.get("call_code") or CALLS[call]["call_code"]}
            extra = {}
            if kind == "call_page":
                text, removed = call_page_static(rec["text"])
                rec = {**rec, "text": text}
                extra = {"dynamic_fields_removed": removed}
            docs.append({**meta, "source": name, "published": rec.get("published"), **extra})
            passages += _with_meta(meta, simple_passages(rec, kind))
    return docs, passages


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=PROCESSED_DIR / "corpus.jsonl")
    args = ap.parse_args(argv)
    all_docs, all_passages = [], []
    for call in sorted(CALLS):
        docs, passages = build_call(call)
        all_docs += docs
        all_passages += passages
        print(f"{call}: {len(docs)} documents, {len(passages)} passages")
    with args.out.open("w", encoding="utf-8") as fh:
        for p in all_passages:
            fh.write(json.dumps(p, ensure_ascii=False) + "\n")
    docs_out = args.out.with_name("corpus_docs.jsonl")
    with docs_out.open("w", encoding="utf-8") as fh:
        for d in all_docs:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"total: {len(all_docs)} documents, {len(all_passages)} passages -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

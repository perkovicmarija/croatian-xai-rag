"""Reader for call forms and annexes published as Word (.docx) and Excel (.xlsx) files.

These files are read directly (python-docx, openpyxl), not through a PDF parser or Azure.

Output: one record per file in data/processed/<call>/forms.jsonl with version metadata from
data/raw_manifest.tsv and
* ``blocks``: the content in reading order. docx: ``heading`` / ``paragraph`` / ``table``
  blocks (a table is a list of rows of cell texts; horizontally merged cells appear once);
  xlsx: one ``sheet`` block per worksheet (non-empty cells with cached values and formulas,
  merged ranges, drop-down lists);
* ``text``: a plain rendering of the blocks (tables as ``|``-separated rows);
* ``markup``: amendment markup kept as in the source: text highlighted in Word (shown in
  ``text`` as ``<mark>..</mark>``), struck-through text (``~~..~~``; usually wording removed by
  the amendment) and counts of tracked insertions/deletions. Deleted tracked text is not in
  ``text``; inserted tracked text is.

Usage:
    python -m croer.ingestion.forms_parser [--call npoo_ki] [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import warnings
from pathlib import Path

from croer.data.manifest import read_manifest
from croer.ingestion.sources import CALLS
from croer.paths import PROCESSED_DIR, RAW_DIR

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SUFFIXES = {".docx", ".xlsx"}


# ---------------------------------------------------------------- docx


def _run_props(r) -> tuple[bool, bool]:
    """(highlighted, struck) for a w:r element."""
    rpr = r.find(f"{W}rPr")
    if rpr is None:
        return False, False
    hl = rpr.find(f"{W}highlight")
    highlighted = hl is not None and hl.get(f"{W}val") not in (None, "none")
    shd = rpr.find(f"{W}shd")  # some editors mark changes with run shading instead
    if shd is not None and (shd.get(f"{W}fill") or "").upper() in {"FFFF00", "YELLOW"}:
        highlighted = True
    struck = any(
        (e := rpr.find(f"{W}{tag}")) is not None and e.get(f"{W}val") not in ("0", "false")
        for tag in ("strike", "dstrike")
    )
    return highlighted, struck


def _run_text(r) -> str:
    out = []
    for el in r:
        if el.tag == f"{W}t":
            out.append(el.text or "")
        elif el.tag == f"{W}tab":
            out.append("\t")
        elif el.tag in (f"{W}br", f"{W}cr"):
            out.append("\n")
    return "".join(out)


def paragraph_text(p, markup: dict) -> str:
    """Text of a w:p with runs inside hyperlinks and tracked insertions; deletions skipped."""
    parts: list[tuple[str, bool, bool]] = []
    for r in p.iter(f"{W}r"):
        if any(a.tag == f"{W}del" for a in r.iterancestors()):
            continue
        text = _run_text(r)
        if not text:
            continue
        hl, st = _run_props(r)
        parts.append((text, hl, st))
    # merge neighbouring runs with the same markup, then wrap
    merged: list[list] = []
    for text, hl, st in parts:
        if merged and merged[-1][1:] == [hl, st]:
            merged[-1][0] += text
        else:
            merged.append([text, hl, st])
    out = []
    for text, hl, st in merged:
        if st and text.strip():
            markup["struck"].append(text.strip())
            text = f"~~{text}~~"
        if hl and text.strip():
            markup["highlighted"].append(text.strip().strip("~"))
            text = f"<mark>{text}</mark>"
        out.append(text)
    return "".join(out).strip()


def _heading_level(p, styles: dict[str, str]) -> int | None:
    ppr = p.find(f"{W}pPr")
    if ppr is None:
        return None
    sid = ppr.find(f"{W}pStyle")
    name = styles.get(sid.get(f"{W}val"), "") if sid is not None else ""
    m = re.match(r"(?:heading|naslov)\s*(\d)", name, re.IGNORECASE)
    if m:
        return int(m.group(1))
    lvl = ppr.find(f"{W}outlineLvl")
    return int(lvl.get(f"{W}val")) + 1 if lvl is not None else None


def table_rows(tbl, markup: dict) -> list[list[str]]:
    rows = []
    for tr in tbl.findall(f"{W}tr"):
        row = []
        for tc in tr.findall(f"{W}tc"):
            tcpr = tc.find(f"{W}tcPr")
            vmerge = tcpr.find(f"{W}vMerge") if tcpr is not None else None
            if vmerge is not None and vmerge.get(f"{W}val") != "restart":
                row.append("")  # continuation of a vertically merged cell
                continue
            texts = [paragraph_text(p, markup) for p in tc.findall(f"{W}p")]
            for inner in tc.findall(f"{W}tbl"):  # nested table: flatten into the cell
                texts += [" | ".join(r) for r in table_rows(inner, markup)]
            row.append("\n".join(t for t in texts if t))
        rows.append(row)
    return rows


def read_docx(path: Path) -> tuple[list[dict], dict]:
    import docx

    d = docx.Document(str(path))
    styles = {s.style_id: s.name for s in d.styles}
    body = d.element.body
    markup = {"highlighted": [], "struck": [],
              "tracked_insertions": len(body.findall(f".//{W}ins")),
              "tracked_deletions": len(body.findall(f".//{W}del"))}
    blocks = []
    for el in body:
        if el.tag == f"{W}p":
            text = paragraph_text(el, markup)
            if not text:
                continue
            level = _heading_level(el, styles)
            blocks.append({"type": "heading", "level": level, "text": text} if level
                          else {"type": "paragraph", "text": text})
        elif el.tag == f"{W}tbl":
            blocks.append({"type": "table", "rows": table_rows(el, markup)})
    return blocks, markup


# ---------------------------------------------------------------- xlsx


def _cell_str(v) -> str:
    if v is None:
        return ""
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_xlsx(path: Path) -> tuple[list[dict], dict]:
    import openpyxl

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # "Data Validation extension is not supported"
        wb_f = openpyxl.load_workbook(path, data_only=False)
        wb_v = openpyxl.load_workbook(path, data_only=True)
    markup = {"highlighted": [], "struck": [], "tracked_insertions": 0, "tracked_deletions": 0}
    blocks = []
    for ws_f in wb_f.worksheets:
        ws_v = wb_v[ws_f.title]
        cells = []
        for row in ws_f.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                formula = c.value if isinstance(c.value, str) and c.value.startswith("=") else None
                value = _cell_str(ws_v[c.coordinate].value) if formula else _cell_str(c.value)
                if not value and not formula:
                    continue
                cell = {"ref": c.coordinate, "row": c.row, "col": c.column, "value": value}
                if formula:
                    cell["formula"] = formula
                if c.font is not None and c.font.strike and value:
                    cell["struck"] = True
                    markup["struck"].append(value)
                fill = c.fill.fgColor.rgb if c.fill is not None and c.fill.fill_type else None
                if isinstance(fill, str) and fill.upper().endswith("FFFF00") and value:
                    cell["highlighted"] = True
                    markup["highlighted"].append(value)
                cells.append(cell)
        validations = [
            {"ranges": str(dv.sqref), "type": dv.type, "options": dv.formula1}
            for dv in ws_f.data_validations.dataValidation if dv.type == "list"
        ]
        blocks.append({"type": "sheet", "name": ws_f.title, "state": ws_f.sheet_state,
                       "cells": cells,
                       "merged": [str(r) for r in ws_f.merged_cells.ranges],
                       "dropdowns": validations})
    return blocks, markup


# ---------------------------------------------------------------- rendering and records


def render(blocks: list[dict]) -> str:
    out = []
    for b in blocks:
        if b["type"] == "heading":
            out.append("#" * min(b["level"], 6) + " " + b["text"])
        elif b["type"] == "paragraph":
            out.append(b["text"])
        elif b["type"] == "table":
            out.append("\n".join("| " + " | ".join(c.replace("\n", " ") for c in r) + " |"
                                 for r in b["rows"]))
        elif b["type"] == "sheet":
            lines, rows = [f"## List: {b['name']}"], {}
            for c in b["cells"]:
                v = c["value"]
                if c.get("struck"):
                    v = f"~~{v}~~"
                if c.get("highlighted"):
                    v = f"<mark>{v}</mark>"
                rows.setdefault(c["row"], []).append(v)
            lines += ["| " + " | ".join(vs) + " |" for _, vs in sorted(rows.items())]
            out.append("\n".join(lines))
    return "\n\n".join(out)


def form_slug(name: str) -> str:
    """'Obrazac 6_prilog_a_tablica ...' -> 'form6a'; 'Prilog 3_...' -> 'annex3'."""
    m = re.match(r"(Obrazac|Prilog)\s*(\d+)(?:[._ ]+prilog_([a-z]))?", name, re.IGNORECASE)
    if not m:
        raise ValueError(f"cannot name {name!r}")
    kind = "form" if m.group(1).lower() == "obrazac" else "annex"
    return f"{kind}{m.group(2)}{m.group(3) or ''}"


def parse_file(path: Path, meta: dict, call: str) -> dict:
    reader = read_docx if path.suffix == ".docx" else read_xlsx
    blocks, markup = reader(path)
    version = meta.get("version") or None
    return {
        "doc_id": f"{call}_{form_slug(path.name)}_{version}",
        "call": call,
        "call_code": CALLS[call]["call_code"],
        "doc_type": meta.get("doc_type"),
        "title": path.stem,
        "version_id": version,
        "valid_from": meta.get("valid_from") or None,
        "valid_to": meta.get("valid_to") or None,
        "source_url": meta.get("source_page") or CALLS[call]["source_url"],
        "retrieved_at": meta.get("retrieved_at") or None,
        "source_file": path.relative_to(RAW_DIR).as_posix(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "format": path.suffix[1:],
        "blocks": blocks,
        "text": render(blocks),
        "markup": markup,
        "synthetic": False,
    }


def parse_call(call: str) -> list[dict]:
    manifest = {e.path: e.meta for e in read_manifest()}
    records = []
    for path in sorted((RAW_DIR / call).rglob("*")):
        if path.suffix.lower() not in SUFFIXES or path.name.startswith("~$"):
            continue
        rel = path.relative_to(RAW_DIR).as_posix()
        if rel not in manifest:
            raise KeyError(f"{rel} is not in data/raw_manifest.tsv")
        records.append(parse_file(path, manifest[rel], call))
    ids = [r["doc_id"] for r in records]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"duplicate doc_ids: {sorted(dup)}")
    return records


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--call", choices=sorted(CALLS), action="append")
    ap.add_argument("--out-dir", type=Path, default=PROCESSED_DIR)
    args = ap.parse_args(argv)
    for call in args.call or sorted(CALLS):
        records = parse_call(call)
        out = args.out_dir / call / "forms.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for r in records:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        n_st = sum(len(r["markup"]["struck"]) for r in records)
        n_hl = sum(len(r["markup"]["highlighted"]) for r in records)
        print(f"{call}: {len(records)} files -> {out} (highlighted spans {n_hl}, struck {n_st})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

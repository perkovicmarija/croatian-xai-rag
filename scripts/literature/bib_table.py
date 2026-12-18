"""List every entry of paper/references.bib as a table for a manual check: key, authors, title,
year, identifier (DOI / arXiv / URL), where the metadata came from, PDF status, and a flag.

Flags:
- NO SOURCE: no DOI, no arXiv id and no URL, so the entry cannot be checked from the .bib alone;
- UNCONFIRMED: the entry has no author or title field, says "to verify" or [CITATION NEEDED],
  or it was written by hand
  (MANUAL in build_references.py) without a downloaded PDF to read it from;
- ok: metadata fetched from the ACL Anthology, Crossref or arXiv (build_references.py).
Nothing is removed or changed; the table only reads the .bib and the source lists.

    python3 scripts/literature/bib_table.py [out.md]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "literature"))
import build_references as br

BIB = ROOT / "paper" / "references.bib"
PDFS = ROOT / "docs" / "literature" / "pdfs.md"


def value(body: str, i: int) -> tuple[str, int]:
    """Read a {braced} or "quoted" value (nested braces allowed) or a bare word from body[i:]."""
    while body[i].isspace():
        i += 1
    if body[i] in "{\"":
        close, depth, j = ("}" if body[i] == "{" else "\""), 0, i + 1
        while True:
            c = body[j]
            if c == "{":
                depth += 1
            elif c == "}" and depth > 0 and not (close == "}" and depth == 0):
                depth -= 1
            elif c == close and depth == 0:
                return body[i + 1:j], j + 1
            j += 1
    m = re.match(r"[\w-]+", body[i:])
    return m.group(0), i + m.end()


def entries(text: str) -> list[dict]:
    out = []
    starts = [m for m in re.finditer(r"^@(\w+)\{([^,\s]+),", text, re.MULTILINE)]
    for n, m in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(text)
        body = text[m.end():end]
        f = {"type": m.group(1), "key": m.group(2).strip()}
        for fm in re.finditer(r"^\s*(\w+)\s*=\s*", body, re.MULTILINE):
            v, _ = value(body, fm.end())
            f[fm.group(1).lower()] = re.sub(r"\s+", " ", v).strip()
        out.append(f)
    return out


def authors(a: str) -> str:
    names = [n.strip() for n in a.split(" and ") if n.strip()]
    if not names:
        return "–"
    first = names[0].split(",")[0]
    return first if len(names) == 1 else (f"{first} and {names[1].split(',')[0]}"
                                          if len(names) == 2 else f"{first} et al.")


def source(key: str) -> str:
    if key in br.MANUAL:
        return "manual"
    if key in br.ACL:
        return "ACL Anthology"
    if key in br.DOI:
        return "Crossref"
    if key in br.ARXIV_ID or key in br.ARXIV_EXTRA:
        return "arXiv"
    return "?"


def pdf_status() -> dict[str, str]:
    st = {}
    if PDFS.exists():
        for ln in PDFS.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\| `([^`]+)` \|.*\| ([^|]+) \|$", ln)
            if m:
                st[m.group(1)] = m.group(2).strip()
    return st


def main() -> None:
    pdf = pdf_status()
    rows = []
    for e in entries(BIB.read_text(encoding="utf-8")):
        k = e["key"]
        ids = []
        if e.get("doi"):
            ids.append(f"DOI {e['doi']}")
        if e.get("eprint"):
            ids.append(f"arXiv {e['eprint']}")
        if e.get("url") and not ids:
            ids.append(e["url"])
        note = e.get("note", "")
        src = source(k)
        p = pdf.get(k, "not listed")
        if not ids:
            flag = "NO SOURCE"
        elif not e.get("author") or not e.get("title"):
            flag = "UNCONFIRMED"
            note = ("no author field; " if not e.get("author") else "no title; ") + note
        elif ("to verify" in note or "CITATION NEEDED" in note
              or "CITATION NEEDED" in e.get("title", "")
              or (src == "manual" and not p.startswith("downloaded"))):
            flag = "UNCONFIRMED"
        else:
            flag = "ok"
        title = re.sub(r"[{}\\]", "", e.get("title", "–")).replace("|", "/")
        rows.append([f"`{k}`", authors(e.get("author", "")), title, e.get("year", "–"),
                     "; ".join(ids) or "–", src, p.split(":")[0], flag,
                     note.replace("|", "/")])
    head = ["Key", "Authors", "Title", "Year", "DOI / arXiv / URL", "Metadata from", "PDF",
            "Flag", "Note in .bib"]
    lines = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    n = {f: sum(r[7] == f for r in rows) for f in ("ok", "UNCONFIRMED", "NO SOURCE")}
    text = (f"{len(rows)} entries in paper/references.bib: {n['ok']} ok, {n['UNCONFIRMED']} "
            f"unconfirmed, {n['NO SOURCE']} without a verifiable source.\n\n" + "\n".join(lines)
            + "\n")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()

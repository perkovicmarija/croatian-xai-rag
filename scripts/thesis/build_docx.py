"""Build the thesis draft as a Word document on the official FER template.

The text lives in Markdown, one file per chapter, in thesis/draft/<lang>/NN_<name>.md (English
is the master, Croatian the parallel version; thesis/writing_rules.md). This script assembles
the chapters in the order of CHAPTERS into thesis/build/thesis_<lang>.docx, using the styles,
page setup, headers and footers of thesis/template/FER_diplomski_predlozak_2026-06.docx
(rules in thesis/word_format.md). Chapters that are not written yet appear as a heading with a
placeholder, so the chapter numbers are already the final ones.

Markdown subset:
- "# Title", "## Title", "### Title" -> Heading 1/2/3; "{-}" after a level-1 title removes its
  number (Introduction, Conclusion, as in the template); "{#sec:x}" sets a label;
- paragraphs (lines joined until a blank line); **bold**, *italic*, `code`;
- "- item" / "  - item" -> bullet1 / bullet2; "1. item" -> bullet1brojevi;
- pipe tables; "{{table:path}}" inserts a Markdown table from a file (generated tables);
- "Table: caption {#tab:x}" just before a table -> caption above it ("Table 2.1. ...");
- "![caption](path){#fig:x}" -> picture (style slika, at most 15.5 cm wide), caption below;
- "{ref:sec:x}", "{ref:tab:x}", "{ref:fig:x}" -> "Section 2.3", "Table 2.1", "Figure 2.1";
  "{refl:...}" is the Croatian locative ("u tablici 2.1", "u odjeljku 2.3", "na slici 2.1");
  in English it equals "{ref:...}";
- HTML comments (<!-- ... -->, used for sources and status notes) are left out.

Caption numbers and cross-references are plain text computed by this script (numbered by
chapter). The table of contents is a Word field; Word fills it on opening, and the PDF preview
(--pdf) fills it through LibreOffice (scripts/thesis/docx_to_pdf.py).

    python scripts/thesis/build_docx.py [--lang en|hr|both] [--pdf]
(dev venv: python-docx) Output: thesis/build/thesis_<lang>.docx and, with --pdf, .pdf (not in
git; the PDF needs the LibreOffice container $WORK/containers/libreoffice.sif)
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "thesis" / "template" / "FER_diplomski_predlozak_2026-06.docx"
DRAFT = ROOT / "thesis" / "draft"
BUILD = ROOT / "thesis" / "build"
MAX_WIDTH = Cm(15.5)

# file stem, unnumbered?, English title, Croatian title (thesis/outline.md)
CHAPTERS = [
    ("01_introduction", True, "Introduction", "Uvod"),
    ("02_background", False, "Background and related work", "Pozadina i srodni radovi"),
    ("03_data", False, "Data: CroER-Bench", "Podaci: CroER-Bench"),
    ("04_method", False, "Method", "Metoda"),
    ("05_protocol", False, "Experimental protocol", "Protokol eksperimenata"),
    ("06_results", False, "Results: answering and deciding", "Rezultati: odgovaranje i odluka"),
    ("07_explanations", False, "Explanations", "Objašnjenja"),
    ("08_error_analysis", False, "Error analysis", "Analiza pogrešaka"),
    ("09_discussion", False, "Discussion", "Rasprava"),
    ("10_conclusion", True, "Conclusion", "Zaključak"),
]
WORDS = {
    "en": {"table": "Table", "figure": "Figure", "section": "Section", "chapter": "Chapter",
           "contents": "Contents", "todo": "[Not written yet.]",
           "loc": {"Table": "Table", "Figure": "Figure", "Section": "Section",
                   "Chapter": "Chapter"}},
    "hr": {"table": "Tablica", "figure": "Sl.", "section": "odjeljak", "chapter": "poglavlje",
           "contents": "Sadržaj", "todo": "[Još nije napisano.]",
           "loc": {"Tablica": "tablici", "Sl.": "slici", "odjeljak": "odjeljku",
                   "poglavlje": "poglavlju"}},
}
LABEL = re.compile(r"\s*\{#([a-z]+:[\w-]+)\}\s*$")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


# ---------------------------------------------------------------- parsing


def strip_comments(text: str) -> str:
    return COMMENT.sub("", text)


def blocks(text: str, base: Path) -> list[tuple]:
    """Markdown -> list of (kind, payload). Kinds: h, p, li, ol, table, caption, fig."""
    text = re.sub(r"\{\{table:([^}]+)\}\}",
                  lambda m: (base / m.group(1).strip()).read_text(encoding="utf-8"),
                  strip_comments(text))
    out: list[tuple] = []
    para: list[str] = []

    def flush():
        if para:
            out.append(("p", " ".join(s.strip() for s in para)))
            para.clear()

    lines = text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            flush()
        elif m := re.match(r"(#{1,3})\s+(.*)$", s):
            flush()
            out.append(("h", len(m.group(1)), m.group(2)))
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            out.append(("table", rows))
            continue
        elif m := re.match(r"Table:\s*(.*)$", s):
            flush()
            cap = [m.group(1)]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and lines[i + 1].strip()[0] not in "|{"):
                i += 1
                cap.append(lines[i].strip())
            out.append(("caption", " ".join(cap)))
        elif m := re.match(r"!\[(.*?)\]\((.*?)\)(\{#[^}]+\})?$", s):
            flush()
            out.append(("fig", m.group(1), m.group(2), (m.group(3) or "")[2:-1] or None))
        elif m := re.match(r"( *)[-*]\s+(.*)$", ln):
            flush()
            item = [m.group(2)]
            level = 2 if len(m.group(1)) >= 2 else 1
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and re.match(r" {2,}\S", lines[i + 1])
                   and not re.match(r" *[-*]\s|\s*\d+\.\s", lines[i + 1])):
                i += 1
                item.append(lines[i].strip())
            out.append(("li", level, " ".join(item)))
        elif m := re.match(r"\d+\.\s+(.*)$", s):
            flush()
            item = [m.group(1)]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and re.match(r" {2,}\S", lines[i + 1])
                   and not re.match(r" *[-*]\s|\s*\d+\.\s", lines[i + 1])):
                i += 1
                item.append(lines[i].strip())
            out.append(("ol", " ".join(item)))
        else:
            para.append(ln)
        i += 1
    flush()
    return out


# ---------------------------------------------------------------- numbering and references


def number(chapters: list[tuple[int | None, list[tuple]]], lang: str) -> dict[str, str]:
    """Label -> reference text, from the chapter numbers and the order of headings, tables and
    figures."""
    W = WORDS[lang]
    refs: dict[str, str] = {}
    for chap_no, bl in chapters:
        sec = [0, 0]
        tab = fig = 0
        for b in bl:
            if b[0] == "h":
                lab = LABEL.search(b[2])
                if b[1] == 1:
                    if lab and chap_no:
                        refs[lab.group(1)] = f"{W['chapter']} {chap_no}"
                    continue
                if b[1] == 2:
                    sec = [sec[0] + 1, 0]
                else:
                    sec[1] += 1
                num = f"{chap_no}.{sec[0]}" + (f".{sec[1]}" if b[1] == 3 else "")
                if lab:
                    refs[lab.group(1)] = f"{W['section']} {num}"
            elif b[0] == "caption":
                tab += 1
                lab = LABEL.search(b[1])
                if lab:
                    refs[lab.group(1)] = f"{W['table']} {chap_no}.{tab}"
            elif b[0] == "fig":
                fig += 1
                if b[3]:
                    refs[b[3]] = f"{W['figure']} {chap_no}.{fig}"
    return refs


LOC: dict[str, str] = {}  # set by build(): reference word -> locative form


def resolve(text: str, refs: dict[str, str]) -> str:
    def rep(m):
        r = refs.get(m.group(2))
        if r is None:
            return f"[?{m.group(2)}]"
        if m.group(1) == "refl":
            word, _, num = r.rpartition(" ")
            return f"{LOC.get(word, word)} {num}"
        return r
    return re.sub(r"\{(refl?):([a-z]+:[\w-]+)\}", rep, text)


# ---------------------------------------------------------------- writing


def add_runs(par, text: str) -> None:
    """**bold**, *italic*, `code`."""
    for tok in re.split(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*)", text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            par.add_run(tok[2:-2]).bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = par.add_run(tok[1:-1])
            r.font.name = "Courier New"
            r.font.size = Pt(10)
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            par.add_run(tok[1:-1]).italic = True
        else:
            par.add_run(tok)


def field(par, instr: str, value: str) -> None:
    """A complex field with a current value (Word updates it)."""
    def fld(kind):
        r = par.add_run()
        e = OxmlElement("w:fldChar")
        e.set(qn("w:fldCharType"), kind)
        r._r.append(e)
    fld("begin")
    r = par.add_run()
    t = OxmlElement("w:instrText")
    t.set(qn("xml:space"), "preserve")
    t.text = f" {instr} "
    r._r.append(t)
    fld("separate")
    par.add_run(value)
    fld("end")


def caption(doc, word: str, chap_no: int, n: int, text: str) -> None:
    """Plain-text number (computed here, like the cross-references): LibreOffice, used for the
    PDF preview, renders Word's chapter-number field (STYLEREF \\s) as the heading text. In the
    final Word version the captions can be turned into Insert Caption fields."""
    p = doc.add_paragraph(style="Caption")
    p.add_run(f"{word} {chap_no}.{n}. ")
    add_runs(p, text)


def no_number(par) -> None:
    pPr = par._p.get_or_add_pPr()
    num = OxmlElement("w:numPr")
    for tag, val in (("w:ilvl", "0"), ("w:numId", "0")):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        num.append(e)
    pPr.append(num)


def table(doc, rows: list[list[str]], refs) -> None:
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    try:
        t.style = doc.styles["Table Grid"]
    except KeyError:
        pass
    for i, r in enumerate(rows):
        for j in range(ncol):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            add_runs(p, resolve(r[j] if j < len(r) else "", refs))
            for run in p.runs:
                run.font.size = Pt(10)
                if i == 0:
                    run.bold = True
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph()


def clear_body(doc) -> None:
    body = doc.element.body
    for el in list(body):
        if el.tag != qn("w:sectPr"):
            body.remove(el)


def toc(doc, W) -> None:
    h = doc.add_paragraph(W["contents"], style="Heading 1")
    no_number(h)
    p = doc.add_paragraph()
    field(p, 'TOC \\o "1-3" \\h \\z \\u', "[Right-click → Update field]")
    p.add_run().add_break(WD_BREAK.PAGE)


def update_on_open(doc) -> None:
    s = doc.settings.element
    e = s.find(qn("w:updateFields"))
    if e is None:
        e = OxmlElement("w:updateFields")
        s.append(e)
    e.set(qn("w:val"), "true")


def build(lang: str) -> Path:
    W = WORDS[lang]
    LOC.clear()
    LOC.update(W["loc"])
    doc = Document(str(TEMPLATE))
    clear_body(doc)
    update_on_open(doc)
    toc(doc, W)
    parsed = []
    n = 0
    for stem, unnumbered, en, hr in CHAPTERS:
        f = DRAFT / lang / f"{stem}.md"
        bl = blocks(f.read_text(encoding="utf-8"), ROOT) if f.exists() else \
            [("h", 1, (en if lang == "en" else hr)), ("p", W["todo"])]
        if not unnumbered:
            n += 1
        parsed.append((None if unnumbered else n, unnumbered, bl))
    refs = number([(c, bl) for c, _, bl in parsed], lang)
    for k, (chap_no, unnumbered, bl) in enumerate(parsed):
        tab = fig = 0
        pending = None
        for b in bl:
            kind = b[0]
            if kind == "h":
                title = LABEL.sub("", b[2]).replace("{-}", "").strip()
                p = doc.add_paragraph(title, style=f"Heading {b[1]}")
                if b[1] == 1:
                    if k:
                        p.paragraph_format.page_break_before = True
                    if unnumbered:
                        no_number(p)
            elif kind == "p":
                add_runs(doc.add_paragraph(style="Normal"), resolve(b[1], refs))
            elif kind == "li":
                add_runs(doc.add_paragraph(style=f"bullet{b[1]}"), resolve(b[2], refs))
            elif kind == "ol":
                add_runs(doc.add_paragraph(style="bullet1brojevi"), resolve(b[1], refs))
            elif kind == "caption":
                pending = LABEL.sub("", b[1]).strip()
            elif kind == "table":
                tab += 1
                if pending is not None:
                    caption(doc, W["table"], chap_no or 0, tab, resolve(pending, refs))
                    pending = None
                table(doc, b[1], refs)
            elif kind == "fig":
                fig += 1
                p = doc.add_paragraph(style="slika")
                path = ROOT / b[2]
                if path.exists():
                    p.add_run().add_picture(str(path), width=MAX_WIDTH)
                else:
                    p.add_run(f"[missing figure: {b[2]}]")
                caption(doc, W["figure"], chap_no or 0, fig, resolve(b[1], refs))
    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / f"thesis_{lang}.docx"
    doc.save(str(out))
    missing = sorted(set(re.findall(r"\[\?([a-z]+:[\w-]+)\]", "\n".join(
        p.text for p in Document(str(out)).paragraphs))))
    if missing:
        print("unresolved references:", ", ".join(missing))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["en", "hr", "both"], default="both")
    ap.add_argument("--pdf", action="store_true", help="also make a PDF preview (LibreOffice)")
    a = ap.parse_args()
    outs = [build(lang) for lang in (["en", "hr"] if a.lang == "both" else [a.lang])]
    for o in outs:
        print(o.relative_to(ROOT))
    if a.pdf:
        sif = Path(os.environ["WORK"]) / "containers" / \
            "libreoffice.sif"
        subprocess.run(["apptainer", "exec", "-B", "/lustre", str(sif), "python3",
                        str(ROOT / "scripts" / "thesis" / "docx_to_pdf.py"),
                        *map(str, outs)], check=True)


if __name__ == "__main__":
    main()

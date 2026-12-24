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
  in English it equals "{ref:...}"; "{Ref:...}" / "{Refl:...}" capitalise the first letter (start
  of a sentence: Croatian reference words are lower case); "{num:sec:x}" -> "2.3" (the number
  alone, for a table column whose header already says "Section");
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
import copy
import os
import re
import subprocess
import sys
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
# a figure never takes more than about 40 % of the text height, so that a figure moved to the next
# page leaves at most a short gap instead of half an empty page
MAX_FIG_HEIGHT = Cm(9.5)

# file stem, unnumbered?, English title, Croatian title (thesis/outline.md)
CHAPTERS = [
    ("01_introduction", True, "Introduction", "Uvod"),
    ("02_background", False, "Theoretical background and related work",
     "Teorijska pozadina i srodni radovi"),
    ("03_data", False, "CroER-Bench: dataset and evaluation scenarios",
     "CroER-Bench: skup podataka i scenariji vrednovanja"),
    ("04_method", False, "XES and evaluation methodology",
     "XES i metodologija vrednovanja"),  # with the experimental protocol
    ("06_results", False, "Experimental results", "Eksperimentalni rezultati"),  # with explanations and error analysis
    ("09_discussion", False, "Discussion and limitations", "Rasprava i ograničenja"),
    ("10_conclusion", True, "Conclusion", "Zaključak"),
    ("11_references", True, "References", "Literatura"),
    ("12_ai_statement", True, "AI-use statement", "Izjava o korištenju umjetne inteligencije"),
    # no appendix (Marija, 21 Dec 2026). An appendix would be added here with a letter string
    # instead of True (FER template: "Privitak", after the AI-use statement).
]
# front matter of the FER template (thesis/word_format.md): the cover is kept and filled in,
# the blank page, the section break and the abstract headings are kept; the template's
# instructions and sample chapters are removed
# official titles of thesis task no. 1696 (FERWeb, EN and HR pages; docs/thesis_task.md)
TITLE = {"en": ("Evaluating the Reliability and Explainability of Retrieval-Augmented "
                "Generation Systems over Croatian Textual Data"),
         "hr": ("Procjena pouzdanosti i objašnjivosti sustava za generiranje odgovora s "
                "dohvatom znanja nad hrvatskim tekstualnim podacima")}
COVER = {
    "en": {"SVEUČILIŠTE U ZAGREBU": "UNIVERSITY OF ZAGREB",
           "FAKULTET ELEKTROTEHNIKE I RAČUNARSTVA": "FACULTY OF ELECTRICAL ENGINEERING AND COMPUTING",
           "DIPLOMSKI RAD br. xxxx": "MASTER THESIS No. 1696",
           "NASLOV DIPLOMSKOG RADA": TITLE["en"].upper(),
           "Ime i prezime studenta": "Marija Perković",
           "Zagreb, mjesec 20xx.": "Zagreb, February 2027"},
    "hr": {"DIPLOMSKI RAD br. xxxx": "DIPLOMSKI RAD br. 1696",
           "NASLOV DIPLOMSKOG RADA": TITLE["hr"].upper(),
           "Ime i prezime studenta": "Marija Perković",
           "Zagreb, mjesec 20xx.": "Zagreb, veljača 2027."},
}
# pages after the cover (FER instructions pasted by Marija, 17 Dec 2026): English thesis =
# cover, identical inner page, task (EN), task (HR), [blank], abstract EN, abstract HR, ...;
# Croatian thesis = cover, identical inner page, task, blank, Sažetak, Summary, ...
# The task pages are downloaded from FERWeb; FERWeb also adds the first three pages itself
# on submission (the upload starts at the blank page).
# Each task page is read from the PDF downloaded from FERWeb (thesis/template/task_{en,hr}.pdf)
# and laid out as text; a placeholder is used while the PDF is missing. The PDF text uses
# typographic ligatures (U+FB00-FB04, e.g. in "conflicting"), written out as plain letters.
LIGATURES = str.maketrans({"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
                           "\ufb04": "ffl"})
TASK = {"en": [("task_en.pdf", ("[Thesis task (EN): download from FERWeb and save as "
                               "thesis/template/task_en.pdf]")),
               ("task_hr.pdf", "[Diplomski zadatak (HR): thesis/template/task_hr.pdf]")],
        "hr": [("task_hr.pdf", "[Diplomski zadatak: thesis/template/task_hr.pdf]")]}
# Abstract pages (heading kept from the template, text language). The English thesis has the EN
# abstract first, then the HR one; the Croatian thesis the other way round. The text is read from
# thesis/draft/<text language>/abstract.md: paragraphs, then one "Keywords: ..." /
# "Ključne riječi: ..." line. The page shows the title and the author centred above the text and
# the keywords label in bold, as in earlier FER theses.
ABSTRACT = {"en": [("Summary", "en"), ("Sažetak", "hr")],
            "hr": [("Sažetak", "hr"), ("Summary", "en")]}
AUTHOR = "Marija Perković"
KEYWORDS = {"en": "Keywords:", "hr": "Ključne riječi:"}
WORDS = {
    "en": {"table": "Table", "figure": "Figure", "section": "Section", "chapter": "Chapter",
           "cap_table": "Table", "cap_figure": "Figure",
           "appendix": "Appendix", "contents": "Contents", "todo": "[Not written yet.]",
           "loc": {"Table": "Table", "Figure": "Figure", "Section": "Section",
                   "Chapter": "Chapter", "Appendix": "Appendix"}},
    # Croatian: lower-case words in running text ("u tablici 2.1", "slika 3.1 prikazuje" via
    # {Ref:...} at the start of a sentence); captions keep the template's "Tablica" and "Sl."
    "hr": {"table": "tablica", "figure": "slika", "section": "odjeljak", "chapter": "poglavlje",
           "cap_table": "Tablica", "cap_figure": "Sl.",
           "appendix": "privitak", "contents": "Sadržaj", "todo": "[Još nije napisano.]",
           "loc": {"tablica": "tablici", "slika": "slici", "odjeljak": "odjeljku",
                   "poglavlje": "poglavlju", "privitak": "privitku"}},
}
LABEL = re.compile(r"\s*\{#([a-z]+:[\w-]+)\}\s*$")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


# ---------------------------------------------------------------- parsing


def strip_comments(text: str) -> str:
    return COMMENT.sub("", text)


def one_space(text: str) -> str:
    """A comment removed from inside a line leaves two spaces; Word would print both."""
    return re.sub(r" {2,}", " ", text)


def blocks(text: str, base: Path) -> list[tuple]:
    """Markdown -> list of (kind, payload). Kinds: h, p, li, ol, table, caption, fig, math."""
    text = strip_comments(re.sub(r"\{\{table:([^}]+)\}\}",
                                 lambda m: (base / m.group(1).strip()).read_text(encoding="utf-8"),
                                 strip_comments(text)))
    out: list[tuple] = []
    para: list[str] = []

    def flush():
        if para:
            out.append(("p", one_space(" ".join(s.strip() for s in para))))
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
        elif s.startswith("```"):  # verbatim block (prompts, pre-registration text)
            flush()
            buf = []
            while i + 1 < len(lines) and not lines[i + 1].strip().startswith("```"):
                i += 1
                buf.append(lines[i].rstrip())
            i += 1
            out.append(("code", "\n".join(buf)))
        elif s.startswith("$$"):  # display math: $$ ... $$ {#eq:x}, one or more lines
            flush()
            buf = s
            while (not re.search(r"\$\$\s*(\{#eq:[\w-]+\})?\s*$", buf[2:])
                   and i + 1 < len(lines) and lines[i + 1].strip()):
                i += 1
                buf += " " + lines[i].strip()
            m = re.match(r"\$\$(.*)\$\$\s*(?:\{#(eq:[\w-]+)\})?\s*$", buf)
            if not m:  # text after the closing $$ or its label, or an unclosed $$
                raise ValueError(f"display math must stand alone in its paragraph: {buf[:120]}")
            out.append(("math", m.group(1).strip(), m.group(2)))
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip().removeprefix("|").removesuffix("|")
                cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            out.append(("table", rows))
            continue
        elif m := re.match(r"Table:\s*(.*)$", s):
            flush()
            cap = [m.group(1)]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and (lines[i + 1].strip()[0] not in "|{"
                        or lines[i + 1].strip().startswith("{#"))):
                i += 1
                cap.append(lines[i].strip())
            out.append(("caption", one_space(" ".join(cap))))
        elif s.startswith("!["):  # figure: ![caption](path){#fig:x}, one or more lines
            flush()
            while not re.search(r"\]\([^)]*\)(\{#[^}]+\})?$", s) and i + 1 < len(lines):
                i += 1
                s += " " + lines[i].strip()
            m = re.match(r"!\[(.*)\]\(([^)]*)\)(\{#[^}]+\})?$", s)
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
            out.append(("li", level, one_space(" ".join(item))))
        elif m := re.match(r"(\d+)\.\s+(.*)$", s):
            flush()
            start = int(m.group(1))
            item = [m.group(2)]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and re.match(r" {2,}\S", lines[i + 1])
                   and not re.match(r" *[-*]\s|\s*\d+\.\s", lines[i + 1])):
                i += 1
                item.append(lines[i].strip())
            out.append(("ol", one_space(" ".join(item)), start))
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
        tab = fig = eq = 0
        for b in bl:
            if b[0] == "h":
                lab = LABEL.search(b[2])
                if b[1] == 1:
                    if lab and isinstance(chap_no, str):
                        refs[lab.group(1)] = f"{W['appendix']} {chap_no}"
                    elif lab and chap_no:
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
                if lab:  # unnumbered chapter (Introduction): the table number alone
                    refs[lab.group(1)] = f"{W['table']} " + (f"{chap_no}.{tab}" if chap_no else f"{tab}")
            elif b[0] == "fig":
                fig += 1
                if b[3]:
                    refs[b[3]] = f"{W['figure']} " + (f"{chap_no}.{fig}" if chap_no else f"{fig}")
            elif b[0] == "math" and b[2]:
                eq += 1
                refs[b[2]] = f"({chap_no}.{eq})"
    return refs


LOC: dict[str, str] = {}  # set by build(): reference word -> locative form


# ---------------------------------------------------------------- citations
# [@key] or [@key1; @key2] in the drafts; numbered [n] in the order of first citation (FER: one
# numeric style); the reference list is built from paper/references.bib (never typed by hand)
CITE = re.compile(r"\[@([\w-]+(?:\s*;\s*@[\w-]+)*)\]")
CITE_NO: dict[str, int] = {}
BIB = ROOT / "paper" / "references.bib"


def cite_keys(m: re.Match) -> list[str]:
    return [k.strip().lstrip("@") for k in m.group(1).split(";")]


def number_citations(parsed: list) -> None:
    """Assign [n] in reading order over every text block of every chapter."""
    CITE_NO.clear()
    for _, _, bl in parsed:
        for b in bl:
            if b[0] == "code":
                continue
            parts = [c for r in b[1] for c in r] if b[0] == "table" else \
                [x for x in b[1:] if isinstance(x, str)]
            for x in parts:
                for m in CITE.finditer(x):
                    for k in cite_keys(m):
                        CITE_NO.setdefault(k, len(CITE_NO) + 1)


def cite_text(m: re.Match) -> str:
    keys = cite_keys(m)
    if any(k not in CITE_NO or k not in BIB_ENTRIES for k in keys):
        return " ".join(f"[?cite:{k}]" for k in keys if k not in BIB_ENTRIES) or "[?cite]"
    nums = sorted({CITE_NO[k] for k in keys})
    parts, i = [], 0
    while i < len(nums):  # ranges of three or more: [2–4]
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        parts += [f"{nums[i]}–{nums[j]}"] if j - i >= 2 else [str(n) for n in nums[i:j + 1]]
        i = j + 1
    return "[" + ", ".join(parts) + "]"


def load_bib() -> dict[str, dict]:
    sys.path.insert(0, str(ROOT / "scripts" / "literature"))
    from bib_table import entries
    return {e["key"]: e for e in entries(BIB.read_text(encoding="utf-8"))} if BIB.exists() else {}


DETEX = [(r"\{\\v\{(\w)\}\}", {"s": "š", "c": "č", "z": "ž", "S": "Š", "C": "Č", "Z": "Ž",
                                    "r": "ř", "R": "Ř", "n": "ň", "N": "Ň", "e": "ě", "E": "Ě"}),
         (r"\{\\'(\w)\}", {"c": "ć", "C": "Ć", "e": "é", "a": "á", "o": "ó", "i": "í",
                             "u": "ú", "n": "ń", "s": "ś", "z": "ź", "y": "ý", "E": "É"}),
         (r"\{\\\"(\w)\}", {"o": "ö", "O": "Ö", "u": "ü", "U": "Ü", "a": "ä", "A": "Ä"}),
         # letters written as a macro ("Ra{\dj}enovi{\'c}", "Micha{\l}"): without this they lost
         # their stroke ("Radjenović")
         (r"\{\\(dj|DJ|l|L|o|O|ss)\}", {"dj": "đ", "DJ": "Đ", "l": "ł", "L": "Ł", "o": "ø",
                                         "O": "Ø", "ss": "ß"})]


def detex(s: str) -> str:
    for pat, table in DETEX:
        s = re.sub(pat, lambda m, t=table: t.get(m.group(1), m.group(1)), s)
    s = s.replace("\\&", "&").replace("--", "–")
    return re.sub(r"[{}]", "", s).replace("\\", "")


def reference(e: dict, lang: str) -> str:
    """IEEE-like entry: authors, "title", venue, year, DOI or URL; draft mark if unverified."""
    names = [n.strip() for n in detex(e.get("author", "")).split(" and ") if n.strip()]

    def short(n: str) -> str:
        last, _, first = n.partition(",")
        ini = " ".join(f"{p[0]}." for p in re.split(r"[\s-]+", first.strip()) if p)
        return f"{ini} {last.strip()}".strip()
    names = [short(n) for n in names]
    if len(names) > 6:
        auth = f"{names[0]} et al."
    elif len(names) > 1:
        auth = ", ".join(names[:-1]) + (", and " if len(names) > 2 else " and ") + names[-1]
    else:
        auth = names[0] if names else "[author missing]"
    venue = e.get("journal") or e.get("booktitle") or e.get("school") or e.get("publisher")
    if not venue and e.get("eprint"):
        venue = f"arXiv preprint arXiv:{e['eprint']}"
    bits = [f"{auth}, „{detex(e.get('title', '[title missing]'))},”" if lang == "hr"
            else f"{auth}, “{detex(e.get('title', '[title missing]'))},”"]
    if venue:
        def span(v: str) -> str:  # a range takes an en dash whether the record has "-" or "--"
            return re.sub(r"(?<=\d)-(?=\d)", "–", detex(v))
        vol = f", vol. {e['volume']}" if e.get("volume") else ""
        num = f", no. {span(e['number'])}" if e.get("number") else ""
        pages = f", pp. {span(e['pages'])}" if e.get("pages") else ""
        bits.append(f"{detex(venue)}{vol}{num}{pages},")
    bits.append(f"{e.get('year', 'n.d.')}.")
    if e.get("doi"):
        bits.append(f"doi: {e['doi']}.")
    elif e.get("url"):
        bits.append(f"{e['url']}.")
    note = e.get("note", "")
    if "to verify" in note or "CITATION NEEDED" in note or "CITATION NEEDED" in e.get("title", ""):
        bits.append("[provjeriti]" if lang == "hr" else "[to verify]")
    if not e.get("author"):
        bits.append("[authors missing in references.bib]")
    return " ".join(bits)


BIB_ENTRIES: dict[str, dict] = {}


def resolve(text: str, refs: dict[str, str]) -> str:
    def rep(m):
        r = refs.get(m.group(2))
        if r is None:
            return f"[?{m.group(2)}]"
        if m.group(1).lower() == "refl":
            word, _, num = r.rpartition(" ")
            r = f"{LOC.get(word, word)} {num}" if word else r
        # {Ref:...} / {Refl:...}: capitalised, for the start of a sentence
        return r[:1].upper() + r[1:] if m.group(1)[0] == "R" else r
    def num(m):  # "{num:sec:x}": the number alone ("4.5"), for a table column headed "Section"
        r = refs.get(m.group(1))
        return f"[?{m.group(1)}]" if r is None else r.rpartition(" ")[2]
    text = re.sub(r"\{num:([a-z]+:[\w-]+)\}", num, text)
    return CITE.sub(cite_text, re.sub(r"\{([Rr]efl?):([a-z]+:[\w-]+)\}", rep, text))


# ---------------------------------------------------------------- writing


INLINE_MATH = re.compile(r"(?<![\\$\w])\$(?=\S)([^$]+?)(?<=\S)\$(?![\w$])")


PANDOC = Path(os.environ.get("PANDOC", "/lustre/scratch/mperkovi2/tools/pandoc-3.15/bin/pandoc"))


class MathCache:
    """LaTeX -> Word equation (OMML). All formulas of a build are converted in one pandoc call
    (pandoc 3.15, official static binary, sha256 b1b952cf...; only its math writer is used: each
    formula becomes one paragraph of a scratch .docx, whose m:oMath element is copied here)."""

    def __init__(self) -> None:
        self.omml: dict[str, object] = {}

    def prepare(self, formulas: set[str]) -> None:
        import tempfile
        import zipfile

        from lxml import etree

        todo = sorted(f for f in formulas if f not in self.omml)
        if not todo:
            return
        with tempfile.TemporaryDirectory() as d:
            md, out = Path(d) / "m.md", Path(d) / "m.docx"
            md.write_text("\n\n".join(f"${f}$" for f in todo) + "\n", encoding="utf-8")
            subprocess.run([str(PANDOC), str(md), "-f", "markdown", "-o", str(out)], check=True)
            xml = zipfile.ZipFile(out).read("word/document.xml")
        body = etree.fromstring(xml).find(qn("w:body"))
        pars = [p for p in body if p.tag == qn("w:p")]
        if len(pars) != len(todo):
            raise SystemExit(f"pandoc returned {len(pars)} paragraphs for {len(todo)} formulas")
        for f, p in zip(todo, pars, strict=True):
            m = p.find(".//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath")
            if m is None:
                raise SystemExit(f"pandoc could not convert the formula: {f}")
            self.omml[f] = m

    def get(self, formula: str):
        return copy.deepcopy(self.omml[formula])


MATH = MathCache()


def code_par(doc, text: str) -> None:
    """A verbatim block: monospace 8.5 pt, left-aligned, line breaks kept."""
    p = doc.add_paragraph()
    f = p.paragraph_format
    f.alignment = WD_ALIGN_PARAGRAPH.LEFT
    f.first_line_indent = Cm(0)
    f.left_indent = Cm(0.5)
    f.line_spacing = 1.0
    f.space_before, f.space_after = Pt(3), Pt(6)
    for k, line in enumerate(text.split("\n")):
        r = p.add_run(line)
        r.font.name = "Courier New"
        r.font.size = Pt(8.5)
        if k < len(text.split("\n")) - 1:
            r.add_break()


def math_par(doc, latex: str, number: str | None) -> None:
    """A displayed equation: centred, with its number "(3.1)" at the right margin."""
    p = doc.add_paragraph(style="Normal")
    pf = p.paragraph_format
    pf.space_before, pf.space_after, pf.first_line_indent = Pt(6), Pt(6), Cm(0)
    if number is None:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p._p.append(MATH.get(latex))
        return
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    from docx.enum.text import WD_TAB_ALIGNMENT
    pf.tab_stops.add_tab_stop(int(MAX_WIDTH / 2), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(int(MAX_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    p._p.append(MATH.get(latex))
    p.add_run("\t" + number)


def add_runs(par, text: str) -> None:
    """**bold**, *italic*, `code`, $inline math$ (Word equation)."""
    for tok in re.split(r"(\$(?=\S)[^$]+?(?<=\S)\$|\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*)", text):
        if not tok:
            continue
        if INLINE_MATH.fullmatch(tok):
            par._p.append(MATH.get(tok[1:-1]))
        elif tok.startswith("**") and tok.endswith("**"):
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


def caption(doc, word: str, chap_no: int | None, n: int, text: str, keep: bool = False) -> None:
    """Plain-text number (computed here, like the cross-references): LibreOffice, used for the
    PDF preview, renders Word's chapter-number field (STYLEREF \\s) as the heading text. In the
    final Word version the captions can be turned into Insert Caption fields."""
    p = doc.add_paragraph(style="Caption")
    p.add_run(f"{word} {chap_no}.{n}. " if chap_no else f"{word} {n}. ")
    add_runs(p, text)
    p.paragraph_format.keep_with_next = keep  # a table caption stays with its table


def restart_numbering(doc, style: str) -> str:
    """A new w:num on the style's list definition with the first level restarting at 1, so
    each Markdown numbered list counts from 1 (the style alone continues across lists)."""
    numbering = doc.part.numbering_part.element
    sid = doc.styles[style].element.pPr.find(qn("w:numPr")).find(qn("w:numId")).get(qn("w:val"))
    base = next(n for n in numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == sid)
    abstract = base.find(qn("w:abstractNumId")).get(qn("w:val"))
    new_id = str(max(int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))) + 1)
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), new_id)
    a = OxmlElement("w:abstractNumId")
    a.set(qn("w:val"), abstract)
    num.append(a)
    ov = OxmlElement("w:lvlOverride")
    ov.set(qn("w:ilvl"), "0")
    st = OxmlElement("w:startOverride")
    st.set(qn("w:val"), "1")
    ov.append(st)
    num.append(ov)
    numbering.append(num)
    return new_id


def set_num(par, num_id: str) -> None:
    pPr = par._p.get_or_add_pPr()
    num = OxmlElement("w:numPr")
    for tag, val in (("w:ilvl", "0"), ("w:numId", num_id)):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        num.append(e)
    pPr.insert(1 if pPr.find(qn("w:pStyle")) is not None else 0, num)


def no_number(par) -> None:
    pPr = par._p.get_or_add_pPr()
    num = OxmlElement("w:numPr")
    for tag, val in (("w:ilvl", "0"), ("w:numId", "0")):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        num.append(e)
    pPr.append(num)


# Times New Roman at 10 pt sets about 100 average characters on the 15.5 cm text width; 90 leaves
# room for bold headers, digits (wider than average letters) and cell margins (checked on the
# rendered PDF, 18 Dec 2026).
CHARS_10PT = 90
MONO = 1.25  # width of a monospaced (code) character relative to an average text character
NUMERIC = re.compile(r"^[\s*−+\-–]*[\d.,]+%?(\s*/\s*[\d.,]+%?)*(\s*\[.*\])?[\s*†✓]*$")


def _borders(el, tag: str, sides: dict[str, int]) -> None:
    """Set single borders (size in eighths of a point) on a table (w:tblBorders) or a cell
    (w:tcBorders); sides not given get none."""
    pr = el.find(qn(tag.replace("Borders", "Pr")))
    old = pr.find(qn(tag))
    if old is not None:
        pr.remove(old)
    # schema order: borders come before these elements
    after = [pr.find(qn(f"w:{x}")) for x in ("shd", "noWrap", "tcMar", "textDirection",
                                             "tcFitText", "vAlign", "hideMark", "tblLayout",
                                             "tblCellMar", "tblLook", "tblCaption")]
    after = [x for x in after if x is not None]
    b = OxmlElement(tag)
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}")
        if side in sides:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(sides[side]))
            e.set(qn("w:color"), "000000")
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    if after:
        min(after, key=list(pr).index).addprevious(b)
    else:
        pr.append(b)


def table(doc, rows: list[list[str]], refs) -> None:
    """Three horizontal rules only (top, under the header, bottom; booktabs style, as in earlier
    FER theses), header bold, numeric columns right-aligned."""
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    _borders(t._tbl, "w:tblBorders", {"top": 12, "bottom": 12})
    numeric = [j > 0 and all(NUMERIC.match(r[j]) or r[j].strip() in ("", "–", "-")
                             for r in rows[1:] if j < len(r)) for j in range(ncol)]
    # column widths in characters (CHARS_10PT per text width at 10 pt): every column gets at least
    # its longest word; a numeric cell breaks only before its interval ("−0.04 / [−0.08, 0.00]"),
    # never inside a number; the rest goes to the columns that would wrap. A table whose minimum
    # does not fit is set in half-point steps down to 8 pt (more characters per line).
    def cells(j):  # widths from the text as printed: "{ref:sec:x}" is "Section 4.5", not one word
        return [re.sub(r"\*\*|`", "", resolve(r[j], refs)) if j < len(r) else "" for r in rows]

    def code(j):  # code cells are set in a monospaced font, wider than average text
        return [j < len(r) and "`" in r[j] for r in rows]

    def n(text: str, mono: bool) -> int:
        return round(len(text) * (MONO if mono else 1))
    mn, want = [], []
    for j in range(ncol):
        cs, cm = cells(j), code(j)
        words = [round(len(w) * 1.15) + 1 for w in cs[0].split()]  # header is bold (wider)
        if numeric[j]:
            words += [len(x) + 1 for c in cs[1:] for x in re.split(r"\s(?=\[)", c)]  # wide "−"
        else:
            words += [n(w, m) for c, m in zip(cs[1:], cm[1:], strict=True) for w in c.split()]
        mn.append(max(words + [3]) + 3)  # + cell margins
        want.append(max([n(c, m) for c, m in zip(cs, cm, strict=True)] + [3]) + 3)
    size = 10.0
    while size > 8 and sum(mn) > CHARS_10PT * 10 / size:
        size -= 0.5
    cap = CHARS_10PT * 10 / size
    if sum(want) <= cap or sum(mn) >= cap:
        need = want if sum(want) <= cap else mn
    else:
        extra = [w - m for w, m in zip(want, mn, strict=True)]
        need = [m + (cap - sum(mn)) * e / sum(extra) for m, e in zip(mn, extra, strict=True)]
    t.autofit = False
    for j, col in enumerate(t.columns):
        w = int(MAX_WIDTH * need[j] / sum(need))
        col.width = w
        for cell in col.cells:
            cell.width = w
    for i, r in enumerate(rows):
        for j in range(ncol):
            cell = t.cell(i, j)
            cell.text = ""
            if i == 0:
                cell._tc.get_or_add_tcPr()
                _borders(cell._tc, "w:tcBorders", {"top": 12, "bottom": 6})
            p = cell.paragraphs[0]
            text = resolve(r[j] if j < len(r) else "", refs)
            if numeric[j]:  # an interval stays on one line: no break inside "[lo, hi]"
                text = re.sub(r"\[[^\]]*\]", lambda m: m.group(0).replace(" ", "\u00a0"), text)
            add_runs(p, text)
            for run in p.runs:
                run.font.size = Pt(size)
                if i == 0:
                    run.bold = True
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if numeric[j] else WD_ALIGN_PARAGRAPH.LEFT
            # a table shorter than a page stays on one page; a longer one breaks between rows
            p.paragraph_format.keep_with_next = i < len(rows) - 1 and len(rows) <= 25
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if i == 0:  # the header row repeats on every page of a long table
            trPr.append(OxmlElement("w:tblHeader"))
    doc.add_paragraph()


def _text(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def _set_text(el, new: str) -> None:
    ts = list(el.iter(qn("w:t")))
    for i, t in enumerate(ts):
        t.text = new if i == 0 else ""


def _task_pars(doc, pdf: Path) -> list | None:
    """The FERWeb task page as editable text: lines read from the downloaded PDF (nothing typed
    by hand) and laid out like the original (header, date, title, label/value rows, description,
    deadline), Arial as in the PDF."""
    if not pdf.exists():
        return None
    import fitz  # PyMuPDF (dev venv)
    lines = []
    for b in fitz.open(str(pdf))[0].get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            sp = ln["spans"]
            text = "".join(x["text"] for x in sp).translate(LIGATURES).strip()
            if text:
                lines.append((ln["bbox"][0], ln["bbox"][1], sp[0]["size"],
                              "Bold" in sp[0]["font"], text))
    lines.sort(key=lambda t: (round(t[1]), t[0]))
    out = []

    def par(align=None, before=0, after=0, indent=None):
        q = doc.add_paragraph(style="Normal")
        f = q.paragraph_format
        f.space_before, f.space_after, f.line_spacing = Pt(before), Pt(after), 1.15
        q.alignment = align if align is not None else WD_ALIGN_PARAGRAPH.LEFT
        if indent is not None:
            f.left_indent, f.first_line_indent = Cm(indent), Cm(-indent)
            f.tab_stops.add_tab_stop(Cm(indent))
        out.append(q)
        return q

    def run(q, text, size=10, bold=False):
        r = q.add_run(text)
        r.font.name, r.font.size, r.font.bold = "Arial", Pt(size), bold
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Arial")
        return r

    title_y = next(y for x, y, size, _, _ in lines if size > 12)
    label = None  # paragraph of the current label/value row
    desc = None
    for x, y, size, bold, text in lines:
        if y < title_y:
            right = x > 300
            q = par(WD_ALIGN_PARAGRAPH.RIGHT if right else None, before=12 if right else 0)
            run(q, text, bold=bold)
        elif size > 12:
            run(par(WD_ALIGN_PARAGRAPH.CENTER, before=24, after=18), text, size=15)
        elif x < 100 and text.endswith(":"):  # a label; its value follows on the same line
            label = par(before=8, indent=3)
            run(label, text + "\t")
            desc = None
            if text.startswith(("Opis", "Description")):
                label.paragraph_format.left_indent = label.paragraph_format.first_line_indent = None
                label = None
        elif label is not None and x > 140:
            run(label, ("" if label.text.endswith("\t") else " ") + text, bold=bold)
        elif 70 < x < 140:  # description lines, joined into one paragraph
            if desc is None:
                desc = par(WD_ALIGN_PARAGRAPH.JUSTIFY, before=4, indent=None)
                desc.paragraph_format.left_indent = Cm(0.5)
                run(desc, text, size=9.5)
            else:
                run(desc, " " + text, size=9.5)
            label = None
        else:
            label = desc = None
            run(par(before=14), text)
    out[0].paragraph_format.page_break_before = True
    return [q._p for q in out]


def _page_break_par(doc, text: str = ""):
    p = doc.add_paragraph(style="Normal")
    p.add_run().add_break(WD_BREAK.PAGE)
    if text:
        p.add_run(text)
    return p._p


def front_matter(doc, lang: str) -> None:
    """Keep the template's cover (filled in), blank page, section break and abstract pages;
    remove its instructions and sample chapters (everything from the contents on)."""
    body = doc.element.body
    els = [e for e in body if e.tag != qn("w:sectPr")]

    def find(prefix: str) -> int:
        return next(i for i, e in enumerate(els) if _text(e).strip().startswith(prefix))
    cover_end, blank = find("Zagreb, mjesec"), find("Ova stranica treba")
    heads = {h: find(h) for h in ("Sažetak", "Summary")}
    sect = next(i for i in range(blank, heads["Sažetak"])
                if els[i].find(".//" + qn("w:sectPr")) is not None)
    # the real title wraps to about four lines instead of one: drop three of the empty lines
    # between the author and the date so the date stays on the cover page
    gap = [i for i in range(find("Ime i prezime"), cover_end) if not _text(els[i]).strip()]
    keep = (set(range(cover_end + 1)) - set(gap[:3])) | {blank, sect} | set(heads.values())
    for i, e in enumerate(els):
        if i not in keep:
            body.remove(e)
    for e in els[:cover_end + 1]:
        new = COVER[lang].get(_text(e).strip())
        if new is not None:
            _set_text(e, new)
    # blank page (FER: "prazna stranica ili zahvala"): a hard break inside the paragraph is
    # dropped by LibreOffice after the task pages, so use page-break-before plus a no-break space
    for br in list(els[blank].iter(qn("w:br"))):
        br.getparent().remove(br)
    _set_text(els[blank], "\u00a0")
    anchor = els[cover_end]
    copies = [copy.deepcopy(e) for e in els[:cover_end + 1] if e.getparent() is not None]
    for c in copies:  # inner title page, identical to the cover
        anchor.addnext(c)
        anchor = c
    from docx.text.paragraph import Paragraph
    Paragraph(copies[0], doc._body).paragraph_format.page_break_before = True
    Paragraph(els[blank], doc._body).paragraph_format.page_break_before = True
    for pdf, placeholder in TASK[lang]:
        pars = _task_pars(doc, TEMPLATE.parent / pdf) or [_page_break_par(doc, placeholder)]
        for par in pars:
            anchor.addnext(par)
            anchor = par
    anchor = els[sect]
    for head, text_lang in ABSTRACT[lang]:
        h = els[heads[head]]
        anchor.addnext(h)
        anchor = h
        for par in _abstract_pars(doc, text_lang):
            anchor.addnext(par)
            anchor = par


def _abstract_pars(doc, lang: str) -> list:
    """Title and author centred, abstract paragraphs, keywords with a bold label."""
    f = DRAFT / lang / "abstract.md"
    kw = KEYWORDS[lang]
    text = strip_comments(f.read_text(encoding="utf-8")) if f.exists() else ""
    paras = [" ".join(x.split()) for x in re.split(r"\n\s*\n", text) if x.strip()]
    keys = next((p[len(kw):].strip() for p in paras if p.startswith(kw)), "[TODO]")
    body = [p for p in paras if not p.startswith(kw) and not p.startswith("#")] or \
        [WORDS[lang]["todo"]]
    out = []
    for line, bold in ((TITLE[lang], True), (AUTHOR, False)):
        p = doc.add_paragraph(style="Normal")
        p.add_run(line).bold = bold
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        out.append(p)
    out[-1].paragraph_format.space_after = Pt(18)
    for b in body:
        p = doc.add_paragraph(style="Normal")
        add_runs(p, b)
        out.append(p)
    p = doc.add_paragraph(style="Normal")
    p.add_run(kw).bold = True
    p.add_run(" " + keys)
    p.paragraph_format.space_before = Pt(12)
    out.append(p)
    return [p._p for p in out]


def toc(doc, W) -> None:
    h = doc.add_paragraph(W["contents"], style="Heading 1")
    no_number(h)
    h.paragraph_format.page_break_before = True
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


def defer_figures(bl: list[tuple], defer: dict[str, int]) -> list[tuple]:
    """Move each figure in `defer` past the next n text blocks (paragraphs, list items, display
    math), never past a heading, a table caption or another figure, so that the text fills the
    page before the figure instead of leaving a gap (Word has no floats like LaTeX)."""
    out = list(bl)
    for lab, n in defer.items():
        i = next((j for j, b in enumerate(out) if b[0] == "fig" and b[3] == lab), None)
        if i is None:
            continue
        b = out.pop(i)
        j = i
        while n > 0 and j < len(out) and out[j][0] in ("p", "li", "ol", "math"):
            j += 1
            n -= 1
        out.insert(j, b)
    return out


def build(lang: str, defer: dict[str, int] | None = None) -> Path:
    W = WORDS[lang]
    LOC.clear()
    LOC.update(W["loc"])
    doc = Document(str(TEMPLATE))
    front_matter(doc, lang)
    update_on_open(doc)
    toc(doc, W)
    parsed = []
    n = 0
    for stem, unnumbered, en, hr in CHAPTERS:
        f = DRAFT / lang / f"{stem}.md"
        if stem == "11_references":  # generated from references.bib, cited entries only
            bl = [("h", 1, (en if lang == "en" else hr)), ("refs",)]
        else:
            bl = blocks(f.read_text(encoding="utf-8"), ROOT) if f.exists() else \
                [("h", 1, (en if lang == "en" else hr)), ("p", W["todo"])]
        if not unnumbered:
            n += 1
        letter = unnumbered if isinstance(unnumbered, str) else None
        parsed.append((letter or (None if unnumbered else n), unnumbered, bl))
    refs = number([(c, bl) for c, _, bl in parsed], lang)
    BIB_ENTRIES.clear()
    BIB_ENTRIES.update(load_bib())
    number_citations(parsed)
    formulas = set()
    for _, _, bl in parsed:
        for b in bl:
            if b[0] == "code":
                continue
            if b[0] == "math":
                formulas.add(b[1])
            parts = [x for x in b[1:] if isinstance(x, str)]
            if b[0] == "table":
                parts = [c for r in b[1] for c in r]
            for x in parts:
                formulas.update(m.group(1) for m in INLINE_MATH.finditer(x))
    MATH.prepare(formulas)
    FIG_LABELS[lang] = {v.rpartition(" ")[2]: k for k, v in refs.items() if k.startswith("fig:")}
    for k, (chap_no, unnumbered, bl) in enumerate(parsed):
        bl = defer_figures(bl, defer or {})
        tab = fig = 0
        pending = None
        prev = ol_num = None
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
                # a list whose Markdown starts at 1 restarts the count; a later number (e.g. "3."
                # after sub-items) continues the current list
                if ol_num is None or (prev != "ol" and b[2] == 1):
                    ol_num = restart_numbering(doc, "bullet1brojevi")
                p = doc.add_paragraph(style="bullet1brojevi")
                set_num(p, ol_num)
                add_runs(p, resolve(b[1], refs))
            elif kind == "math":
                math_par(doc, b[1], refs.get(b[2]) if b[2] else None)
            elif kind == "code":
                code_par(doc, b[1])
            elif kind == "refs":
                lit = next(st for st in doc.styles  # template style "literatura": [n] list
                           if st.name and st.name.startswith("literatura"))
                for key in sorted(CITE_NO, key=CITE_NO.get):
                    if key in BIB_ENTRIES:
                        doc.add_paragraph(reference(BIB_ENTRIES[key], lang), style=lit)
            elif kind == "caption":
                pending = LABEL.sub("", b[1]).strip()
            elif kind == "table":
                tab += 1
                if pending is not None:
                    caption(doc, W["cap_table"], chap_no, tab, resolve(pending, refs), keep=True)
                    pending = None
                table(doc, b[1], refs)
            elif kind == "fig":
                fig += 1
                p = doc.add_paragraph(style="slika")
                path = ROOT / b[2]
                p.paragraph_format.keep_with_next = True
                if path.exists():
                    pic = p.add_run().add_picture(str(path), width=MAX_WIDTH)
                    if pic.height > MAX_FIG_HEIGHT:
                        pic.width = int(pic.width * MAX_FIG_HEIGHT / pic.height)
                        pic.height = MAX_FIG_HEIGHT
                else:
                    p.add_run(f"[missing figure: {b[2]}]")
                caption(doc, W["cap_figure"], chap_no, fig, resolve(b[1], refs))
            prev = kind
    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / f"thesis_{lang}.docx"
    doc.save(str(out))
    missing = sorted(set(re.findall(r"\[\?([a-z]+:[\w-]+)\]", "\n".join(
        p.text for p in Document(str(out)).paragraphs))))
    if missing:
        print("unresolved references:", ", ".join(missing))
    return out


FIG_LABELS: dict[str, dict[str, str]] = {}
GAP = 0.78        # a page whose text ends above this share of the height before a figure: gap
MAX_DEFER = 3     # paragraphs a figure may move down


def to_pdf(outs: list[Path]) -> None:
    sif = Path(os.environ["WORK"]) / "containers" / "libreoffice.sif"
    subprocess.run(["apptainer", "exec", "-B", "/lustre", str(sif), "python3",
                    str(ROOT / "scripts" / "thesis" / "docx_to_pdf.py"),
                    *map(str, outs)], check=True)


def figure_gaps(pdf: Path, lang: str) -> list[str]:
    """Labels of figures that start a page while the previous page ends early (the figure did not
    fit and left a gap). Needs PyMuPDF; returns [] without it."""
    try:
        import fitz
    except ImportError:
        return []
    word = re.escape(WORDS[lang]["cap_figure"])
    doc = fitz.open(str(pdf))
    gaps = []
    for i in range(1, len(doc)):
        page, prev = doc[i], doc[i - 1]
        h = page.rect.height
        text = [b for b in page.get_text("blocks") if b[4].strip() and 0.06 * h < b[1] < 0.93 * h]
        if not text:
            continue
        first = min(text, key=lambda b: b[1])
        m = re.match(rf"{word} (\w+\.\d+)\.", first[4].strip())
        if not m:
            continue  # the page starts with text, not with a figure
        above = [b for b in prev.get_text("blocks") if b[4].strip() and b[3] < 0.93 * h]
        if above and max(b[3] for b in above) < GAP * h:
            lab = FIG_LABELS[lang].get(m.group(1))
            if lab:
                gaps.append(lab)
    return gaps


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["en", "hr", "both"], default="both")
    ap.add_argument("--pdf", action="store_true", help="also make a PDF preview (LibreOffice)")
    a = ap.parse_args()
    langs = ["en", "hr"] if a.lang == "both" else [a.lang]
    for lang in langs:
        out = build(lang)
        if a.pdf:
            # layout passes: a figure that left a gap before it moves down one paragraph at a time
            defer: dict[str, int] = {}
            for _ in range(4):
                to_pdf([out])
                gaps = [g for g in figure_gaps(out.with_suffix(".pdf"), lang)
                        if defer.get(g, 0) < MAX_DEFER]
                if not gaps:
                    break
                for g in gaps:
                    defer[g] = defer.get(g, 0) + 1
                print("moving figures down:", defer)
                out = build(lang, defer)
            else:
                to_pdf([out])
        print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()

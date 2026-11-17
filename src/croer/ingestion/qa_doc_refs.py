"""Which documents does each official Q&A answer refer to?

Rule-based detection over the answer text and its amendments (not the question).
Used to decide which call documents must be in the corpus (docs/data_sources.md).
Every hit keeps a short evidence snippet so the rules can be checked by hand.

Document keys:
    uzp            Upute za prijavitelje (also: "Pojmovnik", any UzP chapter title)
    prilog_1..7    annexes, by number or distinctive name (e.g. "PMF" -> Prilog 6)
    obrazac_2..5   forms, by number or name
    prijavni       Prijavni obrazac (filled in inside eNPOO)
    izmjena        an amendment of the call ("1. izmjena Poziva") -> version dependency
    obavijest      a published notice about the call
    zakon          a named national law ("Zakon o ...")
    eu_uredba      an EU regulation (GBER, "Uredba ...")
    none           no explicit reference (the answer may still apply a rule from UzP/annexes)

Usage:
    python -m croer.ingestion.qa_doc_refs
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from typing import Any

from croer.paths import PROCESSED_DIR, PROJECT_ROOT

OUT_DIR = PROCESSED_DIR / "npoo_ki"
QA_ITEMS = OUT_DIR / "qa_items.jsonl"
UZP_PAGES = OUT_DIR / "npoo_ki_uzp_amend2_pages.jsonl"
TABLE_MD = PROJECT_ROOT / "docs" / "qa_document_dependencies.md"

IC = re.IGNORECASE
NUM = r"\.?\s*(?:br\.?\s*)?"

RULES: dict[str, list[re.Pattern[str]]] = {
    "uzp": [re.compile(r"\buzp\w*|\bupute?\w* za prijavitelje|\bpojmovnik\w*", IC)],
    "prilog_1": [re.compile(rf"prilo[gz]\w*{NUM}1\b", IC), re.compile(r"opć\w* uvjet", IC)],
    "prilog_2": [re.compile(rf"prilo[gz]\w*{NUM}2\b", IC), re.compile(r"nacrt\w* ugovor", IC)],
    "prilog_3": [re.compile(rf"prilo[gz]\w*{NUM}3\b", IC), re.compile(r"kontroln\w* list", IC)],
    "prilog_4": [
        re.compile(rf"prilo[gz]\w*{NUM}4\b", IC),
        re.compile(r"\bnojn\b|neobveznik\w* zakona o javnoj nabavi|postupak\w* nabav\w* za", IC),
    ],
    "prilog_5": [
        re.compile(rf"prilo[gz]\w*{NUM}5\b", IC),
        re.compile(r"financijsk\w* korekcij", IC),
    ],
    "prilog_6": [re.compile(rf"prilo[gz]\w*{NUM}6\b", IC), re.compile(r"\bpmf\b", IC)],
    "prilog_7": [
        re.compile(rf"prilo[gz]\w*{NUM}7\b", IC),
        re.compile(r"garancij\w* za predujam", IC),
    ],
    "obrazac_2": [
        re.compile(rf"obra[sz]c\w*{NUM}2\b", IC),
        re.compile(r"izjav\w* prijavitelja o uskl", IC),
    ],
    "obrazac_3": [
        re.compile(rf"obra[sz]c\w*{NUM}3\b", IC),
        re.compile(r"izjav\w* o korištenim", IC),
    ],
    "obrazac_4": [re.compile(rf"obra[sz]c\w*{NUM}4\b", IC), re.compile(r"skupn\w* izjav", IC)],
    "obrazac_5": [
        re.compile(rf"obra[sz]c\w*{NUM}5\b", IC),
        re.compile(r"obra[sz]c\w* financijsk\w* podac", IC),
    ],
    "prijavni": [re.compile(r"prijavn\w* obra[sz]c", IC)],
    "izmjena": [re.compile(r"izmjen\w* poziva", IC)],
    "obavijest": [
        re.compile(r"objavljen\w* obavijest|obavijest\w* (?:za prijavitelje|objavljen)", IC)
    ],
    # "neobveznike Zakona o javnoj nabavi" is the name of Prilog 4, not a law reference.
    "zakon": [re.compile(r"(?<!neobveznike )(?<!neobveznika )\bzakon\w* o [a-zčćžšđ]+", IC)],
    "eu_uredba": [re.compile(r"\bgber\b|\buredb\w*", IC)],
}

LABELS = {
    "uzp": "Upute za prijavitelje (UzP, guidelines for applicants)",
    "prilog_1": "Prilog 1. Opći uvjeti (Annex 1, general conditions)",
    "prilog_2": "Prilog 2. Nacrt Ugovora (Annex 2, draft grant agreement)",
    "prilog_3": "Prilog 3. Postupak dodjele (Annex 3, award procedure / checklist)",
    "prilog_4": "Prilog 4. Pravila za NOJN (Annex 4, procurement rules)",
    "prilog_5": "Prilog 5. Pravila o financijskim korekcijama (Annex 5, financial corrections)",
    "prilog_6": "Prilog 6. Metodologija PMF (Annex 6, flat-rate methodology)",
    "prilog_7": "Prilog 7. Garancija za predujam (Annex 7, advance payment guarantee)",
    "obrazac_2": "Obrazac 2. Izjava prijavitelja (Form 2, applicant statement)",
    "obrazac_3": "Obrazac 3. Izjava o korištenim potporama (Form 3, aid received)",
    "obrazac_4": "Obrazac 4. Skupna izjava (Form 4, joint statement)",
    "obrazac_5": "Obrazac 5. Financijski podaci (Form 5, financial data, Excel)",
    "prijavni": "Prijavni obrazac (application form in eNPOO)",
    "izmjena": "Izmjena Poziva (call amendment: version dependency)",
    "obavijest": "Obavijest o pozivu (notice about the call)",
    "zakon": "Zakon (national law)",
    "eu_uredba": "EU uredba (EU regulation, GBER etc.)",
    "none": "No explicit reference to a document",
}

# Documents already in data/raw (2026-11-12): UzP and notices. Update when annexes arrive.
IN_CORPUS = {"uzp", "obavijest"}
NOT_A_FILE = {"prijavni", "izmjena", "zakon", "eu_uredba", "none"}


def answer_text(item: dict[str, Any]) -> str:
    parts = [item.get("answer") or ""] + [a["text"] for a in item.get("amendments", [])]
    return re.sub(r"\s+", " ", " ".join(parts))


def uzp_chapter_patterns(pages: list[dict[str, Any]]) -> list[re.Pattern[str]]:
    """Exact UzP chapter titles (from the parsed TOC) as an extra UzP signal."""
    titles = {h["title"] for p in pages for h in p["headings"]}
    generic = {"Pojmovnik", "Prigovori", "Nabava", "Ugovaranje", "Pitanja i odgovori"}
    return [
        re.compile(re.escape(t), IC)
        for t in sorted(titles - generic, key=len, reverse=True)
        if len(t) >= 15
    ]


def detect(text: str, extra_uzp: list[re.Pattern[str]] = ()) -> dict[str, str]:
    """Return {doc_key: evidence snippet} for one answer."""
    found: dict[str, str] = {}
    for key, pats in RULES.items():
        for pat in pats:
            if m := pat.search(text):
                found[key] = text[max(0, m.start() - 30) : m.end() + 30]
                break
    if "uzp" not in found:
        for pat in extra_uzp:
            if m := pat.search(text):
                found["uzp"] = "[poglavlje] " + text[max(0, m.start() - 20) : m.end() + 10]
                break
    return found or {"none": ""}


def table(refs: list[dict[str, Any]]) -> str:
    n = len(refs)
    any_count = Counter(k for r in refs for k in r["docs"])
    only_count = Counter(next(iter(r["docs"])) for r in refs if len(r["docs"]) == 1)
    lines = [
        f"| Document | Questions (of {n}) | % | Only source | In corpus? |",
        "|---|---:|---:|---:|---|",
    ]
    for key, label in LABELS.items():
        c = any_count.get(key, 0)
        status = "yes" if key in IN_CORPUS else ("—" if key in NOT_A_FILE else "**no**")
        lines.append(f"| {label} | {c} | {100 * c / n:.1f} | {only_count.get(key, 0)} | {status} |")
    missing = {k for k in LABELS if k not in IN_CORPUS and k not in NOT_A_FILE}
    dep_missing = sum(1 for r in refs if set(r["docs"]) & missing)
    only_missing = sum(1 for r in refs if set(r["docs"]) and set(r["docs"]) <= missing)
    lines += [
        "",
        (
            f"- Questions whose answer refers to at least one document not yet in the corpus: "
            f"**{dep_missing}** ({100 * dep_missing / n:.1f} %)."
        ),
        (
            f"- Questions whose answer refers **only** to documents not in the corpus: "
            f"**{only_missing}** ({100 * only_missing / n:.1f} %)."
        ),
    ]
    return "\n".join(lines)


def main() -> int:
    items = [json.loads(x) for x in QA_ITEMS.read_text(encoding="utf-8").splitlines() if x]
    pages = (
        [json.loads(x) for x in UZP_PAGES.read_text(encoding="utf-8").splitlines() if x]
        if UZP_PAGES.exists()
        else []
    )
    extra = uzp_chapter_patterns(pages)
    refs = []
    for it in items:
        found = detect(answer_text(it), extra)
        refs.append({"item_no": it["item_no"], "code": it["code"], "docs": found})
    out = OUT_DIR / "qa_doc_refs.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for r in refs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    md = table(refs)
    TABLE_MD.write_text(
        "# Documents referred to by the official answers (NPOO KI Q&A)\n\n"
        "> Generated by `python -m croer.ingestion.qa_doc_refs` (rules in the code, checked "
        "on a sample). Only the answer text and its amendments are scanned, not the question. "
        "One question can refer to several documents.\n\n" + md + "\n\n"
        "**Caution: this is a lower bound on dependency.** Only explicit references are "
        "counted. Many answers without a reference apply a rule from the UzP or an annex "
        "without citing it (e.g. 5.49 'navedeni kriterij' = the checklist from Annex 3; 5.71 "
        "net receipts = Form 5). The actual source is established by the gold-evidence "
        "annotation.\n\n"
        "'Prijavni obrazac' and 'Izmjena Poziva' are not separate files; an amendment means "
        "that the correct answer depends on the document version (relevant for the outdated "
        "scenario S3).\n",
        encoding="utf-8",
    )
    print(md)
    print(f"\nPer-question refs with evidence: {out}\nTable: {TABLE_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

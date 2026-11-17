"""Which documents does each official Q&A answer refer to? (all NPOO calls)

Rule-based detection over the answer text and its amendments (not the question).
Used to decide which call documents must be in the corpus (docs/data_sources.md).
Every hit keeps a short evidence snippet so the rules can be checked by hand.

Annex and form numbers mean different documents in different calls (Prilog 7 is the
advance-payment guarantee in KI but the savings calculation in Tranzicija 2022), so
references by number are generic and references by name are defined per call
(``NAMES``). Whether a document is in the corpus is read from ``data/raw_manifest.tsv``,
not hard-coded.

Document keys:
    uzp            Upute za prijavitelje (also: "Pojmovnik", any UzP chapter title)
    prilog_N       annex N, by number or by its name in that call
    obrazac_N      form N, by number or by its name in that call
    prijavni       Prijavni obrazac (filled in inside eNPOO; not a downloadable file)
    izmjena        an amendment of the call ("1. izmjena Poziva") -> version dependency
    obavijest      a published notice about the call
    zakon          a Croatian law ("Zakon o ...")                       -> external legal act
    podzakonski    a Croatian decree or ordinance ("Uredba o", "Pravilnik o") -> external
    eu_uredba      an EU act (regulation, directive, recommendation; GBER) -> external
    none           no explicit reference (the answer may still apply a rule from UzP/annexes)

Each question also gets ``external_refs`` (canonical names of the external acts it cites,
``croer.ingestion.external_acts``) and ``external_only`` (it cites external acts and no call
document). Pilot questions are drawn from KI questions with ``external_only = false``.

Usage:
    python -m croer.ingestion.qa_doc_refs                 # every call with qa_items.jsonl
    python -m croer.ingestion.qa_doc_refs --call npoo_ki
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from typing import Any

from croer.data.manifest import read_manifest
from croer.ingestion.external_acts import NOTES, eu_number_types, external_acts, kind
from croer.ingestion.sources import CALLS
from croer.paths import PROCESSED_DIR, PROJECT_ROOT, RAW_MANIFEST

TABLE_MD = PROJECT_ROOT / "docs" / "qa_document_dependencies.md"

IC = re.IGNORECASE
NUM = r"\.?\s*(?:br\.?\s*)?"


def _p(*patterns: str) -> list[re.Pattern[str]]:
    return [re.compile(p, IC) for p in patterns]


GENERIC: dict[str, list[re.Pattern[str]]] = {
    "uzp": _p(r"\buzp\w*|\bupute?\w* za prijavitelje|\bpojmovnik\w*"),
    "prijavni": _p(r"prijavn\w* obra[sz]c"),
    "izmjena": _p(r"izmjen\w* poziva"),
    "obavijest": _p(r"objavljen\w* obavijest|obavijest\w* (?:za prijavitelje|objavljen)"),
}
# External acts are detected by croer.ingestion.external_acts, mapped to these keys.
EXTERNAL_KEY = {
    "law": "zakon",
    "bylaw": "podzakonski",
    "eu": "eu_uredba",
    "unidentified": "eu_uredba",
}
NUMBERED = {f"prilog_{n}": _p(rf"prilo[gz]\w*{NUM}{n}\b") for n in range(1, 10)} | {
    f"obrazac_{n}": _p(rf"obra[sz]c\w*{NUM}{n}\b") for n in range(2, 10)
}

# Name patterns per call (Croatian document names as they appear on the call page).
_NOJN = r"\bnojn\b|neobveznik\w* zakona o javnoj nabavi|postupak\w* nabav\w* za"
_TRANZICIJA_COMMON = {
    "prilog_1": _p(r"opć\w* uvjet"),
    "prilog_2": _p(r"nacrt\w* ugovor"),
    "prilog_3": _p(r"kriterij\w* postupk\w* dodjel"),
    "prilog_4": _p(_NOJN),
    "prilog_5": _p(r"financijsk\w* korekcij"),
    "prilog_6": _p(r"garancij\w* za predujam"),
    "obrazac_2": _p(r"izjav\w* prijavitelja o uskl"),
    "obrazac_3": _p(r"izjav\w* o korištenim"),
    "obrazac_4": _p(r"skupn\w* izjav"),
    "obrazac_5": _p(r"upitnik\w* samoprocjen|samoprocjen\w* o usklađenosti"),
    "obrazac_6": _p(r"investicijsk\w* studij"),
}
NAMES: dict[str, dict[str, list[re.Pattern[str]]]] = {
    "npoo_ki": {
        "prilog_1": _p(r"opć\w* uvjet"),
        "prilog_2": _p(r"nacrt\w* ugovor"),
        "prilog_3": _p(r"kontroln\w* list"),
        "prilog_4": _p(_NOJN),
        "prilog_5": _p(r"financijsk\w* korekcij"),
        "prilog_6": _p(r"\bpmf\b"),
        "prilog_7": _p(r"garancij\w* za predujam"),
        "obrazac_2": _p(r"izjav\w* prijavitelja o uskl"),
        "obrazac_3": _p(r"izjav\w* o korištenim"),
        "obrazac_4": _p(r"skupn\w* izjav"),
        "obrazac_5": _p(r"obra[sz]c\w* financijsk\w* podac"),
    },
    "npoo_tranzicija_2022": _TRANZICIJA_COMMON
    | {
        "prilog_7": _p(r"proračun\w* ušted"),
        "obrazac_7": _p(r"izjav\w* ovlašten\w* projektant"),
    },
    "npoo_tranzicija_2024": _TRANZICIJA_COMMON
    | {
        "obrazac_7": _p(r"proračun\w* ušted"),
        "obrazac_8": _p(r"izjav\w* ovlašten\w* projektant"),
        "obrazac_9": _p(r"financijsk\w* konstrukcij\w* projekta"),
    },
}

# Croatian document names per call (with an English gloss) for the generated table.
_T_NAMES = {
    "prilog_1": "Prilog 1. Opći uvjeti (general conditions)",
    "prilog_2": "Prilog 2. Nacrt Ugovora (draft grant agreement)",
    "prilog_3": "Prilog 3. Kriteriji postupka dodjele (award criteria)",
    "prilog_4": "Prilog 4. Pravila za NOJN (procurement rules)",
    "prilog_5": "Prilog 5. Pravila o financijskim korekcijama (financial corrections)",
    "prilog_6": "Prilog 6. Minimalni sadržaj garancije za predujam (advance payment guarantee)",
    "obrazac_2": "Obrazac 2. Izjava prijavitelja (applicant statement)",
    "obrazac_3": "Obrazac 3. Izjava o korištenim potporama (aid received)",
    "obrazac_4": "Obrazac 4. Skupna izjava (joint statement)",
    "obrazac_5": "Obrazac 5. Upitnik samoprocjene DNSH (DNSH self-assessment)",
    "obrazac_6": "Obrazac 6. Investicijska studija (investment study)",
}
DOC_NAMES: dict[str, dict[str, str]] = {
    "npoo_ki": {
        "prilog_1": "Prilog 1. Opći uvjeti (general conditions)",
        "prilog_2": "Prilog 2. Nacrt Ugovora (draft grant agreement)",
        "prilog_3": "Prilog 3. Postupak dodjele (award procedure / checklist)",
        "prilog_4": "Prilog 4. Pravila za NOJN (procurement rules)",
        "prilog_5": "Prilog 5. Pravila o financijskim korekcijama (financial corrections)",
        "prilog_6": "Prilog 6. Metodologija PMF (flat-rate methodology)",
        "prilog_7": "Prilog 7. Garancija za predujam (advance payment guarantee)",
        "obrazac_2": "Obrazac 2. Izjava prijavitelja (applicant statement)",
        "obrazac_3": "Obrazac 3. Izjava o korištenim potporama (aid received)",
        "obrazac_4": "Obrazac 4. Skupna izjava (joint statement)",
        "obrazac_5": "Obrazac 5. Financijski podaci (financial data, Excel)",
    },
    "npoo_tranzicija_2022": _T_NAMES
    | {
        "prilog_7": "Prilog 7. Proračun ušteda (savings calculation, Excel)",
        "obrazac_7": "Obrazac 7. Izjava ovlaštenog projektanta (designer statement)",
    },
    "npoo_tranzicija_2024": _T_NAMES
    | {
        "obrazac_7": "Obrazac 7. Proračun ušteda (savings calculation, Excel)",
        "obrazac_8": "Obrazac 8. Izjava ovlaštenog projektanta (designer statement)",
        "obrazac_9": "Obrazac 9. Financijska konstrukcija projekta (financing plan)",
    },
}
GENERIC_NAMES = {
    "uzp": "Upute za prijavitelje (UzP, guidelines for applicants)",
    "prijavni": "Prijavni obrazac (application form in eNPOO)",
    "izmjena": "Izmjena Poziva (call amendment: version dependency)",
    "obavijest": "Obavijest o pozivu (notice about the call)",
    "zakon": "Zakon (Croatian law)",
    "podzakonski": "Uredba / Pravilnik (Croatian decree or ordinance)",
    "eu_uredba": "EU uredba / direktiva (EU act, GBER etc.)",
    "none": "No explicit reference to a document",
}
NOT_A_FILE = {"prijavni", "none"}
EXTERNAL = {"zakon", "podzakonski", "eu_uredba"}  # legal acts, not downloaded into the corpus
EXTERNAL_ORDER = ("zakon", "podzakonski", "eu_uredba")
VERSION = {"izmjena"}
# Versions that the call page no longer offers (docs/call_timelines.md).
VERSION_GAPS = {
    "npoo_ki": "original (01.04.2022) and 1st amendment (20.04.2022) not available",
    "npoo_tranzicija_2022": "",
    "npoo_tranzicija_2024": "uncorrected 1st amendment (15.07.2024) not available",
}


def rules_for(call: str) -> dict[str, list[re.Pattern[str]]]:
    """Generic rules + numbered annex/form rules + the call's name rules, in table order."""
    rules: dict[str, list[re.Pattern[str]]] = {"uzp": GENERIC["uzp"]}
    for key, pats in NUMBERED.items():
        names = NAMES[call].get(key, [])
        if key in DOC_NAMES[call]:
            rules[key] = pats + names
    for key in ("prijavni", "izmjena", "obavijest"):
        rules[key] = GENERIC[key]
    return rules


def _doc_order(key: str) -> tuple[int, int]:
    kind, n = key.split("_")
    return (0 if kind == "prilog" else 1, int(n))


def labels_for(call: str) -> dict[str, str]:
    out = {"uzp": GENERIC_NAMES["uzp"]}
    out |= {k: DOC_NAMES[call][k] for k in sorted(DOC_NAMES[call], key=_doc_order)}
    out |= {k: GENERIC_NAMES[k] for k in ("prijavni", "izmjena", "obavijest", *EXTERNAL_ORDER)}
    out["none"] = GENERIC_NAMES["none"]
    return out


def available(call: str, manifest_rows: list[Any] | None = None) -> set[str]:
    """Document keys of a call that exist in data/raw (from the manifest)."""
    rows = manifest_rows if manifest_rows is not None else read_manifest(RAW_MANIFEST)
    keys: set[str] = set()
    for e in rows:
        parts = e.path.split("/")
        if len(parts) != 3 or parts[0] != call:
            continue
        sub, name = parts[1], parts[2]
        if sub == "guidelines":
            keys.add("uzp")
        elif sub == "notices" and name.startswith("poziv_stranica"):
            keys.add("obavijest")
        elif m := re.match(r"(Prilog|Obrazac)\s*(\d+)", name):
            keys.add(("prilog_" if m.group(1) == "Prilog" else "obrazac_") + m.group(2))
    return keys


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


def detect(
    text: str, extra_uzp: list[re.Pattern[str]] = (), call: str = "npoo_ki"
) -> dict[str, str]:
    """Return {doc_key: evidence snippet} for one answer."""
    found: dict[str, str] = {}
    for key, pats in rules_for(call).items():
        for pat in pats:
            if m := pat.search(text):
                found[key] = text[max(0, m.start() - 30) : m.end() + 30]
                break
    if "uzp" not in found:
        for pat in extra_uzp:
            if m := pat.search(text):
                found["uzp"] = "[poglavlje] " + text[max(0, m.start() - 20) : m.end() + 10]
                break
    for act in external_acts(text):
        key = EXTERNAL_KEY[kind(act)]
        found[key] = "; ".join(x for x in (found.get(key, ""), act) if x)
    return found or {"none": ""}


def is_external_only(docs: dict[str, str]) -> bool:
    """The answer cites external acts and nothing from the call documentation."""
    keys = set(docs) - {"none"}
    return bool(keys) and keys <= EXTERNAL


def status(key: str, have: set[str]) -> str:
    if key in NOT_A_FILE:
        return "not a file"
    if key in EXTERNAL:
        return "external, not downloaded"
    if key in VERSION:
        return "version dependency"
    return "yes" if key in have else "**no**"


def missing_keys(call: str, have: set[str]) -> set[str]:
    """Call documents (UzP, annexes, forms, notices) that are not in data/raw."""
    return {k for k in labels_for(call) if status(k, have) == "**no**"}


def dependency_counts(refs: list[dict[str, Any]], call: str, have: set[str]) -> dict[str, int]:
    """How many questions still depend on documents that are not in the corpus."""
    miss = missing_keys(call, have)

    def n(keys: set[str]) -> int:
        return sum(1 for r in refs if set(r["docs"]) & keys)

    unavailable = miss | EXTERNAL | {"prijavni"}
    return {
        "questions": len(refs),
        "missing_call_files": n(miss),
        "external_legal_acts": n(EXTERNAL),
        "application_form": n({"prijavni"}),
        "any_unavailable": n(unavailable),
        "only_unavailable": sum(
            1 for r in refs if set(r["docs"]) and set(r["docs"]) <= unavailable
        ),
        "version_dependent": n(VERSION),
        "external_only": sum(1 for r in refs if is_external_only(r["docs"])),
    }


def table(refs: list[dict[str, Any]], call: str, have: set[str]) -> str:
    n = len(refs)
    any_count = Counter(k for r in refs for k in r["docs"])
    only_count = Counter(next(iter(r["docs"])) for r in refs if len(r["docs"]) == 1)
    lines = [
        f"| Document | Questions (of {n}) | % | Only source | In corpus? |",
        "|---|---:|---:|---:|---|",
    ]
    for key, label in labels_for(call).items():
        c = any_count.get(key, 0)
        lines.append(
            f"| {label} | {c} | {100 * c / n:.1f} | {only_count.get(key, 0)} "
            f"| {status(key, have)} |"
        )
    d = dependency_counts(refs, call, have)
    gap = VERSION_GAPS[call]
    lines += [
        "",
        (
            f"- Call documents (UzP, annexes, forms, notices) missing from `data/raw/`: "
            f"{', '.join(sorted(missing_keys(call, have))) or 'none'}."
        ),
        (
            f"- Questions whose answer refers to at least one document we do not have "
            f"(missing call file, national law or EU regulation, eNPOO application form): "
            f"**{d['any_unavailable']}** ({100 * d['any_unavailable'] / n:.1f} %); "
            f"**only** to such documents: **{d['only_unavailable']}** "
            f"({100 * d['only_unavailable'] / n:.1f} %)."
        ),
        (
            f"  - missing call files: {d['missing_call_files']}; external legal acts (Croatian "
            f"laws, decrees, ordinances, EU acts): {d['external_legal_acts']}; eNPOO application "
            f"form: {d['application_form']}; citing **only** external acts (`external_only`): "
            f"{d['external_only']}."
        ),
        f"- Questions that depend on a call amendment (version): **{d['version_dependent']}**"
        + (f" ({gap})." if gap else "; all versions are available."),
    ]
    return "\n".join(lines)


def run_call(call: str, manifest_rows: list[Any]) -> tuple[list[dict[str, Any]], set[str]] | None:
    out_dir = PROCESSED_DIR / call
    qa_items = out_dir / "qa_items.jsonl"
    if not qa_items.exists():
        return None
    items = [json.loads(x) for x in qa_items.read_text(encoding="utf-8").splitlines() if x]
    pages = [
        json.loads(x)
        for f in sorted(out_dir.glob("*_pages.jsonl"))
        for x in f.read_text(encoding="utf-8").splitlines()
        if x
    ]
    extra = uzp_chapter_patterns(pages)
    refs = []
    for it in items:
        text = answer_text(it)
        docs = detect(text, extra, call)
        refs.append(
            {
                "item_no": it["item_no"],
                "code": it["code"],
                "docs": docs,
                "external_refs": external_acts(text),
                "external_only": is_external_only(docs),
                "eu_types": eu_number_types(text),
            }
        )
    with (out_dir / "qa_doc_refs.jsonl").open("w", encoding="utf-8") as f:
        for r in refs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return refs, available(call, manifest_rows)


SHORT = {"npoo_ki": "KI", "npoo_tranzicija_2022": "T2022", "npoo_tranzicija_2024": "T2024"}
KIND_TITLES = {
    "eu": "EU acts (regulations, directives, recommendations)",
    "law": "Croatian laws",
    "bylaw": "Croatian decrees and ordinances (uredbe, pravilnici)",
    "unidentified": "Not identified",
}


def external_acts_tables(all_refs: dict[str, list[dict[str, Any]]]) -> str:
    """Per kind of act: number of questions citing each act, per call."""
    calls = list(all_refs)
    counts = {
        c: Counter(a for r in refs for a in r["external_refs"]) for c, refs in all_refs.items()
    }
    types: dict[str, Counter[str]] = {}
    for refs in all_refs.values():
        for r in refs:
            for num, typ in r.get("eu_types", {}).items():
                types.setdefault(num, Counter())[typ] += 1
    acts = sorted({a for c in counts.values() for a in c})
    out = [
        "## External legal acts cited in the answers",
        "",
        (
            "Number of **questions** whose answer (or addendum) cites the act; one question can cite "
            "several acts. Detected by `croer.ingestion.external_acts`; nothing is downloaded. "
            'EU 651/2014 includes answers that only say "GBER". Numbers are as written in the '
            "answers; see the Note column."
        ),
    ]
    for k, title in KIND_TITLES.items():
        rows = [a for a in acts if kind(a) == k]
        if not rows:
            continue
        rows.sort(key=lambda a: (-sum(counts[c][a] for c in calls), a))
        typ_col = k == "eu"
        head = "| Act |" + (" Type |" if typ_col else "") + "".join(f" {SHORT[c]} |" for c in calls)
        sep = "|---|" + ("---|" if typ_col else "") + "---:|" * len(calls) + "---:|---|"
        out += ["", f"### {title}", "", head + " Total | Note |", sep]
        for a in rows:
            t = ""
            if typ_col:
                t = f" {types[a].most_common(1)[0][0]} |" if a in types else " — |"
            vals = [counts[c][a] for c in calls]
            out.append(
                f"| {a} |{t}"
                + "".join(f" {v} |" for v in vals)
                + f" {sum(vals)} | {NOTES.get(a, '')} |"
            )
    return "\n".join(out)


TITLES = {
    "npoo_ki": "Komercijalizacija inovacija (KI, NPOO.C1.1.2.R2-I5.01)",
    "npoo_tranzicija_2022": "Tranzicija 2022 (NPOO.C1.1.1.R4-I1.01)",
    "npoo_tranzicija_2024": "Tranzicija 2024 (NPOO.C1.1.1.R4-I1.02)",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--call", choices=sorted(CALLS), action="append")
    args = parser.parse_args(argv)
    rows = read_manifest(RAW_MANIFEST)
    sections, summary_rows, all_refs = [], [], {}
    for call in args.call or list(CALLS):
        res = run_call(call, rows)
        if res is None:
            print(f"{call}: no qa_items.jsonl (run qa_parser --call {call}); skipped")
            continue
        refs, have = res
        all_refs[call] = refs
        d = dependency_counts(refs, call, have)
        summary_rows.append(
            f"| {TITLES[call]} | {d['questions']} | {d['any_unavailable']} | "
            f"{d['only_unavailable']} | {d['missing_call_files']} | {d['external_legal_acts']} | "
            f"{d['application_form']} | {d['external_only']} | {d['version_dependent']} |"
        )
        sections.append(f"## {TITLES[call]}\n\n" + table(refs, call, have))
        print(f"{call}: {d}")
    TABLE_MD.write_text(
        "# Documents referred to by the official answers (NPOO Q&A)\n\n"
        "> Generated by `python -m croer.ingestion.qa_doc_refs` (rules in the code, checked "
        "on a sample). Only the answer text and its amendments are scanned, not the question. "
        "One question can refer to several documents. Availability comes from "
        "`data/raw_manifest.tsv`.\n\n"
        "## Summary\n\n"
        "| Call | Questions | Refer to a document we do not have | Only to such documents "
        "| Missing call files | External legal acts | eNPOO application form "
        "| Only external acts (`external_only`) | Depend on an amendment |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n"
        + "\n".join(summary_rows)
        + "\n\n"
        + "\n\n".join(sections)
        + "\n\n"
        + external_acts_tables(all_refs)
        + "\n\n**Caution: these are lower bounds on dependency.** Only explicit references are "
        "counted. Many answers without a reference apply a rule from the UzP or an annex "
        "without citing it (e.g. KI 5.49 'navedeni kriterij' = the checklist from Annex 3; KI "
        "5.71 net receipts = Form 5). The actual source is established by the gold-evidence "
        "annotation. 'Prijavni obrazac' is filled in inside eNPOO and is not a downloadable "
        "file; 'Izmjena Poziva' means the correct answer depends on the document version "
        "(relevant for the outdated scenario S3).\n",
        encoding="utf-8",
    )
    print(f"Table: {TABLE_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

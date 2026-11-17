"""External legal acts cited in official answers (EU regulations, Croatian laws and bylaws).

External acts are not part of the call documentation and are not in the corpus (decision of
17 Nov 2026: nothing is downloaded for the pilot). Each question gets ``external_refs`` (the
acts its answer cites) and ``external_only`` (it cites only external acts, no call document);
see ``croer.ingestion.qa_doc_refs``.

Canonical names:
* EU acts by number: ``EU 651/2014`` (old style number/year) or ``EU 2021/1060`` (year/number).
  "GBER" and its Croatian names ("Uredba o općem skupnom izuzeću") map to ``EU 651/2014``, as
  the answers themselves state ("Uredbe Komisije (EU) br. 651/2014 ... (GBER)"). A de minimis
  regulation named without a number becomes ``EU de minimis (number not stated)``.
* Croatian acts by title, from a list curated on the NPOO answers (``NATIONAL``): ``Zakon o
  gradnji``, ``Uredba o procjeni utjecaja zahvata na okoliš``, ``Pravilnik o ...``. Titles not in
  the list are kept as ``Zakon o <first words> [unlisted]`` for manual review (never cut silently).
* A "Uredba" mention that cannot be identified becomes ``regulation (not identified)``.

Narodne novine citations ("NN 153/13", "NN br. 61/14", "NN 061/2014") are not EU numbers.
"""

from __future__ import annotations

import re

IC = re.IGNORECASE

# --------------------------------------------------------------------------- EU acts

EU_TRIGGER_RE = re.compile(r"\buredb\w*|\bdirektiv\w*|\bpreporuk\w*|\(E[UZ]{1,2}\)|\bGBER\b", IC)
NN_RE = re.compile(r"\bNN\b|narodn\w* novin", IC)
OLD_STYLE_RE = re.compile(r"\b(\d{1,4})/((?:19|20)\d\d)\b")  # 651/2014
NEW_STYLE_RE = re.compile(r"\b((?:19|20)\d\d)/(\d{1,4})\b")  # 2021/1060
WINDOW = 120
# The regulation, not the aid type: "GBER", or "Uredba ... skupnom izuzeću / de minimis".
GBER_RE = re.compile(r"\bGBER\b|uredb\w*[^.]{0,30}skupn\w* izuze", IC)
DE_MINIMIS_RE = re.compile(
    r"uredb\w*[^.]{0,40}(?:de minimis|potpor\w* male vrijednosti)|de minimis uredb", IC
)
GBER = "EU 651/2014"
DE_MINIMIS_UNNUMBERED = "EU de minimis (number not stated)"
UNIDENTIFIED = "regulation (not identified)"
# Notes on acts as cited. The official answers are never corrected: the act keeps the number
# as written and the note is shown next to it.
NOTES = {
    "EU 2021/4476": "as written in the official answers; probably Commission Implementing "
    "Regulation (EU) 2021/447",
}


def _is_year(s: str) -> bool:
    return len(s) == 4 and s[:2] in ("19", "20")


EU_TYPES = (("uredb", "regulation"), ("direktiv", "directive"), ("preporuk", "recommendation"))


TYPE_WORD_RE = re.compile(r"\b(uredb|direktiv|preporuk)\w*", IC)


def eu_number_types(text: str) -> dict[str, str]:
    """{canonical EU number: regulation | directive | recommendation | act} for one text.

    The type is the type word closest before the number (within WINDOW characters), so in
    "Uredbe GBER u skladu s Preporukom Komisije 2003/361/EZ" the number is a recommendation.
    """
    names = dict(EU_TYPES)
    out: dict[str, str] = {}
    for num in eu_numbers(text):
        a, b = num[3:].split("/")
        pos = [m.start() for m in re.finditer(rf"\b0*{a}/{b}\b", text)]
        for p in pos:
            words = list(TYPE_WORD_RE.finditer(text[max(0, p - WINDOW) : p]))
            if words:
                out.setdefault(num, names[words[-1].group(1).lower()])
                break
        out.setdefault(num, "act")
    return out


def eu_numbers(text: str) -> set[str]:
    """EU act numbers within WINDOW characters after an EU trigger, stopping at an NN citation."""
    found: set[str] = set()
    for t in EU_TRIGGER_RE.finditer(text):
        window = text[t.start() : t.start() + WINDOW]
        if nn := NN_RE.search(window):
            window = window[: nn.start()]
        for m in OLD_STYLE_RE.finditer(window):
            if not _is_year(m.group(1)):
                found.add(f"EU {int(m.group(1))}/{m.group(2)}")
        for m in NEW_STYLE_RE.finditer(window):
            if not _is_year(m.group(2)):
                found.add(f"EU {m.group(1)}/{int(m.group(2))}")
    return found


# --------------------------------------------------------------------------- Croatian acts

# Canonical title -> pattern for the part after "Zakon/Uredba/Pravilnik ... o" (any case form
# of the head noun; the title after "o" is in the locative and does not change).
NATIONAL: dict[str, str] = {
    # laws
    "Zakon o autorskom pravu i srodnim pravima": r"zakon\w* o autorskom pravu",
    "Zakon o energetskoj učinkovitosti": r"zakon\w* o energetskoj učinkovitosti",
    "Zakon o financijskom poslovanju i predstečajnoj nagodbi": r"zakon\w* o financijskom poslovanju",
    "Zakon o gospodarenju otpadom": r"zakon\w* o gospodarenju otpadom",
    "Zakon o gradnji": r"zakon\w* o gradnji",
    "Zakon o obveznim odnosima": r"zakon\w* o obveznim odnosima",
    "Zakon o porezu na dobit": r"zakon\w* o porezu na dobit",
    "Zakon o porezu na dodanu vrijednost": r"zakon\w* o porezu na dodanu vrijednost",
    "Zakon o poslovima i djelatnostima prostornoga uređenja i gradnje": (
        r"zakon\w* o poslovima i djelatnostima prostorno"
    ),
    "Zakon o postupanju s nezakonito izgrađenim zgradama": r"zakon\w* o postupanju s nezakonito",
    "Zakon o računovodstvu": r"zakon\w* o računovodstvu",
    "Zakon o radu": r"zakon\w* o radu\b",
    "Zakon o trgovačkim društvima": r"zakon\w* o trgovačkim društvima",
    "Zakon o tržištu električne energije": r"zakon\w* o tržištu električne energije",
    "Zakon o zaštiti okoliša": r"zakon\w* o zaštiti okoliša",
    "Zakon o zaštiti prirode": r"zakon\w* o zaštiti prirode",
    "Zakon o zaštiti zraka": r"zakon\w* o zaštiti zraka",
    "Zakon o javnoj nabavi": r"(?<!neobveznike )(?<!neobveznika )zakon\w* o javnoj nabavi",
    "Zakon o državnim potporama": r"zakon\w* o državnim potporama",
    # government decrees (uredbe)
    "Uredba o procjeni utjecaja zahvata na okoliš": r"uredb\w* o procjeni utjecaja zahvata",
    "Uredba o izdavanju energetskih suglasnosti i utvrđivanju uvjeta i rokova": (
        r"uredb\w* o izdavanju energetskih suglasnosti"
    ),
    "Uredba o graničnim vrijednostima emisija onečišćujućih tvari u zrak": (
        r"uredb\w* o graničnim vrijednostima emisija"
    ),
    # ordinances (pravilnici)
    "Pravilnik o energetskom pregledu za velika poduzeća": (
        r"pravilnik\w* o energetskom pregledu (?:za )?velik"
    ),
    "Pravilnik o jednostavnim i drugim građevinama i radovima": (
        r"pravilnik\w* o jednostavnim (?:i drugim )?građevinama"
    ),
    "Pravilnik o nusproizvodima i ukidanju statusa otpada": r"pravilnik\w* o nusproizvodima",
    "Pravilnik o obveznom sadržaju i opremanju projekata građevina": (
        r"pravilnik\w* o obveznom sadržaju i opremanju projekata"
    ),
    "Pravilnik o praćenju emisija stakleničkih plinova u Republici Hrvatskoj": (
        r"pravilnik\w* o praćenju emisija stakleničkih plinova"
    ),
    "Pravilnik o gospodarenju otpadom": r"pravilnik\w* o gospodarenju otpadom",
    "Pravilnik o registru onečišćavanja okoliša": r"pravilnik\w* o registru onečišćavanja okoliša",
    "Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije": (
        r"pravilnik\w* o (?:izmjenama i dopunama pravilnika o )?sustavu za praćenje"
    ),
}
NATIONAL_RES = {name: re.compile(p, IC) for name, p in NATIONAL.items()}
# Any "Zakon/Uredba/Pravilnik ... o <words>"; the head-noun case varies.
GENERIC_NATIONAL_RE = re.compile(
    r"(?<!neobveznike )(?<!neobveznika )\b(zakon|uredb|pravilnik)\w*\s+o\s+((?:[^\s,.;:()]+\s+){0,2}[^\s,.;:()]+)",
    IC,
)
HEAD = {"zakon": "Zakon", "uredb": "Uredba", "pravilnik": "Pravilnik"}


def national_acts(text: str) -> set[str]:
    found = {name for name, rx in NATIONAL_RES.items() if rx.search(text)}
    for m in GENERIC_NATIONAL_RE.finditer(text):
        rest = text[m.start() :]
        if any(rx.match(rest) for rx in NATIONAL_RES.values()):
            continue
        if GBER_RE.match(rest) or DE_MINIMIS_RE.match(rest):
            continue  # Croatian names of EU regulations ("Uredba o općem skupnom izuzeću")
        found.add(f"{HEAD[m.group(1).lower()]} o {m.group(2)} [unlisted]")
    return found


def kind(act: str) -> str:
    """'eu' | 'law' | 'bylaw' | 'unidentified'"""
    if act.startswith("EU "):
        return "eu"
    if act.startswith("Zakon "):
        return "law"
    if act.startswith(("Uredba ", "Pravilnik ")):
        return "bylaw"
    return "unidentified"


def external_acts(text: str) -> list[str]:
    """Sorted canonical names of the external legal acts cited in ``text``."""
    acts = eu_numbers(text) | national_acts(text)
    if GBER_RE.search(text):
        acts.add(GBER)
    if DE_MINIMIS_RE.search(text) and not acts & {"EU 1407/2013", "EU 2023/2831"}:
        acts.add(DE_MINIMIS_UNNUMBERED)
    if re.search(r"\buredb\w*", text, IC) and not any(kind(a) in ("eu", "bylaw") for a in acts):
        acts.add(UNIDENTIFIED)
    return sorted(acts)

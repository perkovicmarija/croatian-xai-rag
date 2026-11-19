"""Post-processing of generated answers (model-independent).

Some models put a label in front of the answer: EuroLLM wrote "Odgovor: Rok za podnošenje
zahtjeva nije naveden ... [D1]" in the Supek smoke test (job 1880174). ``clean_answer``
removes such leading labels, also in markdown ("**Odgovor:**") or repeated, and only at the
very start, so a sentence that merely contains the word "odgovor" is left alone.
``extract_citations`` returns the document tags ([D1], [D2, D3]) in order of first use.
"""

from __future__ import annotations

import re

# Labels a model may put before the answer (Croatian and English).
ANSWER_LABELS = ("odgovor", "odg", "konačni odgovor", "kratki odgovor", "answer", "final answer")
_LABEL_RE = re.compile(
    r"^\s*(?:[*_#>`\s]*)(?:" + "|".join(re.escape(x) for x in ANSWER_LABELS) + r")\.?"
    r"(?:[*_`\s]*)\s*[:\-–—]\s*(?:[*_`]+\s*)?",
    re.IGNORECASE,
)
_CITATION_RE = re.compile(r"\[\s*(D\d+(?:\s*,\s*D\d+)*)\s*\]")


def clean_answer(text: str) -> str:
    """Strip leading answer labels ("Odgovor:", "**Odgovor:**", "Answer -") and outer whitespace."""
    out = text.strip()
    while (m := _LABEL_RE.match(out)) and m.end() < len(out):
        out = out[m.end() :].lstrip()
    return out


def extract_citations(text: str) -> list[str]:
    """Document tags cited in the answer, e.g. "... [D1] ... [D2, D3]" -> ["D1", "D2", "D3"]."""
    seen: list[str] = []
    for m in _CITATION_RE.finditer(text):
        for tag in re.split(r"\s*,\s*", m.group(1)):
            if tag not in seen:
                seen.append(tag)
    return seen


_ABSTAIN_RE = re.compile(
    r"\b(ne mogu (odgovoriti|dati)|nema(ju)? dovoljno|nedovoljno informacija|ne sadrž[ei]|"
    r"nije moguće (odgovoriti|utvrditi|potvrditi)|suzdržavam|nema informacij|"
    r"ne mogu potvrditi)", re.IGNORECASE)


def parse_answer(text: str) -> dict:
    """Parse the generator's JSON {odgovor, citirani_id, suzdrzavanje}. Falls back to the raw
    text, citations in [D1] form and an abstention phrase match when the JSON is broken."""
    import json

    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    obj = None
    for cand in (t, (re.search(r"\{.*\}", t, re.DOTALL) or [None])[0]):
        if not cand:
            continue
        try:
            obj = json.loads(cand)
            break
        except json.JSONDecodeError:
            continue
    if isinstance(obj, dict) and "odgovor" in obj:
        cited = obj.get("citirani_id") or []
        if isinstance(cited, str):
            cited = [cited]
        cited = [str(c).strip("[] ") for c in cited]
        abst = obj.get("suzdrzavanje")
        if isinstance(abst, str):
            abst = abst.strip().lower() in ("true", "da", "1")
        answer = clean_answer(str(obj["odgovor"]))
        # the flag alone is unreliable (dry run 19 Nov: "Dokumenti ne sadrže informacije ..."
        # with suzdrzavanje = false), so an abstention phrase in the answer also counts
        return {"answer": answer, "cited": cited,
                "abstain": bool(abst) or bool(_ABSTAIN_RE.search(answer)),
                "abstain_flag": bool(abst), "parse_ok": True}
    return {"answer": clean_answer(t), "cited": extract_citations(t),
            "abstain": bool(_ABSTAIN_RE.search(t)), "parse_ok": False}

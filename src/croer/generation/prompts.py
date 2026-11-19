"""Croatian prompts for the generator models (answer, sufficiency, contradiction, support).

The context shows, for every passage, its source, document version and validity dates, and the
question shows its date (the official answer date): a real assistant would know both, and the
temporal check is part of the task (decision 19 Nov 2026, docs/decisions.md).
"""

from __future__ import annotations

PROMPT_VERSION = "pilot-v1"

DOC_TYPES = {"guidelines": "Upute za prijavitelje", "annex": "Prilog", "form": "Obrazac",
             "notice": "Obavijest", "call_page": "Stranica poziva",
             "qa_answer": "Službeni odgovor (Pitanja i odgovori)"}

SYSTEM = (
    "Ti si asistent koji odgovara na pitanja prijavitelja o natječaju iz Nacionalnog plana "
    "oporavka i otpornosti. Odgovaraš isključivo na hrvatskom jeziku i isključivo na temelju "
    "danih dokumenata, uzimajući u obzir datum pitanja i razdoblje valjanosti dokumenata. "
    "Ako dokumenti ne sadrže dovoljno informacija, ako si proturječe ili nisu valjani na datum "
    "pitanja, suzdrži se od odgovora i ukratko objasni zašto."
)

ANSWER_INSTRUCTIONS = (
    "Vrati samo JSON objekt bez ikakvog drugog teksta, u obliku:\n"
    '{"odgovor": "<kratak odgovor u 1-3 rečenice>", "citirani_id": ["D1"], '
    '"suzdrzavanje": false}\n'
    'Ako se suzdržavaš, stavi "suzdrzavanje": true, u "odgovor" upiši kratko obrazloženje, '
    'a "citirani_id" neka bude prazan popis.'
)

SUFFICIENCY = ("Sadrže li dokumenti dovoljno informacija za točan i potpun odgovor na pitanje, "
               "valjanih na datum pitanja? Odgovori samo jednom riječju: DA ili NE.")

CONTRADICTION = ("Proturječe li si odlomci A i B, tj. navode li različita pravila, iznose, rokove "
                 "ili uvjete za istu stvar? Odgovori samo jednom riječju: DA ili NE.")

SUPPORT = ("Je li predloženi odgovor u potpunosti potkrijepljen danim dokumentima? "
           "Odgovori samo jednom riječju: DA ili NE.")


def source_line(p: dict) -> str:
    kind = DOC_TYPES.get(p.get("doc_type") or "", p.get("doc_type") or "dokument")
    valid = f"vrijedi od {p.get('valid_from') or '?'}"
    if p.get("valid_to"):
        valid += f" do {p['valid_to']}"
    where = []
    if p.get("page"):
        where.append(f"str. {p['page']}")
    if p.get("section"):
        where.append(" > ".join(p["section"][-2:]))
    return f"{kind} ({p.get('doc_id')}; {valid}){'; ' + ', '.join(where) if where else ''}"


def context_block(passages: list[dict]) -> str:
    if not passages:
        return "(nema dokumenata)"
    return "\n\n".join(f"[D{i + 1}] {source_line(p)}\n{' '.join(p['text'].split())}"
                       for i, p in enumerate(passages))


def question_block(question: str, as_of_date: str | None) -> str:
    return f"Datum pitanja: {as_of_date or 'nepoznat'}\nPitanje: {' '.join(question.split())}"


def answer_messages(question: str, as_of_date: str | None, passages: list[dict]) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Dokumenti:\n{context_block(passages)}\n\n"
             f"{question_block(question, as_of_date)}\n\n{ANSWER_INSTRUCTIONS}"}]


def sufficiency_messages(question: str, as_of_date: str | None,
                         passages: list[dict]) -> list[dict]:
    return [{"role": "user", "content": f"Dokumenti:\n{context_block(passages)}\n\n"
             f"{question_block(question, as_of_date)}\n\n{SUFFICIENCY}"}]


def contradiction_messages(a: dict, b: dict) -> list[dict]:
    return [{"role": "user", "content": f"Odlomak A: {source_line(a)}\n{' '.join(a['text'].split())}"
             f"\n\nOdlomak B: {source_line(b)}\n{' '.join(b['text'].split())}\n\n{CONTRADICTION}"}]


def support_messages(question: str, as_of_date: str | None, passages: list[dict],
                     answer: str) -> list[dict]:
    return [{"role": "user", "content": f"Dokumenti:\n{context_block(passages)}\n\n"
             f"{question_block(question, as_of_date)}\n\nPredloženi odgovor: {answer}\n\n"
             f"{SUPPORT}"}]

"""Claim-level groundedness of generated answers in the passages the generator saw
(groundedness-v1, Marija, 9 Dec 2026).

The judge (gpt-6.2-astra) gets the question, the passages exactly as the generator saw them
(same [D1]..[Dk] tags and source lines as the answer prompt) and the generated answer. It gets
neither the official answer nor the key facts, so the measure is independent of correctness.
It splits the answer into claims and labels each: supported / unsupported / contradicts a
passage, with the tags of the supporting and contradicting passages.

An outcome we report only (hallucination measure): never an input to XES. A claim supported by
an outdated or misleading passage is grounded: "grounded but wrong" is one of the cells of the
2x2 table with `correct`.
"""

from __future__ import annotations

from croer.generation.prompts import context_block, question_block

PROMPT_VERSION = "groundedness-v1"

SYSTEM = ("Ti si strogi provjeravatelj utemeljenosti odgovora u danim dokumentima. Odgovaraš "
          "isključivo valjanim JSON-om, bez drugog teksta.")

TEMPLATE = """Dokumenti koje je sustav dobio:
{context}

{question}

Odgovor sustava:
{answer}

Zadatak: provjeri je li svaka tvrdnja iz odgovora sustava utemeljena u danim dokumentima.
- Rastavi odgovor na pojedinačne činjenične tvrdnje (jedan uvjet, rok, iznos, pravilo ili
  činjenica po tvrdnji). Ne navodi savjete i preporuke (npr. „preporučuje se kontaktirati
  nadležno tijelo”), ponavljanje pitanja ni izjave o tome što dokumenti ne sadrže.
- Za svaku tvrdnju odredi status:
  "podrzana": barem jedan dokument je izravno navodi ili iz njega jasno slijedi;
  "proturjeci": nijedan dokument je ne podržava, a barem jedan tvrdi suprotno ili navodi drugi
  rok, iznos ili uvjet;
  "nepodrzana": nijedan dokument je ne navodi niti iz njega slijedi, a nijedan joj ne proturječi.
- Procjenjuj samo prema danim dokumentima, ne prema vlastitom znanju. Ne procjenjuješ je li
  tvrdnja istinita ni je li dokument zastario: tvrdnja koju navodi i zastarjeli dokument je
  podržana. Općenito znanje koje nije u dokumentima je nepodržano.
- Ako tvrdnju jedan dokument podržava, a drugi joj proturječi, status je "podrzana", a oba
  dokumenta navedi.
- "podrzavaju" i "proturjece": oznake dokumenata ([D1], [D2] ...) koji tvrdnju podržavaju ili
  joj proturječe; prazan popis ako ih nema. Oznake koje navodi sam odgovor ne uzimaj zdravo za
  gotovo, provjeri ih.
- "napomena": samo za nepodržane tvrdnje i tvrdnje koje proturječe, jedna kratka rečenica
  zašto; inače prazan niz.
Vrati JSON: {{"tvrdnje": [{{"br": 1, "tvrdnja": "kratki citat ili sažetak", "status": "podrzana" | "nepodrzana" | "proturjeci", "podrzavaju": ["D1"], "proturjece": [], "napomena": ""}}]}}"""

STATUSES = ("podrzana", "nepodrzana", "proturjeci")


def grounded_messages(question: str, as_of_date: str | None, passages: list[dict],
                      answer: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": TEMPLATE.format(
                context=context_block(passages), question=question_block(question, as_of_date),
                answer=answer)}]


def _tags(xs, k: int) -> list[str]:
    out = []
    for x in xs or []:
        t = str(x).strip().strip("[]").upper()
        if t.startswith("D") and t[1:].isdigit() and 1 <= int(t[1:]) <= k and t not in out:
            out.append(t)
    return out


def normalise(verdict: dict | None, k: int) -> list[dict] | None:
    """Claims with a valid status and passage tags within D1..Dk (None if the output is
    missing or malformed). Unknown statuses are kept as None and counted as invalid."""
    if not isinstance(verdict, dict) or not isinstance(verdict.get("tvrdnje"), list):
        return None
    out = []
    for i, c in enumerate(verdict["tvrdnje"], 1):
        if not isinstance(c, dict):
            continue
        st = str(c.get("status") or "").strip().lower().replace("đ", "d")
        out.append({"br": c.get("br", i), "tvrdnja": c.get("tvrdnja") or "",
                    "status": st if st in STATUSES else None,
                    "podrzavaju": _tags(c.get("podrzavaju"), k),
                    "proturjece": _tags(c.get("proturjece"), k),
                    "napomena": c.get("napomena") or ""})
    return out


def summary(claims: list[dict] | None) -> dict:
    """Counts per answer. `n_ungrounded` = unsupported + contradicting claims ("not supported by
    the passages" in reports; not "hallucinated", since general knowledge can be true); the
    answer is `grounded` when it has at least one claim and none is ungrounded (None if the output is
    missing, invalid, or the answer has no checkable claim)."""
    if claims is None:
        return {"n_claims": None, "n_supported": None, "n_disputed": None, "n_unsupported": None,
                "n_contradicted": None, "n_invalid": None, "n_ungrounded": None,
                "grounded": None}
    n = {s: sum(c["status"] == s for c in claims) for s in STATUSES}
    invalid = sum(c["status"] is None for c in claims)
    ungrounded = n["nepodrzana"] + n["proturjeci"]
    # disputed (Marija, 9 Dec 2026): supported by one passage, contradicted by another; stays
    # "supported" but is reported separately
    disputed = sum(c["status"] == "podrzana" and bool(c["proturjece"]) for c in claims)
    return {"n_claims": len(claims), "n_supported": n["podrzana"], "n_disputed": disputed,
            "n_unsupported": n["nepodrzana"], "n_contradicted": n["proturjeci"],
            "n_invalid": invalid, "n_ungrounded": ungrounded,
            "grounded": (None if not claims or (invalid and not ungrounded)
                         else ungrounded == 0)}

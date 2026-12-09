"""Correctness of generated answers: LLM judge (gpt-6-luna, a different model family from the
generators) against the official answer and its key facts, plus a deterministic check of the
numbers and dates in the key facts.

Reference: the official answer with all its official amendments, dated; the judge is told that
a later amendment replaces the earlier text (natural amended cases).
Key facts: the reviewed annotation when available, else the Luna draft (marked provisional).
"""

from __future__ import annotations

import re

PROMPT_VERSION = "answer-judge-v2"  # v2 (8 Dec 2026): also lists wrong claims in the answer
PARAMS = {"reasoning_effort": "none", "temperature": 0, "seed": 42, "max_completion_tokens": 800}

SYSTEM = ("Ti si strogi ocjenjivač odgovora na pitanja prijavitelja o natječaju iz Nacionalnog "
          "plana oporavka i otpornosti. Odgovaraš isključivo valjanim JSON-om, bez drugog teksta.")

TEMPLATE = """Pitanje prijavitelja (datum {date}):
{question}

Službeni odgovor:
{reference}

Ključne činjenice službenog odgovora:
{facts}

Odgovor sustava:
{answer}

Zadatak: usporedi odgovor sustava sa službenim odgovorom.
- Za svaku ključnu činjenicu odredi status: "pokrivena" (odgovor je sadrži ili iz njega jasno
  slijedi), "nedostaje" (odgovor je ne spominje) ili "proturjecna" (odgovor tvrdi suprotno ili
  navodi drugi rok, iznos ili uvjet).
- Ukupna ocjena: "tocno" (sve bitne činjenice pokrivene, ništa proturječno), "djelomicno" (dio
  pokriven, ništa bitno proturječno) ili "netocno" (bitna činjenica proturječna ili odgovor
  promašuje pitanje).
- "suzdrzavanje": true ako sustav zapravo ne odgovara (kaže da ne zna ili da nema informacija).
- "krive_tvrdnje": popis tvrdnji iz odgovora sustava koje su netočne, tj. proturječe službenom
  odgovoru ili navode rok, iznos, uvjet ili pravilo koje nije točno (kratki citat ili sažetak
  svake). Tvrdnje koje su točne ili ih službeni odgovor samo ne spominje, a nisu u suprotnosti s
  njim, ne navodi. Prazan popis ako nema netočnih tvrdnji.
Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.
Vrati JSON: {{"cinjenice": [{{"br": 1, "status": "..."}}], "ocjena": "tocno" | "djelomicno" | "netocno", "suzdrzavanje": false, "krive_tvrdnje": ["..."], "obrazlozenje": "jedna kratka rečenica"}}"""


def reference_text(q: dict) -> str:
    parts = [f"({q.get('answer_date') or q.get('as_of_date') or '?'}) " + " ".join((q.get("answer") or "").split())]
    for am in q.get("answer_amendments") or []:
        parts.append(f"Izmjena {am.get('item_no')} ({am.get('date') or '?'}): "
                     + " ".join((am.get("text") or "").split()))
    return "\n".join(parts)


def facts_text(facts: list[dict]) -> str:
    if not facts:
        return "(nema izdvojenih činjenica)"
    return "\n".join(f"{i}. ({f.get('vrsta', '?')}) {f.get('cinjenica', '')}"
                     for i, f in enumerate(facts, 1))


def judge_messages(q: dict, facts: list[dict], answer: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": TEMPLATE.format(
                date=q.get("as_of_date") or "?", question=" ".join(q["question"].split()),
                reference=reference_text(q), facts=facts_text(facts), answer=answer)}]


# answer-judge-v3 (Marija, 9 Dec 2026): v2 plus an explicit rule for extra details. A detail the
# official answer does not mention is neither a wrong claim nor a contradiction when both can be
# true; only claims that cannot be true if the official answer is true count as wrong or
# contradictory. Not yet run; v2 stays the prompt of record until the v3 re-judging.
PROMPT_VERSION_V3 = "answer-judge-v3"

TEMPLATE_V3 = TEMPLATE.replace(
    "Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.",
    "- Dodatni detalj koji službeni odgovor ne spominje nije kriva tvrdnja ni proturječje ako on\n"
    "  i službeni odgovor mogu oba biti istiniti (npr. „do obustave Poziva” i „poziv se zatvara\n"
    "  iscrpljenjem sredstava”). Kriva tvrdnja i proturječje su samo tvrdnje koje ne mogu biti\n"
    "  istinite ako je službeni odgovor istinit (npr. „ISO je prihvatljiv” kad službeni odgovor\n"
    "  kaže da nije, ili drugi rok).\n"
    "Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.")


def judge_messages_v3(q: dict, facts: list[dict], answer: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": TEMPLATE_V3.format(
                date=q.get("as_of_date") or "?", question=" ".join(q["question"].split()),
                reference=reference_text(q), facts=facts_text(facts), answer=answer)}]


_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _nums(text: str) -> set[str]:
    return {re.sub(r"[.,]$", "", n).replace(" ", "") for n in _NUM.findall(text or "")}


def numeric_fact_match(facts: list[dict], answer: str) -> float | None:
    """Share of numbers/dates in the key facts that appear in the answer (None if the facts have
    no numbers). Deterministic complement to the LLM judge."""
    want = set().union(*(_nums(f.get("cinjenica", "")) for f in facts)) if facts else set()
    want = {n for n in want if len(n) > 1 or n not in "123456789"}
    if not want:
        return None
    have = _nums(answer)
    return sum(n in have for n in want) / len(want)


def correctness(verdict: dict | None) -> float | None:
    """1 correct, 0.5 partial, 0 incorrect; None when the judge output is missing."""
    if not verdict:
        return None
    if any(c.get("status") == "proturjecna" for c in verdict.get("cinjenice") or []):
        return 0.0
    return {"tocno": 1.0, "djelomicno": 0.5, "netocno": 0.0}.get(verdict.get("ocjena"))


def fact_status(verdict: dict | None, n: int) -> list[str | None]:
    """Per-fact status from the judge ("pokrivena" / "nedostaje" / "proturjecna"), aligned with
    the n facts given to the judge (numbered 1..n in the prompt)."""
    out: list[str | None] = [None] * n
    for c in (verdict or {}).get("cinjenice") or []:
        try:
            i = int(c.get("br")) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= i < n:
            out[i] = c.get("status")
    return out


def correct_from_facts(statuses: list[str | None], wrong_claims: int) -> float | None:
    """The single definition of `correct` (Marija, 9 Dec 2026), used for every question and for
    judges and the rater alike, from the statuses of the corpus-supported facts and the number
    of wrong claims: any wrong claim or any contradicted supported fact -> 0; all covered -> 1;
    some covered (a rater's "partial" counts as partly covered) -> 0.5; none covered -> 0; no
    supported fact -> None."""
    if not statuses:
        return None
    if wrong_claims > 0 or "proturjecna" in statuses or "contradicted" in statuses:
        return 0.0
    covered = [s in ("pokrivena", "covered") for s in statuses]
    if all(covered):
        return 1.0
    if any(covered) or any(s == "partial" for s in statuses):
        return 0.5
    return 0.0


def correct_facts_only(statuses: list[str | None]) -> float | None:
    """Sensitivity analysis (Marija, 9 Dec 2026), NOT the label of record: from the supported
    facts only, ignoring wrong claims: any contradicted supported fact -> 0, otherwise by
    coverage (all 1, some 0.5, none 0); no supported fact -> None."""
    return correct_from_facts(statuses, 0)


def corpus_scores(verdict: dict | None, facts: list[dict]) -> dict:
    """Completeness against the facts the corpus supports (decision 8 Dec 2026): facts marked
    `corpus_support` unsupported / contradicted are tracked separately as knowledge outside the
    corpus. `correct_corpus` = correct_from_facts over the supported facts and the judge's wrong
    claims, the same rule for every question (9 Dec 2026). The judge's own overall verdict is
    kept apart (`correctness`, stored as judge.correct_judge). Judge v1 verdicts have no
    wrong-claims list, so only contradictions count there."""
    if not verdict:
        return {"correct_corpus": None, "correct_facts_only": None, "out_of_corpus": None}
    st = fact_status(verdict, len(facts))
    sup = [i for i, f in enumerate(facts) if f.get("corpus_support", "supported") == "supported"]
    other = [i for i in range(len(facts)) if i not in sup]
    cc = correct_from_facts([st[i] for i in sup], len(verdict.get("krive_tvrdnje") or []))
    cfo = correct_facts_only([st[i] for i in sup])
    ooc = None
    if other:
        ooc = {"n": len(other),
               "covered": sum(st[i] == "pokrivena" for i in other),
               "contradicted_by_answer": sum(st[i] == "proturjecna" for i in other),
               "facts": [{"ref": facts[i].get("ref"), "corpus_support": facts[i]["corpus_support"],
                          "status": st[i]} for i in other]}
    return {"correct_corpus": cc, "correct_facts_only": cfo, "out_of_corpus": ooc}


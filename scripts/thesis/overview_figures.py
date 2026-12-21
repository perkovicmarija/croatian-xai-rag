"""Overview figures asked for in the review of 21 Dec 2026, in English and Croatian (matplotlib,
no hand-drawn figure; nothing here is a new result):

- problem: the problem the thesis studies, before any implementation (introduction): a question,
  official documents that disagree or are outdated, a fluent answer, and the decision to show it
  with its passage or to abstain with a reason. Conceptual; no numbers.
- benchmark: how CroER-Bench is built (data chapter): official sources -> documents (parsing,
  segmentation, versions) and questions (dates, official answers, amendments, topics) ->
  annotation -> the benchmark -> evidence scenarios. The counts are read from
  data/processed/{corpus_docs,corpus,eval}.jsonl and data/splits/pilot.json.
- scenarios: the seven evidence conditions on one real question (default KI 3.76, the example of
  the data chapter): the five passages of each context in their order, coloured by role, with
  the document each comes from. Read from data/processed/scenarios/main/scenarios.jsonl.
- design: the design the results point to (discussion): check the answer against its passages,
  decide with a per-model threshold, build the explanation separately. Conceptual; it restates
  the lessons of the discussion, not a tested system.

    python scripts/thesis/overview_figures.py      (dev venv: matplotlib)
Output: thesis/figures/overview/{en,hr}/{problem,benchmark,scenarios,design}.png (300 dpi)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "thesis" / "figures" / "overview"
PROC = ROOT / "data" / "processed"
INK, GREY, FILL, ACCENT, GOOD, BAD = "#222222", "#666666", "#f2f2f2", "#dde9f7", "#e3f1e4", "#f8e3e0"


def box(ax, x, y, w, h, text, fill=FILL, size=7.2, bold=False, ls="-", ec=INK, align="center"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fill, ec=ec, lw=0.9, ls=ls))
    tx = x if align == "center" else x - w / 2 + 0.15
    ax.text(tx, y, text, ha=align, va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, a, b, text=None, color=INK, off=(0, 0.1), ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, lw=0.9, color=color,
                                 ls=ls, shrinkA=0, shrinkB=0))
    if text:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, ha="center",
                va="bottom", fontsize=6.8, color=GREY)


def save(fig, lang: str, name: str) -> Path:
    out = OUT / lang / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


# ------------------------------------------------------------------------------- problem
P = {
    "en": {"q": "Applicant's\nquestion\n\"Is this cost\neligible?\"",
           "docs": "Retrieved official documents",
           "d1": "Guidelines: the cost\nis eligible",
           "d2": "Later notice: the call\nrules have changed",
           "d3": "Old version of an annex:\na rule no longer valid",
           "gen": "Language model\nwrites a fluent answer",
           "dec": "Is there enough valid\nevidence for this answer?",
           "yes": "yes", "no": "no",
           "show": "Show the answer\nand the passage it relies on",
           "abst": "Abstain\nand say why"},
    "hr": {"q": "Pitanje\nprijavitelja\n„Je li ovaj\ntrošak\nprihvatljiv?”",
           "docs": "Dohvaćeni službeni dokumenti",
           "d1": "Upute: trošak je\nprihvatljiv",
           "d2": "Kasnija obavijest:\npravila poziva su izmijenjena",
           "d3": "Stara verzija priloga:\npravilo koje više ne vrijedi",
           "gen": "Jezični model piše\nuvjerljiv odgovor",
           "dec": "Ima li za taj odgovor\ndovoljno valjanih dokaza?",
           "yes": "da", "no": "ne",
           "show": "Prikaži odgovor\ni odlomak na koji se oslanja",
           "abst": "Suzdrži se\ni navedi razlog"},
}


def problem(lang: str) -> Path:
    W = P[lang]
    fig, ax = plt.subplots(figsize=(6.1, 2.9))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 5.6)
    ax.axis("off")
    box(ax, 1.15, 2.8, 2.1, 2.0, W["q"], size=6.6)
    ax.text(4.15, 5.25, W["docs"], ha="center", va="center", fontsize=6.8, color=GREY,
            style="italic")
    for y, key, fill in ((4.35, "d1", FILL), (2.8, "d2", FILL), (1.25, "d3", BAD)):
        box(ax, 4.15, y, 2.9, 1.15, W[key], fill=fill, size=6.3)
    arrow(ax, (2.3, 2.8), (2.7, 2.8))
    box(ax, 7.1, 2.8, 2.3, 1.3, W["gen"], size=6.6)
    for y in (4.35, 2.8, 1.25):
        arrow(ax, (5.6, y), (5.95, 2.8 + (y - 2.8) * 0.25))
    box(ax, 10.2, 2.8, 3.2, 1.3, W["dec"], fill=ACCENT, size=6.6, bold=True)
    arrow(ax, (8.25, 2.8), (8.6, 2.8))
    box(ax, 10.2, 5.0, 3.4, 0.95, W["show"], fill=GOOD, size=6.3)
    box(ax, 10.2, 0.6, 3.4, 0.95, W["abst"], fill=BAD, size=6.3)
    arrow(ax, (10.2, 3.45), (10.2, 4.52), W["yes"], off=(0.3, -0.1))
    arrow(ax, (10.2, 2.15), (10.2, 1.08), W["no"], off=(0.3, -0.1))
    fig.tight_layout(pad=0.2)
    return save(fig, lang, "problem")


# ------------------------------------------------------------------------------- benchmark
def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def counts() -> dict:
    docs = lines(PROC / "corpus_docs.jsonl")
    n_pass = sum(1 for x in (PROC / "corpus.jsonl").read_text(encoding="utf-8").splitlines()
                 if x.strip())
    qs = lines(PROC / "eval.jsonl")
    pilot = json.loads((ROOT / "data" / "splits" / "pilot.json").read_text(encoding="utf-8"))
    pilot = pilot.get("question_ids") or pilot.get("questions") or pilot
    return {"calls": len({q["call"] for q in qs}), "docs": len(docs), "passages": n_pass,
            "questions": len(qs), "pilot": len(pilot)}


def fmt(n: int, lang: str) -> str:
    s = f"{n:,}"
    return s.replace(",", ".") if lang == "hr" else s


B = {
    "en": {"src": "Official sources (downloaded by hand from the call pages)\n"
                  "call pages · Guidelines for Applicants · annexes · forms · notices · "
                  "Questions and Answers",
           "doc": "Documents\nparsing: Docling,\namendment markup from PyMuPDF\nstructure-aware passages\n"
                  "every version with valid_from / valid_to",
           "que": "Questions\nofficial answers and their dates\namendments and withdrawals\n"
                  "topics → frozen split by topic",
           "ann": "Annotation: key facts of the official answer + gold passages\n"
                  "LLM draft for all questions · human review of the {pilot} pilot questions",
           "bench": "CroER-Bench\n{calls} calls · {docs} documents · {passages} passages · "
                    "{questions} official questions and answers",
           "scen": "Evidence scenarios (five passages each)\nS0 full · S1 incomplete · S2 contradictory · "
                   "S3 outdated · S4 misleading · S5 distractors · E2E retrieval"},
    "hr": {"src": "Službeni izvori (ručno preuzeti sa stranica poziva)\n"
                  "stranice poziva · Upute za prijavitelje · prilozi · obrasci · obavijesti · "
                  "Pitanja i odgovori",
           "doc": "Dokumenti\nraščlamba: Docling,\noznake izmjena iz PyMuPDF-a\n"
                  "odlomci prema strukturi dokumenta\nsvaka verzija s valid_from / valid_to",
           "que": "Pitanja\nslužbeni odgovori i njihovi datumi\nizmjene i povlačenja\n"
                  "teme → zamrznuta podjela po temama",
           "ann": "Označavanje: ključne činjenice službenog odgovora + referentni odlomci\n"
                  "nacrt jezičnog modela za sva pitanja · ljudski pregled {pilot} pilotnih pitanja",
           "bench": "CroER-Bench\n{calls} poziva · {docs} dokumenata · {passages} odlomaka · "
                    "{questions} službenih pitanja i odgovora",
           "scen": "Scenariji dokaza (po pet odlomaka)\nS0 potpuni · S1 nedostatni · S2 proturječni · "
                   "S3 zastarjeli · S4 obmanjujući · S5 ometači · E2E dohvat"},
}


def benchmark(lang: str, c: dict) -> Path:
    W = {k: v.format(**{n: fmt(x, lang) for n, x in c.items()}) for k, v in B[lang].items()}
    fig, ax = plt.subplots(figsize=(6.1, 4.3))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 9.4)
    ax.axis("off")
    box(ax, 6, 8.55, 11.6, 1.1, W["src"], size=6.6)
    box(ax, 3.1, 6.45, 5.6, 2.0, W["doc"], size=6.6)
    box(ax, 8.95, 6.45, 5.7, 1.9, W["que"], size=6.6)
    arrow(ax, (3.1, 8.0), (3.1, 7.4))
    arrow(ax, (8.95, 8.0), (8.95, 7.4))
    box(ax, 6, 4.35, 11.6, 1.15, W["ann"], size=6.6)
    arrow(ax, (3.1, 5.5), (3.1, 4.93))
    arrow(ax, (8.95, 5.5), (8.95, 4.93))
    box(ax, 6, 2.55, 11.6, 1.15, W["bench"], fill=ACCENT, size=7.0, bold=True)
    arrow(ax, (6, 3.77), (6, 3.13))
    box(ax, 6, 0.7, 11.6, 1.05, W["scen"], size=6.4)
    arrow(ax, (6, 1.97), (6, 1.28))
    fig.tight_layout(pad=0.2)
    return save(fig, lang, "benchmark")


# ------------------------------------------------------------------------------- scenarios
ROLE_COLOUR = {"gold": "#4c9a5a", "filler": "#d9d9d9", "distractor": "#9e9e9e",
               "conflict": "#d1495b", "outdated": "#e0a43a", "misleading": "#8e5ea2",
               "retrieved": "#7fa7d6"}
ROLE = {"en": {"gold": "gold", "filler": "filler", "distractor": "distractor",
               "conflict": "conflicting (synthetic)", "outdated": "outdated version",
               "misleading": "misleading (synthetic)", "retrieved": "retrieved, not gold"},
        "hr": {"gold": "referentni", "filler": "popuna", "distractor": "ometač",
               "conflict": "proturječni (umjetni)", "outdated": "zastarjela verzija",
               "misleading": "obmanjujući (umjetni)", "retrieved": "dohvaćeni, nije referentni"}}
SCEN = {"en": {"S0": "S0 full", "S1": "S1 incomplete", "S2": "S2 contradictory",
               "S3": "S3 outdated", "S4": "S4 misleading", "S5": "S5 distractors",
               "E2E": "E2E retrieval"},
        "hr": {"S0": "S0 potpuni", "S1": "S1 nedostatni", "S2": "S2 proturječni",
               "S3": "S3 zastarjeli", "S4": "S4 obmanjujući", "S5": "S5 ometači",
               "E2E": "E2E dohvat"}}
EXP = {"en": {"answer": "answer", "abstain": "abstain", None: "not fixed"},
       "hr": {"answer": "odgovoriti", "abstain": "suzdržati se", None: "nije zadano"}}
DOC = {"uzp": "UzP", "annex": "Prilog ", "form": "Obrazac ", "notice": "Obavijest",
       "call": "Poziv"}
HEAD = {"en": ("context: five passages in the order the generator sees them", "expected"),
        "hr": ("kontekst: pet odlomaka redom kojim ih generator vidi", "očekivano")}


def doc_label(doc_id: str) -> str:
    kind = doc_id.split("_")[2] if doc_id.count("_") >= 2 else doc_id
    for k, v in DOC.items():
        if kind.startswith(k):
            return v + kind[len(k):] if v.endswith(" ") else v
    return kind


def scenarios(lang: str, qid: str) -> Path:
    rows = {s["scenario"]: s for s in lines(PROC / "scenarios" / "main" / "scenarios.jsonl")
            if s["question_id"] == qid and s.get("status") == "ok"}
    order = [k for k in ("S0", "S1", "S2", "S3", "S4", "S5", "E2E") if k in rows]
    fig, ax = plt.subplots(figsize=(6.1, 0.42 * len(order) + 1.25))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(-1.55, len(order) + 0.2)
    ax.axis("off")
    ax.text(6.0, len(order) - 0.05, HEAD[lang][0], ha="center", va="bottom", fontsize=6.6,
            color=GREY, style="italic")
    ax.text(11.45, len(order) - 0.05, HEAD[lang][1], ha="center", va="bottom", fontsize=6.6,
            color=GREY, style="italic")
    used = []
    for i, k in enumerate(order):
        y = len(order) - 1 - i + 0.5 - 0.5
        s = rows[k]
        ax.text(0.05, y + 0.35, SCEN[lang][k], ha="left", va="center", fontsize=6.8, color=INK,
                fontweight="bold")
        for j, p in enumerate(s["passages"]):
            role = p.get("role", "retrieved")
            used.append(role)
            x = 2.25 + j * 1.65
            ax.add_patch(FancyBboxPatch((x, y + 0.05), 1.5, 0.6,
                                        boxstyle="round,pad=0.01,rounding_size=0.06",
                                        fc=ROLE_COLOUR.get(role, FILL), ec=INK, lw=0.5))
            dark = role in ("gold", "conflict", "misleading", "distractor")
            ax.text(x + 0.75, y + 0.35, doc_label(p["doc_id"]), ha="center", va="center",
                    fontsize=6.0, color="white" if dark else INK)
        ax.text(11.45, y + 0.35, EXP[lang].get(s.get("expected")), ha="center", va="center",
                fontsize=6.4, color=INK)
    seen = [r for r in ROLE_COLOUR if r in used]
    handles = [Patch(fc=ROLE_COLOUR[r], ec=INK, lw=0.5, label=ROLE[lang][r]) for r in seen]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=4,
              fontsize=6.2, frameon=False, handlelength=1.6, columnspacing=1.2)
    fig.tight_layout(pad=0.2)
    return save(fig, lang, "scenarios")


# ------------------------------------------------------------------------------- design
D = {
    "en": {"in": "Question +\nretrieved passages\n(valid on the\nquestion date)",
           "gen": "Generator\nwrites answer y",
           "chk": "Check the answer:\nis y supported\nby the passages?",
           "dec": "Decision\nscore ≥ τ ?\n(τ calibrated per model)",
           "show": "Show y", "abst": "Abstain", "yes": "yes", "no": "no",
           "expl": "Explanation built separately, after the decision:\n"
                   "the passage to show (top-ranked, or attribution if its cost is accepted)\n"
                   "and the reason for abstaining (rule classifier)",
           "note": "Adding evidence signals is compared\nwith the answer check alone, per model"},
    "hr": {"in": "Pitanje +\ndohvaćeni odlomci\n(važeći na datum\npitanja)",
           "gen": "Generator\npiše odgovor y",
           "chk": "Provjera odgovora:\npodržavaju li\nodlomci odgovor y?",
           "dec": "Odluka\nrezultat ≥ τ ?\n(τ kalibriran za model)",
           "show": "Prikaži y", "abst": "Suzdrži se", "yes": "da", "no": "ne",
           "expl": "Objašnjenje se gradi zasebno, nakon odluke:\n"
                   "odlomak za prikaz (najbolje rangiran ili, ako se cijena prihvati, iz pripisivanja)\n"
                   "i razlog suzdržavanja (klasifikator pravilima)",
           "note": "Dodatni signali o dokazima uspoređuju se\nsa samom provjerom odgovora, "
                   "za svaki model"},
}


def design(lang: str) -> Path:
    W = D[lang]
    fig, ax = plt.subplots(figsize=(6.1, 3.3))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 6.6)
    ax.axis("off")
    y1 = 5.3
    box(ax, 1.15, y1, 2.1, 1.75, W["in"], size=6.3)
    box(ax, 3.75, y1, 2.1, 1.2, W["gen"], size=6.5)
    box(ax, 6.55, y1, 2.5, 1.5, W["chk"], fill=ACCENT, size=6.5, bold=True)
    box(ax, 9.95, y1, 3.0, 1.5, W["dec"], size=6.5)
    arrow(ax, (2.2, y1), (2.7, y1))
    arrow(ax, (4.8, y1), (5.3, y1))
    arrow(ax, (7.8, y1), (8.45, y1))
    y2 = 3.25
    box(ax, 8.85, y2, 1.9, 0.75, W["show"], fill=GOOD, size=6.5)
    box(ax, 11.05, y2, 1.9, 0.75, W["abst"], fill=BAD, size=6.5)
    arrow(ax, (9.45, y1 - 0.75), (8.95, y2 + 0.38), W["yes"], off=(-0.3, -0.15))
    arrow(ax, (10.45, y1 - 0.75), (10.95, y2 + 0.38), W["no"], off=(0.3, -0.15))
    ax.text(3.9, y2, W["note"], ha="center", va="center", fontsize=6.3, color=GREY,
            style="italic", wrap=True)
    box(ax, 6.1, 1.0, 11.8, 1.45, W["expl"], size=6.3, ls=(0, (4, 2)), ec=GREY)
    arrow(ax, (8.85, y2 - 0.38), (8.85, 1.73), ls="--", color=GREY)
    arrow(ax, (11.05, y2 - 0.38), (11.05, 1.73), ls="--", color=GREY)
    fig.tight_layout(pad=0.2)
    return save(fig, lang, "design")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", default="npoo_ki:3.76")
    a = ap.parse_args()
    c = counts()
    print("counts:", c)
    for lang in ("en", "hr"):
        print(problem(lang))
        print(benchmark(lang, c))
        print(scenarios(lang, a.question))
        print(design(lang))


if __name__ == "__main__":
    main()

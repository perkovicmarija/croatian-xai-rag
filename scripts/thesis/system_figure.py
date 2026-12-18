"""System diagram for the method chapter (Section 3.1), in English and Croatian.

A block diagram drawn with matplotlib (no hand-drawn figure): question and reference date ->
retrieval among the documents valid on that date -> generator that always answers -> reliability
signals -> decision (score >= tau) -> shown answer with a passage, or abstention with a reason.
The official answer enters only the correctness label used for evaluation (note at the bottom left, outside the system). The
labels follow thesis/draft/{en,hr}/04_method.md; nothing here is a result.

    python scripts/thesis/system_figure.py      (dev venv: matplotlib)
Output: thesis/figures/method/{en,hr}/system.png (300 dpi, 15.5 cm wide)
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "thesis" / "figures" / "method"
INK, GREY, FILL, ACCENT = "#222222", "#666666", "#f2f2f2", "#dde9f7"

T = {
    "en": {
        "q": "Question q\nreference date d",
        "ret": "Retrieval\nBM25 (lemmas) + BGE-M3, RRF\nonly documents valid on d\ntop 5 passages",
        "gen": "Generator\n(Qwen, Gemma, EuroLLM)\nalways writes answer y",
        "sig": "Reliability signals (16)\nr relevance · s sufficiency\nc contradiction · t validity"
               "\na attribution (Shapley, LOO)\nu uncertainty (u_support = A3)",
        "dec": "Decision\nscore(q, D, y) ≥ τ ?",
        "show": "Show y\n+ passage it relies on (P1)",
        "abst": "Abstain\n+ reason (R3)",
        "yes": "yes", "no": "no",
        "ctx": "passages D1…D5",
        "eval": "Evaluation only (not part of the system):\nan LLM judge compares y with the\n"
                "official answer → correctness label\n→ AURC and tests",
        "xes": "decision module (XES)",
    },
    "hr": {
        "q": "Pitanje q\nreferentni datum d",
        "ret": "Dohvat\nBM25 (leme) + BGE-M3, RRF\nsamo dokumenti važeći na d\nprvih 5 odlomaka",
        "gen": "Generator\n(Qwen, Gemma, EuroLLM)\nuvijek piše odgovor y",
        "sig": "Signali pouzdanosti (16)\nr relevantnost · s dostatnost\nc proturječnost · "
               "t valjanost\na pripisivanje (Shapley, LOO)\nu nesigurnost (u_support = A3)",
        "dec": "Odluka\nrezultat(q, D, y) ≥ τ ?",
        "show": "Prikaži y\n+ odlomak na koji se oslanja (P1)",
        "abst": "Suzdrži se\n+ razlog (R3)",
        "yes": "da", "no": "ne",
        "ctx": "odlomci D1…D5",
        "eval": "Samo za evaluaciju (nije dio sustava):\njezični model-sudac uspoređuje y\n"
                "sa službenim odgovorom → oznaka\ntočnosti → AURC i testovi",
        "xes": "modul odluke (XES)",
    },
}


def box(ax, x, y, w, h, text, fill=FILL, size=7.5, bold=False, ls="-"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fill, ec=INK, lw=0.9, ls=ls))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, a, b, text=None, ls="-", color=INK, off=(0, 0.12)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, lw=0.9, color=color,
                                 ls=ls, shrinkA=0, shrinkB=0))
    if text:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, ha="center",
                va="bottom", fontsize=7, color=GREY)


def draw(lang: str) -> Path:
    W = T[lang]
    fig, ax = plt.subplots(figsize=(6.1, 4.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 9)
    ax.axis("off")
    # top row: question -> retrieval -> generator
    box(ax, 1.3, 7.6, 2.2, 1.1, W["q"])
    box(ax, 5.15, 7.6, 4.3, 1.5, W["ret"])
    box(ax, 10.2, 7.6, 3.2, 1.3, W["gen"])
    arrow(ax, (2.4, 7.6), (3.0, 7.6))
    arrow(ax, (7.3, 7.6), (8.6, 7.6))
    ax.text(5.55, 6.4, W["ctx"], ha="left", va="center", fontsize=7, color=GREY)
    # decision module (XES): signals -> decision
    ax.add_patch(FancyBboxPatch((0.4, 2.05), 11.2, 3.75, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc="none", ec=GREY, lw=0.8, ls=(0, (4, 2))))
    ax.text(0.6, 5.55, W["xes"], ha="left", va="center", fontsize=7.5, color=GREY,
            style="italic")
    box(ax, 3.4, 3.9, 5.0, 2.3, W["sig"], fill=ACCENT)
    box(ax, 8.9, 3.9, 3.6, 1.2, W["dec"], bold=True)
    arrow(ax, (9.6, 6.95), (5.6, 5.05))  # answer y -> signals
    ax.text(7.75, 6.15, "y", fontsize=8, color=INK, style="italic")
    arrow(ax, (5.15, 6.85), (5.15, 5.05))  # passages -> signals
    arrow(ax, (5.9, 3.9), (7.1, 3.9))
    # outcomes
    box(ax, 7.1, 0.95, 3.4, 1.1, W["show"], size=7)
    box(ax, 10.5, 0.95, 2.2, 1.1, W["abst"], size=7)
    arrow(ax, (8.5, 3.3), (7.4, 1.5), W["yes"], off=(-0.35, 0.0))
    arrow(ax, (9.4, 3.3), (10.3, 1.5), W["no"], off=(0.3, 0.0))
    # evaluation path (dashed, outside the system)
    ax.text(0.4, 0.95, W["eval"], ha="left", va="center", fontsize=6.6, color=GREY,
            linespacing=1.3, style="italic")
    fig.tight_layout(pad=0.2)
    out = OUT / lang / "system.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300)
    plt.close(fig)
    return out


def main() -> None:
    for lang in ("en", "hr"):
        print(draw(lang))


if __name__ == "__main__":
    main()

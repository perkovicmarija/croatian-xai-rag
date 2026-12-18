"""Figures for the results chapter (thesis chapter 5), in English and Croatian, drawn from the
result files only (read-only):

- risk_coverage_test.png: risk-coverage curves on the test split, A3 / XES (M6) /
  u_support + s, per generator (results/main/main-v1-test/final_eval_test.json, field curves);
- learning_curve.png: validation AURC of XES (M6) and u_support + s fitted on nested subsets
  of the training questions, with A3, random and oracle as references
  (results/main/main-v1/learning_curve/learning_curve.json).

The same three colours mean the same method in both figures (validated default categorical
slots; A3 green, XES blue, u_support + s orange). Titles are left to the captions in the text.

    python scripts/thesis/results_figures.py      (dev venv: matplotlib)
Output: thesis/figures/results/{en,hr}/*.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "main"
OUT = ROOT / "thesis" / "figures" / "results"
GENS = ("qwen", "gemma", "eurollm")
A3, M6, US = "A3 u_support", "XES (M6)", "u_support + s"
COLORS = {M6: "#257de0", US: "#f47230", A3: "#00b894"}
GREY = "#666666"
# line styles and markers keep the methods apart in black-and-white print (thesis/word_format.md)
LS = {A3: "-", M6: "-.", US: (0, (6, 2))}
MK = {M6: "o", US: "s"}
INK = "#191919"
COVERAGE = 0.8

T = {
    "en": {"cov": "coverage", "risk": "risk = share of shown answers that are incorrect",
           "risk_short": "risk", "auc_short": "validation AURC",
           "random": "random", "oracle": "oracle", "a3_ref": "A3 (no training)",
           "ntrain": "training questions used for fitting",
           "auc_y": "validation AURC (lower is better)", "name": {A3: "A3", M6: "XES (M6)",
                                                                US: "u_support + s"}},
    "hr": {"cov": "pokrivenost", "risk": "rizik = udio netočnih među prikazanim odgovorima",
           "risk_short": "rizik", "auc_short": "AURC na validaciji",
           "random": "slučajno", "oracle": "orakul", "a3_ref": "A3 (bez učenja)",
           "ntrain": "broj pitanja za učenje",
           "auc_y": "AURC na validaciji (manje je bolje)", "name": {A3: "A3", M6: "XES (M6)",
                                                                   US: "u_support + s"}},
}


def num(x: float, lang: str) -> str:
    s = f"{x:.3f}"
    return s.replace(".", ",") if lang == "hr" else s


SHOW = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}  # display names
W_IN = 6.1  # printed text width (15.5 cm): fonts below are real sizes, none under 8 pt


def style(ax) -> None:
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8, colors=INK)


def grid4(height: float):
    """Three generator panels in a 2 x 2 grid; the fourth cell holds the shared legend."""
    fig, axes = plt.subplots(2, 2, figsize=(W_IN, height))
    axes = axes.ravel()
    axes[3].axis("off")
    return fig, axes[:3], axes[3]


def risk_coverage(lang: str, path: Path) -> None:
    W = T[lang]
    d = json.loads((RES / "main-v1-test" / "final_eval_test.json").read_text())
    fig, axes, leg = grid4(3.7)
    for k, (ax, g) in enumerate(zip(axes, GENS)):
        r = d["generators"][g]
        lines = []
        for m in (A3, M6, US):
            c = r["curves"][m]
            ax.plot(c["coverage"], c["risk"], color=COLORS[m], lw=1.5, ls=LS[m],
                    label=W["name"][m])
            lines.append((f"{W['name'][m]}  {num(r['methods'][m]['aurc'], lang)}", COLORS[m]))
        ax.axhline(r["random_risk"], color=GREY, lw=1.0, ls=(0, (2, 2)), label=W["random"])
        lines.append((f"{W['random']}  {num(r['random_risk'], lang)}", GREY))
        ax.axvline(COVERAGE, color=GREY, lw=0.6, ls=":")
        ax.set_title(SHOW[g], fontsize=9.5, color=INK)
        ax.set_ylim(0, 1.02)
        ax.set_xlim(0, 1)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        style(ax)
        # AURC of each method in the panel corner, in the method's colour
        # (bottom right: no curve passes there at coverage > 0.5)
        ax.text(0.98, 0.03 + 0.11 * len(lines), "AURC", transform=ax.transAxes, fontsize=8,
                color=INK, va="bottom", ha="right", weight="bold")
        for i, (txt, col) in enumerate(lines):
            ax.text(0.98, 0.03 + 0.11 * (len(lines) - 1 - i), txt, transform=ax.transAxes,
                    fontsize=8, color=col, va="bottom", ha="right",
                    bbox={"fc": "white", "ec": "none", "pad": 0.3})
        if k in (1, 2):
            ax.set_xlabel(W["cov"], fontsize=8.5)
        if k in (0, 2):
            ax.set_ylabel(W["risk_short"], fontsize=8.5)
        if lang == "hr":
            ax.xaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace(".", ","))
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace(".", ","))
    h, lab = axes[0].get_legend_handles_labels()
    leg.legend(h, lab, loc="center", fontsize=8.5, frameon=False,
               title=W["risk"], title_fontsize=8)
    fig.tight_layout(h_pad=1.2, w_pad=1.5)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def learning_curve(lang: str, path: Path) -> None:
    W = T[lang]
    d = json.loads((RES / "main-v1" / "learning_curve" / "learning_curve.json").read_text())
    fig, axes, leg = grid4(3.7)
    for k, (ax, g) in enumerate(zip(axes, GENS)):
        r = d["generators"][g]
        for v in d["variants"]:
            pts = r["variants"][v]
            n = [p["n_questions"] for p in pts]
            mu = [p["mean"] for p in pts]
            sd = [p["std"] for p in pts]
            ax.fill_between(n, [a - b for a, b in zip(mu, sd)], [a + b for a, b in zip(mu, sd)],
                            color=COLORS[v], alpha=0.18, lw=0)
            ax.plot(n, mu, color=COLORS[v], lw=1.6, ls=LS[v], marker=MK[v], ms=4,
                    label=W["name"][v])
        refs = ((r["a3_aurc"], W["a3_ref"], COLORS[A3], "-", -1),
                (r["random_risk"], W["random"], GREY, "--", 1),
                (r["oracle_aurc"], W["oracle"], GREY, ":", 1))
        for val, lab, col, ls, side in refs:
            ax.axhline(val, color=col, lw=1.1, ls=ls, label=lab)
            ax.annotate(num(val, lang), (1.0, val),
                        xycoords=("axes fraction", "data"), xytext=(-2, 2 * side),
                        textcoords="offset points", ha="right",
                        va="bottom" if side > 0 else "top", fontsize=8, color=INK)
        ax.set_title(SHOW[g], fontsize=9.5, color=INK)
        style(ax)
        if k in (1, 2):
            ax.set_xlabel(W["ntrain"], fontsize=8.5)
        if k in (0, 2):
            ax.set_ylabel(W["auc_short"], fontsize=8.5)
        if lang == "hr":
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.2f}".replace(".", ","))
    h, lab = axes[0].get_legend_handles_labels()
    leg.legend(h, lab, loc="center", fontsize=8.5, frameon=False,
               title=W["auc_y"], title_fontsize=8)
    fig.tight_layout(h_pad=1.2, w_pad=1.5)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main() -> None:
    for lang in ("en", "hr"):
        d = OUT / lang
        d.mkdir(parents=True, exist_ok=True)
        risk_coverage(lang, d / "risk_coverage_test.png")
        learning_curve(lang, d / "learning_curve.png")
    print(f"figures -> {OUT}/{{en,hr}}")


if __name__ == "__main__":
    main()

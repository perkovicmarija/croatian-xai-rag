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
    "en": {"cov": "coverage", "risk": "risk (share of shown answers that are incorrect)",
           "random": "random", "oracle": "oracle", "a3_ref": "A3 (no training)",
           "ntrain": "training questions used for fitting",
           "auc_y": "validation AURC (lower is better)", "name": {A3: "A3", M6: "XES (M6)",
                                                                US: "u_support + s"}},
    "hr": {"cov": "pokrivenost", "risk": "rizik (udio netočnih među prikazanim odgovorima)",
           "random": "slučajno", "oracle": "orakul", "a3_ref": "A3 (bez učenja)",
           "ntrain": "broj pitanja za učenje",
           "auc_y": "AURC na validaciji (manje je bolje)", "name": {A3: "A3", M6: "XES (M6)",
                                                                   US: "u_support + s"}},
}


def num(x: float, lang: str) -> str:
    s = f"{x:.3f}"
    return s.replace(".", ",") if lang == "hr" else s


def style(ax) -> None:
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8, colors=INK)


def risk_coverage(lang: str, path: Path) -> None:
    W = T[lang]
    d = json.loads((RES / "main-v1-test" / "final_eval_test.json").read_text())
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.9), sharey=True)
    for ax, g in zip(axes, GENS):
        r = d["generators"][g]
        for m in (A3, M6, US):
            c = r["curves"][m]
            ax.plot(c["coverage"], c["risk"], color=COLORS[m], lw=1.6, ls=LS[m],
                    label=f"{W['name'][m]} (AURC {num(r['methods'][m]['aurc'], lang)})")
        ax.axhline(r["random_risk"], color=GREY, lw=1.0, ls=(0, (2, 2)),
                   label=f"{W['random']} ({num(r['random_risk'], lang)})")
        ax.axvline(COVERAGE, color=GREY, lw=0.6, ls=":")
        ax.set_title(g, fontsize=10, color=INK)
        ax.set_xlabel(W["cov"], fontsize=9)
        ax.set_ylim(0, 1.02)
        style(ax)
        ax.legend(fontsize=7.5, frameon=False, loc="lower right")
        if lang == "hr":
            ax.xaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace(".", ","))
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace(".", ","))
    axes[0].set_ylabel(W["risk"], fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def learning_curve(lang: str, path: Path) -> None:
    W = T[lang]
    d = json.loads((RES / "main-v1" / "learning_curve" / "learning_curve.json").read_text())
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.9))
    for ax, g in zip(axes, GENS):
        r = d["generators"][g]
        for v in d["variants"]:
            pts = r["variants"][v]
            n = [p["n_questions"] for p in pts]
            mu = [p["mean"] for p in pts]
            sd = [p["std"] for p in pts]
            ax.fill_between(n, [a - b for a, b in zip(mu, sd)], [a + b for a, b in zip(mu, sd)],
                            color=COLORS[v], alpha=0.18, lw=0)
            ax.plot(n, mu, color=COLORS[v], lw=2, ls=LS[v], marker=MK[v], ms=5, label=W["name"][v])
        refs = ((r["a3_aurc"], W["a3_ref"], COLORS[A3], "-", -1),
                (r["random_risk"], W["random"], GREY, "--", 1),
                (r["oracle_aurc"], W["oracle"], GREY, ":", 1))
        for val, lab, col, ls, side in refs:
            ax.axhline(val, color=col, lw=1.2, ls=ls)
            ax.annotate(f"{lab} {num(val, lang)}", (1.0, val),
                        xycoords=("axes fraction", "data"), xytext=(-3, 3 * side),
                        textcoords="offset points", ha="right",
                        va="bottom" if side > 0 else "top", fontsize=7.5, color=INK)
        ax.set_title(g, fontsize=10, color=INK)
        ax.set_xlabel(W["ntrain"], fontsize=9)
        style(ax)
        if lang == "hr":
            ax.yaxis.set_major_formatter(lambda v, _: f"{v:.2f}".replace(".", ","))
    axes[0].set_ylabel(W["auc_y"], fontsize=9)
    axes[0].legend(fontsize=8, frameon=False, loc="center right")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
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

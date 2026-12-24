"""Figures and CSV tables for the thesis defence (dark slide style), from STORED results only.

Nothing is re-evaluated: no model, judge or decision method is run or refitted. Every number is
read from a result file, with two derivations that need no model call:
- rq2_attribution: the per-passage points (retrieval relevance r, Shapley value phi) are not stored
  as such; they are derived from the stored sufficiency values f(S) of every subset and the stored
  BGE-M3 embeddings with the same functions as scripts/main/rq2_descriptive.py. The rho shown is
  read from results/main/main-v1/rq2_descriptive.json (mean within-context Spearman).
- risk_coverage: the oracle curve is analytic, risk(c) = max(0, (c - p) / c) with p the stored
  positive rate; its mean over the stored coverage grid is checked against the stored oracle AURC.

Figures (PNG 1920x900 and SVG, no title inside the image), thesis/figures/defense/<lang>/:
1. rq1_scenarios     share judged correct per evidence condition, validation
                     (results/main/main-v1/rq1_descriptive.json)
2. rq2_attribution   phi vs r per passage, validation, controlled contexts S0-S5
3. learning_curve    validation AURC of XES (M6) vs training size, A3 as reference
                     (results/main/main-v1/learning_curve/learning_curve.json)
4. risk_coverage     test risk-coverage curves of A3 and XES (M6), random and oracle
                     (results/main/main-v1-test/final_eval_test.json, field curves)
5. xes_ablation       (white background, Croatian only, on request of 24 Dec 2026) validation AURC of
                     XES without one signal group, of the compact variants and of A3 alone, minus
                     AURC(XES (M6)), with the stored 95 % cluster-bootstrap intervals
                     (results/main/main-v1/xes_main_judged_astra_v3.json, diff_vs_XES / ci_vs_XES;
                     for A3 the sign of XES's diff_vs_A3 is flipped); exploratory analysis
CSV tables, thesis/tables/defense/:
5. strict_label.csv  A3 - XES AURC under the label of record and the strict label, with 95 %
                     cluster-bootstrap intervals (results/main/<run>/sensitivity_strict_<split>.json)
6. e2e.csv           AURC of A3 and XES on the end-to-end test contexts, post hoc
                     (results/main/main-v1-test/e2e_eval_test.json)

    PYTHONPATH=src python scripts/thesis/defense_figures.py [--only xes_ablation]
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "main"))
sys.path.insert(0, str(ROOT / "scripts" / "pilot"))
RES = ROOT / "results" / "main"
FIG = ROOT / "thesis" / "figures" / "defense"
TAB = ROOT / "thesis" / "tables" / "defense"
GENS = ("qwen", "gemma", "eurollm")
NAME = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}
A3, M6 = "A3 u_support", "XES (M6)"

BG, INK, GRID, MAIN, ACC, GREY = "#0B1220", "#ECEFF4", "#26324A", "#4CC3D9", "#F2A93B", "#8A96AB"
GCOL = {"qwen": MAIN, "gemma": ACC, "eurollm": GREY}
W_IN, H_IN, DPI = 19.2, 9.0, 100  # 1920 x 900 px
FS = 22  # base font size in pt (>= 14 pt at 1920 px width)

T = {
    "hr": {"correct": "Udio točnih odgovora (validacija)", "s2": "S2 (umj.)",
           "r": "Relevantnost iz dohvata r (BGE-M3)", "phi": "Shapleyjev doprinos φ",
           "rho": "prosječni ρ unutar konteksta", "ntrain": "Broj pitanja za učenje",
           "aurc": "AURC na validaciji (niže je bolje)", "cov": "Pokrivenost",
           "risk": "Rizik (udio netočnih među prikazanima)", "random": "slučajno",
           "oracle": "orakul", "xes": "XES (M6)", "a3": "A3 (u_support)",
           "band": "XES: sredina ± SD (5 podskupova)", "ctx": "konteksta"},
    "en": {"correct": "Share judged correct (validation)", "s2": "S2 (syn.)",
           "r": "Retrieval relevance r (BGE-M3)", "phi": "Shapley contribution φ",
           "rho": "mean within-context ρ", "ntrain": "Training questions",
           "aurc": "Validation AURC (lower is better)", "cov": "Coverage",
           "risk": "Risk (share incorrect among shown)", "random": "random",
           "oracle": "oracle", "xes": "XES (M6)", "a3": "A3 (u_support)",
           "band": "XES: mean ± SD (5 subsets)", "ctx": "contexts"},
}


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def num(x: float, lang: str, nd: int = 2) -> str:
    s = f"{x:.{nd}f}".replace("-", "−")
    return s.replace(".", ",") if lang == "hr" else s


def setup() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.edgecolor": GRID, "grid.color": GRID, "font.family": "sans-serif",
        "font.size": FS, "axes.labelsize": FS, "xtick.labelsize": FS - 2,
        "ytick.labelsize": FS - 2, "legend.fontsize": FS - 2, "svg.fonttype": "path",
        "legend.frameon": False})


def style(ax, grid: str = "y") -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
        ax.spines[s].set_linewidth(1.5)
    ax.grid(axis=grid, color=GRID, lw=1.2)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=8)


def fmt_axis(ax, lang: str, axis: str, nd: int) -> None:
    if lang == "hr":
        f = (lambda v, _: f"{v:.{nd}f}".replace(".", ",").replace("-", "−"))
        (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(f)


def save(fig, lang: str, stem: str) -> list[Path]:
    d = FIG / lang
    d.mkdir(parents=True, exist_ok=True)
    out = [d / f"{stem}.png", d / f"{stem}.svg"]
    fig.savefig(out[0], dpi=DPI)
    fig.savefig(out[1])
    plt.close(fig)
    return out


def rq1_scenarios(lang: str) -> list[Path]:
    W = T[lang]
    d = load(RES / "main-v1" / "rq1_descriptive.json")
    conds = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
    labels = [W["s2"] if c == "S2 synthetic" else c for c in conds]
    fig, ax = plt.subplots(figsize=(W_IN, H_IN))
    x = np.arange(len(conds))
    w = 0.27
    for i, g in enumerate(GENS):
        v = d["generators"][g]["validation"]
        mu = np.array([v[c]["correct"]["mean"] for c in conds])
        lo = np.array([v[c]["correct"]["ci"][0] for c in conds])
        hi = np.array([v[c]["correct"]["ci"][1] for c in conds])
        xs = x + (i - 1) * w
        ax.bar(xs, mu, width=w, color=GCOL[g], edgecolor=BG, linewidth=2, label=NAME[g],
               zorder=2)
        ax.errorbar(xs, mu, yerr=[mu - lo, hi - mu], fmt="none", ecolor=INK, elinewidth=1.5,
                    capsize=0, alpha=0.75, zorder=3)
    ax.set_xticks(x, labels)
    ax.set_ylabel(W["correct"])
    ax.set_ylim(0, 0.5)
    style(ax)
    fmt_axis(ax, lang, "y", 1)
    ax.legend(loc="upper right", ncol=3, handlelength=1.2, columnspacing=1.5)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.95, bottom=0.11)
    return save(fig, lang, "rq1_scenarios")


def rq2_points() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """(r, phi) per passage, validation controlled contexts, as rq2_descriptive.py."""
    from analyze import relevance_fn
    from rq2_descriptive import JUDGED, RUN, SCENARIOS
    from rq2_descriptive import load as load_jsonl
    from xes_main import load_split

    from croer.xai.shapley import shapley
    split = load_split(None)
    scen = {s["scenario_id"]: s for s in load_jsonl(SCENARIOS)}
    rel = relevance_fn()
    out = {}
    for g in GENS:
        rs, ps, n = [], [], 0
        for r in load_jsonl(RUN / JUDGED / f"{g}.jsonl"):
            if r.get("record") != "context" or split.get(r["question_id"]) != "validation":
                continue
            s = scen[r["scenario_id"]]
            if s["scenario"] == "E2E":
                continue
            k = len(s["passages"])
            f = {int(m): v for m, v in (r.get("f") or {}).items()}
            if k < 2 or any(f.get(m) is None for m in range(1 << k)):
                continue
            rs += rel(r["question_id"], s["passages"])
            ps += shapley(f, k).tolist()
            n += 1
        out[g] = (np.array(rs), np.array(ps), n)
    return out


def rq2_attribution(lang: str, pts: dict) -> list[Path]:
    W = T[lang]
    d = load(RES / "main-v1" / "rq2_descriptive.json")
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, H_IN), sharey=True)
    for ax, g in zip(axes, GENS):
        r, phi, n = pts[g]
        sp = d["generators"][g]["validation"]["controlled"]
        if sp["n_contexts"] != n:
            raise SystemExit(f"{g}: {n} contexts, rq2_descriptive has {sp['n_contexts']}")
        rho = sp["spearman"]["r_phi"]
        ax.scatter(r, phi, s=14, color=GCOL[g], alpha=0.35, linewidths=0, rasterized=True)
        ax.axhline(0, color=GREY, lw=1.2, alpha=0.6)
        lo, hi = rho["ci"]
        sep = "; " if lang == "hr" else ", "
        ax.text(0.04, 0.96, f"{NAME[g]}\n{W['rho']}\nρ = {num(rho['mean'], lang)} "
                f"[{num(lo, lang)}{sep}{num(hi, lang)}]", transform=ax.transAxes,
                va="top", ha="left", fontsize=FS - 2, color=INK, linespacing=1.4)
        ax.set_xlabel(W["r"], fontsize=FS - 2)
        style(ax, grid="both")
        fmt_axis(ax, lang, "x", 1)
        fmt_axis(ax, lang, "y", 1)
    axes[0].set_ylabel(W["phi"])
    fig.subplots_adjust(left=0.07, right=0.99, top=0.96, bottom=0.12, wspace=0.08)
    return save(fig, lang, "rq2_attribution")


def learning_curve(lang: str) -> list[Path]:
    W = T[lang]
    d = load(RES / "main-v1" / "learning_curve" / "learning_curve.json")
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, H_IN))
    for ax, g in zip(axes, GENS):
        r = d["generators"][g]
        pts = r["variants"][M6]
        n = [p["n_questions"] for p in pts]
        mu = np.array([p["mean"] for p in pts])
        sd = np.array([p["std"] for p in pts])
        ax.fill_between(n, mu - sd, mu + sd, color=MAIN, alpha=0.22, lw=0)
        ax.plot(n, mu, color=MAIN, lw=3, marker="o", ms=10, mec=BG, mew=2, label=W["xes"])
        ax.axhline(r["a3_aurc"], color=ACC, lw=3, label=W["a3"])
        ax.annotate(f"A3 {num(r['a3_aurc'], lang, 3)}", (1.0, r["a3_aurc"]),
                    xycoords=("axes fraction", "data"), xytext=(-4, -10),
                    textcoords="offset points", ha="right", va="top", color=INK,
                    fontsize=FS - 4)
        ax.annotate(f"XES {num(mu[-1], lang, 3)}", (n[-1], mu[-1]), xytext=(-4, 14),
                    textcoords="offset points", ha="right", va="bottom", color=INK,
                    fontsize=FS - 4)
        ax.text(0.5, 0.97, NAME[g], transform=ax.transAxes, ha="center", va="top",
                fontsize=FS, color=INK)
        ax.set_xlabel(W["ntrain"], fontsize=FS - 2)
        ax.set_xticks(n)
        style(ax)
        fmt_axis(ax, lang, "y", 2)
        lo = min(r["a3_aurc"], (mu - sd).min())
        hi = max(r["a3_aurc"], (mu + sd).max())
        ax.set_ylim(lo - 0.25 * (hi - lo), hi + 0.35 * (hi - lo))
    axes[0].set_ylabel(W["aurc"])
    axes[0].legend(loc="center right", handlelength=1.5)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.96, bottom=0.12, wspace=0.22)
    return save(fig, lang, "learning_curve")


def risk_coverage(lang: str) -> list[Path]:
    W = T[lang]
    d = load(RES / "main-v1-test" / "final_eval_test.json")
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, H_IN), sharey=True)
    for ax, g in zip(axes, GENS):
        r = d["generators"][g]
        cov = np.array(r["curves"][A3]["coverage"], float)
        p = r["positive_rate"]
        oracle = np.maximum(0.0, (cov - p) / cov)
        if abs(oracle.mean() - r["oracle_aurc"]) > 1e-3:
            raise SystemExit(f"{g}: oracle curve {oracle.mean():.4f} vs {r['oracle_aurc']:.4f}")
        ax.plot(cov, oracle, color=GREY, lw=2.5, ls=":",
                label=f"{W['oracle']} {num(r['oracle_aurc'], lang)}")
        ax.axhline(r["random_risk"], color=GREY, lw=2.5, ls="--",
                   label=f"{W['random']} {num(r['random_risk'], lang)}")
        for m, col, lab in ((M6, MAIN, "XES"), (A3, ACC, "A3")):
            c = r["curves"][m]
            ax.plot(c["coverage"], c["risk"], color=col, lw=3.2,
                    label=f"{lab} {num(r['methods'][m]['aurc'], lang)}")
        ax.text(0.5, 0.06, NAME[g], transform=ax.transAxes, ha="center", va="bottom",
                fontsize=FS, color=INK)
        ax.set_xlabel(W["cov"], fontsize=FS - 2)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
        style(ax, grid="both")
        fmt_axis(ax, lang, "x", 1)
        fmt_axis(ax, lang, "y", 1)
        h, lab = ax.get_legend_handles_labels()
        ax.legend(h[::-1], lab[::-1], loc="center right", title="AURC", handlelength=1.6,
                  fontsize=FS - 4, title_fontsize=FS - 4, labelcolor=INK)
        ax.get_legend().get_title().set_color(INK)
    axes[0].set_ylabel(W["risk"], fontsize=FS - 2)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.96, bottom=0.12, wspace=0.08)
    return save(fig, lang, "risk_coverage")


# white slide style for figures requested on a white background (thesis colours of A3, M6, u_support + s)
LIGHT = {"bg": "white", "ink": "#191919", "grid": "#e3e3e3", "muted": "#666666",
         "a3": "#00b894", "m6": "#257de0", "us": "#f47230"}
ABLATION = (  # (key in xes_main's method table, Croatian label as in thesis_hr, colour key)
    ("XES without r", "XES bez relevantnosti", "ink"),
    ("XES without s", "XES bez dostatnosti", "ink"),
    ("XES without c", "XES bez proturječja", "ink"),
    ("XES without t", "XES bez vremenske valjanosti", "ink"),
    ("XES without a", "XES bez atribucije", "ink"),
    ("XES without u", "XES bez nesigurnosti", "ink"),
    ("u group", "samo skupina nesigurnosti", "ink"),
    ("u_support + s", "samoprovjera s dostatnošću", "us"),
    ("u_support + c", "samoprovjera s proturječjem", "ink"),
    (A3, "samoprovjera", "a3"),
)


def xes_ablation() -> list[Path]:
    """Croatian, white background: AURC(variant) - AURC(XES) on validation, 95 % intervals."""
    L = LIGHT
    d = load(RES / "main-v1" / "xes_main_judged_astra_v3.json")["generators"]
    rc = {"figure.facecolor": L["bg"], "axes.facecolor": L["bg"], "savefig.facecolor": L["bg"],
          "text.color": L["ink"], "axes.labelcolor": L["ink"], "xtick.color": L["ink"],
          "ytick.color": L["ink"], "axes.edgecolor": L["grid"], "grid.color": L["grid"]}
    with plt.rc_context(rc):
        fig, axes = plt.subplots(1, 3, figsize=(W_IN, H_IN), sharey=True)
        n = len(ABLATION)
        for ax, g in zip(axes, GENS, strict=True):
            m = d[g]["methods"]
            for i, (key, _lab, ck) in enumerate(ABLATION):
                if key == A3:  # A3 - XES = -(XES - A3)
                    x = -m[M6]["diff_vs_A3"]
                    lo, hi = (-m[M6]["ci_vs_A3"][1], -m[M6]["ci_vs_A3"][0])
                else:
                    x, (lo, hi) = m[key]["diff_vs_XES"], m[key]["ci_vs_XES"]
                y = n - 1 - i
                col = L[ck]
                filled = lo > 0 or hi < 0
                ax.plot([lo, hi], [y, y], color=col, lw=3, solid_capstyle="round", zorder=2)
                ax.plot(x, y, "o", ms=13, color=col, mfc=col if filled else L["bg"], mew=2.5,
                        zorder=3)
            ax.vlines(0, -0.6, n - 0.45, color=L["m6"], lw=2.5, zorder=1)  # ends below its label
            ax.text(0, n - 0.35, "XES", color=L["m6"], ha="center", va="bottom",
                    fontsize=FS - 4, fontweight="bold",
                    bbox={"facecolor": L["bg"], "edgecolor": "none", "pad": 3})
            ax.axhline(n - 6 - 0.5, color=L["grid"], lw=2)  # group ablations | compact variants
            ax.set_xlim(-0.085, 0.085)
            ax.set_xticks([-0.05, 0, 0.05])
            ax.set_ylim(-0.6, n + 0.2)
            ax.set_title(NAME[g], fontsize=FS + 2, fontweight="bold", pad=14)
            for s_ in ("top", "right", "left"):
                ax.spines[s_].set_visible(False)
            ax.spines["bottom"].set_color(L["grid"])
            ax.grid(axis="x", color=L["grid"], lw=1.2)
            ax.set_axisbelow(True)
            ax.tick_params(length=0, pad=8, labelsize=FS - 4)
            ax.xaxis.set_major_formatter(
                lambda v, _: "0" if abs(v) < 1e-12 else f"{v:+.2f}".replace(".", ",").replace("-", "−"))
        axes[0].set_yticks(range(n), [lab for _k, lab, _c in ABLATION][::-1], fontsize=FS - 3)
        fig.supxlabel("AURC(inačica) − AURC(XES);  manje od 0: inačica rangira bolje od XES-a",
                      fontsize=FS - 3, y=0.075)
        mk = {"ls": "none", "marker": "o", "ms": 13, "mew": 2.5, "color": L["ink"]}
        handles = [plt.Line2D([], [], mfc=L["ink"], **mk), plt.Line2D([], [], mfc=L["bg"], **mk)]
        fig.legend(handles, ["interval od 95 % isključuje 0", "interval od 95 % uključuje 0"],
                   loc="lower left", bbox_to_anchor=(0.012, 0.0), ncol=2, frameon=False,
                   fontsize=FS - 5, handletextpad=0.4, columnspacing=1.6)
        fig.text(0.988, 0.012, "validacija, istraživačka analiza", ha="right", va="bottom",
                 fontsize=FS - 5, color=L["muted"], style="italic")
        fig.subplots_adjust(left=0.215, right=0.985, top=0.9, bottom=0.2, wspace=0.08)
        return save(fig, "hr", "xes_ablation")


def strict_label_csv() -> Path:
    TAB.mkdir(parents=True, exist_ok=True)
    p = TAB / "strict_label.csv"
    cols = ["split", "generator", "label", "n_contexts", "n_questions", "n_correct",
            "random_risk", "oracle_aurc", "aurc_A3", "aurc_XES_M6", "A3_minus_XES",
            "ci95_low", "ci95_high"]
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for split, run in (("validation", "main-v1"), ("test", "main-v1-test")):
            d = load(RES / run / f"sensitivity_strict_{split}.json")
            for g in GENS:
                v = d["generators"][g]
                for lab, key in (("strict (score = 1)", "strict (correct = 1)"),
                                 ("record (score >= 0.5)", "record (correct >= 0.5)")):
                    x = v["labels"][key]
                    a = x["a3_minus"][M6]
                    w.writerow([split, g, lab, v["n"], v["n_questions"], x["n_positive"],
                                f"{x['random_risk']:.4f}", f"{x['oracle_aurc']:.4f}",
                                f"{x['aurc'][A3]:.4f}", f"{x['aurc'][M6]:.4f}",
                                f"{a['diff']:.4f}", f"{a['ci'][0]:.4f}", f"{a['ci'][1]:.4f}"])
    return p


def e2e_csv() -> Path:
    TAB.mkdir(parents=True, exist_ok=True)
    p = TAB / "e2e.csv"
    d = load(RES / "main-v1-test" / "e2e_eval_test.json")
    cols = ["split", "generator", "n_contexts", "positive_rate", "random_risk", "oracle_aurc",
            "aurc_A3", "aurc_XES_M6", "A3_minus_XES", "ci95_low", "ci95_high", "post_hoc"]
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for g in GENS:
            v = d["generators"][g]
            m = v["methods"]
            w.writerow(["test", g, v["n"], f"{v['positive_rate']:.4f}",
                        f"{v['random_risk']:.4f}", f"{v['oracle_aurc']:.4f}",
                        f"{m[A3]['aurc']:.4f}", f"{m[M6]['aurc']:.4f}",
                        f"{m[M6]['a3_minus_method']:.4f}", f"{m[M6]['ci_a3_minus_method'][0]:.4f}",
                        f"{m[M6]['ci_a3_minus_method'][1]:.4f}", "yes"])
    return p


def main() -> None:
    setup()
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
        for p in {"xes_ablation": xes_ablation}[only]():
            print(p.relative_to(ROOT))
        return
    pts = rq2_points()
    paths = []
    for lang in ("hr", "en"):
        paths += rq1_scenarios(lang) + rq2_attribution(lang, pts)
        paths += learning_curve(lang) + risk_coverage(lang)
    paths += xes_ablation() + [strict_label_csv(), e2e_csv()]
    for p in paths:
        print(p.relative_to(ROOT))


if __name__ == "__main__":
    main()

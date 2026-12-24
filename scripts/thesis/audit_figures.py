"""Candidate figures from the figure audit of 18 Dec 2026, in English and Croatian, drawn from
existing result files only (read-only; no model or judge calls, no new bootstrap, nothing on the
test split). They are written to a separate folder; m6_coefficients is used in the thesis (error
analysis, 21 Dec 2026), the others are not:

- signals_vs_a3: validation AURC of each of the 16 single signals minus AURC(A3), with the 95 %
  cluster-bootstrap interval over questions stored by xes_main.py; filled marker = interval
  excludes 0. Direction of each signal fixed in advance (croer.decision.features.SINGLE).
  Source: results/main/main-v1/xes_main_judged_astra_v3.json, methods "raw *", "A2 s",
  "A4 u_mean_logprob" (diff_vs_A3, ci_vs_A3).
- xes_ablation: validation AURC of XES without one signal group, of the compact variants and of
  A3 alone, minus AURC(XES (M6)), with the stored 95 % intervals (diff_vs_XES, ci_vs_XES; for A3
  the sign of XES's diff_vs_A3 is flipped). Same source.
- outcomes_by_condition: validation, per evidence condition: share of answers judged correct,
  incorrect but stating that information is missing (the A0 phrase flag), and incorrect without
  such a statement. Derived exactly from results/main/main-v1/rq1_descriptive.json:
  incorrect & flagged = flagged x (1 - correct | flagged). Point estimates (intervals for the
  correct share are in correctness_scenarios.png).
- abstention_by_scenario: validation, abstention rate per scenario at the threshold frozen on
  validation (coverage 0.8) for A3, XES (M6) and u_support + s, against the share of incorrect
  answers in that scenario. Source: xes_main_judged_astra_v3.json "threshold" -> "by_scenario";
  share incorrect from rq1_descriptive.json (S2 = natural and synthetic weighted by n).
- m6_coefficients: standardised coefficients of the frozen XES (M6) per generator (fitted on
  train). Source: results/main/main-v1/xes_frozen_judged_astra_v3/<generator>.json. Several
  features are correlated, so a coefficient is not the importance of a feature.

    python scripts/thesis/audit_figures.py      (dev venv: matplotlib)
Output: thesis/figures/audit/{en,hr}/<name>.{pdf,png} (PNG 300 dpi)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from more_figures import GENS, GREY, INK, OUT, RES, SHOW, W_IN, decimal, load, plt, style
from results_figures import COLORS

A3, M6, US = "A3 u_support", "XES (M6)", "u_support + s"
RUN = RES / "main-v1"
XES = RUN / "xes_main_judged_astra_v3.json"
RQ1 = RUN / "rq1_descriptive.json"
FROZEN = RUN / "xes_frozen_judged_astra_v3"
DEST = OUT / "audit"

# the 16 signals in group order; key in xes_main's method table
SIGNALS = (("r", "r_max", "raw r_max"), ("r", "r_mean", "raw r_mean"),
           ("s", "s", "A2 s"), ("s", "s_empty", "raw s_empty"),
           ("c", "c_max", "raw c_max"), ("c", "c_mean", "raw c_mean"),
           ("t", "t_invalid_share", "raw t_invalid_share"),
           ("a", "a_phi_max", "raw a_phi_max"),
           ("a", "a_phi_concentration", "raw a_phi_concentration"),
           ("a", "a_phi_neg_sum", "raw a_phi_neg_sum"), ("a", "a_loo_max", "raw a_loo_max"),
           ("a", "a_loo_phi_gap", "raw a_loo_phi_gap"), ("a", "a_top_cited", "raw a_top_cited"),
           ("u", "u_mean_logprob", "A4 u_mean_logprob"),
           ("u", "u_min_logprob", "raw u_min_logprob"), ("u", "u_support", A3))
GROUPS = "rsctau"
CONDS = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
SCEN = ("S0", "S1", "S2", "S3", "S4", "S5", "E2E")

T = {
    "en": {"d_a3": "AURC(signal) − AURC(A3)   (> 0: worse than A3)",
           "d_xes": "AURC(variant) − AURC(XES)   (< 0: better than XES)",
           "random": "random", "ref": "(reference)",
           "without": "XES without {g}", "ugroup": "u group (3 signals)",
           "A3alone": "A3 alone (u_support)",
           "grp": {"r": "relevance", "s": "sufficiency", "c": "contradiction", "t": "validity",
                   "a": "attribution", "u": "uncertainty"},
           "share": "share of answers", "cond": {"S2 synthetic": "S2 syn."},
           "out": ("correct", "incorrect, states information is missing",
                   "incorrect, no such statement"),
           "abst": "share of contexts", "wrong": "incorrect answers (share)",
           "meth": {A3: "A3 abstains", M6: "XES (M6) abstains", US: "u_support + s abstains"},
           "coef": "standardised coefficient of XES (M6)"},
    "hr": {"d_a3": "AURC(signal) − AURC(A3)   (> 0: lošiji od A3)",
           "d_xes": "AURC(varijanta) − AURC(XES)   (< 0: bolja od XES-a)",
           "random": "slučajno", "ref": "(referenca)",
           "without": "XES bez {g}", "ugroup": "skupina u (3 signala)",
           "A3alone": "samo A3 (u_support)",
           "grp": {"r": "relevantnost", "s": "dostatnost", "c": "proturječje", "t": "valjanost",
                   "a": "pripisivanje", "u": "nesigurnost"},
           "share": "udio odgovora", "cond": {"S2 synthetic": "S2 umj."},
           "out": ("točan", "netočan, navodi da informacija nedostaje",
                   "netočan, bez takve izjave"),
           "abst": "udio konteksta", "wrong": "netočni odgovori (udio)",
           "meth": {A3: "A3 se suzdržava", M6: "XES (M6) se suzdržava",
                    US: "u_support + s se suzdržava"},
           "coef": "standardizirani koeficijent XES-a (M6)"},
}
OUTCOME_COL = ("#1757ac", "#b3b3b3", "#f47230")


def save(fig, lang: str, name: str) -> None:
    d = DEST / lang
    d.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(d / f"{name}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(d / f"{name}.png")


def interval_rows(ax, rows, lang, xlabel, ref_x=None, ref_label=None) -> None:
    """rows: (label, diff, (lo, hi) or None, colour); drawn top to bottom."""
    n = len(rows)
    for i, (lab, d, ci, col) in enumerate(rows):
        y = n - 1 - i
        if ci is None:
            ax.plot(d, y, "D", color=col, ms=4.5)
            continue
        lo, hi = ci
        filled = lo > 0 or hi < 0
        ax.plot([lo, hi], [y, y], color=col, lw=1.4)
        ax.plot(d, y, "o", ms=4.5, color=col, mfc=col if filled else "white", mew=1.2)
    ax.axvline(0, color=INK, lw=0.8)
    if ref_x is not None:
        ax.axvline(ref_x, color=GREY, lw=0.9, ls=(0, (2, 2)))
        ax.text(ref_x, n - 0.3, " " + ref_label, fontsize=6.5, color=GREY, ha="left",
                va="bottom")
    ax.set_ylim(-0.7, n - 0.1)
    ax.set_yticks(range(n))
    ax.set_xlabel(xlabel, fontsize=7.5, color=INK)
    style(ax, grid="x")
    decimal(ax, lang, "x", 2)


def signals_vs_a3(lang: str) -> None:
    W = T[lang]
    d = load(XES)["generators"]
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 4.3), sharey=True)
    for ax, g in zip(axes, GENS):
        m = d[g]["methods"]
        rows = []
        for _, name, key in SIGNALS:
            if key == A3:
                rows.append((name, 0.0, None, COLORS[A3]))
            else:
                rows.append((name, m[key]["diff_vs_A3"], m[key]["ci_vs_A3"], INK))
        rnd = m["A1 always answer"]["diff_vs_A3"]
        interval_rows(ax, rows, lang, "", rnd, W["random"])
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        # group separators
        n = len(rows)
        start = 0
        for gr in GROUPS:
            k = sum(1 for s in SIGNALS if s[0] == gr)
            if start:
                ax.axhline(n - start - 0.5, color="#d0d0d0", lw=0.5)
            start += k
    labels = [s[1] + (" = A3" if s[2] == A3 else "") for s in SIGNALS]
    axes[0].set_yticks(range(len(labels)))
    axes[0].set_yticklabels(labels[::-1], fontsize=7)
    fig.supxlabel(W["d_a3"], fontsize=7.5, color=INK, y=0.01)
    fig.tight_layout(w_pad=0.6)
    save(fig, lang, "signals_vs_a3")


def xes_ablation(lang: str) -> None:
    W = T[lang]
    d = load(XES)["generators"]
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.9), sharey=True)
    labels = []
    for ax, g in zip(axes, GENS):
        m = d[g]["methods"]
        rows = []
        for gr in GROUPS:
            k = f"XES without {gr}"
            rows.append((W["without"].format(g=W["grp"][gr]), m[k]["diff_vs_XES"],
                         m[k]["ci_vs_XES"], INK))
        for k, lab in (("u group", W["ugroup"]), (US, US), ("u_support + c", "u_support + c")):
            rows.append((lab, m[k]["diff_vs_XES"], m[k]["ci_vs_XES"],
                         COLORS[US] if k == US else INK))
        x = m[M6]["diff_vs_A3"]
        lo, hi = m[M6]["ci_vs_A3"]
        rows.append((W["A3alone"], -x, (-hi, -lo), COLORS[A3]))
        labels = [r[0] for r in rows]
        interval_rows(ax, rows, lang, "")
        ax.axhline(len(rows) - 6 - 0.5, color="#d0d0d0", lw=0.5)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
    axes[0].set_yticks(range(len(labels)))
    axes[0].set_yticklabels(labels[::-1], fontsize=7)
    fig.supxlabel(W["d_xes"], fontsize=7.5, color=INK, y=0.01)
    fig.tight_layout(w_pad=0.6)
    save(fig, lang, "xes_ablation")


def outcomes_by_condition(lang: str) -> None:
    W = T[lang]
    d = load(RQ1)["generators"]
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.6), sharey=True)
    for ax, g in zip(axes, GENS):
        v = d[g]["validation"]
        x = np.arange(len(CONDS))
        c = np.array([v[k]["correct"]["mean"] for k in CONDS])
        f = np.array([v[k]["flagged"]["mean"] for k in CONDS])
        # no flagged answers in a condition: correct_flagged is None and f = 0
        cf = np.array([(v[k]["correct_flagged"] or {"mean": 0.0})["mean"] for k in CONDS])
        inc_flag = f * (1 - cf)
        inc_other = 1 - c - inc_flag
        bottom = np.zeros(len(CONDS))
        for vals, col, lab in zip((c, inc_flag, inc_other), OUTCOME_COL, W["out"]):
            ax.bar(x, vals, bottom=bottom, color=col, width=0.72, label=lab,
                   edgecolor="white", lw=0.8)
            bottom += vals
        ax.set_xticks(x)
        ax.set_xticklabels([W["cond"].get(k, k) for k in CONDS], fontsize=6.5, rotation=90)
        ax.set_ylim(0, 1)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        style(ax, grid=None)
        decimal(ax, lang)
    axes[0].set_ylabel(W["share"], fontsize=7.5, color=INK)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, fontsize=7, frameon=False,
               bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.06, 1, 1), w_pad=0.6)
    save(fig, lang, "outcomes_by_condition")


def abstention_by_scenario(lang: str) -> None:
    W = T[lang]
    d = load(XES)["generators"]
    r1 = load(RQ1)["generators"]
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.5), sharey=True)
    for ax, g in zip(axes, GENS):
        v = r1[g]["validation"]
        wrong = []
        for s in SCEN:
            if s == "S2":
                nn = v["S2 natural"]["n"], v["S2 synthetic"]["n"]
                cc = v["S2 natural"]["correct"]["mean"], v["S2 synthetic"]["correct"]["mean"]
                wrong.append(1 - (nn[0] * cc[0] + nn[1] * cc[1]) / sum(nn))
            else:
                wrong.append(1 - v[s]["correct"]["mean"])
        x = np.arange(len(SCEN))
        ax.bar(x, wrong, width=0.75, color="#e5e5e5", label=W["wrong"])
        for j, (meth, mk) in enumerate(((A3, "o"), (M6, "s"), (US, "^"))):
            bs = d[g]["threshold"][meth]["by_scenario"]
            ax.plot(x + (j - 1) * 0.18, [bs[s]["abstain_rate"] for s in SCEN], mk, ms=4,
                    color=COLORS[meth], label=W["meth"][meth], ls="none")
        ax.set_xticks(x)
        ax.set_xticklabels(SCEN, fontsize=6.5, rotation=90)
        ax.set_ylim(0, 1)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        style(ax)
        decimal(ax, lang)
    axes[0].set_ylabel(W["abst"], fontsize=7.5, color=INK)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, fontsize=7, frameon=False,
               bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout(rect=(0, 0.1, 1, 1), w_pad=0.6)
    save(fig, lang, "abstention_by_scenario")


def m6_coefficients(lang: str) -> None:
    W = T[lang]
    names = [s[1] for s in SIGNALS]
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 4.0), sharey=True)
    for ax, g in zip(axes, GENS):
        m = load(FROZEN / f"{g}.json")["models"][M6]
        coef = dict(zip(m["features"], np.ravel(m["coef"])))
        vals = [coef[n] for n in names]
        y = np.arange(len(names))[::-1]
        ax.barh(y, vals, color=[COLORS[A3] if n == "u_support" else "#7a7a7a" for n in names],
                height=0.65)
        ax.axvline(0, color=INK, lw=0.8)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        style(ax, grid="x")
        decimal(ax, lang, "x", 1)
    axes[0].set_yticks(np.arange(len(names))[::-1])
    axes[0].set_yticklabels(names, fontsize=7)
    fig.supxlabel(W["coef"], fontsize=7.5, color=INK, y=0.01)
    fig.tight_layout(w_pad=0.6)
    save(fig, lang, "m6_coefficients")


def main() -> None:
    for lang in ("en", "hr"):
        signals_vs_a3(lang)
        xes_ablation(lang)
        outcomes_by_condition(lang)
        abstention_by_scenario(lang)
        m6_coefficients(lang)


if __name__ == "__main__":
    main()

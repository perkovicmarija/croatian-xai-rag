"""Pilot figures and tables, generated only from result files (no numbers typed in by hand).

Inputs (all produced by other scripts):
- results/retrieval/pilot_recall.json                      (retrieval, recall@k)
- results/pilot/pilot-v2/analysis*_judged_{astra,sol}_v3_thr0.5.json   (AURC, after the 9 Dec fix)
- results/pilot/pilot-v2/risk_coverage_astra_v3_binary.csv (risk-coverage points, Astra v3)
- results/pilot/judge_agreement.json                       (judge check, rounds 1-3)
- results/pilot/pilot-v2/groundedness.json, groundedness_judged_sol_v3.json
- results/pilot/pilot-v1-c2/report_tables_judged_astra.json, pilot-v2/report_tables.json
  (pilot-v1-c2 vs pilot-v2, both Astra with answer-judge-v2 and the single correct rule)

Outputs:
- thesis/figures/pilot/{en,hr}/<name>.{pdf,png}  (PDF vector, PNG 300 dpi; English labels for the
  paper, Croatian for the presentation)
- thesis/tables/pilot/<name>.{md,tex}            (Markdown and LaTeX booktabs)

Deterministic: fixed style, no timestamps in PDF/PNG metadata, sorted inputs; running it twice
gives byte-identical files.

    python scripts/pilot/make_figures.py [--tables-only]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from croer.paths import PROJECT_ROOT, RESULTS_DIR

PILOT = RESULTS_DIR / "pilot"
FIG = PROJECT_ROOT / "thesis" / "figures" / "pilot"
TAB = PROJECT_ROOT / "thesis" / "tables" / "pilot"

MODELS = ["qwen", "gemma", "eurollm"]
MODEL_NAME = {"qwen": "Qwen3.5-9B", "gemma": "Gemma 4 12B", "eurollm": "EuroLLM-9B"}
MARKERS = {"qwen": "o", "gemma": "s", "eurollm": "^"}
LINES = {"qwen": "-", "gemma": "--", "eurollm": ":"}
HATCH = {"qwen": "", "gemma": "//", "eurollm": ".."}
SCEN = ["S0", "S1", "S2", "S3", "S4", "S5", "E2E"]
METHODS = ["A1", "A0", "A2", "A3", "A4", "A5", "M1", "M3", "M4", "XES", "Oracle"]
CURVE_METHODS = ["A1", "A2", "A3", "XES", "Oracle"]
RETRIEVAL = ["bm25_raw", "bm25_lemma", "dense", "rrf_raw", "rrf", "rrf_rerank"]
RETRIEVAL_NAME = {"bm25_raw": "BM25 (raw)", "bm25_lemma": "BM25 (lemma)", "dense": "BGE-M3",
                  "rrf_raw": "RRF (raw BM25 + BGE-M3)", "rrf": "RRF (lemma BM25 + BGE-M3)",
                  "rrf_rerank": "RRF + reranker"}
VARIANTS = [("judged_astra_v3", "", "Astra v3", "correct"),
            ("judged_astra_v3", "correct_facts_only_", "Astra v3", "correct_facts_only"),
            ("judged_sol_v3", "", "Sol v3", "correct"),
            ("judged_sol_v3", "correct_facts_only_", "Sol v3", "correct_facts_only")]

T = {  # figure text: English (paper) and Croatian (presentation)
    "en": {"k": "k (passages retrieved)", "recall": "Recall@k", "coverage": "Coverage",
           "risk": "Risk\n(share of answers with score < 0.5)",
           "random": "random order (= answer all)", "kappa": "Cohen's κ (95 % CI)",
           "facts": "Key facts", "correct": "Correct ≥ 0.5", "overall3": "Overall, 3 levels",
           "wrong": "Wrong claims 0/1/2+", "anywrong": "Any wrong claim",
           "notsup": "Share of claims not supported by the passages", "scenario": "Scenario",
           "share_correct": "Correct ≥ 0.5\n(share of answered)",
           "completeness": "Completeness\n(supported facts)",
           "wrong_mean": "Wrong claims\nper answer", "all": "all"},
    "hr": {"k": "k (dohvaćenih odlomaka)", "recall": "Odziv@k", "coverage": "Pokrivenost",
           "risk": "Rizik\n(udio odgovora s ocjenom < 0,5)",
           "random": "nasumični poredak (= odgovori sve)", "kappa": "Cohenov κ (95 % CI)",
           "facts": "Ključne činjenice", "correct": "Točno ≥ 0,5",
           "overall3": "Ukupno, 3 razine", "wrong": "Krive tvrdnje 0/1/2+",
           "anywrong": "Bilo koja kriva tvrdnja",
           "notsup": "Udio tvrdnji koje odlomci ne podržavaju", "scenario": "Scenarij",
           "share_correct": "Točno ≥ 0,5\n(udio odgovorenih)",
           "completeness": "Pokrivenost činjenica\n(s potporom)",
           "wrong_mean": "Krive tvrdnje\npo odgovoru", "all": "sve"},
}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def f3(v) -> str:
    return "–" if v is None else f"{v:.3f}"


def f2(v) -> str:
    return "–" if v is None else f"{v:.2f}"


# ---------------------------------------------------------------- tables
def write_table(name: str, caption: str, header: list[str], rows: list[list[str]],
                note: str = "") -> list[Path]:
    """One table as Markdown and as LaTeX (booktabs)."""
    TAB.mkdir(parents=True, exist_ok=True)
    md = [f"**{caption}**", "", "| " + " | ".join(header) + " |",
          "|" + "---|" * len(header)]
    md += ["| " + " | ".join(r) + " |" for r in rows]
    if note:
        md += ["", note]
    esc = (lambda s: s.replace("%", r"\%").replace("&", r"\&").replace("_", r"\_")
           .replace("≥", r"$\geq$").replace("κ", r"$\kappa$").replace("×", r"$\times$")
           .replace("–", "--").replace("↓", r"$\downarrow$").replace("→", r"$\rightarrow$")
           .replace("−", "$-$"))
    bold = (lambda c: re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", esc(c)))
    tex = [r"\begin{table}[t]", r"\centering", r"\small",
           r"\caption{" + esc(caption) + "}", r"\label{tab:" + name.replace("_", "-") + "}",
           r"\begin{tabular}{l" + "r" * (len(header) - 1) + "}", r"\toprule",
           " & ".join(esc(h) for h in header) + r" \\", r"\midrule"]
    tex += [" & ".join(bold(c) for c in r) + r" \\" for r in rows]
    tex += [r"\bottomrule", r"\end{tabular}"]
    if note:
        tex += [r"\par\smallskip\footnotesize " + esc(note)]
    tex += [r"\end{table}"]
    out = [TAB / f"{name}.md", TAB / f"{name}.tex"]
    out[0].write_text("\n".join(md) + "\n", encoding="utf-8")
    out[1].write_text("\n".join(tex) + "\n", encoding="utf-8")
    return out


def table_retrieval(rec) -> list[Path]:
    ks = rec["ks"]
    rows = [[RETRIEVAL_NAME[m]] + [f3(rec["summary"][m][f"recall@{k}"]) for k in ks]
            + [f3(rec["summary"][m]["hit@5"]), f3(rec["summary"][m]["mrr"])]
            for m in RETRIEVAL if m in rec["summary"]]
    return write_table(
        "retrieval", f"Retrieval against the reviewed gold ({rec['questions_with_gold']} of "
        f"{rec['questions']} pilot questions with gold passages)",
        ["Method"] + [f"R@{k}" for k in ks] + ["Hit@5", "MRR"], rows)


def table_judge(agr) -> list[Path]:
    meas = [("Facts (partial = covered)", ("facts_partial_as_covered", "kappa")),
            ("Correct ≥ 0.5 (rater facts → rule)", ("overall_B", "correct_ge_0.5", "kappa")),
            ("Overall, 3 levels (weighted)", ("overall_B", "three_levels", "kappa_linear")),
            ("Any wrong claim", ("wrong_claims", "any_wrong", "kappa"))]
    cols = [("round2", "astra"), ("round2", "sol"), ("round2", "luna"),
            ("round3_independent", "astra_v3"), ("round3_independent", "sol_v3")]
    if "original" in agr:
        cols = [("original", "astra"), ("original", "sol"), ("original", "luna")] + cols

    def get(d, path):
        for k in path:
            d = (d or {}).get(k)
        return d
    ci_key = {m: lab for lab, m in [
        ("Facts (partial = covered)", "Facts (partial = covered)"),
        ("Overall B: correct ≥ 0.5", "Correct ≥ 0.5 (rater facts → rule)"),
        ("Overall B: 3 levels (weighted)", "Overall, 3 levels (weighted)"),
        ("Any wrong claim", "Any wrong claim")]}
    rows = []
    for label, path in meas:
        row = [label]
        for ver, j in cols:
            v = get(agr[ver]["judges"].get(j), path)
            cell = f2(v)
            if ver == "round3_independent" and v is not None:
                ci = agr[ver]["ci"][j][ci_key[label]]
                cell += f" [{ci['lo']:.2f}, {ci['hi']:.2f}]"
            row.append(cell)
        rows.append(row)
    rname = {"original": "R1", "round2": "R2", "round3_independent": "R3"}
    header = ["κ"] + [f"{rname[v]} {j.replace('_v3', ' v3').capitalize()}" for v, j in cols]
    r1 = agr.get("original", {})
    note = (f"R1: first round ({r1.get('rated', '–')} answers); R2: second round under the "
            f"judges' conditions ({agr['round2']['rated']} answers); R3: independent sample "
            f"({agr['round3_independent']['rated']} answers), rated by M.P. alone without "
            "proposals, judges with prompt v3, 95 % bootstrap CIs over items; R1-R2 judges with prompt "
            "v2. Provenance: in "
            "R1 and R2 the rating proposals were made by Claude (R1 blind; R2 after seeing the "
            "judges' ratings for the discussed items) and reviewed by M.P., so R1-R2 are "
            "agreement with another model, not human validation. Items without a supported fact "
            "are excluded.")
    return write_table("judge_agreement", "Judge agreement with the rater (Cohen's κ)",
                       header, rows, note)


def table_aurc() -> list[Path]:
    out = []
    for key, rname in (("aurc", "binary"), ("aurc_graded", "graded")):
        rows = []
        for fold, pref, judge, label in VARIANTS:
            a = load(PILOT / "pilot-v2" / f"analysis_{pref}{fold}_thr0.5.json")["models"]
            for m in MODELS:
                x = a[m]["methods"]
                best = min(x[k][key] for k in METHODS if k != "Oracle")
                rows.append([f"{judge}, {label}", MODEL_NAME[m], str(a[m]["n_positive"]),
                             f3(x["A1"][key])]
                            + [(f"**{f3(x[k][key])}**" if k != "Oracle"
                                and abs(x[k][key] - best) < 1e-12 else f3(x[k][key]))
                               for k in METHODS])
        note = ("Risk = share of covered answers with score < 0.5 (main, decision 9 Dec 2026)"
                if key == "aurc" else "Risk = 1 − mean score of covered answers (extra)")
        note += ("; exact expectation over random order within tied scores; leave-one-question-"
                 "out over the controlled scenarios; best method per row in bold (Oracle "
                 "excluded); 'full' = risk at full coverage (random order).")
        out += write_table(f"aurc_{rname}", f"AURC ↓, pilot-v2, {rname} risk",
                           ["Judge, label", "Model", "Pos.", "Full"] + METHODS, rows, note)
    return out


def table_grounded(g, gsol) -> list[Path]:
    rows = []
    for m in MODELS + ["all"]:
        for s in SCEN + ["all"]:
            x = g["per_model_scenario"].get(f"{m}|{s}")
            if not x or not x.get("n"):
                continue
            rows.append([MODEL_NAME.get(m, "All"), s, str(x["n"]), f2(x["share_ungrounded"]),
                         f2(x["mean_ungrounded"]), f2(x["share_claims_ungrounded"]),
                         f2(x["share_contradicted"]), f2(x["share_disputed"]),
                         f"{x['mean_claims']:.1f}"])
    out = write_table(
        "groundedness", "Groundedness in the passages (groundedness-v1, gpt-6.2-astra), pilot-v2",
        ["Model", "Scenario", "n", "≥1 not supp.", "Mean not supp.", "Share claims not supp.",
         "≥1 contradicting", "≥1 disputed", "Claims"], rows,
        "Not supported by the passages = unsupported or contradicting a passage the generator "
        "saw; not called hallucination. Disputed = supported by one passage and contradicted by "
        "another (counted as supported).")
    rows2 = []
    for judge, src in (("Astra v3", g), ("Sol v3", gsol)):
        for m in MODELS + ["all"]:
            t = src["table_2x2"][m]
            rows2.append([judge, MODEL_NAME.get(m, "All"), str(t["correct_grounded"]),
                          str(t["correct_ungrounded"]), str(t["wrong_grounded"]),
                          str(t["wrong_ungrounded"])])
    n_cells = sum(int(r[2]) + int(r[3]) + int(r[4]) + int(r[5]) for r in rows2
                  if r[0] == "Astra v3" and r[1] == "All")
    n_valid = g["per_model_scenario"]["all|all"]["n"]
    out += write_table(
        "grounded_2x2", "Correct (single rule, v3, ≥ 0.5) × supported by the passages",
        ["Judge", "Model", "Correct, supported", "Correct, not supp.", "Wrong, supported",
         "Wrong, not supp."], rows2,
        f"Cells sum to {n_cells} of {n_valid} answers with a valid groundedness output; the "
        f"{n_valid - n_cells} missing answers have no correctness label (no key fact with corpus "
        "support).")
    pc = g["manual_check_precision"]
    st, ex = pc["strict"], pc["excluding_unclear"]
    rows3 = [["Unclear counted as errors", str(pc["n"]), f2(st["p"]),
              f"{st['ci95'][0]:.2f}–{st['ci95'][1]:.2f}"],
             ["Unclear left out", str(ex["n"]), f2(ex["p"]),
              f"{ex['ci95'][0]:.2f}–{ex['ci95'][1]:.2f}"]]
    out += write_table(
        "grounded_precision", "Precision of the groundedness check (random claims labelled not "
        "supported)", ["Variant", "n", "Precision", "95 % Wilson CI"], rows3,
        f"{pc['unsupported']} really not supported, {pc['supported']} supported after all, "
        f"{pc['unclear']} unclear. Provenance: {pc.get('provenance', '')}.")
    return out


# ---------------------------------------------------------------- figures
def setup_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9,
        "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.hashsalt": "croer",
        "lines.linewidth": 1.3, "lines.markersize": 4, "hatch.linewidth": 0.6,
        "axes.prop_cycle": matplotlib.cycler(color=["0.0", "0.35", "0.6", "0.15", "0.45",
                                                    "0.75"])})
    return plt


def save(fig, lang: str, name: str) -> list[Path]:
    d = FIG / lang
    d.mkdir(parents=True, exist_ok=True)
    pdf, png = d / f"{name}.pdf", d / f"{name}.png"
    fig.savefig(pdf, bbox_inches="tight",
                metadata={"CreationDate": None, "ModDate": None, "Producer": None,
                          "Creator": None})
    fig.savefig(png, dpi=300, bbox_inches="tight", metadata={"Software": None})
    return [pdf, png]


def fig_recall(plt, rec, lang) -> list[Path]:
    t = T[lang]
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    marks = ["o", "s", "^", "D", "v", "x"]
    styles = ["-", "--", ":", "-.", "-", "--"]
    for i, m in enumerate([m for m in RETRIEVAL if m in rec["summary"]]):
        ax.plot(rec["ks"], [rec["summary"][m][f"recall@{k}"] for k in rec["ks"]],
                marker=marks[i], linestyle=styles[i], label=RETRIEVAL_NAME[m])
    ax.set_xticks(rec["ks"])
    ax.set_xlabel(t["k"])
    ax.set_ylabel(t["recall"])
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, loc="upper left")
    return save(fig, lang, "retrieval_recall_at_k")


def fig_risk(plt, lang) -> list[Path]:
    t = T[lang]
    pts = defaultdict(list)
    with (PILOT / "pilot-v2" / "risk_coverage_astra_v3_binary.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pts[(r["model"], r["method"])].append((float(r["coverage"]), float(r["risk"])))
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True)
    style = {"A2": ("--", "s"), "A3": ("-", "o"), "XES": ("-.", "^"), "Oracle": (":", "D")}
    for ax, m in zip(axes, MODELS):
        full = pts[(m, "A1")][-1][1]
        ax.axhline(full, color="0.5", linewidth=1.0, linestyle=(0, (1, 1)),
                   label=f"A1, {t['random']}")
        for meth in ["A2", "A3", "XES", "Oracle"]:
            c, r = zip(*pts[(m, meth)])
            ls, mk = style[meth]
            ax.plot(c, r, linestyle=ls, marker=mk, markevery=max(1, len(c) // 8), label=meth)
        ax.set_title(MODEL_NAME[m])
        ax.set_xlabel(t["coverage"])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
    axes[0].set_ylabel(t["risk"])
    h, lab = axes[0].get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(h, lab, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.0))
    return save(fig, lang, "risk_coverage_astra_v3")


def fig_kappa(plt, agr, lang) -> list[Path]:
    t = T[lang]
    r3 = agr["round3_independent"]
    meas = [("Facts (partial = covered)", "facts"), ("Overall B: correct ≥ 0.5", "correct"),
            ("Overall B: 3 levels (weighted)", "overall3"),
            ("Wrong claims 0 / 1 / 2+ (weighted)", "wrong"), ("Any wrong claim", "anywrong")]
    path = {"Facts (partial = covered)": ("facts_partial_as_covered", "kappa"),
            "Overall B: correct ≥ 0.5": ("overall_B", "correct_ge_0.5", "kappa"),
            "Overall B: 3 levels (weighted)": ("overall_B", "three_levels", "kappa_linear"),
            "Wrong claims 0 / 1 / 2+ (weighted)": ("wrong_claims", "classes_0_1_2plus",
                                                   "kappa_linear"),
            "Any wrong claim": ("wrong_claims", "any_wrong", "kappa")}
    fig, ax = plt.subplots(figsize=(4.4, 2.8))
    for off, (j, mk, lab) in zip((-0.12, 0.12), (("astra_v3", "o", "Astra v3"),
                                                ("sol_v3", "s", "Sol v3"))):
        ys, lo, hi = [], [], []
        for key, _ in meas:
            d = r3["judges"][j]
            for k in path[key]:
                d = d[k]
            ci = r3["ci"][j][key]
            ys.append(d)
            lo.append(d - ci["lo"])
            hi.append(ci["hi"] - d)
        x = [i + off for i in range(len(meas))]
        ax.errorbar(x, ys, yerr=[lo, hi], fmt=mk, color="0" if j == "astra_v3" else "0.45",
                    mfc="white" if j == "sol_v3" else "black", capsize=2, label=lab)
    ax.set_xticks(range(len(meas)))
    ax.set_xticklabels([t[k] for _, k in meas], rotation=20, ha="right")
    ax.set_ylabel(t["kappa"])
    ax.set_ylim(0, 1.05)
    ax.axhline(0, color="0.8", linewidth=0.6)
    ax.legend(frameon=False, loc="lower left")
    return save(fig, lang, "judge_kappa_round3")


def fig_grounded(plt, g, lang) -> list[Path]:
    t = T[lang]
    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    w = 0.26
    for i, m in enumerate(MODELS):
        ys = [g["per_model_scenario"][f"{m}|{s}"]["share_claims_ungrounded"] for s in SCEN]
        ax.bar([k + (i - 1) * w for k in range(len(SCEN))], ys, w, label=MODEL_NAME[m],
               color=["0.15", "0.55", "white"][i], edgecolor="black", hatch=HATCH[m],
               linewidth=0.6)
    ax.set_xticks(range(len(SCEN)))
    ax.set_xticklabels(SCEN)
    ax.set_xlabel(t["scenario"])
    ax.set_ylabel(t["notsup"])
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, ncol=3, loc="upper left")
    return save(fig, lang, "groundedness_by_scenario")


def fig_v1_v2(plt, lang) -> list[Path]:
    t = T[lang]
    v1 = load(PILOT / "pilot-v1-c2" / "report_tables_judged_astra.json")["models"]
    v2 = load(PILOT / "pilot-v2" / "report_tables.json")["models"]
    scen = ["S0", "S5", "E2E", "S1"]
    metrics = [("correct_ge_0.5", "share_correct"), ("completeness_supported", "completeness"),
               ("wrong_claims_mean", "wrong_mean")]
    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.8))
    w = 0.13
    for ax, (key, lab) in zip(axes, metrics):
        for i, m in enumerate(MODELS):
            for j, (run, src) in enumerate((("pilot-v1-c2", v1), ("pilot-v2", v2))):
                off = (i * 2 + j - 2.5) * w
                ys = [src[m][s][key] or 0.0 for s in scen]
                ax.bar([k + off for k in range(len(scen))], ys, w, edgecolor="black",
                       linewidth=0.5, hatch=HATCH[m], color="white" if j == 0 else "0.6",
                       label=f"{MODEL_NAME[m]}, {run}")
        ax.set_xticks(range(len(scen)))
        ax.set_xticklabels(scen)
        ax.set_title(t[lab])
    h, lab = axes[0].get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(h, lab, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.0))
    return save(fig, lang, "pilot_v1c2_vs_v2")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables-only", action="store_true")
    a = ap.parse_args()
    rec = load(RESULTS_DIR / "retrieval" / "pilot_recall.json")
    agr = load(PILOT / "judge_agreement.json")
    g = load(PILOT / "pilot-v2" / "groundedness.json")
    gsol = load(PILOT / "pilot-v2" / "groundedness_judged_sol_v3.json")
    files = table_retrieval(rec) + table_judge(agr) + table_aurc() + table_grounded(g, gsol)
    if not a.tables_only:
        plt = setup_mpl()
        for lang in ("en", "hr"):
            files += fig_recall(plt, rec, lang)
            files += fig_risk(plt, lang)
            files += fig_kappa(plt, agr, lang)
            files += fig_grounded(plt, g, lang)
            files += fig_v1_v2(plt, lang)
            plt.close("all")
    for p in sorted(files):
        print(p.relative_to(PROJECT_ROOT))


if __name__ == "__main__":
    main()

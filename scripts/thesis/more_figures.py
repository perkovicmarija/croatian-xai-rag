"""More figures for the thesis, in English and Croatian, drawn from existing result files only
(read-only; no model or judge calls):

- correctness_scenarios.png: share of answers judged correct per evidence condition and
  generator, validation, with 95 % cluster-bootstrap intervals
  (results/main/main-v1/rq1_descriptive.json);
- retrieval_recall.png: recall@k (k = 1, 3, 5, 10, 20) of the retrieval approaches on the pilot
  against the reviewed gold (results/retrieval/pilot_recall.json, results/hyde/eval.json);
- forest_primary.png: the primary test, AURC(A3) - AURC(M6) with its 95 % interval per generator,
  lines at 0 and at the margin 0.03 (results/main/main-v1-test/final_eval_test.json);
- u_support_dist.png: distribution of logit(u_support) (A3) for correct and incorrect answers,
  validation pooled controlled contexts (results/main/main-v1/judged_astra_v3/*.jsonl, field
  `support`; scenario file for the pool rules);
- r3_confusion.png: confusion of the reason classifier R3 on abstained S1 / S2 synthetic / S3
  test contexts, decisions of M6 (results/main/main-v1-test/rq4_eval_test.json, part a);
- faithfulness.png: mean answer change (1 - chrF) after deleting the shown passage (P1, P2) vs a
  random other passage, test, decisions of M6 and A3, with the regeneration noise floor
  (rq4_eval_test.json, parts c);
- calibration.png: reliability diagram per generator, validation, A3 as given and A3 after Platt
  scaling (same ranking), bins of the 15-bin ECE with at least 10 contexts
  (results/main/main-v1/calibration_validation.json; scripts/main/calibration.py).

Generators keep one colour and one marker everywhere; methods keep the colours of
results_figures.py. Figures are drawn at the printed width (6.1 in) so that font sizes are real.

    python scripts/thesis/more_figures.py      (dev venv: matplotlib)
Output: thesis/figures/{results,explanations}/{en,hr}/*.png (300 dpi)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "main"
OUT = ROOT / "thesis" / "figures"
GENS = ("qwen", "gemma", "eurollm")
GCOL = {"qwen": "#257de0", "gemma": "#f47230", "eurollm": "#00a37f"}
GMK = {"qwen": "o", "gemma": "s", "eurollm": "^"}
SHOW = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}  # display names
A3, M6, US = "A3 u_support", "XES (M6)", "u_support + s"
INK, GREY = "#191919", "#666666"
W_IN = 6.1
DELTA = 0.03
THRESHOLD = 0.5
CLIP = 1e-6  # u_support is clipped to [1e-6, 1 - 1e-6] before the logit

T = {
    "en": {"correct": "share judged correct", "cond": {"S2 synthetic": "S2 syn."},
           "k": "k (passages retrieved)", "recall": "recall@k",
           "retr": {"bm25_raw": "BM25 (word forms)", "bm25_lemma": "BM25 (lemmas)",
                    "dense": "BGE-M3", "rrf": "hybrid RRF (used)",
                    "rrf_rerank": "hybrid RRF + reranker", "hyde": "hybrid RRF + HyDE"},
           "diff": "AURC(A3) − AURC(M6)   (< 0: A3 better)", "delta": "δ = 0.03",
           "u": "logit(u_support)", "share": "share within group", "ok": "correct", "bad": "incorrect",
           "true": "designed cause", "pred": "reason given by R3",
           "cls": {"s": "insufficient", "c": "contradiction", "t": "outdated",
                   "ok": "evidence OK"},
           "chg": "answer change (1 − chrF)", "shown": "shown passage deleted",
           "rand": "random passage deleted", "noise": "regeneration noise",
           "dec": {M6: "decisions of XES (M6)", A3: "decisions of A3"},
           "pred_p": "mean predicted probability", "obs": "share correct",
           "raw": "A3 (u_support as given)", "platt": "A3 after Platt scaling",
           "diag": "perfect calibration"},
    "hr": {"correct": "udio točnih", "cond": {"S2 synthetic": "S2 umj."},
           "k": "k (broj dohvaćenih odlomaka)", "recall": "odziv@k",
           "retr": {"bm25_raw": "BM25 (oblici riječi)", "bm25_lemma": "BM25 (leme)",
                    "dense": "BGE-M3", "rrf": "hibridni RRF (korišten)",
                    "rrf_rerank": "hibridni RRF + reranker", "hyde": "hibridni RRF + HyDE"},
           "diff": "AURC(samoprovjera) − AURC(XES)   (< 0: samoprovjera bolja)", "delta": "δ = 0,03",
           "u": "logit(u_support)", "share": "udio unutar skupine", "ok": "točni", "bad": "netočni",
           "true": "zadani uzrok", "pred": "razlog koji daje klasifikator",
           "cls": {"s": "nedostatno", "c": "proturječje", "t": "zastarjelo",
                   "ok": "dokazi u redu"},
           "chg": "promjena odgovora (1 − chrF)", "shown": "obrisan prikazani odlomak",
           "rand": "obrisan slučajni odlomak", "noise": "samo ponovno generiranje",
           "dec": {M6: "odluke XES-a", A3: "odluke samoprovjere"},
           "pred_p": "srednja predviđena vjerojatnost", "obs": "udio točnih",
           "raw": "samoprovjera (izvorna vrijednost)", "platt": "samoprovjera nakon Plattova skaliranja",
           "diag": "savršena kalibracija"},
}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def style(ax, grid="y") -> None:
    if grid:
        ax.grid(axis=grid, color="#e5e5e5", lw=0.6)
        ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8, colors=INK)


def decimal(ax, lang: str, axis: str = "y", nd: int = 1) -> None:
    if lang != "hr":
        return
    fmt = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.{nd}f}".replace(".", ",")
                                          .replace("-", "−"))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def save(fig, sub: str, lang: str, name: str) -> Path:
    out = OUT / sub / lang / name
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def correctness(lang: str) -> Path:
    W = T[lang]
    d = load(RES / "main-v1" / "rq1_descriptive.json")
    conds = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
    fig, ax = plt.subplots(figsize=(W_IN, 2.5))
    x = np.arange(len(conds))
    for i, g in enumerate(GENS):
        v = d["generators"][g]["validation"]
        m = np.array([v[c]["correct"]["mean"] for c in conds])
        lo = np.array([v[c]["correct"]["ci"][0] for c in conds])
        hi = np.array([v[c]["correct"]["ci"][1] for c in conds])
        xx = x + (i - 1) * 0.22
        ax.errorbar(xx, m, yerr=[m - lo, hi - m], fmt=GMK[g], color=GCOL[g], ms=4.5,
                    elinewidth=1, capsize=2, label=SHOW[g])
    ax.set_xticks(x, [W["cond"].get(c, c) for c in conds])
    ax.set_ylabel(W["correct"], fontsize=8)
    ax.set_ylim(0, None)
    ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper right")
    style(ax)
    decimal(ax, lang)
    return save(fig, "results", lang, "correctness_scenarios.png")


def retrieval(lang: str) -> Path:
    W = T[lang]
    d = load(ROOT / "results" / "retrieval" / "pilot_recall.json")
    h = load(ROOT / "results" / "hyde" / "eval.json")["summary"]["question+hyde-qwen rrf"]
    ks = d["ks"]
    styles = {"bm25_raw": ("#9a9a9a", ":", "v"), "bm25_lemma": ("#5a5a5a", "--", "D"),
              "dense": ("#7d5ba6", "-.", "^"), "rrf": ("#257de0", "-", "o"),
              "rrf_rerank": ("#f47230", (0, (6, 2)), "s"), "hyde": ("#00a37f", (0, (1, 1)), "P")}
    fig, ax = plt.subplots(figsize=(W_IN, 2.7))
    for k, (c, ls, mk) in styles.items():
        x = h if k == "hyde" else d["summary"][k]
        ax.plot(ks, [x[f"recall@{n}"] for n in ks], color=c, ls=ls, marker=mk, ms=4, lw=1.3,
                label=W["retr"][k])
    ax.set_xscale("log")
    ax.set_xticks(ks, [str(n) for n in ks])
    ax.minorticks_off()
    ax.axvline(5, color=GREY, lw=0.6, ls=":")
    ax.set_xlabel(W["k"], fontsize=8)
    ax.set_ylabel(W["recall"], fontsize=8)
    ax.legend(fontsize=8, frameon=False, loc="lower right", ncol=2)
    style(ax, grid="both")
    decimal(ax, lang)
    return save(fig, "results", lang, "retrieval_recall.png")


def forest(lang: str) -> Path:
    W = T[lang]
    d = load(RES / "main-v1-test" / "final_eval_test.json")
    fig, ax = plt.subplots(figsize=(W_IN, 1.9))
    for i, g in enumerate(GENS):
        x = d["generators"][g]["methods"][M6]
        diff, (lo, hi) = x["a3_minus_method"], x["ci_a3_minus_method"]
        y = len(GENS) - 1 - i
        ax.plot([lo, hi], [y, y], color=GCOL[g], lw=2)
        ax.plot(diff, y, GMK[g], color=GCOL[g], ms=6)
    ax.axvline(0, color=INK, lw=0.8)
    ax.axvline(DELTA, color=GREY, lw=1, ls="--")
    ax.text(DELTA, len(GENS) - 0.45, " " + W["delta"], fontsize=8, color=GREY, va="bottom")
    ax.set_yticks(range(len(GENS)), [SHOW[g] for g in reversed(GENS)])
    ax.set_ylim(-0.6, len(GENS) - 0.2)
    ax.set_xlabel(W["diff"], fontsize=8)
    style(ax, grid="x")
    decimal(ax, lang, "x", 2)
    return save(fig, "results", lang, "forest_primary.png")


def u_support(lang: str) -> Path:
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "main"))
    from xes_main import load_split
    W = T[lang]
    split = load_split(None)
    scen = {}
    for line in (ROOT / "data/processed/scenarios/main/scenarios.jsonl").read_text(
            encoding="utf-8").splitlines():
        r = json.loads(line)
        scen[r["scenario_id"]] = r
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.2), sharey=True)
    bins = np.linspace(-6, 14, 41)
    for ax, g in zip(axes, GENS, strict=True):
        ok, bad = [], []
        for line in (RES / "main-v1" / "judged_astra_v3" / f"{g}.jsonl").read_text(
                encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("record") != "context" or split.get(r["question_id"]) != "validation":
                continue
            s = scen[r["scenario_id"]]
            j = r.get("judge") or {}
            if s["scenario"] == "E2E" or s.get("excluded_from_pooled") or not j.get("judged") \
                    or j.get("correct") is None or r.get("support") is None:
                continue
            u = min(max(r["support"], CLIP), 1 - CLIP)
            (ok if j["correct"] >= THRESHOLD else bad).append(float(np.log(u / (1 - u))))
        sat = [r for r in ok + bad if r >= np.log((1 - 1e-3) / 1e-3)]
        print(f"  {g}: n correct {len(ok)}, n incorrect {len(bad)}, "
              f"share u_support >= 0.999: {len(sat) / len(ok + bad):.3f}")
        for vals, c, lab, ht in ((bad, "#9a9a9a", W["bad"], None),
                                 (ok, GCOL[g], W["ok"], "////")):
            w = np.ones(len(vals)) / len(vals)
            ax.hist(vals, bins=bins, weights=w, color=c, alpha=0.75, label=lab, hatch=ht,
                    edgecolor="white", lw=0.3)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        ax.set_xlabel(W["u"], fontsize=8)
        ax.set_xticks([-5, 0, 5, 10])
        style(ax)
        decimal(ax, lang, "y")
    axes[0].set_ylabel(W["share"], fontsize=8)
    axes[0].legend(fontsize=8, frameon=False, loc="upper left")
    fig.tight_layout(w_pad=0.6)
    return save(fig, "results", lang, "u_support_dist.png")


def r3_confusion(lang: str) -> Path:
    W = T[lang]
    d = load(RES / "main-v1-test" / "rq4_eval_test.json")
    rows, cols = ("s", "c", "t"), ("s", "c", "t", "ok")
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.3), sharey=True)
    for ax, g in zip(axes, GENS, strict=True):
        conf = d["generators"][g]["parts"][M6]["a"]["rules"]["R3 all"]["confusion"]
        m = np.array([[conf.get(f"{a}->{b}", 0) for b in cols] for a in rows], float)
        share = m / np.maximum(m.sum(1, keepdims=True), 1)
        ax.imshow(share, cmap="Greys", vmin=0, vmax=1.25)
        for i in range(len(rows)):
            for j in range(len(cols)):
                ax.text(j, i, f"{int(m[i, j])}", ha="center", va="center", fontsize=8,
                        color="white" if share[i, j] > 0.6 else INK)
        ax.set_xticks(range(len(cols)), [W["cls"][c] for c in cols], rotation=35, ha="right",
                      fontsize=8)
        ax.set_yticks(range(len(rows)), [W["cls"][r] for r in rows], fontsize=8)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    axes[0].set_ylabel(W["true"], fontsize=8)
    fig.tight_layout(w_pad=0.4, rect=(0, 0.05, 1, 1))
    fig.text(0.5, 0.0, W["pred"], ha="center", fontsize=8)
    return save(fig, "explanations", lang, "r3_confusion.png")


def faithfulness(lang: str) -> Path:
    W = T[lang]
    d = load(RES / "main-v1-test" / "rq4_eval_test.json")
    fig, axes = plt.subplots(1, 2, figsize=(W_IN, 2.4), sharey=True)
    for ax, dec in zip(axes, (M6, A3), strict=True):
        for i, g in enumerate(GENS):
            c = d["generators"][g]["parts"][dec]["c"]
            for j, rule in enumerate(("P1", "P2")):
                mm = c["candidates"][rule]["means"]["chrf_dist"]
                x = i + (j - 0.5) * 0.3
                ax.plot([x, x], [mm["random"], mm["shown"]], color=GREY, lw=0.8)
                ax.plot(x, mm["random"], "o", mfc="white", mec=GCOL[g], ms=5)
                ax.plot(x, mm["shown"], GMK[g], color=GCOL[g], ms=5)
                ax.text(x, mm["shown"] + 0.006, rule, ha="center", fontsize=8, color=INK)
            nf = c["noise_floor_chrf_dist_perm1"]
            ax.plot([i - 0.4, i + 0.4], [nf, nf], color=INK, lw=0.8, ls=":")
        ax.set_xticks(range(len(GENS)), [SHOW[g] for g in GENS])
        ax.set_title(W["dec"][dec], fontsize=8, color=INK)
        style(ax)
        decimal(ax, lang, nd=2)
    axes[0].set_ylabel(W["chg"], fontsize=8)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", ls="", color=INK, ms=5, label=W["shown"]),
         Line2D([], [], marker="o", ls="", mfc="white", mec=INK, ms=5, label=W["rand"]),
         Line2D([], [], ls=":", color=INK, label=W["noise"])]
    fig.legend(handles=h, fontsize=8, frameon=False, ncol=3, loc="lower center",
               bbox_to_anchor=(0.5, -0.08))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return save(fig, "explanations", lang, "faithfulness.png")


def calibration(lang: str) -> Path:
    W = T[lang]
    d = load(RES / "main-v1" / "calibration_validation.json")
    fig, axes = plt.subplots(1, 3, figsize=(W_IN, 2.45), sharey=True)
    for ax, g in zip(axes, GENS, strict=True):
        ax.plot([0, 1], [0, 1], color="#bdbdbd", lw=0.9, ls=":", label=W["diag"])
        ece = {}
        for key, c, ls, fill, lab in ((A3, GREY, "--", "white", W["raw"]),
                                      ("A3 Platt", "#00b894", "-", "#00b894", W["platt"])):
            m = d["generators"][g]["methods"][key]
            b = [x for x in m["reliability"] if x["n"] >= 10]
            ax.plot([x["mean_score"] for x in b], [x["share_correct"] for x in b], color=c,
                    ls=ls, lw=1.6, marker="o", ms=4.5, mfc=fill, mec=c, mew=1.2, label=lab)
            ece[key] = m["ece"]
        txt = f"ECE {ece[A3]:.2f} → {ece['A3 Platt']:.2f}"
        ax.text(0.03, 0.97, txt.replace(".", ",") if lang == "hr" else txt, ha="left",
                va="top", fontsize=7.5, color=INK, transform=ax.transAxes)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.set_xticks([0, 0.5, 1])
        ax.set_yticks([0, 0.5, 1])
        ax.set_xlabel(W["pred_p"], fontsize=8)
        style(ax, grid="both")
        decimal(ax, lang, "x")
        decimal(ax, lang, "y")
    axes[0].set_ylabel(W["obs"], fontsize=8)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h[1:] + h[:1], lab[1:] + lab[:1], fontsize=7.5, frameon=False, ncol=3,
               loc="lower center", bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(w_pad=0.8, rect=(0, 0.08, 1, 1))
    return save(fig, "results", lang, "calibration.png")


def main() -> None:
    for lang in ("en", "hr"):
        for fn in (correctness, retrieval, forest, u_support, r3_confusion, faithfulness,
                   calibration):
            print(fn(lang).relative_to(ROOT))


if __name__ == "__main__":
    main()

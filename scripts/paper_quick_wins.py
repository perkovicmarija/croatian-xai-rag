"""Quick additions for the journal paper, from STORED results only (no model or judge call).

Exploratory and post hoc; the measures were fixed before running (docs/decisions.md, 24 Dec
2026). Frozen models and thresholds are applied as stored: nothing is refitted or tuned. Default
split: validation. The test split needs --confirm-test and the valid final-test lock, as
scripts/main/sensitivity_strict.py.

Pool, label and scores are those of the thesis (scripts/main/final_test_eval.py): the controlled
contexts S0-S5 of the split (E2E, document-error cases and unjudged items left out), the label of
record (judge score >= 0.5) and the frozen A3 (u_support), XES (M6) and u_support + s, scored by
score_frozen. Honest refusal: the judge's verdict field `suzdrzavanje` = true ("the system does
not actually answer: it says it does not know or has no information"), the reading used in the
thesis error analysis. Every result is checked against the stored evaluation first; a mismatch
stops the script.

--only risk           damage-weighted risk (item 1)
  (a) binary AURC: croer.evaluation.selective.aurc, equal to final_eval_<split>.json;
  (b) harm-weighted selective risk: among the shown answers a correct one costs 0, an incorrect
      honest refusal lambda, any other incorrect answer 1. It is computed by the same
      risk_coverage/aurc with the graded label 1 - cost, so ties are handled as in the thesis.
      lambda = 1 is the binary AURC; lambda = 0 means a refusal does no harm.
      Expected cost per question, with explicit costs: shown correct 0, shown incorrect
      --w-fp, shown incorrect refusal --w-ref, withheld correct --w-fn, withheld incorrect
      --w-abs. Reported at the frozen tau, for always answering and always abstaining, and at
      the best coverage in hindsight (an oracle threshold, not an operating point);
  (c) oracle: perfect ranking under each cost (AURC), perfect selector (per context the cheaper
      of showing and withholding), and an oracle router over the three generators (share of
      contexts in which at least one generator is correct).
  Sensitivity grid: lambda x w_abs / w_fp, with w_fn = w_abs and w_ref = lambda * w_fp.
  95 % cluster-bootstrap intervals over questions for [method] - A3 on the resamples of
  final_test_eval.cluster_boot (seeds [42, generator, method], 10,000 replicates): AURC binary,
  which must equal the stored interval, AURC at --lam, and the expected cost at tau.
  Figures: risk_coverage_comparison.{png,pdf} and, for validation, reliability_before_after.{png,
  pdf} from results/main/main-v1/calibration_validation.json (scripts/main/calibration.py; on
  test the reliability diagram comes from --only aggregate).
--only collinearity   Pearson (median-imputed) and Spearman correlations and VIF of the XES (M6)
  signals on its fit pool (labelled train contexts, E2E included), with the functions of
  scripts/main/m6_coefficients.py; must equal m6_coefficients.json. Heatmap and VIF panel.
--only aggregate      per scenario group and per tertile of context length (characters of the
  passages) and answer length (characters of the answer): n, positive rate, refusal shares, AURC
  (binary and at --lam), coverage and risk at tau. No tests. Also the calibration differences
  (ECE and Brier of A3 and XES (M6) minus those of Platt-scaled A3; paired cluster bootstrap,
  seed [42, generator, 9000]), with the functions of scripts/main/calibration.py and the Platt
  parameters of its training fit (refitted and checked against calibration_validation.json). On
  validation the point values must equal calibration_validation.json. On test (post hoc) there
  is nothing stored to check against: each method's own ECE and Brier get intervals too, and the
  reliability diagram is reliability_before_after_test.{png,pdf}.
--only card           dataset card draft from thesis/tables/data/data_stats.json
  (scripts/thesis/data_tables.py) and docs/data_sources.md. No licence term is assumed.
With --split test, "all" runs risk and aggregate only: collinearity (training pool) and the card
do not depend on the split. Test outputs carry the suffix _test.

    PYTHONPATH=src python scripts/paper_quick_wins.py [--only risk] [--n-boot 10000]
    qsub scripts/supek/paper_quick_wins.pbs              (full run on a CPU node)
    qsub -v QW_ARGS="--split test --confirm-test" scripts/supek/paper_quick_wins.pbs
Output: reports/quick_wins/*.{csv,json,md}, figures/*.{png,pdf}; both folders are git-ignored
(unpublished results; the repository is public).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import platform
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "main"))
sys.path.insert(0, str(ROOT / "scripts" / "pilot"))
from analyze import EMB_DEFAULT, relevance_fn
from calibration import brier, ece, logit, platt_fit, prob, reliability
from final_test_eval import (
    A3,
    GENERATORS,
    N_BOOT,
    SCENARIO_GROUPS,
    SEED,
    XES_COMPACT,
    XES_FULL,
    check_lock,
    method_idx,
    prereg_section,
    scenario_group,
    score_frozen,
)
from m6_coefficients import spearman, vif
from xes_ablation import GROUPS
from xes_main import THRESHOLD, load_split, rows_for

from croer.evaluation.selective import aurc, risk_coverage
from croer.paths import PROCESSED_DIR, RESULTS_DIR, SPLITS_DIR
from croer.provenance import git_hash

RUN_VAL = RESULTS_DIR / "main" / "main-v1"
RUN_TEST = RESULTS_DIR / "main" / "main-v1-test"
JUDGED = "judged_astra_v3"
FROZEN = RUN_VAL / f"xes_frozen_{JUDGED}"
DATA_STATS = ROOT / "thesis" / "tables" / "data" / "data_stats.json"
METHODS = (A3, XES_FULL, XES_COMPACT)
KEY = {A3: "a3", XES_FULL: "xes", XES_COMPACT: "xes_compact"}
NAME = {A3: "A3 (self-check)", XES_FULL: "XES (M6)", XES_COMPACT: "u_support + s"}
SHOW = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}
CAL_SEED = 9000  # third element of the calibration bootstrap seed [42, generator, 9000]
# colours of the thesis figures (scripts/thesis/results_figures.py, more_figures.py)
COL = {XES_FULL: "#257de0", A3: "#00b894", XES_COMPACT: "#f47230"}
GCOL = {"qwen": "#257de0", "gemma": "#f47230", "eurollm": "#00a37f"}
INK, GREY = "#191919", "#666666"
# diverging pair of the dataviz palette: blue and red arms, neutral grey midpoint
DIVERGING = ["#0f4a96", "#338ced", "#b6d5f8", "#efefef", "#f7b6b6", "#ec4647", "#9e1f20"]
INPUTS: set[Path] = set()


# ------------------------------------------------------------------ helpers


def read_jsonl(p: Path) -> list[dict]:
    INPUTS.add(p)
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def read_json(p: Path):
    INPUTS.add(p)
    return json.loads(p.read_text(encoding="utf-8"))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(p: Path, rows: list[dict]) -> Path:
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else round(v, 6) if isinstance(v, float) else v)
                        for k, v in r.items()})
    return p


def write_json(p: Path, obj) -> Path:
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def shown(p: Path) -> str:
    """Path relative to the repository when inside it, absolute otherwise."""
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def harm_cost(y: np.ndarray, refusal: np.ndarray, lam: float) -> np.ndarray:
    """Cost of SHOWING an answer in the harm-weighted selective risk: correct 0, incorrect
    honest refusal lam, any other incorrect answer 1 (lam = 1: the binary risk)."""
    return np.where(y == 1.0, 0.0, np.where(refusal, lam, 1.0))


def ec_costs(y: np.ndarray, refusal: np.ndarray, w: dict) -> tuple[np.ndarray, np.ndarray]:
    """Expected-cost view: cost of showing and of withholding each answer."""
    show = np.where(y == 1.0, 0.0, np.where(refusal, w["ref"], w["fp"]))
    hold = np.where(y == 1.0, w["fn"], w["abs"])
    return show, hold


def ec_curve(s: np.ndarray, show: np.ndarray, hold: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Expected cost per context when the k best-scored contexts are shown (k = 0..n), with the
    tie rule of risk_coverage (expectation over the order within equal scores)."""
    n = len(s)
    _, r_show = risk_coverage(s, 1 - show)  # mean cost of showing among the k shown
    _, r_hold = risk_coverage(s, 1 - hold)  # mean cost of withholding among the k shown
    if len(r_show) != n:
        raise SystemExit("non-finite scores: the expected-cost curve needs every context ranked")
    k = np.arange(1, n + 1)
    ec = (k * r_show + hold.sum() - k * r_hold) / n
    return np.concatenate([[0.0], k / n]), np.concatenate([[hold.sum() / n], ec])


def ec_at(s: np.ndarray, tau: float, show: np.ndarray, hold: np.ndarray,
          r: np.ndarray | None = None) -> float:
    """Expected cost per context when the contexts with score >= tau are shown (rows r)."""
    if r is not None:
        s, show, hold = s[r], show[r], hold[r]
    sh = s >= tau
    return float((show[sh].sum() + hold[~sh].sum()) / len(s))


def boot(stats: dict[str, Callable[[np.ndarray], float]], q: np.ndarray,
         rng: np.random.Generator, n_boot: int) -> dict[str, np.ndarray]:
    """Cluster bootstrap over questions with the resampling of final_test_eval.cluster_boot
    (one rng.integers call per replicate), every statistic on the same resamples."""
    qs = np.array(sorted(set(q)))
    idx = [np.where(q == k)[0] for k in qs]
    out = {k: np.empty(n_boot) for k in stats}
    for b in range(n_boot):
        rows = np.concatenate([idx[i] for i in rng.integers(0, len(qs), len(qs))])
        for k, f in stats.items():
            out[k][b] = f(rows)
    return out


def ci(d: np.ndarray) -> tuple[float, float]:
    lo, hi = np.percentile(d, [2.5, 97.5])
    return float(lo), float(hi)


def aurc_diff(s: np.ndarray, ref: np.ndarray, lab: np.ndarray) -> Callable[[np.ndarray], float]:
    return lambda r: aurc(s[r], lab[r]) - aurc(ref[r], lab[r])


def cost_diff(s: np.ndarray, tau: float, ref: np.ndarray, tau_ref: float, show: np.ndarray,
              hold: np.ndarray) -> Callable[[np.ndarray], float]:
    return lambda r: ec_at(s, tau, show, hold, r) - ec_at(ref, tau_ref, show, hold, r)


def cal_diff(fa: Callable, pa: np.ndarray, pb: np.ndarray,
             y: np.ndarray) -> Callable[[np.ndarray], float]:
    return lambda r: fa(pa[r], y[r]) - fa(pb[r], y[r])


def cal_one(fa: Callable, p: np.ndarray, y: np.ndarray) -> Callable[[np.ndarray], float]:
    return lambda r: fa(p[r], y[r])


# ------------------------------------------------------------------ data


class Inputs:
    """Scenarios, split, relevance and the rows of a run, loaded once."""

    def __init__(self, split_name: str):
        self.split_name = split_name
        self.run = RUN_TEST if split_name == "test" else RUN_VAL
        files = [PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl"]
        if split_name == "test":
            files.append(PROCESSED_DIR / "scenarios" / "main_test" / "scenarios.jsonl")
        self.scen = {r["scenario_id"]: r for p in files for r in read_jsonl(p)}
        INPUTS.update([SPLITS_DIR / "splits.json", EMB_DEFAULT / "passages.npy",
                       EMB_DEFAULT / "questions.npy"])
        self.split = load_split(None)
        self.rel = relevance_fn()
        self._rows: dict[tuple[Path, str], tuple[list[dict], dict]] = {}

    def rows(self, run: Path, g: str) -> tuple[list[dict], dict[str, dict]]:
        if (run, g) not in self._rows:
            recs = read_jsonl(run / JUDGED / f"{g}.jsonl")
            ctx = {r["scenario_id"]: r for r in recs if r.get("record") == "context"}
            self._rows[run, g] = (rows_for(recs, self.scen, self.rel), ctx)
        return self._rows[run, g]

    def train_pool(self, g: str) -> list[dict]:
        """The M6 fit pool: labelled train contexts, E2E included (scripts/main/xes_main.py)."""
        rows, _ = self.rows(RUN_VAL, g)
        return [x for x in rows if self.split.get(x["qid"]) == "train"
                and x["correct"] is not None and not x["s"].get("excluded_from_pooled")]


def make_pool(inp: Inputs, g: str) -> dict:
    """Pooled controlled contexts of the split, with scores, label and refusal flag; checked
    against the stored evaluation (final_eval_<split>.json)."""
    rows, ctx = inp.rows(inp.run, g)
    rows = [x for x in rows if inp.split.get(x["qid"]) == inp.split_name
            and x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
            and x["correct"] is not None]
    frozen = read_json(FROZEN / f"{g}.json")["models"]
    sid = [x["s"]["scenario_id"] for x in rows]
    verdict = [((ctx[s].get("judge") or {}).get("verdict") or {}) for s in sid]
    P = {"rows": rows, "frozen": frozen, "sid": np.array(sid),
         "q": np.array([x["qid"] for x in rows]),
         "y": np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in rows]),
         "refusal": np.array([bool(v.get("suzdrzavanje")) for v in verdict]),
         "scores": {m: score_frozen(frozen[m], rows) for m in METHODS},
         "tau": {m: float(frozen[m]["tau"]) for m in METHODS},
         "ctx_chars": np.array([sum(len(p.get("text") or "") for p in x["s"]["passages"])
                                for x in rows], float),
         "ans_chars": np.array([len(ctx[s].get("answer") or "") for s in sid], float),
         "groups": [scenario_group(x) for x in rows]}
    fe = read_json(inp.run / f"final_eval_{inp.split_name}.json")
    st = fe["generators"][g]
    if len(rows) != st["n_pooled"]:
        raise SystemExit(f"{g}: pool {len(rows)} != stored {st['n_pooled']}")
    for m in METHODS:
        if abs(aurc(P["scores"][m], P["y"]) - st["methods"][m]["aurc"]) > 1e-12:
            raise SystemExit(f"{g} {m}: AURC differs from final_eval_{inp.split_name}.json")
    if abs(aurc(P["y"], P["y"]) - st["oracle_aurc"]) > 1e-12:
        raise SystemExit(f"{g}: oracle AURC differs from the stored one")
    P["stored"] = st
    P["stored_boot"] = {"n_boot": fe["n_boot"], "seed": fe["seed"]}
    return P


# ------------------------------------------------------------------ 1. risk


def risk(pools: dict, a, meta: dict, out: Path, fig: Path) -> list[Path]:
    lams = [float(x) for x in a.lambdas.split(",")]
    if 1.0 not in lams:
        lams.append(1.0)
    if a.lam not in lams:
        lams.append(a.lam)
    wdef = {"fp": a.w_fp, "ref": a.w_abs if a.w_ref is None else a.w_ref,
            "fn": a.w_abs if a.w_fn is None else a.w_fn, "abs": a.w_abs}
    aurc_rows, cost_rows, grid_rows, ci_rows, curves = [], [], [], [], {}
    for gi, g in enumerate(GENERATORS):
        P = pools[g]
        y, ref, s = P["y"], P["refusal"], P["scores"]
        base = {"split": a.split, "generator": g, "n": len(y), "n_questions": len(set(P["q"])),
                "positive_rate": float(y.mean()), "refusal_share": float(ref.mean()),
                "incorrect_refusal_share": float(((y == 0) & ref).mean())}
        for lam in sorted(lams):
            lab = 1 - harm_cost(y, ref, lam)
            r = {**base, "lambda": lam, "oracle_aurc": aurc(lab, lab),
                 "random_aurc": float(1 - lab.mean())}
            for m in METHODS:
                r[f"aurc_{KEY[m]}"] = aurc(s[m], lab)
            r["d_xes_minus_a3"] = r["aurc_xes"] - r["aurc_a3"]
            r["d_xes_compact_minus_a3"] = r["aurc_xes_compact"] - r["aurc_a3"]
            aurc_rows.append(r)

        def ec_row(w: dict, P=P) -> dict:
            show, hold = ec_costs(P["y"], P["refusal"], w)
            r = {"w_fp": w["fp"], "w_ref": w["ref"], "w_fn": w["fn"], "w_abs": w["abs"],
                 "cost_always_answer": float(show.mean()),
                 "cost_always_abstain": float(hold.mean()),
                 "cost_oracle_selector": float(np.minimum(show, hold).mean())}
            for m in METHODS:
                cov, ec = ec_curve(P["scores"][m], show, hold)
                i = int(np.argmin(ec))
                r[f"coverage_tau_{KEY[m]}"] = float((P["scores"][m] >= P["tau"][m]).mean())
                r[f"cost_tau_{KEY[m]}"] = ec_at(P["scores"][m], P["tau"][m], show, hold)
                r[f"cost_best_hindsight_{KEY[m]}"] = float(ec[i])
                r[f"coverage_best_hindsight_{KEY[m]}"] = float(cov[i])
            r["d_cost_tau_xes_minus_a3"] = r["cost_tau_xes"] - r["cost_tau_a3"]
            return r

        cost_rows.append({**base, **ec_row(wdef)})
        for lam in [x for x in sorted(lams) if 0 <= x <= 1]:
            lab = 1 - harm_cost(y, ref, lam)
            for ab in (float(x) for x in a.abs_grid.split(",")):
                w = {"fp": a.w_fp, "ref": lam * a.w_fp, "fn": ab * a.w_fp, "abs": ab * a.w_fp}
                grid_rows.append({"split": a.split, "generator": g, "lambda": lam,
                                  "abs_ratio": ab, **{f"aurc_harm_{KEY[m]}": aurc(s[m], lab)
                                                      for m in METHODS}, **ec_row(w)})
        # intervals: same resamples as final_test_eval.cluster_boot
        lab = 1 - harm_cost(y, ref, a.lam)
        show, hold = ec_costs(y, ref, wdef)
        for m in (XES_FULL, XES_COMPACT):
            rng = np.random.default_rng([a.seed, gi, method_idx(m)])
            st = {"aurc_binary": aurc_diff(s[m], s[A3], y),
                  "aurc_harm": aurc_diff(s[m], s[A3], lab),
                  "cost_tau": cost_diff(s[m], P["tau"][m], s[A3], P["tau"][A3], show, hold)}
            d = boot(st, P["q"], rng, a.n_boot)
            every = np.arange(len(y))
            for k, label in (("aurc_binary", "AURC, binary label"),
                             ("aurc_harm", f"AURC, harm-weighted (lambda = {a.lam:g})"),
                             ("cost_tau", ("expected cost per question at the frozen tau "
                                           f"(w_fp {wdef['fp']:g}, w_ref {wdef['ref']:g}, "
                                           f"w_fn {wdef['fn']:g}, w_abs {wdef['abs']:g})"))):
                lo, hi = ci(d[k])
                check = "new"
                if k == "aurc_binary":
                    sb = P["stored_boot"]
                    if a.n_boot == sb["n_boot"] and a.seed == sb["seed"]:
                        want = P["stored"]["methods"][m]["ci_vs_A3"]
                        if not np.allclose([lo, hi], want, rtol=0, atol=1e-12):
                            raise SystemExit(f"{g} {m}: interval {lo, hi} != stored {want}")
                        check = "equals stored final_eval interval"
                    else:
                        check = "not checked (n_boot or seed differs from the stored run)"
                ci_rows.append({"split": a.split, "generator": g,
                                "comparison": f"{NAME[m]} - {NAME[A3]}", "measure": label,
                                "estimate": st[k](every), "ci_lo": lo, "ci_hi": hi,
                                "n_boot": a.n_boot, "seed": f"[{a.seed}, {gi}, {method_idx(m)}]",
                                "check": check})
            print(g, m, "bootstrap done", flush=True)
        curves[g] = {}
        for m in (XES_FULL, A3):
            cov, rb = risk_coverage(s[m], y)
            _, rl = risk_coverage(s[m], lab)
            curves[g][m] = {"coverage": cov, "binary": rb, "harm": rl}
        cov, rb = risk_coverage(y, y)
        _, rl = risk_coverage(lab, lab)
        curves[g]["oracle"] = {"coverage": cov, "binary": rb, "harm": rl}
    # oracle router over the generators, on the contexts all three share
    ys = {g: dict(zip(pools[g]["sid"], pools[g]["y"], strict=True)) for g in GENERATORS}
    common = sorted(set.intersection(*(set(v) for v in ys.values())))
    router = {"split": a.split, "n_common_contexts": len(common),
              **{f"positive_rate_{g}": float(np.mean([ys[g][c] for c in common]))
                 for g in GENERATORS},
              "share_at_least_one_correct": float(np.mean([max(ys[g][c] for g in GENERATORS)
                                                           for c in common])),
              "share_all_correct": float(np.mean([min(ys[g][c] for g in GENERATORS)
                                                  for c in common]))}
    x = sfx(a)
    files = [write_csv(out / f"risk_aurc{x}.csv", aurc_rows),
             write_csv(out / f"expected_cost{x}.csv", cost_rows),
             write_csv(out / f"sensitivity_grid{x}.csv", grid_rows),
             write_csv(out / f"oracle_router{x}.csv", [router]),
             write_csv(out / f"bootstrap_ci_risk{x}.csv", ci_rows),
             write_json(out / f"risk_curves{x}.json",
                        {"meta": meta, "lambda": a.lam,
                         "curves": {g: {k: {kk: np.round(v, 6).tolist() for kk, v in c.items()}
                                        for k, c in cg.items()}
                                    for g, cg in curves.items()}})]
    files += plot_risk(curves, aurc_rows, a, fig / f"risk_coverage_comparison{x}")
    if a.split == "validation":
        d = read_json(RUN_VAL / "calibration_validation.json")["generators"]
        files += plot_reliability(fig / "reliability_before_after",
                                  {g: d[g]["methods"] for g in GENERATORS}, a.split)
    return files


def plt_setup():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 8, "axes.edgecolor": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK, "svg.fonttype": "none",
                         "pdf.fonttype": 42})
    return plt


def style(ax, grid: str = "y") -> None:
    ax.grid(axis=grid, color="#e5e5e5", lw=0.6)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(labelsize=7.5)


def save(fig, stem: Path) -> list[Path]:
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = [stem.with_suffix(".png"), stem.with_suffix(".pdf")]
    fig.savefig(paths[0], dpi=300, facecolor="white")
    fig.savefig(paths[1], facecolor="white")
    return paths


def plot_risk(curves: dict, aurc_rows: list[dict], a, stem: Path) -> list[Path]:
    plt = plt_setup()
    from matplotlib.lines import Line2D

    lam = a.lam
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 5.7), sharex=True,
                             gridspec_kw={"height_ratios": [1.55, 1]})
    get = {(r["generator"], r["lambda"]): r for r in aurc_rows}
    gap_max = max(float(np.max(c[m]["binary"] - c[m]["harm"])) for c in curves.values()
                  for m in (XES_FULL, A3))
    for j, g in enumerate(GENERATORS):
        top, bot = axes[0, j], axes[1, j]
        c = curves[g]
        top.plot(c["oracle"]["coverage"], c["oracle"]["binary"], color=GREY, lw=1.0)
        top.plot(c["oracle"]["coverage"], c["oracle"]["harm"], color=GREY, lw=1.0, ls="--")
        for m in (XES_FULL, A3):
            top.plot(c[m]["coverage"], c[m]["binary"], color=COL[m], lw=1.5)
            top.plot(c[m]["coverage"], c[m]["harm"], color=COL[m], lw=1.5, ls="--")
            bot.plot(c[m]["coverage"], c[m]["binary"] - c[m]["harm"], color=COL[m], lw=1.5)
        rb, rl = get[g, 1.0], get[g, lam]
        lines = [(f"XES  {rb['aurc_xes']:.3f} → {rl['aurc_xes']:.3f}", COL[XES_FULL]),
                 (f"A3  {rb['aurc_a3']:.3f} → {rl['aurc_a3']:.3f}", COL[A3]),
                 (f"oracle  {rb['oracle_aurc']:.3f} → {rl['oracle_aurc']:.3f}", GREY)]
        for i, (t, col) in enumerate(lines):  # AURC above the panel, binary -> harm-weighted
            top.annotate(t, xy=(0.5, 1.0), xycoords="axes fraction",
                         xytext=(0, 3 + 9.5 * (len(lines) - 1 - i)), textcoords="offset points",
                         ha="center", va="bottom", fontsize=7, color=col)
        top.set_title(SHOW[g], fontsize=9, color=INK, pad=34)
        gtxt = "AURC gap  " + "   ".join(
            f"{t} {rb['aurc_' + k] - rl['aurc_' + k]:.3f}" for t, k in (("XES", "xes"),
                                                                       ("A3", "a3")))
        bot.text(0.98, 0.95, gtxt, transform=bot.transAxes, ha="right", va="top", fontsize=7,
                 color=INK, bbox={"fc": "white", "ec": "none", "pad": 0.4})
        top.set_ylim(0, 1.0)
        top.set_xlim(0, 1)
        bot.set_ylim(0, gap_max * 1.3)
        bot.set_xlabel("coverage", fontsize=8)
        style(top)
        style(bot)
        if j:
            top.tick_params(labelleft=False)
            bot.tick_params(labelleft=False)
    axes[0, 0].set_ylabel("selective risk", fontsize=8)
    axes[1, 0].set_ylabel("risk gap", fontsize=8)
    h = [Line2D([], [], color=COL[XES_FULL], lw=1.5, label=NAME[XES_FULL]),
         Line2D([], [], color=INK, lw=1.2, label="binary risk (refusal = error)"),
         Line2D([], [], color=COL[A3], lw=1.5, label=NAME[A3]),
         Line2D([], [], color=INK, lw=1.2, ls="--",
                label=f"harm-weighted risk (refusal costs {lam:g})"),
         Line2D([], [], color=GREY, lw=1.0, label="oracle (perfect ranking)")]
    note = ("Above each panel: AURC, binary → harm-weighted. Risk gap = binary − harm-weighted "
            "risk" + (" = share of shown answers that are incorrect honest refusals."
                      if lam == 0 else ".")
            + f"\n{a.split.capitalize()} split, exploratory (post hoc).")
    fig.text(0.01, 0.006, note, fontsize=6.5, color=GREY, style="italic", va="bottom",
             linespacing=1.4)
    fig.legend(handles=h, loc="lower center", ncol=3, fontsize=7.5, frameon=False,
               bbox_to_anchor=(0.5, 0.06))
    fig.tight_layout(rect=(0, 0.125, 1, 1), h_pad=0.6, w_pad=0.8)
    paths = save(fig, stem)
    plt.close(fig)
    return paths


def plot_reliability(stem: Path, cal: dict, split: str) -> list[Path]:
    """Reliability diagram of A3 before and after Platt scaling. cal[generator][method] holds
    'reliability' (bins of scripts/main/calibration.py) and 'ece'; same bins and n >= 10 rule as
    the thesis figure."""
    plt = plt_setup()
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.05), sharey=True)
    for ax, g in zip(axes, GENERATORS, strict=True):
        ax.plot([0, 1], [0, 1], color="#bdbdbd", lw=0.9, ls=":", label="perfect calibration")
        e = {}
        for key, c, ls, fill, lab in ((A3, GREY, "--", "white", "A3 (u_support as given)"),
                                      ("A3 Platt", COL[A3], "-", COL[A3],
                                       "A3 after Platt scaling")):
            m = cal[g][key]
            b = [x for x in m["reliability"] if x["n"] >= 10]
            ax.plot([x["mean_score"] for x in b], [x["share_correct"] for x in b], color=c,
                    ls=ls, lw=1.5, marker="o", ms=4.2, mfc=fill, mec=c, mew=1.1, label=lab)
            e[key] = m["ece"]
        ax.text(0.03, 0.97, f"ECE {e[A3]:.3f} → {e['A3 Platt']:.3f}", ha="left", va="top",
                fontsize=7.5, color=INK, transform=ax.transAxes)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.set_xticks([0, 0.5, 1])
        ax.set_yticks([0, 0.5, 1])
        ax.set_xlabel("mean score in bin", fontsize=8)
        style(ax, grid="both")
    axes[0].set_ylabel("share correct in bin", fontsize=8)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h[1:] + h[:1], lab[1:] + lab[:1], fontsize=7.5, frameon=False, ncol=3,
               loc="lower center", bbox_to_anchor=(0.5, 0.055))
    where = "Validation split" if split == "validation" else "Test split, post hoc"
    fig.text(0.01, 0.01, f"{where}; bins with n ≥ 10 (15 equal-width bins); Platt "
             "scaling fitted on the training contexts.", fontsize=6.5, color=GREY,
             style="italic", va="bottom")
    fig.tight_layout(w_pad=0.8, rect=(0, 0.2, 1, 0.97))
    paths = save(fig, stem)
    plt.close(fig)
    return paths


# ------------------------------------------------------------------ 2. collinearity


def collinearity(inp: Inputs, a, meta: dict, out: Path, fig: Path) -> list[Path]:
    stored = read_json(RUN_VAL / "m6_coefficients.json")["generators"]
    res, per_signal, pairs = {}, [], []
    group_of = {f: k for k, fs in GROUPS.items() for f in fs}
    for g in GENERATORS:
        m = read_json(FROZEN / f"{g}.json")["models"][XES_FULL]
        feats = m["features"]
        rows = inp.train_pool(g)
        X = np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in feats]
                      for x in rows], float)
        med = np.array(m["impute_median"])
        if not np.allclose(np.nanmedian(X, axis=0), med):
            raise SystemExit(f"{g}: rebuilt pool does not match the M6 fit pool")
        Xi = np.where(np.isnan(X), med, X)
        Pm = np.corrcoef(Xi, rowvar=False)
        Sm = np.array([[spearman(X[:, i], X[:, j]) for j in range(len(feats))]
                       for i in range(len(feats))])
        V = vif(Xi)
        st = stored[g]
        if not (st["features"] == feats and np.allclose(V.round(3), st["vif"], atol=1e-9)
                and np.allclose(Pm.round(4), st["pearson_imputed"], atol=1e-9)
                and np.allclose(Sm.round(4), st["spearman"], atol=1e-9)):
            raise SystemExit(f"{g}: correlations or VIF differ from m6_coefficients.json")
        miss = np.isnan(X).mean(axis=0)
        res[g] = {"n_contexts": len(rows), "n_questions": len({x["qid"] for x in rows}),
                  "features": feats, "vif": V.tolist(), "missing_share": miss.tolist(),
                  "pearson_imputed": Pm.tolist(), "spearman": Sm.tolist()}
        for i, f in enumerate(feats):
            o = [j for j in range(len(feats)) if j != i]
            js = max(o, key=lambda j, i=i, M=Sm: abs(M[i, j]))
            jp = max(o, key=lambda j, i=i, M=Pm: abs(M[i, j]))
            per_signal.append({"generator": g, "signal": f, "group": group_of.get(f, ""),
                               "vif": float(V[i]), "missing_share": float(miss[i]),
                               "max_abs_spearman": float(abs(Sm[i, js])),
                               "spearman_partner": feats[js], "spearman": float(Sm[i, js]),
                               "max_abs_pearson": float(abs(Pm[i, jp])),
                               "pearson_partner": feats[jp], "pearson": float(Pm[i, jp])})
            for j in range(i + 1, len(feats)):
                pairs.append({"generator": g, "signal_a": f, "signal_b": feats[j],
                              "pearson_imputed": float(Pm[i, j]),
                              "spearman": float(Sm[i, j])})
    files = [write_csv(out / "xes_collinearity.csv", per_signal),
             write_csv(out / "xes_correlations_long.csv", pairs),
             write_json(out / "xes_collinearity.json",
                        {"meta": meta, "pool": "labelled train contexts, E2E included (the "
                                                "M6 fit pool); Pearson on median-imputed "
                                                "values, Spearman pairwise complete",
                         "generators": res})]
    files += plot_heatmap(res, fig / "xes_correlation_heatmap")
    return files


def plot_heatmap(res: dict, stem: Path) -> list[Path]:
    """Lower triangles of the Spearman correlations (empty first row and last column dropped)
    for the three generators, and the VIF of every signal as an annotated table."""
    plt = plt_setup()
    from matplotlib.colors import LinearSegmentedColormap, LogNorm

    cmap = LinearSegmentedColormap.from_list("bluegreyred", DIVERGING)
    seq = LinearSegmentedColormap.from_list("blues", ["#f4f8fe", "#b6d5f8", "#6aabf1"])
    feats = res[GENERATORS[0]]["features"]
    n = len(feats)
    cuts = np.cumsum([len(GROUPS[k]) for k in ("r", "s", "c", "t", "a", "u")])[:-1]
    fig = plt.figure(figsize=(7.2, 8.8))
    gs = fig.add_gridspec(2, 2, wspace=0.06, hspace=0.42, left=0.165, right=0.985,
                          top=0.965, bottom=0.125)
    im = None
    for k, (cell, g) in enumerate(zip((gs[0, 0], gs[0, 1], gs[1, 0]), GENERATORS,
                                      strict=True)):
        ax = fig.add_subplot(cell)
        S = np.array(res[g]["spearman"])[1:, :-1]  # row i is signal i + 1, column j signal j
        S = np.where(np.tril(np.ones((n - 1, n - 1), bool)), S, np.nan)
        im = ax.imshow(S, cmap=cmap, vmin=-1, vmax=1, interpolation="nearest")
        for c in cuts:  # group boundaries r | s | c | t | a | u
            ax.axhline(c - 1.5, color="white", lw=1.2)
            ax.axvline(c - 0.5, color="white", lw=1.2)
        ax.set_xticks(range(n - 1))
        ax.set_xticklabels(feats[:-1], rotation=90, fontsize=6.5)
        ax.set_yticks(range(n - 1))
        ax.set_yticklabels(feats[1:], fontsize=6.5)
        ax.tick_params(length=0, labelleft=k != 1)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(SHOW[g], fontsize=9, color=INK)
    sub = gs[1, 1].subgridspec(2, 2, width_ratios=[1.5, 1.0], height_ratios=[1, 0.045],
                               wspace=0.02, hspace=0.55)
    ax = fig.add_subplot(sub[0, 0])
    V = np.array([res[g]["vif"] for g in GENERATORS]).T
    ax.imshow(V, cmap=seq, norm=LogNorm(vmin=1, vmax=max(20.0, float(V.max()))),
              aspect="auto", interpolation="nearest")
    for i in range(n):
        for j in range(len(GENERATORS)):
            ax.text(j, i, f"{V[i, j]:.1f}", ha="center", va="center", fontsize=6.5, color=INK)
    for c in cuts:
        ax.axhline(c - 0.5, color="white", lw=1.2)
    ax.set_xticks(range(len(GENERATORS)))
    ax.set_xticklabels([SHOW[g] for g in GENERATORS], fontsize=7)
    ax.xaxis.tick_top()
    ax.set_yticks(range(n))
    ax.set_yticklabels(feats, fontsize=6.5)
    ax.yaxis.tick_right()
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("variance inflation factor", fontsize=8, color=INK, pad=16)
    cax = fig.add_subplot(sub[1, :])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[-1, -0.5, 0, 0.5, 1])
    cb.ax.tick_params(labelsize=7)
    cb.outline.set_visible(False)
    cb.set_label("Spearman correlation", fontsize=7.5)
    fig.text(0.01, 0.006, "M6 training pool (labelled train contexts, E2E included). Spearman "
             "on pairwise complete values; VIF on the median-imputed values M6 sees.",
             fontsize=6.5, color=GREY, style="italic", va="bottom")
    paths = save(fig, stem)
    plt.close(fig)
    return paths


# ------------------------------------------------------------------ 3. aggregates


def group_metrics(P: dict, sel: np.ndarray, lam: float) -> dict:
    y, ref = P["y"][sel], P["refusal"][sel]
    pr = float(y.mean())
    lab = 1 - harm_cost(y, ref, lam)
    r = {"n": int(sel.sum()), "n_questions": len(set(P["q"][sel])), "positive_rate": pr,
         "refusal_share": float(ref.mean()),
         "incorrect_refusal_share": float(((y == 0) & ref).mean()),
         "mean_context_chars": float(P["ctx_chars"][sel].mean()),
         "mean_answer_chars": float(P["ans_chars"][sel].mean())}
    for m in METHODS:
        s = P["scores"][m][sel]
        sh = s >= P["tau"][m]
        r[f"aurc_{KEY[m]}"] = aurc(s, y) if 0 < pr < 1 else None
        r[f"aurc_harm_{KEY[m]}"] = aurc(s, lab) if lab.min() < lab.max() else None
        r[f"coverage_tau_{KEY[m]}"] = float(sh.mean())
        r[f"risk_tau_{KEY[m]}"] = float(1 - y[sh].mean()) if sh.any() else None
    return r


def aggregate(inp: Inputs, pools: dict, a, meta: dict, out: Path, fig: Path) -> list[Path]:
    by_scen, by_len, cal_rows = [], [], []
    for g in GENERATORS:
        P = pools[g]
        for grp in SCENARIO_GROUPS:
            sel = np.array([grp in gl for gl in P["groups"]])
            if not sel.any():
                continue
            r = group_metrics(P, sel, a.lam)
            st = P["stored"]["scenarios"].get(grp)
            for m in METHODS:  # binary AURC per group must equal the stored one
                want = None if st is None else st["aurc"][m]
                got = r[f"aurc_{KEY[m]}"]
                if (want is None) != (got is None) or (got is not None
                                                       and abs(got - want) > 1e-12):
                    raise SystemExit(f"{g} {grp} {m}: AURC differs from the stored one")
            by_scen.append({"split": a.split, "generator": g, "group": grp, **r})
        for var, label in (("ctx_chars", "context length"), ("ans_chars", "answer length")):
            x = P[var]
            q1, q2 = np.quantile(x, [1 / 3, 2 / 3])
            b = np.digitize(x, [q1, q2], right=True)
            for t in range(3):
                sel = b == t
                by_len.append({"split": a.split, "generator": g, "variable": label,
                               "tertile": t + 1, "chars_min": float(x[sel].min()),
                               "chars_max": float(x[sel].max()),
                               **group_metrics(P, sel, a.lam)})
    files = [write_csv(out / f"aggregates_by_scenario{sfx(a)}.csv", by_scen),
             write_csv(out / f"aggregates_by_length{sfx(a)}.csv", by_len)]
    cal = read_json(RUN_VAL / "calibration_validation.json")["generators"]
    val = a.split == "validation"
    rel: dict[str, dict] = {}
    for gi, g in enumerate(GENERATORS):
        P = pools[g]
        tr = [x for x in inp.train_pool(g) if x["z"].get("u_support") is not None]
        pa, pb = platt_fit(logit(np.array([x["z"]["u_support"] for x in tr])),
                           np.array([1.0 if x["correct"] >= THRESHOLD else 0.0 for x in tr]))
        if not np.allclose([pa, pb], [cal[g]["platt"]["a"], cal[g]["platt"]["b"]], atol=1e-9):
            raise SystemExit(f"{g}: Platt refit differs from calibration_validation.json")
        y = P["y"]
        p_a3 = prob(P["frozen"][A3], P["rows"])
        p_xes = prob(P["frozen"][XES_FULL], P["rows"])
        ok = ~np.isnan(p_a3)
        p_pl = np.where(ok, 1 / (1 + np.exp(-(pa * logit(np.nan_to_num(p_a3, nan=0.5)) + pb))),
                        np.nan)
        if val:
            cm = cal[g]["methods"]
            for got, want in ((ece(p_a3[ok], y[ok]), cm[A3]["ece"]),
                              (ece(p_pl[ok], y[ok]), cm["A3 Platt"]["ece"]),
                              (ece(p_xes, y), cm[XES_FULL]["ece"])):
                if abs(got - want) > 1e-12:
                    raise SystemExit(f"{g}: ECE differs from calibration_validation.json")
        yo, qa, ra, rp, rx = y[ok], P["q"][ok], p_a3[ok], p_pl[ok], p_xes[ok]
        st = {f"{f.__name__}|{lab}": cal_diff(f, pa_, rp, yo)
              for f in (ece, brier)
              for lab, pa_ in ((f"{NAME[A3]} - A3 after Platt", ra),
                               (f"{NAME[XES_FULL]} - A3 after Platt", rx))}
        if not val:  # nothing stored for test: each method's own values get intervals too
            st |= {f"{f.__name__}|{lab}": cal_one(f, p_, yo)
                   for f in (ece, brier)
                   for lab, p_ in ((NAME[A3], ra), ("A3 after Platt", rp), (NAME[XES_FULL], rx))}
            rel[g] = {A3: {"reliability": reliability(ra, yo), "ece": ece(ra, yo)},
                      "A3 Platt": {"reliability": reliability(rp, yo), "ece": ece(rp, yo)}}
        d = boot(st, qa, np.random.default_rng([a.seed, gi, CAL_SEED]), a.n_boot)
        every = np.arange(len(yo))
        for k, f in st.items():
            measure, comp = k.split("|")
            lo, hi = ci(d[k])
            cal_rows.append({"split": a.split, "generator": g, "comparison": comp,
                             "measure": measure.upper() if measure == "ece" else "Brier score",
                             "estimate": f(every), "ci_lo": lo, "ci_hi": hi,
                             "n": int(ok.sum()), "n_boot": a.n_boot,
                             "seed": f"[{a.seed}, {gi}, {CAL_SEED}]",
                             "check": ("point values equal calibration_validation.json" if val
                                       else "new (post hoc); Platt parameters equal "
                                            "calibration_validation.json")})
        print(g, "calibration bootstrap done", flush=True)
    files.append(write_csv(out / f"bootstrap_ci_calibration{sfx(a)}.csv", cal_rows))
    if not val:
        files += plot_reliability(fig / f"reliability_before_after{sfx(a)}", rel, a.split)
    return files


def sfx(a) -> str:
    return "" if a.split == "validation" else f"_{a.split}"


# ------------------------------------------------------------------ dataset card


def card(a, meta: dict, out: Path) -> list[Path]:
    d = read_json(DATA_STATS)
    sp = read_json(SPLITS_DIR / "splits.json")
    name = {"npoo_ki": ("Komercijalizacija inovacija (KI)", "NPOO.C1.1.2.R2-I5.01"),
            "npoo_tranzicija_2022": ("Tranzicija 2022", "NPOO.C1.1.1.R4-I1.01"),
            "npoo_tranzicija_2024": ("Tranzicija 2024", "NPOO.C1.1.1.R4-I1.02")}
    c = d["calls"]
    rows = "\n".join(
        f"| {name[k][0]} | {name[k][1]} | {v['questions']:,} | {v['topics']:,} | {v['docs']} | "
        f"{v['passages']:,} | {v['amended']} | {v['withdrawn']} | {v['external_only']} | "
        f"{' / '.join(f'{x:,}' for x in v['split'])} |" for k, v in c.items())
    vs = "\n".join(f"  - {name[k][0]}: " + ", ".join(f"{s} {n:,}" for s, n in
                                                     v["version_status"].items())
                    for k, v in c.items())
    n_dated = sum(1 for r in read_jsonl(PROCESSED_DIR / "eval.jsonl") if r.get("as_of_date"))
    sm = d["scenarios_main"]
    scen_rows = "\n".join(
        f"| {s} | " + " | ".join(
            f"{sm[x][s]['natural']:,} / {sm[x][s]['synthetic']:,}"
            for x in ("train", "validation", "test")) + " |"
        for s in ("S0", "S1", "S2", "S3", "S4", "S5", "E2E"))
    ann = d["annotation"]
    fr = sp.get("fractions") or {}
    frac = " / ".join(f"{100 * fr[x]:g}" for x in ("train", "validation", "test")) + " %"
    text = f"""# CroER-Bench: dataset card (DRAFT)

Draft for the journal paper, not for publication as it stands. Generated by
`scripts/paper_quick_wins.py --only card` on {meta['date_utc'][:10]} (commit
{meta['git_hash'][:7]}) from `thesis/tables/data/data_stats.json` (`scripts/thesis/data_tables.py`,
the numbers of the thesis data chapter) and `docs/data_sources.md`. Items marked **[TO CHECK]** are
not recorded in any project file and must be checked before publication.

## Summary

CroER-Bench is a Croatian benchmark for retrieval-augmented question answering over official
administrative documents, built to evaluate whether a system answers correctly and whether a
decision module can tell when an answer should not be shown. Questions and reference answers are
the official questions of applicants and the published answers of the managing authority for
three calls of the Croatian National Recovery and Resilience Plan (NPOO); none was written for the
benchmark. The corpus holds every version of the call documentation that was in force while the
questions were answered.

## Sources

| Call | Code | Official Q&A | Topics | Documents | Passages | Amended answers | Withdrawn | External only | Train / val. / test |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
{rows}

- All three calls are managed by the Ministry of Economy (thesis, section "Sources").
- Corpus documents: Guidelines for applicants (UzP), annexes, forms, dated notices and the call
  page. In total {d['n_docs']} documents and {d['n_passages']:,} passages
  (document types: {', '.join(f'{k} {v}' for k, v in d['doc_types'].items())}; median passage
  length {d['words_median']:g} words).
- The official answers are not part of the retrieval corpus (a check in the repository
  enforces this). The only official answer text in any context is in natural S2: the other
  version of an amended official answer, labelled `conflict_injection`.
- "External only": the official answer relies only on acts outside the call documentation.
- The external legal acts the answers cite most often were collected from EUR-Lex and Narodne
  novine in every version in force during the calls: GBER, the de minimis regulations 1407/2013
  (expired 31 Dec 2023) and 2023/2831, the Building Act and three ordinances
  (`docs/data_sources.md`, `data/raw/legal/`). They are **not** part of the corpus used in the
  experiments. **[TO CHECK: the thesis data chapter says six acts with two ordinances; the
  collected files hold three ordinances.]**

## Versions and dates

- Every document carries version metadata: valid from and to, version id, source URL and SHA-256
  (`data/raw_manifest.tsv`). A document without validity dates does not enter the corpus.
- Each question carries the date of its official answer ({n_dated:,} of {d['n_questions']:,}; the
  rest have version status `no_date`), and retrieval searches only the documents valid on that
  date.
- Version status of the documents each answer refers to:
{vs}
- The original and first-amendment KI documents are no longer published; they are
  reconstructed from the markup of the second amendment, which recovers only what that
  amendment marks.

## Splits and evidence scenarios

- Questions are split by topic, so questions on the same topic stay in one split. The split was
  generated once and frozen (seed {sp.get('seed')}; target shares of the questions train /
  validation / test {frac}, filled with whole topics; group key `{sp.get('group_key')}`;
  created {str(sp.get('created_at'))[:10]}).
  Questions: train {sm['train']['questions']:,}, validation {sm['validation']['questions']:,},
  test {sm['test']['questions']:,}.
- Evidence scenarios built from every question (contexts natural / synthetic, per split; the
  remaining questions have no such context):

| Scenario | Train | Validation | Test |
| --- | --- | --- | --- |
{scen_rows}

- S0 full evidence, S1 insufficient (gold passages removed), S2 contradictory, S3 outdated,
  S4 misleading, S5 distractors, E2E the context returned by retrieval. Synthetic edits (S2
  synthetic, S4) are labelled as synthetic and never presented as official text; natural and
  synthetic cases are reported separately.

## Annotation and labels

- Pilot: {ann['questions']} questions with reviewed key facts and gold passages
  ({ann['draft_facts']} drafted facts, {ann['final_facts']} after review; {ann['gold']} gold
  passages).
- All other questions: key facts and gold passages from an unreviewed LLM draft. A human check of
  a sample is pending **[TO CHECK: update when the 100-question check is analysed]**.
- Correctness: an LLM judge compares each generated answer with the key facts of the official
  answer; the label of record is a judge score of at least 0.5. An honest refusal ("the documents
  do not say") is scored like any other answer, so it is usually incorrect.

## Terms of use and licence

- The documents were downloaded by hand from the call pages: the terms of use of the portal
  fondovieu.gov.hr forbid automated use (Terms of use, Art. 10(8)).
- Licence or terms for redistributing the official Q&A texts and the call documents:
  **[TO CHECK]**. Until this is clarified, release identifiers, derived labels and code, and
  point to the official sources for the texts **[TO CHECK: confirm this release plan]**.
- Reuse terms of EUR-Lex and Narodne novine for the external acts (not in the corpus):
  **[TO CHECK]**.

## Known limitations

- **Gold evidence from an LLM draft** outside the pilot: errors in the draft affect the scenarios
  and the correctness labels.
- **Missing versions**: the original and first-amendment KI documents are no longer published; the
  reconstruction recovers only what the second amendment marks.
- **Knowledge outside the corpus**: official answers also draw on the electronic application
  system, legal acts and form validation rules.
- **One domain**: three calls of one ministry; transfer to other administrative domains is not
  tested.
- **Synthetic edits**: S2 synthetic and S4 rely on one rule-based edit per passage.
- **Few natural contradictions**: 23 questions with natural S2 contexts over all splits.

(Source: thesis, section "Limitations of the data".)

## Intended use

Research on the reliability of retrieval-augmented answers, on abstention and on explanations
for Croatian administrative text. Not legal or funding advice: every answer is tied to the
document versions in force on its date. **[TO CHECK: maintainer, contact and release version]**
"""
    p = out / "dataset_card_draft.md"
    p.write_text(text, encoding="utf-8")
    return [p]


# ------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", choices=("all", "risk", "collinearity", "aggregate", "card"),
                    default="all")
    ap.add_argument("--split", choices=("validation", "test"), default="validation")
    ap.add_argument("--confirm-test", action="store_true")
    ap.add_argument("--lam", type=float, default=0.0,
                    help="harm of a shown incorrect honest refusal for the figure, the group "
                         "tables and the intervals (1 = binary risk; default 0)")
    ap.add_argument("--lambdas", default="0,0.25,0.5,0.75,1")
    ap.add_argument("--w-fp", type=float, default=1.0, help="cost: shown incorrect answer")
    ap.add_argument("--w-ref", type=float, default=None,
                    help="cost: shown incorrect honest refusal (default: = --w-abs)")
    ap.add_argument("--w-fn", type=float, default=None,
                    help="cost: withheld correct answer (default: = --w-abs)")
    ap.add_argument("--w-abs", type=float, default=0.25, help="cost: withheld incorrect answer")
    ap.add_argument("--abs-grid", default="0.1,0.25,0.5", help="w_abs / w_fp in the grid")
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out-dir", default="reports/quick_wins")
    ap.add_argument("--fig-dir", default="figures")
    a = ap.parse_args(argv)
    if a.split == "test":
        if not a.confirm_test:
            raise SystemExit("refusing the test split without --confirm-test")
        if a.only in ("collinearity", "card"):
            raise SystemExit(f"--only {a.only} does not depend on the split; run it without "
                             "--split test")
        check_lock(prereg_section())
    out, fig = ROOT / a.out_dir, ROOT / a.fig_dir
    out.mkdir(parents=True, exist_ok=True)
    fig.mkdir(parents=True, exist_ok=True)
    meta = {"script": "scripts/paper_quick_wins.py", "git_hash": git_hash(),
            "date_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "argv": sys.argv[1:] if argv is None else argv, "split": a.split, "seed": a.seed,
            "n_boot": a.n_boot, "lambda": a.lam,
            "costs": {"w_fp": a.w_fp, "w_ref": a.w_abs if a.w_ref is None else a.w_ref,
                      "w_fn": a.w_abs if a.w_fn is None else a.w_fn, "w_abs": a.w_abs},
            "costs_note": "illustrative parameters, not estimated from data",
            "python": platform.python_version(), "numpy": np.__version__,
            "status": "exploratory, post hoc; measures fixed before running "
                      "(docs/decisions.md, 24 Dec 2026)"}
    files: list[Path] = []
    inp = Inputs(a.split) if a.only != "card" else None
    pools = ({g: make_pool(inp, g) for g in GENERATORS}
             if a.only in ("all", "risk", "aggregate") else {})
    if pools:
        print("checks passed: pools and AURC equal final_eval_" + a.split + ".json", flush=True)
    if a.only in ("all", "risk"):
        files += risk(pools, a, meta, out, fig)
    if a.only in ("all", "collinearity") and a.split == "validation":
        files += collinearity(inp, a, meta, out, fig)
    if a.only in ("all", "aggregate"):
        files += aggregate(inp, pools, a, meta, out, fig)
    if a.only in ("all", "card") and a.split == "validation":
        files += card(a, meta, out)
    run = {"meta": meta, "inputs": {shown(p): sha256(p) for p in sorted(INPUTS)},
           "outputs": [shown(p) for p in files]}
    files.append(write_json(out / f"run_meta_{a.only}{sfx(a)}.json", run))
    for p in files:
        print(shown(p))


if __name__ == "__main__":
    main()

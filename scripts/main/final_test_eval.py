"""Final comparison A3 vs XES (pre-registered in docs/decisions.md, "PRE-REGISTRATION: final
test"). Applies the FROZEN models (fitted on train only, exported as plain numbers by
scripts/main/xes_main.py, with the threshold chosen on validation) to one split; nothing is
fitted or tuned here.

Per generator, on the pooled controlled contexts of the split (every scenario except E2E,
without document-error cases and unjudged items; the same pool as xes_main.py):
* AURC (binary risk: Astra v3 `correct` < 0.5) of every compared method;
* paired differences against A3 with a two-sided 95 % cluster-bootstrap CI, resampling
  QUESTIONS (10,000 replicates), and one-sided bootstrap tests, each Holm-adjusted over the
  three generators (alpha 0.025):
  - PRIMARY: non-inferiority of A3 against the full XES (M6, the XES of the original plan and
    the only compared method with attribution): the upper CI bound of AURC(A3) - AURC(M6)
    must be < DELTA and the Holm-adjusted one-sided p for AURC(A3) - AURC(M6) < DELTA <= 0.025;
  - SECONDARY: non-inferiority of A3 against `u_support + s` (A3 + sufficiency, the best of the
    14 XES variants on validation), same rule;
  - SECONDARY: superiority of M6 over A3 (the original hypothesis): the CI of
    AURC(M6) - AURC(A3) entirely below 0 and the Holm-adjusted one-sided p <= 0.025;
  - EXPLORATORY: superiority of `u_support + s` over A3;
* every (generator, method) bootstrap has its own seed [42, generator index, method index];
* risk and coverage at the frozen threshold (secondary), and the risk at exactly 80 % coverage,
  marked ORACLE because its quantile is taken on the same split;
* exploratory: AURC per scenario (S0-S5, S2 natural/synthetic apart) and natural vs synthetic;
* risk-coverage curves (PNG) and the exact curve points (JSON).
A3 = u_support = P("DA") to "Is the proposed answer fully supported by the documents?"; higher
means more confidence (direction +1, stored in the frozen export and applied in score_frozen).

Guards: the test split is refused without --confirm-test, and unless the section
"PRE-REGISTRATION: final test" of docs/decisions.md exists, contains no "TBD", and its SHA-256
equals the hash committed in configs/final_test_preregistration.sha256 (file tracked by git and
without uncommitted changes). docs/decisions.md itself is private (git-ignored since the
repository became public), so the committed hash is the tamper-evident lock: write it with
--write-lock once the section is final, then commit that file.

    PYTHONPATH=src python scripts/main/final_test_eval.py --split validation
    PYTHONPATH=src python scripts/main/final_test_eval.py --split test --run <test run> \
        --scenarios <test scenarios> --confirm-test          # ONLY after Marija's go-ahead
Output: results/main/<run>/final_eval_<split>.{json,md,png}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from xes_main import SYNTHETIC_SCEN, THRESHOLD, load_split, rows_for

from croer.evaluation.selective import aurc, risk_coverage
from croer.paths import PROCESSED_DIR, PROJECT_ROOT, RESULTS_DIR
from croer.provenance import git_hash

GENERATORS = ("qwen", "gemma", "eurollm")
A3 = "A3 u_support"
XES_FULL = "XES (M6)"  # the XES of the original plan; the only compared method with attribution
XES_COMPACT = "u_support + s"  # lowest mean validation AURC of the 14 XES variants; no attribution
PRIMARY = (A3, XES_FULL, XES_COMPACT)  # always evaluated
DELTA = 0.03  # non-inferiority margin on AURC(A3) - AURC(XES)
N_BOOT = 10_000
SEED = 42
COVERAGE = 0.8
ALPHA = 0.025  # one-sided, Holm over the generators (two-sided 95 % CI as the second condition)
# (role, method compared with A3, test); Holm is applied per row over the three generators
TESTS = (("primary", XES_FULL, "non-inferiority"),
         ("secondary", XES_COMPACT, "non-inferiority"),
         ("secondary", XES_FULL, "superiority"),
         ("exploratory", XES_COMPACT, "superiority"))
# stable indices for the bootstrap seeds: rng = default_rng([SEED, generator, method]), so a
# result does not depend on the order or the number of compared methods
METHOD_IDX = {A3: 0, XES_COMPACT: 1, XES_FULL: 2, "u_support + c": 3, "u group": 4}
SCENARIO_GROUPS = ("S0", "S1", "S2 natural", "S2 synthetic", "S3", "S4", "S5",
                   "natural", "synthetic")
# short names for the command line (PBS -v cannot pass spaces)
ALIASES = {"xes": XES_FULL, "a3": A3, "us_c": "u_support + c", "us_s": XES_COMPACT, "u": "u group"}
PREREG_MARK = "PRE-REGISTRATION: final test"
LOCK = PROJECT_ROOT / "configs" / "final_test_preregistration.sha256"
DECISIONS = PROJECT_ROOT / "docs" / "decisions.md"
RULE = {  # {m} = the method compared with A3
    "non-inferiority": (
        "A3 is non-inferior to {m} for a generator only if the upper bound of the two-sided "
        "95 % cluster-bootstrap CI of AURC(A3) - AURC({m}) (10,000 replicates over questions, "
        f"seed [42, generator, method]) is < δ = {DELTA} AND the one-sided bootstrap p for "
        f"AURC(A3) - AURC({{m}}) < δ, Holm-adjusted over the three generators, is <= {ALPHA}."),
    "superiority": (
        "{m} has a lower AURC than A3 for a generator only if the two-sided 95 % "
        "cluster-bootstrap CI of AURC({m}) - AURC(A3) (10,000 replicates over questions, seed "
        "[42, generator, method]) lies entirely below 0 AND the one-sided bootstrap p for "
        f"AURC({{m}}) - AURC(A3) < 0, Holm-adjusted over the three generators, is <= {ALPHA}."),
}
CRITERION = (f"Primary success: A3 is non-inferior to the full XES ({XES_FULL}) under the "
             "non-inferiority rule for ALL three generators. Otherwise the result is reported per generator, and nothing (variant, "
             "threshold, model, margin) is changed after the test.")


def prereg_section() -> str | None:
    """The '## PRE-REGISTRATION: final test' section of docs/decisions.md (to the next '## ')."""
    if not DECISIONS.exists():
        return None
    lines = DECISIONS.read_text(encoding="utf-8").splitlines()
    start = next((i for i, x in enumerate(lines)
                  if x.startswith("## ") and PREREG_MARK in x), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
               len(lines))
    return "\n".join(x.rstrip() for x in lines[start:end]).strip() + "\n"


def sha(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_lock(section: str | None) -> None:
    """Refuse the test unless the pre-registration is final and locked by a committed hash."""
    import subprocess

    if section is None:
        raise SystemExit("refusing the test split: no pre-registration section")
    if "TBD" in section:
        raise SystemExit("refusing the test split: the pre-registration still contains TBD")
    rel = str(LOCK.relative_to(PROJECT_ROOT))
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=PROJECT_ROOT,
                             capture_output=True, check=False).returncode == 0
    dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=PROJECT_ROOT,
                           capture_output=True, text=True, check=False).stdout.strip()
    if not LOCK.exists() or not tracked or dirty:
        raise SystemExit(f"refusing the test split: {rel} missing, untracked or not committed")
    if LOCK.read_text().strip() != sha(section):
        raise SystemExit("refusing the test split: the pre-registration changed after it was "
                         "locked (hash mismatch)")


def score_frozen(m: dict, rows: list[dict]) -> np.ndarray:
    """Score of a frozen model on the rows: raw signal (A3) or the exported pipeline
    (median imputation -> standard scaling -> logistic regression)."""
    if m.get("raw_signal"):
        col = m["features"][0]
        v = np.array([np.nan if x["z"].get(col) is None else x["z"][col] for x in rows], float)
        return np.nan_to_num(m.get("direction", 1) * v, nan=-1e9)
    cols = m["features"]
    X = np.array([[np.nan if x["z"].get(c) is None else x["z"][c] for c in cols]
                  for x in rows], float)
    X = np.where(np.isnan(X), np.asarray(m["impute_median"]), X)
    z = ((X - np.asarray(m["scale_mean"])) / np.asarray(m["scale_scale"])) @ \
        np.asarray(m["coef"]) + m["intercept"]
    return 1.0 / (1.0 + np.exp(-z))


def method_idx(name: str) -> int:
    """Stable index of a method for its bootstrap seed (CRC32 for names outside METHOD_IDX)."""
    import zlib

    return METHOD_IDX.get(name, zlib.crc32(name.encode("utf-8")))


def cluster_boot(s: np.ndarray, ref: np.ndarray, y: np.ndarray, gq: np.ndarray,
                 rng: np.random.Generator) -> np.ndarray:
    """Bootstrap replicates of AURC(s) - AURC(ref), resampling questions with replacement."""
    qs = np.array(sorted(set(gq)))
    idx = [np.where(gq == q)[0] for q in qs]
    out = np.empty(N_BOOT)
    for b in range(N_BOOT):
        rows = np.concatenate([idx[i] for i in rng.integers(0, len(qs), len(qs))])
        out[b] = aurc(s[rows], y[rows]) - aurc(ref[rows], y[rows])
    return out


def holm(p: dict[str, float], alpha: float = ALPHA) -> dict[str, dict]:
    order = sorted(p, key=p.get)
    out, m, stop = {}, len(p), False
    adj_prev = 0.0
    for i, k in enumerate(order):
        adj = max(adj_prev, min(1.0, (m - i) * p[k]))
        adj_prev = adj
        reject = (not stop) and p[k] <= alpha / (m - i)
        stop = stop or not reject
        out[k] = {"p": p[k], "p_holm": adj, "reject": reject}
    return out


def scenario_group(x: dict) -> list[str]:
    """Exploratory groups a context belongs to (S2 split by the `synthetic` flag)."""
    sc = x["scenario"]
    synth = bool(x["s"].get("synthetic")) or sc in SYNTHETIC_SCEN
    name = sc if sc != "S2" else ("S2 synthetic" if synth else "S2 natural")
    return [name, "synthetic" if synth else "natural"]


def evaluate(name: str, rows: list[dict], split: dict[str, str], want: str,
             frozen: dict, methods: list[str]) -> dict:
    g = np.array([x["qid"] for x in rows])
    sp = np.array([split.get(q) for q in g])
    y = np.array([1.0 if (x["correct"] or 0) >= THRESHOLD else 0.0 for x in rows])
    pool = np.array([x["scenario"] != "E2E" and not x["s"].get("excluded_from_pooled")
                     and x["correct"] is not None for x in rows]) & (sp == want)
    yy, gg = y[pool], g[pool]
    res = {"generator": name, "n_pooled": int(pool.sum()),
           "n_questions": len(set(gg)), "positive_rate": float(yy.mean()),
           "random_risk": float(1 - yy.mean()),
           "oracle_aurc": aurc(yy.copy(), yy),  # perfect ranking: the lower bound
           "methods": {}, "curves": {}, "scenarios": {}}
    scores = {k: score_frozen(frozen[k], rows) for k in methods}
    ref = scores[A3][pool]
    for k in methods:
        s = scores[k][pool]
        tau = frozen[k]["tau"]  # presence checked in main(): every method has a frozen tau
        ans = s >= tau
        q = float(np.quantile(s, 1 - COVERAGE))  # ORACLE: quantile on the same split
        at_cov = s >= q
        m = {"aurc": aurc(s, yy), "tau": tau,
             "coverage_at_tau": float(ans.mean()),
             "risk_at_tau": float(1 - yy[ans].mean()) if ans.any() else None,
             "oracle_risk_at_coverage": float(1 - yy[at_cov].mean()),
             "oracle_coverage_achieved": float(at_cov.mean()),
             "coverage_target": COVERAGE}
        if k != A3:
            rng = np.random.default_rng([SEED, GENERATORS.index(name), method_idx(k)])
            d = cluster_boot(s, ref, yy, gg, rng)  # AURC(method) - AURC(A3)
            lo, hi = (float(x) for x in np.percentile(d, [2.5, 97.5]))
            diff = m["aurc"] - aurc(ref, yy)
            m.update(
                # superiority of the method (XES) over A3: Δ = AURC(XES) - AURC(A3) < 0
                diff_vs_A3=diff, ci_vs_A3=[lo, hi], ci_below_0=hi < 0,
                p_superiority=float((np.sum(d >= 0) + 1) / (N_BOOT + 1)),
                # non-inferiority of A3: AURC(A3) - AURC(XES) < DELTA
                a3_minus_method=-diff, ci_a3_minus_method=[-hi, -lo],
                ci_upper_below_delta=-lo < DELTA,
                p_noninferiority=float((np.sum(-d >= DELTA) + 1) / (N_BOOT + 1)))
        cov, risk = risk_coverage(s, yy)
        res["curves"][k] = {"coverage": cov.tolist(), "risk": risk.tolist()}
        res["methods"][k] = m
    groups = [scenario_group(x) for x in rows]
    for grp in SCENARIO_GROUPS:  # exploratory, no tests
        sel = pool & np.array([grp in gl for gl in groups])
        if not sel.any():
            continue
        pr = float(y[sel].mean())
        res["scenarios"][grp] = {
            "n": int(sel.sum()), "positive_rate": pr, "random_risk": 1 - pr,
            "aurc": {k: (aurc(scores[k][sel], y[sel]) if 0 < pr < 1 else None)
                     for k in methods}}
    return res


def run_tests(gens: dict) -> list[dict]:
    """The pre-registered tests, each with Holm over the generators and the per-generator
    decision (CI condition AND Holm rejection)."""
    out = []
    for role, method, kind in TESTS:
        if any(method not in r["methods"] for r in gens.values()):
            continue
        pkey, ckey = (("p_noninferiority", "ci_upper_below_delta") if kind == "non-inferiority"
                      else ("p_superiority", "ci_below_0"))
        h = holm({g: r["methods"][method][pkey] for g, r in gens.items()})
        dec = {g: bool(h[g]["reject"] and gens[g]["methods"][method][ckey]) for g in gens}
        out.append({"role": role, "method": method, "test": kind, "rule": RULE[kind].format(m=method),
                    "holm": h, "decision": dec, "all_generators": all(dec.values())})
    return out


def plot(out: dict, path: Path) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib missing: curves only in the JSON")
        return
    gens = list(out["generators"])
    fig, axes = plt.subplots(1, len(gens), figsize=(4.2 * len(gens), 3.6), sharey=True)
    for ax, gname in zip(np.atleast_1d(axes), gens):
        r = out["generators"][gname]
        for k, c in r["curves"].items():
            ax.plot(c["coverage"], c["risk"], label=f"{k} (AURC {r['methods'][k]['aurc']:.3f})")
        ax.axhline(r["random_risk"], color="grey", lw=0.8, ls="--", label="random")
        ax.axvline(COVERAGE, color="grey", lw=0.6, ls=":")
        ax.set_title(gname)
        ax.set_xlabel("coverage")
        ax.legend(fontsize=7)
    np.atleast_1d(axes)[0].set_ylabel("risk (share incorrect)")
    fig.suptitle(f"Risk-coverage, {out['split']} split (frozen models)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def f3(v: float | None) -> str:
    return "–" if v is None else f"{v:.3f}"


def markdown(out: dict) -> str:
    gens = out["generators"]
    md = [f"# Final comparison on the {out['split']} split (frozen models)", "",
          (f"Run `{out['run']}`, judge `{out['judged']}`, frozen models `{out['frozen']}`. "
           "AURC, binary risk (correct < 0.5), lower is better. Pool: controlled scenarios "
           "S0–S5; E2E excluded from this primary result. "
           f"Primary comparison: A3 vs the full `{XES_FULL}`; `{XES_COMPACT}` (chosen on "
           "validation) is a secondary comparison."), "",
          "## AURC per method", "",
          ("| Generator | n (questions) | positive rate | random risk | oracle AURC | "
           + " | ".join(out["methods"]) + " |"),
          "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in out["methods"]) + " |"]
    for gname, r in gens.items():
        md.append(f"| {gname} | {r['n_pooled']} ({r['n_questions']}) | {r['positive_rate']:.3f} "
                  f"| {r['random_risk']:.3f} | {r['oracle_aurc']:.3f} | "
                  + " | ".join(f"{r['methods'][k]['aurc']:.3f}" for k in out["methods"]) + " |")
    for t in out["tests"]:
        ni = t["test"] == "non-inferiority"
        md += ["", f"## {t['role'].upper()}: {t['test']}, A3 vs {t['method']}", "",
               f"**Rule (pre-registered):** {t['rule']}", "",
               (f"| Generator | AURC(A3) − AURC({t['method']}) [95 % CI] | CI upper < δ | "
                if ni else
                f"| Generator | AURC({t['method']}) − AURC(A3) [95 % CI] | CI below 0 | ")
               + "p (one-sided) | Holm p_adj (α 0.025) | decision |",
               "| --- | --- | --- | --- | --- | --- |"]
        for gname, r in gens.items():
            m = r["methods"][t["method"]]
            if ni:
                d, ci, ok, p = (m["a3_minus_method"], m["ci_a3_minus_method"],
                                m["ci_upper_below_delta"], m["p_noninferiority"])
                verdict = "**A3 non-inferior**" if t["decision"][gname] else "not shown"
            else:
                d, ci, ok, p = (m["diff_vs_A3"], m["ci_vs_A3"], m["ci_below_0"],
                                m["p_superiority"])
                verdict = "**XES lower**" if t["decision"][gname] else "no proven difference"
            h = t["holm"][gname]
            md.append(f"| {gname} | {d:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}] | "
                      f"{'yes' if ok else 'no'} | {p:.4f} | {h['p_holm']:.4f} | {verdict} |")
        md.append("")
        md.append(f"Holds for all three generators: **{'yes' if t['all_generators'] else 'no'}**")
    prim = next((t for t in out["tests"] if t["role"] == "primary"), None)
    md += ["", f"**Success criterion (pre-registered):** {out['criterion']}", "",
           ("**Conclusion (primary):** " + (
               f"A3 is non-inferior to {prim['method']} on every generator (margin δ = "
               f"{DELTA})." if prim and prim["all_generators"] else
               f"A3 is NOT shown non-inferior to {prim['method']} on every generator; see the "
               "per-generator rows.")) if prim else "", "",
           "## Thresholds (frozen on validation)", "",
           ("| Generator | Method | tau | coverage at tau | risk at tau | "
            "ORACLE risk at 80 % (coverage achieved) |"),
           "| --- | --- | --- | --- | --- | --- |"]
    for gname, r in gens.items():
        for k, m in r["methods"].items():
            md.append(f"| {gname} | {k} | {m['tau']:.6f} | {m['coverage_at_tau']:.3f} | "
                      f"{f3(m['risk_at_tau'])} | {m['oracle_risk_at_coverage']:.3f} "
                      f"({m['oracle_coverage_achieved']:.3f}) |")
    md += ["", ("ORACLE: the 80 % coverage quantile is taken on this same split, so that column "
                "is not a deployable result; the deployable one is the frozen threshold (tau)."),
           "", "## Exploratory: AURC per scenario (no tests)", "",
           ("| Generator | Group | n | positive rate | random risk | "
            + " | ".join(out["methods"]) + " |"),
           "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in out["methods"]) + " |"]
    for gname, r in gens.items():
        for grp, v in r["scenarios"].items():
            md.append(f"| {gname} | {grp} | {v['n']} | {v['positive_rate']:.3f} | "
                      f"{v['random_risk']:.3f} | "
                      + " | ".join(f3(v["aurc"][k]) for k in out["methods"]) + " |")
    return "\n".join(md)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["validation", "test"])
    ap.add_argument("--run", default="main-v1")
    ap.add_argument("--judged", default="judged_astra_v3")
    ap.add_argument("--frozen", default=str(RESULTS_DIR / "main" / "main-v1" /
                                            "xes_frozen_judged_astra_v3"))
    ap.add_argument("--scenarios", default=str(PROCESSED_DIR / "scenarios" / "main" /
                                                "scenarios.jsonl"))
    ap.add_argument("--methods", nargs="+", default=list(PRIMARY),
                    help="frozen model names or aliases (" + ", ".join(ALIASES) + "); A3 and "
                         "both XES models always included")
    ap.add_argument("--confirm-test", action="store_true")
    ap.add_argument("--write-lock", action="store_true",
                    help="write the SHA-256 of the final pre-registration section to "
                         "configs/final_test_preregistration.sha256 (then commit that file)")
    a = ap.parse_args(argv)
    section = prereg_section()
    has_plan = section is not None
    if not has_plan:
        print(f"WARNING: no '{PREREG_MARK}' section in {DECISIONS}", flush=True)
    if a.write_lock:
        if not has_plan or "TBD" in section:
            raise SystemExit("not locking: the pre-registration is missing or still has TBD")
        LOCK.write_text(sha(section) + "\n")
        print(f"wrote {LOCK}; commit it to lock the pre-registration")
        return
    if a.split == "test":
        if not a.confirm_test:
            raise SystemExit("refusing the test split without --confirm-test (Marija's go-ahead)")
        check_lock(section)
    methods = list(dict.fromkeys([*PRIMARY, *(ALIASES.get(m, m) for m in a.methods)]))
    base = RESULTS_DIR / "main" / a.run
    scen = {r["scenario_id"]: r for r in map(
        json.loads, Path(a.scenarios).read_text(encoding="utf-8").splitlines())}
    split = load_split(None)
    rel = relevance_fn()
    out = {"split": a.split, "run": a.run, "judged": a.judged, "frozen": a.frozen,
           "methods": methods, "xes_compact": XES_COMPACT, "xes_full": XES_FULL, "delta": DELTA,
           "n_boot": N_BOOT, "seed": SEED, "bootstrap_seed": "[seed, generator index, method "
           "index]", "method_idx": {k: method_idx(k) for k in methods}, "coverage": COVERAGE, "label_threshold": THRESHOLD,
           "criterion": CRITERION, "alpha_one_sided": ALPHA, "e2e_in_primary_pool": False,
           "preregistered": has_plan,
           "prereg_sha256": sha(section) if has_plan else None,
           "git_hash": git_hash(), "generators": {}}
    for gname in GENERATORS:
        frozen = json.loads((Path(a.frozen) / f"{gname}.json").read_text())["models"]
        missing = [k for k in methods if k not in frozen or frozen[k].get("tau") is None]
        if missing:  # without a frozen tau a method would answer everything (coverage 1.0)
            raise SystemExit(f"{gname}: no frozen model or tau for {missing} in {a.frozen}; "
                             "rerun scripts/main/xes_main.py")
        recs = [json.loads(x) for x in (base / a.judged / f"{gname}.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        out["generators"][gname] = evaluate(gname, rows_for(recs, scen, rel), split, a.split,
                                            frozen, methods)
        print(gname, "done", flush=True)
    out["tests"] = run_tests(out["generators"])
    prim = next(t for t in out["tests"] if t["role"] == "primary")
    out["primary_success"] = prim["all_generators"]
    stem = base / f"final_eval_{a.split}"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    plot(out, stem.with_suffix(".png"))
    print(markdown(out))


if __name__ == "__main__":
    main()

"""Design analysis of the primary non-inferiority test (A3 vs XES (M6)) and margin sensitivity.

EXPLORATORY and POST HOC (decisions.md, 22 Dec 2026). Reads stored results only; nothing is
recomputed, no model or judge calls.

1. Design analysis from VALIDATION: the standard error of AURC(A3) - AURC(M6) is taken from the
   stored two-sided 95 % cluster-bootstrap interval (SE = width / 3.92, normal approximation);
   validation (265 questions) and test (267) have about the same size, so it stands in for the
   test SE the design could have expected. Power to show non-inferiority at margin delta
   (upper bound of the interval below delta) is Phi((delta - Delta) / SE - z), for a true
   difference Delta = 0 and Delta = the validation difference, with z for one-sided
   alpha = 0.025 (last Holm step) and alpha = 0.025 / 3 (strictest Holm step). The margin that
   gives 80 % power at Delta = 0 is (z + z_0.80) * SE.
2. Margin sensitivity from the stored TEST intervals: for delta in 0.02, 0.03 (pre-registered)
   and 0.05, whether the upper bound of the stored interval is below delta (the CI part of the
   rule only; the bootstrap p at another margin is not stored and is not recomputed).

    PYTHONPATH=src python scripts/main/design_power.py
Output: results/main/main-v1/design_power.{json,md}
"""

from __future__ import annotations

import json
from statistics import NormalDist

from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

GENS = ("qwen", "gemma", "eurollm")
M6 = "XES (M6)"
DELTA = 0.03
ALPHAS = (0.025, 0.025 / 3)
MARGINS = (0.02, 0.03, 0.05)
N = NormalDist()


def stored(path) -> dict:
    d = json.loads(path.read_text())
    return {g: {"diff": d["generators"][g]["methods"][M6]["a3_minus_method"],
                "ci": d["generators"][g]["methods"][M6]["ci_a3_minus_method"],
                "n_questions": d["generators"][g]["n_questions"]} for g in GENS}


def main() -> None:
    run = RESULTS_DIR / "main"
    val = stored(run / "main-v1" / "final_eval_validation.json")
    test = stored(run / "main-v1-test" / "final_eval_test.json")
    out = {"delta": DELTA, "alphas": ALPHAS, "margins": MARGINS, "git_hash": git_hash(),
           "se_from": "validation 95 % interval width / 3.92", "generators": {}}
    for g in GENS:
        v = val[g]
        se = (v["ci"][1] - v["ci"][0]) / (2 * N.inv_cdf(0.975))
        power = {}
        for a in ALPHAS:
            z = N.inv_cdf(1 - a)
            power[f"{a:.4f}"] = {
                "true_0": N.cdf(DELTA / se - z),
                "true_val": N.cdf((DELTA - v["diff"]) / se - z),
                "margin_80": (z + N.inv_cdf(0.8)) * se}
        t = test[g]
        out["generators"][g] = {
            "val_diff": v["diff"], "val_ci": v["ci"], "val_n_questions": v["n_questions"],
            "se": se, "power": power, "test_diff": t["diff"], "test_ci": t["ci"],
            "test_n_questions": t["n_questions"],
            "test_ci_upper_below": {f"{m:.2f}": t["ci"][1] < m for m in MARGINS}}
    (run / "main-v1" / "design_power.json").write_text(json.dumps(out, indent=1))
    (run / "main-v1" / "design_power.md").write_text(markdown(out), encoding="utf-8")
    print(markdown(out))


def markdown(out: dict) -> str:
    G = out["generators"]
    L = ["# Design analysis of the primary test and margin sensitivity (exploratory, post hoc)",
         "", f"git {out['git_hash'][:7]}. SE from the validation interval (width / 3.92).", "",
         ("| generator | val A3 − M6 [95 % CI] | SE | alpha | power, true Δ = 0 | "
         "power, true Δ = val | margin for 80 % at Δ = 0 |"),
         "| --- | --- | --- | --- | --- | --- | --- |"]
    for g in GENS:
        x = G[g]
        for a, p in x["power"].items():
            L.append(f"| {g} | {x['val_diff']:+.3f} [{x['val_ci'][0]:+.3f}, {x['val_ci'][1]:+.3f}]"
                     f" | {x['se']:.4f} | {a} | {p['true_0']:.2f} | {p['true_val']:.2f} | "
                     f"{p['margin_80']:.3f} |")
    L += ["", "## Margin sensitivity on the stored test intervals (CI part of the rule only)", "",
          "| generator | test A3 − M6 [95 % CI] | " + " | ".join(
              f"upper < {m:.2f}" for m in out["margins"]) + " |",
          "| --- | --- |" + " --- |" * len(out["margins"])]
    for g in GENS:
        x = G[g]
        L.append(f"| {g} | {x['test_diff']:+.4f} [{x['test_ci'][0]:+.4f}, {x['test_ci'][1]:+.4f}]"
                 " | " + " | ".join("yes" if v else "no"
                                    for v in x["test_ci_upper_below"].values()) + " |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()

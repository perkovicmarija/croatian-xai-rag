"""Tables for the results chapter (thesis chapter 5), in English and Croatian, computed from the
result files only (read-only). Nothing is typed by hand: every number in these tables is read
from the files below, so a rerun of an evaluation updates the tables.

- rq1.md: correctness / self-flagged share per evidence condition, validation
  (results/main/main-v1/rq1_descriptive.json);
- rq2.md: relevance vs Shapley / LOO, validation, controlled pool
  (results/main/main-v1/rq2_descriptive.json);
- val_aurc.md, test_aurc.md: AURC per method (results/main/main-v1/final_eval_validation.json,
  results/main/main-v1-test/final_eval_test.json);
- test_comparisons.md: the pre-registered comparisons on the test (same test file);
- cost.md: AURC(M6) - AURC(A3) on the test (same test file);
- learning_curve.md: mean validation AURC per training size
  (results/main/main-v1/learning_curve/learning_curve.json).

    python scripts/thesis/results_tables.py
Output: thesis/tables/results/{en,hr}/*.md
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "main"
OUT = ROOT / "thesis" / "tables" / "results"
GENS = ("qwen", "gemma", "eurollm")
A3, M6, US = "A3 u_support", "XES (M6)", "u_support + s"
DELTA = 0.03

L = {
    "en": {
        "gen": "Generator", "pos": "positive rate", "rand": "random", "orc": "oracle",
        "m": {A3: "A3", M6: "XES (M6)", US: "u_support + s"},
        "cond": {"S0": "S0", "S1": "S1", "S2 synthetic": "S2 synthetic", "S3": "S3", "S4": "S4",
                 "S5": "S5", "E2E": "E2E", "B0": "B0"},
        "rq2": ["ρ(r, φ)", "ρ(r, LOO)", "ρ(φ, LOO)", "top r = top φ", "hit@1 r", "hit@1 φ",
                "hit@1 LOO"],
        "cmp": ["Comparison", "Generator", "Difference [95 % CI]", "Holm p", "Decision"],
        "rows": {"primary": "**Primary:** A3 − M6 < δ",
                 "secondary_ni": "Secondary: A3 − (u_support + s) < δ",
                 "secondary_sup": "Secondary: M6 − A3 < 0"},
        "dec": {"ni": "non-inferior", "ni_narrow": "non-inferior (narrow)", "not": "not shown",
                "sup": "M6 lower", "nodiff": "no proven difference"},
        "cost": ["Generator", "M6 − A3 [95 % CI]", "interval excludes 0", "upper bound above δ"],
        "yes": "yes", "no": "no", "yes_worse": "yes (M6 worse)",
        "variant": "Variant",
    },
    "hr": {
        "gen": "Generator", "pos": "udio točnih", "rand": "slučajno", "orc": "orakul",
        "m": {A3: "A3", M6: "XES (M6)", US: "u_support + s"},
        "cond": {"S0": "S0", "S1": "S1", "S2 synthetic": "S2 umjetni", "S3": "S3", "S4": "S4",
                 "S5": "S5", "E2E": "E2E", "B0": "B0"},
        "rq2": ["ρ(r, φ)", "ρ(r, LOO)", "ρ(φ, LOO)", "vrh r = vrh φ", "hit@1 r", "hit@1 φ",
                "hit@1 LOO"],
        "cmp": ["Usporedba", "Generator", "Razlika [95 % CI]", "Holm p", "Odluka"],
        "rows": {"primary": "**Primarna:** A3 − M6 < δ",
                 "secondary_ni": "Sekundarna: A3 − (u_support + s) < δ",
                 "secondary_sup": "Sekundarna: M6 − A3 < 0"},
        "dec": {"ni": "neinferioran", "ni_narrow": "neinferioran (tijesno)", "not": "nije pokazano",
                "sup": "M6 niži", "nodiff": "razlika nije dokazana"},
        "cost": ["Generator", "M6 − A3 [95 % CI]", "interval isključuje 0",
                 "gornja granica iznad δ"],
        "yes": "da", "no": "ne", "yes_worse": "da (M6 lošiji)",
        "variant": "Varijanta",
    },
}


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def f(x: float, lang: str, nd: int = 3, sign: bool = False) -> str:
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    s = s.replace("-", "−")
    return s.replace(".", ",") if lang == "hr" else s


def ci(lo: float, hi: float, lang: str) -> str:
    sep = "; " if lang == "hr" else ", "
    return f"[{f(lo, lang, sign=True)}{sep}{f(hi, lang, sign=True)}]"


def table(head: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join(["---"] * len(head)) + " |"]
    return "\n".join(out + ["| " + " | ".join(r) + " |" for r in rows]) + "\n"


def rq1(lang: str) -> str:
    d = load(RES / "main-v1" / "rq1_descriptive.json")
    conds = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
    rows = []
    for g in GENS:
        v = d["generators"][g]["validation"]
        rows.append([g] + [f"{f(v[c]['correct']['mean'], lang)} / {f(v[c]['flagged']['mean'], lang)}"
                           for c in conds])
    return table([L[lang]["gen"]] + [L[lang]["cond"][c] for c in conds], rows)


def rq2(lang: str) -> str:
    d = load(RES / "main-v1" / "rq2_descriptive.json")
    rows = []
    for g in GENS:
        x = d["generators"][g]["validation"]["controlled"]
        s, a, h = x["spearman"], x["agreement"], x["hit1"]
        rows.append([g] + [f(v["mean"], lang) for v in (
            s["r_phi"], s["r_loo"], s["phi_loo"], a["r=phi"], h["r"], h["phi"], h["loo"])])
    return table([L[lang]["gen"]] + L[lang]["rq2"], rows)


def aurc(path: Path, lang: str) -> str:
    d = load(path)
    rows = []
    for g in GENS:
        r = d["generators"][g]
        rows.append([g, f(r["positive_rate"], lang), f(r["random_risk"], lang),
                     f(r["oracle_aurc"], lang)]
                    + [f(r["methods"][m]["aurc"], lang) for m in (A3, M6, US)])
    W = L[lang]
    return table([W["gen"], W["pos"], W["rand"], W["orc"]] + [W["m"][m] for m in (A3, M6, US)],
                 rows)


def holm_of(d: dict, role: str, method: str, test: str) -> dict:
    for t in d["tests"]:
        if t["role"] == role and t["method"] == method and t["test"] == test:
            return t
    raise KeyError((role, method, test))


def comparisons(lang: str) -> str:
    d = load(RES / "main-v1-test" / "final_eval_test.json")
    W = L[lang]
    rows = []
    specs = (("primary", M6, "non-inferiority", "primary"),
             ("secondary_ni", US, "non-inferiority", "secondary"),
             ("secondary_sup", M6, "superiority", "secondary"))
    for key, m, test, role in specs:
        t = holm_of(d, role, m, test)
        for i, g in enumerate(GENS):
            x = d["generators"][g]["methods"][m]
            if test == "non-inferiority":
                diff, (lo, hi) = x["a3_minus_method"], x["ci_a3_minus_method"]
                ok = t["decision"][g]
                narrow = ok and (DELTA - hi < 0.001 or 0.025 - t["holm"][g]["p_holm"] < 0.001)
                dec = W["dec"]["ni_narrow" if narrow else "ni"] if ok else W["dec"]["not"]
            else:
                diff, (lo, hi) = x["diff_vs_A3"], x["ci_vs_A3"]
                dec = W["dec"]["sup"] if t["decision"][g] else W["dec"]["nodiff"]
            rows.append([W["rows"][key] if i == 0 else "", g,
                         f"{f(diff, lang, sign=True)} {ci(lo, hi, lang)}",
                         f(t["holm"][g]["p_holm"], lang, 4), dec])
    return table(W["cmp"], rows)


def cost(lang: str) -> str:
    d = load(RES / "main-v1-test" / "final_eval_test.json")
    W = L[lang]
    rows = []
    for g in GENS:
        x = d["generators"][g]["methods"][M6]
        lo, hi = x["ci_vs_A3"]
        rows.append([g, f"{f(x['diff_vs_A3'], lang, sign=True)} {ci(lo, hi, lang)}",
                     W["yes_worse"] if lo > 0 else W["no"], W["yes"] if hi > DELTA else W["no"]])
    return table(W["cost"], rows)


def learning_curve(lang: str) -> str:
    d = load(RES / "main-v1" / "learning_curve" / "learning_curve.json")
    sizes = d["sizes"]
    W = L[lang]
    rows = []
    for g in GENS:
        r = d["generators"][g]
        for v in d["variants"]:
            pts = {p["n_questions"]: p["mean"] for p in r["variants"][v]}
            rows.append([g, v] + [f(pts[n], lang) for n in sizes] + [f(r["a3_aurc"], lang)])
    return table([W["gen"], W["variant"]] + [str(n) for n in sizes] + ["A3"], rows)


def main() -> None:
    for lang in ("en", "hr"):
        d = OUT / lang
        d.mkdir(parents=True, exist_ok=True)
        files = {"rq1.md": rq1(lang), "rq2.md": rq2(lang),
                 "val_aurc.md": aurc(RES / "main-v1" / "final_eval_validation.json", lang),
                 "test_aurc.md": aurc(RES / "main-v1-test" / "final_eval_test.json", lang),
                 "test_comparisons.md": comparisons(lang), "cost.md": cost(lang),
                 "learning_curve.md": learning_curve(lang)}
        for name, text in files.items():
            (d / name).write_text(text, encoding="utf-8")
    print(f"tables -> {OUT}/{{en,hr}}")


if __name__ == "__main__":
    main()

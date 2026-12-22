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
  (results/main/main-v1/learning_curve/learning_curve.json);
- retrieval.md: pilot retrieval against the reviewed gold passages (29 KI train questions with
  gold; results/retrieval/pilot_recall.json, HyDE row from results/hyde/eval.json);
- e2e_test.md: AURC on the end-to-end contexts of the test, post hoc
  (results/main/main-v1-test/e2e_eval_test.json);
- multisource_correct.md, multisource_aurc.md: multi- vs single-source questions, validation
  (results/main/main-v1/multisource.json);
- version_status.md: KI questions answered against an exactly known vs a reconstructed document
  version, Tranzicija as reference, train + validation (results/main/main-v1/version_status.json);
- rq4_primary.md, rq4_secondary.md: the pre-registered RQ4 tests on the test split, per decision
  method and generator (results/main/main-v1-test/rq4_eval_test.json);
- sensitivity_validation.md, sensitivity_test.md: AURC under the label of record and the strict
  label (correct only with score 1), exploratory, post hoc
  (results/main/<run>/sensitivity_strict_{validation,test}.json);
- m6_coefficients.md: standardised coefficients of the frozen M6 per generator, sorted by mean
  absolute value, with the sign checked against the signal-table direction, exploratory, train
  (results/main/main-v1/m6_coefficients.json).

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
        "retr": ["Retrieval", "R@1", "R@3", "R@5", "R@10", "R@20", "hit@5", "MRR",
                 "unrated in top 5"],
        "retr_rows": {"bm25_raw": "BM25 (word forms)", "bm25_lemma": "BM25 (lemmas)",
                      "dense": "BGE-M3 (dense)", "rrf": "Hybrid RRF (BM25 lemmas + BGE-M3), used",
                      "rrf_rerank": "Hybrid RRF + reranker (bge-reranker-v2-m3)",
                      "hyde": "Hybrid RRF, question + HyDE (Qwen)"},
        "sub": {"multi": "multi-source", "single": "single-source"},
        "vs": {"KI exact": "KI, exact", "KI reconstructed": "KI, reconstructed",
               "Tranzicija (reference)": "Tranzicija (ref.)"},
        "vs_head": ["Subgroup (questions)", "A3 AURC", "random"],
        "rq4": {"dec": "Decisions", "test": "Test", "all": "all three", "met": "met",
                "not": "not met",
                "names": {"a_wo": "(a) reason R3 vs R0, without S3 (claim)",
                          "a_w": "(a) reason R3 vs R0, with S3",
                          "b1": "(b) hit@1, P1 vs P4", "c1": "(c) 1 − chrF, P1 vs random",
                          "b2": "(b) hit@1, P2 vs P4", "c2": "(c) 1 − chrF, P2 vs random",
                          "c2n": "(c) numeric facts, P2 vs random",
                          "c2a": "(c) abstention phrase, P2 vs random"}},
        "label": "Label", "lab": {"record (correct >= 0.5)": "score ≥ 0.5 (record)",
                                  "strict (correct = 1)": "score = 1 (strict)"},
        "corr": "correct (n)",
        "ms_head": ["Generator", "Questions", "contexts", "positive rate", "random"],
        "diff": "A3 − M6 [95 % CI]",
        "diff_us": "A3 − (u_support + s) [95 % CI]",
        "n": "n (questions)",
        "cal": ["Generator", "Positive rate", "Method", "Mean score", "ECE [95 % CI]",
                "Brier [95 % CI]"],
        "platt": "A3, Platt scaling",
    },
    "hr": {
        "gen": "Generator", "pos": "udio točnih", "rand": "slučajno", "orc": "orakul",
        "m": {A3: "samoprovjera", M6: "XES", US: "samoprovjera s dostatnošću"},
        "cond": {"S0": "S0", "S1": "S1", "S2 synthetic": "S2 umjetni", "S3": "S3", "S4": "S4",
                 "S5": "S5", "E2E": "E2E", "B0": "B0"},
        "rq2": ["ρ(r, φ)", "ρ(r, LOO)", "ρ(φ, LOO)", "vrh r = vrh φ", "hit@1 r", "hit@1 φ",
                "hit@1 LOO"],
        "cmp": ["Usporedba", "Generator", "Razlika [95 % CI]", "Holm p", "Odluka"],
        "rows": {"primary": "**Glavna:** samoprovjera − XES < δ",
                 "secondary_ni": "Sporedna: samoprovjera − (s dostatnošću) < δ",
                 "secondary_sup": "Sporedna: XES − samoprovjera < 0"},
        "dec": {"ni": "neinferioran", "ni_narrow": "neinferioran (tijesno)", "not": "nije pokazano",
                "sup": "XES niži", "nodiff": "razlika nije dokazana"},
        "cost": ["Generator", "XES − samoprovjera [95 % CI]", "interval isključuje 0",
                 "gornja granica iznad δ"],
        "yes": "da", "no": "ne", "yes_worse": "da (XES lošiji)",
        "variant": "Varijanta",
        "retr": ["Dohvat", "R@1", "R@3", "R@5", "R@10", "R@20", "hit@5", "MRR",
                 "neocijenjeni u prvih 5"],
        "retr_rows": {"bm25_raw": "BM25 (oblici riječi)", "bm25_lemma": "BM25 (leme)",
                      "dense": "BGE-M3 (gusti)", "rrf": "Hibridni RRF (BM25 leme + BGE-M3), korišten",
                      "rrf_rerank": "Hibridni RRF + preporedavanje (bge-reranker-v2-m3)",
                      "hyde": "Hibridni RRF, pitanje + HyDE (Qwen)"},
        "sub": {"multi": "više izvora", "single": "jedan izvor"},
        "vs": {"KI exact": "KI, točna", "KI reconstructed": "KI, rekonstruirana",
               "Tranzicija (reference)": "Tranzicija (ref.)"},
        "vs_head": ["Podskupina (pitanja)", "AURC samoprovjere", "slučajno"],
        "rq4": {"dec": "Odluke", "test": "Test", "all": "sva tri", "met": "ispunjeno",
                "not": "nije ispunjeno",
                "names": {"a_wo": "(a) razlog: klasifikator prema najčešćem, bez S3 (tvrdnja)",
                          "a_w": "(a) razlog: klasifikator prema najčešćem, sa S3",
                          "b1": "(b) hit@1: Shapleyjevo pravilo prema najrelevantnijem",
                          "c1": "(c) 1 − chrF: Shapleyjevo pravilo prema slučajnom",
                          "b2": "(b) hit@1: pravilo izostavljanja prema najrelevantnijem",
                          "c2": "(c) 1 − chrF: pravilo izostavljanja prema slučajnom",
                          "c2n": "(c) brojčane činjenice: pravilo izostavljanja prema slučajnom",
                          "c2a": "(c) izraz suzdržavanja: pravilo izostavljanja prema slučajnom"}},
        "label": "Oznaka", "lab": {"record (correct >= 0.5)": "ocjena ≥ 0,5 (službena)",
                                   "strict (correct = 1)": "ocjena = 1 (stroga)"},
        "corr": "točni (n)",
        "ms_head": ["Generator", "Pitanja", "konteksti", "udio točnih", "slučajno"],
        "diff": "samoprovjera − XES [95 % CI]",
        "diff_us": "samoprovjera − (s dostatnošću) [95 % CI]",
        "n": "n (pitanja)",
        "cal": ["Generator", "Udio točnih", "Metoda", "Srednja ocjena", "ECE [95 % CI]",
                "Brier [95 % CI]"],
        "platt": "samoprovjera, Plattovo skaliranje",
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


# generator names as written in the text (the run keys stay lower case in the result files)
SHOW = {"qwen": "Qwen", "gemma": "Gemma", "eurollm": "EuroLLM"}


def table(head: list[str], rows: list[list[str]]) -> str:
    head = [SHOW.get(c, c) for c in head]
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join(["---"] * len(head)) + " |"]
    rows = [[SHOW.get(c, c) for c in r] for r in rows]
    return "\n".join(out + ["| " + " | ".join(r) + " |" for r in rows]) + "\n"


def rq1(lang: str, what: str = "correct") -> str:
    """One measure per table ("correct" or "flagged"): two numbers in one cell ("0.283 / 0.245")
    forced the table to 8 pt and broke every cell over two lines."""
    d = load(RES / "main-v1" / "rq1_descriptive.json")
    conds = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
    rows = []
    for g in GENS:
        v = d["generators"][g]["validation"]
        rows.append([g] + [f(v[c][what]["mean"], lang) for c in conds])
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


def calibration(lang: str) -> str:
    d = load(RES / "main-v1" / "calibration_validation.json")
    W = L[lang]
    names = {**W["m"], "A3 Platt": W["platt"]}
    sep = "; " if lang == "hr" else ", "

    def ci0(lo: float, hi: float) -> str:  # unsigned: ECE and Brier are never negative
        return f"[{f(lo, lang)}{sep}{f(hi, lang)}]"
    rows = []
    for g in GENS:
        r = d["generators"][g]
        for i, (k, m) in enumerate(r["methods"].items()):
            rows.append([g if i == 0 else "", f(r["positive_rate"], lang) if i == 0 else "",
                         names[k], f(m["mean_score"], lang),
                         f"{f(m['ece'], lang)} {ci0(*m['ece_ci'])}",
                         f"{f(m['brier'], lang)} {ci0(*m['brier_ci'])}"])
    return table(W["cal"], rows)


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
            rows.append([g, W["m"].get(v, v)] + [f(pts[n], lang) for n in sizes]
                        + [f(r["a3_aurc"], lang)])
    return table([W["gen"], W["variant"]] + [str(n) for n in sizes] + [W["m"][A3]], rows)


def retrieval(lang: str) -> str:
    d = load(ROOT / "results" / "retrieval" / "pilot_recall.json")["summary"]
    h = load(ROOT / "results" / "hyde" / "eval.json")["summary"]["question+hyde-qwen rrf"]
    W = L[lang]
    rows = []
    for k in ("bm25_raw", "bm25_lemma", "dense", "rrf", "rrf_rerank", "hyde"):
        x = h if k == "hyde" else d[k]
        rows.append([W["retr_rows"][k]]
                    + [f(x[f"recall@{n}"], lang) for n in (1, 3, 5, 10, 20)]
                    + [f(x["hit@5"], lang), f(x["mrr"], lang),
                       str(x["unjudged_in_top5"]) if "unjudged_in_top5" in x else "–"])
    return table(W["retr"], rows)


def e2e_test(lang: str) -> str:
    """n (one context per question) and the positive rate (1 - random) are in the caption and the
    source file; the table keeps what is compared."""
    d = load(RES / "main-v1-test" / "e2e_eval_test.json")
    W = L[lang]
    rows = []
    for g in GENS:
        r = d["generators"][g]
        cis = []
        for m in (M6, US):
            x = r["methods"][m]
            cis.append(f"{f(x['a3_minus_method'], lang, sign=True)} "
                       f"{ci(*x['ci_a3_minus_method'], lang)}")
        rows.append([g, f(r["random_risk"], lang), f(r["oracle_aurc"], lang)]
                    + [f(r["methods"][m]["aurc"], lang) for m in (A3, M6, US)] + cis)
    return table([W["gen"], W["rand"], W["orc"]]
                 + [W["m"][m] for m in (A3, M6, US)] + [W["diff"], W["diff_us"]], rows)


def multisource_correct(lang: str) -> str:
    d = load(RES / "main-v1" / "multisource.json")
    conds = ("S0", "S1", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0")
    W = L[lang]
    rows = []
    for g in GENS:
        for u in ("multi", "single"):
            v = d["generators"][g]["correct"]["validation"][u]
            n = d["questions_by_split"]["validation"][u]
            rows.append([g if u == "multi" else "", f"{W['sub'][u]} ({n})"]
                        + [f(v[c]["mean"], lang) if c in v else "–" for c in conds])
    return table([W["gen"], W["ms_head"][1]] + [W["cond"][c] for c in conds], rows)


def multisource_aurc(lang: str) -> str:
    """Positive rate and oracle AURC per subgroup are in the source file."""
    d = load(RES / "main-v1" / "multisource.json")
    W = L[lang]
    rows = []
    for g in GENS:
        for u in ("multi", "single"):
            x = d["generators"][g]["aurc_validation"][u]
            rows.append([g if u == "multi" else "", f"{W['sub'][u]} ({x['n_questions']})",
                         str(x["n"]), f(x["random_risk"], lang)]
                        + [f(x["aurc"][m], lang) for m in (A3, M6, US)]
                        + [(f"{f(x['a3_minus_m6'], lang, sign=True)} "
                            f"{ci(*x['ci_a3_minus_m6'], lang)}")])
    return table([W["gen"], W["ms_head"][1], W["ms_head"][2], W["rand"]]
                 + [W["m"][m] for m in (A3, M6, US)] + [W["diff"]], rows)


def sensitivity(path: Path, lang: str) -> str:
    """Oracle AURC and the A3 - (u_support + s) difference are in the source file."""
    d = load(path)
    W = L[lang]
    rows = []
    for g in GENS:
        for i, (lab, x) in enumerate(d["generators"][g]["labels"].items()):
            dm = x["a3_minus"][M6]
            rows.append([g if i == 0 else "", W["lab"][lab],
                         f"{f(x['positive_rate'], lang)} ({x['n_positive']})",
                         f(x["random_risk"], lang)]
                        + [f(x["aurc"][m], lang) for m in (A3, M6, US)]
                        + [f"{f(dm['diff'], lang, sign=True)} {ci(*dm['ci'], lang)}"])
    return table([W["gen"], W["label"], W["corr"], W["rand"]]
                 + [W["m"][m] for m in (A3, M6, US)] + [W["diff"]], rows)


def version_status(lang: str) -> str:
    """Correct share per condition and A3 AURC (pooled S0–S5), train + validation; intervals,
    the other conditions and the validation AURC of M6 are in the source file."""
    d = load(RES / "main-v1" / "version_status.json")
    W = L[lang]
    conds = ("S0", "S1", "S3", "S5", "E2E")
    rows = []
    for g in GENS:
        r = d["generators"][g]
        for i, u in enumerate(W["vs"]):
            a = r["aurc"][u]["a3_train_validation"]
            rows.append([g if i == 0 else "", f"{W['vs'][u]} ({a['n_questions']})"]
                        + [f(r["correct"][u][c]["mean"], lang) for c in conds]
                        + [f(a["aurc"][A3], lang), f(a["random_risk"], lang)])
    return table([W["gen"], W["vs_head"][0]] + [W["cond"][c] for c in conds]
                 + W["vs_head"][1:], rows)


RQ4_TESTS = {  # name -> (part, path into the part)
    "a_wo": ("a", ("tests", "R3 all vs R0, without S3")),
    "a_w": ("a", ("tests", "R3 all vs R0, with S3")),
    "b1": ("b", ("tests", "P1 vs P4")), "b2": ("b", ("tests", "P2 vs P4")),
    "c1": ("c", ("candidates", "P1", "tests", "chrf_dist")),
    "c2": ("c", ("candidates", "P2", "tests", "chrf_dist")),
    "c2n": ("c", ("candidates", "P2", "tests", "numeric")),
    "c2a": ("c", ("candidates", "P2", "tests", "abstain_flag")),
}


def rq4(lang: str, names: tuple[str, ...]) -> str:
    """Difference [95 % CI], ✓ = interval above 0 and Holm rejection (as rq4_eval.py)."""
    d = load(RES / "main-v1-test" / "rq4_eval_test.json")
    W, Q = L[lang], L[lang]["rq4"]
    rows = []
    for dec in (M6, A3):
        for i, nm in enumerate(names):
            part, path = RQ4_TESTS[nm]
            cells, ok = [], []
            for g in GENS:
                x = d["generators"][g]["parts"][dec][part]
                for k in path:
                    x = x[k]
                ok.append(bool(x["decision"]))
                cells.append(f"{f(x['diff'], lang, sign=True)} {ci(*x['ci'], lang)}"
                             + (" ✓" if x["decision"] else ""))
            rows.append([W["m"][dec] if i == 0 else "", Q["names"][nm]] + cells
                        + [Q["met"] if all(ok) else Q["not"]])
    return table([Q["dec"], Q["test"]] + list(GENS) + [Q["all"]], rows)


def m6_coefficients(lang: str) -> str:
    d = load(RES / "main-v1" / "m6_coefficients.json")
    G = d["generators"]
    feats = G[GENS[0]]["features"]
    order = sorted(feats, key=lambda c: -sum(abs(G[g]["coef"][c]) for g in GENS))
    # the group is the first letter of the signal name, so no group column (room for VIF)
    head = (["Signal", "Direction"] if lang == "en" else ["Signal", "Smjer"])
    boot = all(G[g].get("boot") for g in GENS)

    def stable(g: str, i: int) -> bool:  # bootstrap 95 % interval excludes 0
        b = G[g]["boot"]
        return b["lo"][i] > 0 or b["hi"][i] < 0

    rows = []
    for c in order:
        i = feats.index(c)
        cells = [f(G[g]["coef"][c], lang, sign=True) + ("*" if boot and stable(g, i) else "")
                 + (" †" if c in G[g]["opposite_sign"] else "") for g in GENS]
        vifs = [G[g]["vif"][i] for g in GENS] if all("vif" in G[g] for g in GENS) else []
        vif = ([f"{f(min(vifs), lang, nd=1)}–{f(max(vifs), lang, nd=1)}"] if vifs else [])
        rows.append([f"`{c}`", "+" if d["direction"][c] > 0 else "−"] + cells + vif)
    tail = (["VIF"] if all("vif" in G[g] for g in GENS) else [])
    return table(head + list(GENS) + tail, rows)


def main() -> None:
    for lang in ("en", "hr"):
        d = OUT / lang
        d.mkdir(parents=True, exist_ok=True)
        files = {"rq1.md": rq1(lang), "rq1_correct.md": rq1(lang, "correct"),
                 "rq1_flagged.md": rq1(lang, "flagged"), "rq2.md": rq2(lang),
                 "val_aurc.md": aurc(RES / "main-v1" / "final_eval_validation.json", lang),
                 "test_aurc.md": aurc(RES / "main-v1-test" / "final_eval_test.json", lang),
                 "test_comparisons.md": comparisons(lang), "cost.md": cost(lang),
                 "learning_curve.md": learning_curve(lang), "retrieval.md": retrieval(lang)}
        optional = {"e2e_test.md": (RES / "main-v1-test" / "e2e_eval_test.json", e2e_test),
                    "multisource_correct.md": (RES / "main-v1" / "multisource.json",
                                               multisource_correct),
                    "multisource_aurc.md": (RES / "main-v1" / "multisource.json",
                                            multisource_aurc)}
        rq4src = RES / "main-v1-test" / "rq4_eval_test.json"
        optional["rq4_primary.md"] = (rq4src, lambda lang: rq4(lang, ("a_wo", "a_w", "b1", "c1")))
        optional["rq4_secondary.md"] = (rq4src, lambda lang: rq4(lang, ("b2", "c2", "c2n", "c2a")))
        optional["version_status.md"] = (RES / "main-v1" / "version_status.json",
                                         version_status)
        optional["m6_coefficients.md"] = (RES / "main-v1" / "m6_coefficients.json",
                                          m6_coefficients)
        optional["calibration.md"] = (RES / "main-v1" / "calibration_validation.json",
                                      calibration)
        for split, run in (("validation", "main-v1"), ("test", "main-v1-test")):
            src = RES / run / f"sensitivity_strict_{split}.json"
            optional[f"sensitivity_{split}.md"] = (
                src, lambda lang, src=src: sensitivity(src, lang))
        for name, (src, fn) in optional.items():
            if src.exists():
                files[name] = fn(lang)
        for name, text in files.items():
            (d / name).write_text(text, encoding="utf-8")
    print(f"tables -> {OUT}/{{en,hr}}")


if __name__ == "__main__":
    main()

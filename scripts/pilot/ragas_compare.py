"""RAGAS against our judge, our groundedness check and XES (pilot-v2; reads only).

1. Correctness vs M.P.'s manual ratings: the independent round 3 (40 answers, rated alone) and
   round 2 (148 answers, rated after seeing judge proposals). Scorers: our judges (their
   `correct`, 0 / 0.5 / 1) and RAGAS factual_correctness (F1, precision, recall). Measures:
   Cohen's kappa on "correct >= 0.5" (RAGAS cut at 0.5, the same rule as the judges), AUROC for
   the rater's "correct >= 0.5" (threshold-free), Spearman with the rater's 3-level score.
   Round 3 gets bootstrap 95 % CIs (2,000 resamples, seed 42).
2. RAGAS faithfulness vs our groundedness check (share of supported claims, and "at least one
   claim not supported"), pilot-v2 context answers.
3. RAGAS faithfulness as a confidence signal: AURC on the pooled controlled contexts of the
   pilot analysis (labels from the Astra v3 judge), alone and combined with u_support
   (leave-one-question-out logistic regression, as for XES), and its Spearman correlation with
   u_support.
4. Language of the claims RAGAS writes (its prompts are English, the texts Croatian): a
   function-word count per claim, Croatian (diacritics or Croatian function words) vs English
   (at least two English function words). A rough heuristic, reported as such.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src:$PWD/scripts/pilot $SIF \
        $WORK/venvs/pilot/bin/python scripts/pilot/ragas_compare.py [--ragas luna]
Output: results/pilot/ragas_compare_<tag>.json and .md
"""

from __future__ import annotations

import argparse
import json
import re

import numpy as np
from analyze import loqo_scores  # sibling script
from judge_agreement import HUMAN_SCORE, JUDGES, JUDGES_V3, jcorrect, judge_records, load, supported

from croer.evaluation.selective import aurc
from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR

PILOT = RESULTS_DIR / "pilot"
MODELS = ["qwen", "gemma", "eurollm"]
BOOT = 2000
GROUND_OK = "podrzana"


def kappa(a: list[bool], b: list[bool]) -> float | None:
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    po = float(np.mean(a == b))
    pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return None if pe == 1 else (po - pe) / (1 - pe)


def auroc(score, pos) -> float | None:
    s, p = np.asarray(score, float), np.asarray(pos, bool)
    if p.all() or not p.any():
        return None
    order = s.argsort(kind="mergesort")
    ranks = np.empty(len(s))
    ranks[order] = np.arange(1, len(s) + 1)
    for v in np.unique(s):  # average ranks for ties
        m = s == v
        ranks[m] = ranks[m].mean()
    n1, n0 = p.sum(), (~p).sum()
    return float((ranks[p].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def spearman(x, y) -> float | None:
    def rank(v):
        v = np.asarray(v, float)
        o = v.argsort(kind="mergesort")
        r = np.empty(len(v))
        r[o] = np.arange(len(v))
        for u in np.unique(v):
            r[v == u] = r[v == u].mean()
        return r
    rx, ry = rank(x), rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def measures(h: list[float], s: list[float]) -> dict:
    return {"n": len(h), "kappa_ge_0.5": kappa([x >= 0.5 for x in h], [x >= 0.5 for x in s]),
            "auroc": auroc(s, [x >= 0.5 for x in h]), "spearman": spearman(h, s)}


def boot_ci(h, s, seed=42) -> dict:
    rng = np.random.default_rng(seed)
    h, s = np.asarray(h), np.asarray(s)
    out = {"kappa_ge_0.5": [], "auroc": [], "spearman": []}
    for _ in range(BOOT):
        i = rng.integers(0, len(h), len(h))
        m = measures(list(h[i]), list(s[i]))
        for k, vals in out.items():
            if m[k] is not None:
                vals.append(m[k])
    return {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in out.items()}


def ragas_rows(tag: str) -> dict:
    out = {}
    for run in ("pilot-v2", "pilot-v1-c2"):
        d = PILOT / run / f"ragas_{tag}"
        for f in sorted(d.glob("*.jsonl")) if d.exists() else []:
            for r in load(f):
                out[(run, f.stem, r["scenario_id"])] = r
    return out


def correctness(tag: str, R: dict) -> dict:
    rounds = {
        "round3_independent": ("judge_check3_sample.jsonl", "judge_check3_key.jsonl",
                               "judge_check_ratings_v3.jsonl", JUDGES_V3),
        "round2": ("judge_check_sample.jsonl", "judge_check_key.jsonl",
                   "judge_check_ratings_v2.jsonl", JUDGES)}
    res = {}
    for name, (fs, fk, fr, judges) in rounds.items():
        items = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / fs)}
        keys = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / fk)}
        rated = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / fr) if r.get("status") == "done"}
        js = {j: judge_records(j, keys) for j in judges}
        rr = {i: R.get((k["run"], k["model"], k["scenario_id"])) for i, k in keys.items()}
        # the same items for every scorer: rated, with a supported fact, judged by all, RAGAS ok
        ids = [i for i in rated if supported(items[i]) and all(i in J for J in js.values())
               and rr.get(i) and rr[i].get("fc_f1") is not None]
        h = [HUMAN_SCORE[rated[i]["overall"]] for i in ids]
        scorers = {f"judge_{j}": [jcorrect(J[i]) for i in ids] for j, J in js.items()}
        for k in ("fc_f1", "fc_precision", "fc_recall"):
            scorers[f"ragas_{k}"] = [rr[i][k] if rr[i][k] is not None else 0.0 for i in ids]
        f1 = scorers["ragas_fc_f1"]
        res[name] = {"n_rated": len(rated), "n_used": len(ids),
                     "human_correct_share": float(np.mean([x >= 0.5 for x in h])) if h else None,
                     "ragas_f1_ge_0.5_share": float(np.mean([x >= 0.5 for x in f1])) if f1 else None,
                     "ragas_f1_zero_share": float(np.mean([x == 0 for x in f1])) if f1 else None,
                     "scorers": {n: measures(h, s) for n, s in scorers.items()}}
        if name.startswith("round3"):
            res[name]["ci95"] = {n: boot_ci(h, s) for n, s in scorers.items()}
    return res


def grounded_vs_faith(R: dict) -> dict:
    res = {}
    for m in MODELS + ["qwen27"]:
        f = PILOT / "pilot-v2" / "grounded" / f"{m}.jsonl"
        if not f.exists():
            continue
        ours, theirs = [], []
        for r in load(f):
            claims = (r.get("grounded") or {}).get("claims") or []
            x = R.get(("pilot-v2", m, r["scenario_id"]))
            if not claims or not x or x.get("faithfulness") is None:
                continue
            ours.append(sum(c.get("status") == GROUND_OK for c in claims) / len(claims))
            theirs.append(x["faithfulness"])
        o, t = np.asarray(ours), np.asarray(theirs)
        res[m] = {"n": len(o), "ours_mean_supported_share": float(o.mean()),
                  "ragas_mean_faithfulness": float(t.mean()),
                  "ours_any_unsupported": float(np.mean(o < 1)),
                  "ragas_any_unsupported": float(np.mean(t < 1)),
                  "kappa_any_unsupported": kappa(list(o < 1), list(t < 1)),
                  "spearman": spearman(o, t)}
    return res


def faith_signal(R: dict) -> dict:
    a = json.loads((PILOT / "pilot-v2" / "analysis_judged_astra_v3_thr0.5.json").read_text())
    res = {}
    for m in MODELS:
        rows = [r for r in a["models"][m]["feature_rows"] if r["in_pooled"]]
        y = np.array([1.0 if (r["correct"] or 0) >= 0.5 else 0.0 for r in rows])
        faith = np.array([(R.get(("pilot-v2", m, r["scenario_id"])) or {}).get("faithfulness")
                          for r in rows], dtype=float)
        u = np.array([np.nan if r.get("u_support") is None else r["u_support"] for r in rows])
        groups = [r["scenario_id"].split("|")[0] for r in rows]
        sc = {k: np.array([r["scores"][k] for r in rows]) for k in ("A1", "A3", "XES")}
        sc["RAGAS_faith"] = np.nan_to_num(faith, nan=-1e9)
        sc["A3+RAGAS_faith"] = loqo_scores(np.column_stack([u, faith]), y, groups)
        ok = ~np.isnan(faith) & ~np.isnan(u)
        res[m] = {"n": len(rows), "n_faith_missing": int(np.isnan(faith).sum()),
                  "spearman_u_support_faith": spearman(u[ok], faith[ok]),
                  "aurc": {k: aurc(v, y) for k, v in sc.items()}}
    return res


HR_WORDS = re.compile(r"[čćžšđČĆŽŠĐ]|\b(je|su|se|na|za|od|ili|nije|prema|koji|koja|koje)\b")
EN_WORDS = re.compile(r"\b(the|is|are|of|and|must|be|for|to|in)\b")


def claim_language(R: dict) -> dict:
    """Share of claims written in English, per kind of claim (pilot-v2 rows only)."""
    res = {}
    for kind, field in (("faithfulness statements", "faith_statements"),
                        ("factual correctness, answer claims", "fc_answer_claims"),
                        ("factual correctness, reference claims", "fc_reference_claims")):
        n = en = hr = 0
        for (run, _m, _s), r in R.items():
            if run != "pilot-v2":
                continue
            for c in r.get(field) or []:
                t = c.get("statement", "") if isinstance(c, dict) else str(c)
                is_hr, is_en = bool(HR_WORDS.search(t)), len(EN_WORDS.findall(t)) >= 2
                n += 1
                en += is_en and not is_hr
                hr += is_hr and not is_en
        res[kind] = {"n": n, "english_share": en / n if n else None,
                     "croatian_share": hr / n if n else None}
    return res


def fmt(v, d=2):
    return "–" if v is None else f"{v:.{d}f}"


def report(out: dict) -> list[str]:
    md = [f"# RAGAS ({out['ragas_tag']}) vs our judge, groundedness and XES (pilot-v2)", ""]
    for name, r in out["correctness"].items():
        md += [(f"## Correctness vs manual ratings: {name} (n = {r['n_used']} of "
                f"{r['n_rated']}; rater correct ≥ 0.5: {fmt(r['human_correct_share'])})"), "",
               "| Scorer | κ (≥ 0.5) | AUROC | Spearman |", "|---|---|---|---|"]
        ci = r.get("ci95", {})
        for n, m in r["scorers"].items():
            c = ci.get(n, {})

            def cell(k, m=m, c=c):
                return fmt(m[k]) + (f" [{fmt(c[k][0])}, {fmt(c[k][1])}]" if k in c else "")
            md.append(f"| {n} | {cell('kappa_ge_0.5')} | {cell('auroc')} | {cell('spearman')} |")
        md.append("")
    md += ["## RAGAS faithfulness vs our groundedness check", "",
           ("| Model | n | ours: mean supported | RAGAS: mean faithfulness | "
            "ours: ≥1 unsupported | RAGAS: ≥1 unsupported | κ (≥1 unsupported) | Spearman |"),
           "|---|---|---|---|---|---|---|---|"]
    for m, r in out["groundedness"].items():
        md.append(f"| {m} | {r['n']} | {fmt(r['ours_mean_supported_share'])} | "
                  f"{fmt(r['ragas_mean_faithfulness'])} | {fmt(r['ours_any_unsupported'])} | "
                  f"{fmt(r['ragas_any_unsupported'])} | {fmt(r['kappa_any_unsupported'])} | "
                  f"{fmt(r['spearman'])} |")
    md += ["", "## RAGAS faithfulness as a confidence signal (AURC, lower is better)", "",
           ("| Model | n | A1 | A3 | XES | RAGAS faith | A3 + RAGAS faith | "
            "Spearman(u_support, faith) |"), "|---|---|---|---|---|---|---|---|"]
    for m, r in out["signal"].items():
        a = r["aurc"]
        md.append(f"| {m} | {r['n']} | {fmt(a['A1'], 3)} | {fmt(a['A3'], 3)} | {fmt(a['XES'], 3)} "
                  f"| {fmt(a['RAGAS_faith'], 3)} | {fmt(a['A3+RAGAS_faith'], 3)} "
                  f"| {fmt(r['spearman_u_support_faith'])} |")
    r3 = out["correctness"].get("round3_independent", {})
    md += ["", (f"Round 3: RAGAS F1 ≥ 0.5 for {fmt(r3.get('ragas_f1_ge_0.5_share'))} of the answers "
                f"(rater: {fmt(r3.get('human_correct_share'))}); F1 = 0 for "
                f"{fmt(r3.get('ragas_f1_zero_share'))}."),
           "", "## Language of the claims RAGAS writes (heuristic)", "",
           "| Claims | n | English | Croatian |", "|---|---|---|---|"]
    for k, r in out["claim_language"].items():
        md.append(f"| {k} | {r['n']} | {fmt(r['english_share'])} | {fmt(r['croatian_share'])} |")
    return md


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ragas", default="luna", help="tag of the RAGAS run (ragas_<tag>)")
    a = ap.parse_args()
    R = ragas_rows(a.ragas)
    meta = json.loads((PILOT / "pilot-v2" / f"ragas_{a.ragas}" / "meta.json").read_text())
    out = {"ragas_tag": a.ragas, "ragas_meta": meta, "correctness": correctness(a.ragas, R),
           "groundedness": grounded_vs_faith(R), "signal": faith_signal(R),
           "claim_language": claim_language(R)}
    (PILOT / f"ragas_compare_{a.ragas}.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    md = report(out)
    (PILOT / f"ragas_compare_{a.ragas}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

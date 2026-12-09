"""Groundedness report (groundedness-v1) for one pilot run: CPU only, no API calls.

- per model x scenario: answers checked, share of answers with at least one ungrounded claim
  (unsupported or contradicting a passage), mean ungrounded claims per answer, and the same
  for contradicting claims alone;
- 2x2 table per model and overall: correct (judge, label of record, >= threshold) x grounded;
- 20 random ungrounded claims (seed 42) with the answer and the passages, for a manual check.

    python scripts/pilot/groundedness_report.py --run pilot-v2 [--judged judged_astra_v3]
Output: results/pilot/<run>/groundedness.{json,md}, grounded_check_sample.{jsonl,md}.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict

from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.evaluation import groundedness as G
from croer.paths import ANNOTATIONS_DIR, EVAL_PATH, RESULTS_DIR

SCEN_ORDER = ["S0", "S1", "S2", "S3", "S4", "S5", "E2E"]


def rows_of(base, judged: str, label: str, thr: float):
    out = []
    for path in sorted((base / "grounded").glob("*.jsonl")):
        jpath = base / judged / path.name
        jud = ({json.loads(x)["scenario_id"]: json.loads(x).get("judge") or {}
                for x in jpath.read_text(encoding="utf-8").splitlines()}
               if jpath.exists() else {})
        for x in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            # recompute the counts from the stored claims with the current summary()
            r["grounded"].update(G.summary(r["grounded"]["claims"]))
            c = (jud.get(r["scenario_id"]) or {}).get(label)
            out.append({**r, "correct_bin": None if c is None else c >= thr})
    return out


def agg(rs):
    g = [r["grounded"] for r in rs if r["grounded"]["grounded"] is not None]
    n = len(g)
    if not n:
        return {"n": 0}
    return {"n": n, "n_invalid_or_empty": len(rs) - n,
            "share_ungrounded": sum(not x["grounded"] for x in g) / n,
            "mean_ungrounded": sum(x["n_ungrounded"] for x in g) / n,
            "share_contradicted": sum(x["n_contradicted"] > 0 for x in g) / n,
            "share_disputed": sum((x.get("n_disputed") or 0) > 0 for x in g) / n,
            "mean_disputed": sum(x.get("n_disputed") or 0 for x in g) / n,
            "mean_contradicted": sum(x["n_contradicted"] for x in g) / n,
            "mean_claims": sum(x["n_claims"] for x in g) / n,
            # share of all claims that the passages do not support
            "share_claims_ungrounded": (sum(x["n_ungrounded"] for x in g)
                                        / max(1, sum(x["n_claims"] for x in g)))}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 % Wilson score interval for a proportion k / n."""
    if not n:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (c - h, c + h)


def precision_of_check(path) -> dict | None:
    """Precision of the "not supported" label against the check (decisions proposed by Claude,
    reviewed and accepted by M.P.; not an independent human check): unclear counted
    as errors (strict) and left out (excluding unclear)."""
    if not path.exists():
        return None
    labs = [json.loads(x).get("manual_check", {}).get("label")
            for x in path.read_text(encoding="utf-8").splitlines()]
    labs = [x for x in labs if x]
    if not labs:
        return None
    k = labs.count("unsupported")
    n_clear = k + labs.count("supported")
    return {"n": len(labs), "unsupported": k, "supported": labs.count("supported"),
            "unclear": labs.count("unclear"),
            "provenance": "proposed by Claude, reviewed and accepted by M.P.; not an "
                          "independent human check",
            "strict": {"p": k / len(labs), "ci95": wilson(k, len(labs))},
            "excluding_unclear": {"p": k / n_clear if n_clear else None,
                                  "ci95": wilson(k, n_clear), "n": n_clear}}


def table2x2(rs):
    t = {(c, g): 0 for c in (True, False) for g in (True, False)}
    for r in rs:
        g = r["grounded"]["grounded"]
        if g is not None and r["correct_bin"] is not None:
            t[(r["correct_bin"], g)] += 1
    return {"correct_grounded": t[(True, True)], "correct_ungrounded": t[(True, False)],
            "wrong_grounded": t[(False, True)], "wrong_ungrounded": t[(False, False)]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--judged", default="judged_astra_v3",
                    help="judge folder for the 2x2 table (label of record: v3 verdicts)")
    ap.add_argument("--label", default="correct", choices=["correct", "correct_facts_only"])
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--sample", type=int, default=20)
    a = ap.parse_args()
    base = RESULTS_DIR / "pilot" / a.run
    rs = rows_of(base, a.judged, a.label, a.threshold)
    models = sorted({r["model_key"] for r in rs})

    by_ms = defaultdict(list)
    for r in rs:
        by_ms[(r["model_key"], r["scenario"])].append(r)
        by_ms[(r["model_key"], "all")].append(r)
        by_ms[("all", r["scenario"])].append(r)
        by_ms[("all", "all")].append(r)
    res = {"run": a.run, "judged": a.judged, "label": a.label, "threshold": a.threshold,
           "per_model_scenario": {f"{m}|{s}": agg(v) for (m, s), v in by_ms.items()},
           "table_2x2": {m: table2x2([r for r in rs if m == "all" or r["model_key"] == m])
                         for m in models + ["all"]}}

    # manual-check sample: 20 random ungrounded claims, one per answer at most
    qs = {json.loads(x)["question_id"]: json.loads(x)
          for x in EVAL_PATH.read_text(encoding="utf-8").splitlines()}
    scen = {json.loads(x)["scenario_id"]: json.loads(x)
            for x in (SCEN_DIR / "scenarios.jsonl").read_text(encoding="utf-8").splitlines()}
    pool = [(r, c) for r in rs for c in (r["grounded"]["claims"] or [])
            if c["status"] in ("nepodrzana", "proturjeci")]
    rng = random.Random(42)
    rng.shuffle(pool)
    seen, sample = set(), []
    for r, c in pool:
        k = (r["model_key"], r["scenario_id"])
        if k not in seen:
            seen.add(k)
            sample.append((r, c))
        if len(sample) == a.sample:
            break

    sfx = "" if a.judged == "judged_astra_v3" and a.label == "correct" else (
        f"_{a.judged}" + ("" if a.label == "correct" else f"_{a.label}"))
    res["manual_check_precision"] = precision_of_check(
        ANNOTATIONS_DIR / f"grounded_check_{a.run}_key.jsonl")
    (base / f"groundedness{sfx}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Groundedness (groundedness-v1), {a.run}", "",
          ("**Not supported by the passages** = a claim no passage the generator saw supports "
           "(unsupported, or contradicting a passage). Not called hallucination: general "
           "knowledge outside the passages can be true. **Disputed** = supported by one passage "
           "and contradicted by another (counted as supported). Judge: gpt-6.2-astra, without "
           "the official answer. An outcome only, not an XES input."), "",
          ("| model | scenario | n | share >=1 not supported | mean not supported | share of "
           "claims not supported | share >=1 contradicting | share >=1 disputed | mean disputed "
           "| mean claims |"),
          "|---|---|---|---|---|---|---|---|---|---|"]
    for m in models + ["all"]:
        for s in [s for s in SCEN_ORDER if (m, s) in by_ms] + ["all"]:
            g = res["per_model_scenario"][f"{m}|{s}"]
            if g["n"]:
                md.append(f"| {m} | {s} | {g['n']} | {g['share_ungrounded']:.2f} | "
                          f"{g['mean_ungrounded']:.2f} | {g['share_claims_ungrounded']:.2f} | "
                          f"{g['share_contradicted']:.2f} | "
                          f"{g['share_disputed']:.2f} | {g['mean_disputed']:.2f} | "
                          f"{g['mean_claims']:.1f} |")
    md += ["", f"## Correct ({a.judged}, {a.label} >= {a.threshold}) x supported by passages",
           "", ("| model | correct, supported | correct, not supported | wrong, supported | "
                "wrong, not supported |"), "|---|---|---|---|---|"]
    for m, t in res["table_2x2"].items():
        md.append(f"| {m} | {t['correct_grounded']} | {t['correct_ungrounded']} | "
                  f"{t['wrong_grounded']} | {t['wrong_ungrounded']} |")
    pc = res["manual_check_precision"]
    if pc:
        st, ex = pc["strict"], pc["excluding_unclear"]
        md += ["", "## Precision of the check (manual check of random 'not supported' claims)", "",
               (f"Decisions on {pc['n']} claims (proposed by Claude, reviewed and accepted by "
                f"M.P.; agreement with another model reviewed by a human, not an independent "
                f"human check): {pc['unsupported']} really not "
                f"supported, {pc['supported']} supported after all, {pc['unclear']} unclear."), "",
               (f"- unclear counted as errors: {st['p']:.2f} (95 % Wilson CI "
                f"{st['ci95'][0]:.2f}–{st['ci95'][1]:.2f}, n = {pc['n']})"),
               (f"- unclear left out: {ex['p']:.2f} (95 % Wilson CI "
                f"{ex['ci95'][0]:.2f}–{ex['ci95'][1]:.2f}, n = {ex['n']})")]
    (base / f"groundedness{sfx}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    if sfx:  # the manual-check sample does not depend on the judge: written once
        print((base / f"groundedness{sfx}.md").read_text(encoding="utf-8"))
        return

    srows, smd = [], [f"# Manual check: {len(sample)} random claims not supported by the passages ({a.run}, seed 42)",
                      ""]
    for i, (r, c) in enumerate(sample, 1):
        q = qs[r["question_id"]]
        ps = scen[r["scenario_id"]]["passages"]
        srows.append({"n": i, "run": a.run, "model": r["model_key"],
                      "scenario_id": r["scenario_id"], "claim": c, "answer": r["answer"],
                      "passage_ids": r["passage_ids"]})
        smd += [f"## {i}. {r['model_key']} | {r['scenario_id']}", "",
                f"**Pitanje ({q['as_of_date']}):** {' '.join(q['question'].split())}", "",
                f"**Tvrdnja ({c['status']}):** {c['tvrdnja']}", "",
                f"**Napomena suca:** {c['napomena']}  ",
                (f"**Podržavaju:** {', '.join(c['podrzavaju']) or '-'}; "
                 f"**proturječe:** {', '.join(c['proturjece']) or '-'}"), "",
                f"**Odgovor sustava:** {r['answer']}", "", "**Odlomci:**", ""]
        smd += [f"- [D{j}] ({p['doc_id']}) {' '.join(p['text'].split())}"
                for j, p in enumerate(ps, 1)]
        smd += ["", "Provjera: stvarno nepodržana odlomcima / ipak podržana / nejasno", ""]
    (base / "grounded_check_sample.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in srows), encoding="utf-8")
    (base / "grounded_check_sample.md").write_text("\n".join(smd) + "\n", encoding="utf-8")
    print((base / "groundedness.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

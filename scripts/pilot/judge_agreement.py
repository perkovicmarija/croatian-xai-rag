"""Agreement between the LLM answer judges and M.P.'s blind ratings (judge check, Dec 2026).

Read-only: data/annotations/judge_check_sample.jsonl (what the rater saw), judge_check_key.jsonl
(run, model, scenario per item), judge_check_ratings.jsonl (ratings with status "done").
Judges (all prompt answer-judge-v2):
  astra  gpt-6.2-astra   pilot-v1-c2/judged_astra, pilot-v2/judged
  luna   gpt-6-luna      pilot-v1-c2/judged_v2,    pilot-v2/judged_luna_v2
  sol    gpt-6.2-sol     pilot-v1-c2/judged_sol,   pilot-v2/judged_sol

Analyses (percent agreement and Cohen's kappa everywhere):
1. Facts, only those with corpus support (the ones the rater saw). The judge has no "partial",
   so two variants: partial = covered, and partial = missing. Labels covered / missing /
   contradicted.
2. Overall A: the rater's overall score (1 / 0.5 / 0) vs each judge's `correct`.
3. Overall B: "rater correct" computed from the rater's fact statuses with the corpus_scores
   rule (any contradicted -> 0; all covered -> 1; some covered or partial -> 0.5; none -> 0;
   no supported fact -> excluded), vs each judge's `correct`. Reason: for questions with
   unsupported facts `correct` comes from the fact statuses and ignores wrong claims, while
   the rater's overall score counts them.
   Also reported: B-mirror, which copies corpus_scores exactly (the rater's overall score when
   every fact of the question is supported, the fact rule otherwise).
4. Wrong claims: agreement on the count in classes 0 / 1 / 2+ (also linearly weighted kappa)
   and on "any wrong claim".
5. Overall comparisons: linearly weighted kappa on the three levels, and kappa for
   "correct >= 0.5". The largest disagreements are listed with question, answer, the rater's and
   every judge's ratings.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_agreement.py
Output: results/pilot/judge_agreement.json, results/pilot/judge_agreement.md (tables) and
results/pilot/judge_disagreements.md
"""

from __future__ import annotations

import json
from collections import Counter

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR

JUDGES = {"astra": {"pilot-v1-c2": "judged_astra", "pilot-v2": "judged"},
          "luna": {"pilot-v1-c2": "judged_v2", "pilot-v2": "judged_luna_v2"},
          "sol": {"pilot-v1-c2": "judged_sol", "pilot-v2": "judged_sol"}}
# prompt v3 verdicts (9 Dec 2026), used for the independent round-3 sample
JUDGES_V3 = {"astra_v3": {"pilot-v1-c2": "judged_astra_v3", "pilot-v2": "judged_astra_v3"},
             "sol_v3": {"pilot-v1-c2": "judged_sol_v3", "pilot-v2": "judged_sol_v3"}}
FACT = {"pokrivena": "covered", "nedostaje": "missing", "proturjecna": "contradicted"}
HUMAN_SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
FACT_HR = {"covered": "pokrivena", "partial": "djelomično", "missing": "nedostaje",
           "contradicted": "proturječna", None: "–"}
JFACT_HR = {"pokrivena": "pokrivena", "nedostaje": "nedostaje", "proturjecna": "proturječna",
            None: "–"}
LEVELS = [1.0, 0.5, 0.0]


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] \
        if path.exists() else []


def kappa(a, b, labels, weights=None):
    n = len(a)
    if not n:
        return None
    idx = {lab: i for i, lab in enumerate(labels)}
    k = len(labels)

    def w(i, j):
        return abs(i - j) / (k - 1) if weights == "linear" else float(i != j)
    obs = Counter(zip(a, b))
    pa, pb = Counter(a), Counter(b)
    do = sum(w(idx[x], idx[y]) * c for (x, y), c in obs.items()) / n
    de = sum(w(idx[x], idx[y]) * pa[x] * pb[y] for x in labels for y in labels) / n ** 2
    return None if de == 0 else 1 - do / de


def block(h, j, labels, weighted=False):
    out = {"n": len(h), "agreement": sum(x == y for x, y in zip(h, j)) / len(h) if h else None,
           "kappa": kappa(h, j, labels),
           "confusion_rater_x_judge": {str(a): {str(b): sum(1 for x, y in zip(h, j)
                                                            if x == a and y == b)
                                                for b in labels} for a in labels}}
    if weighted:
        out["kappa_linear"] = kappa(h, j, labels, "linear")
    return out


def judge_records(judge: str, keys: dict) -> dict:
    cache, out = {}, {}
    folders = {**JUDGES, **JUDGES_V3}[judge]
    for iid, k in keys.items():
        f = RESULTS_DIR / "pilot" / k["run"] / folders[k["run"]] / f"{k['model']}.jsonl"
        if f not in cache:
            cache[f] = {r["scenario_id"]: r for r in load(f)}
        r = cache[f].get(k["scenario_id"])
        j = (r or {}).get("judge") or {}
        if j.get("verdict"):
            out[iid] = j
    return out


def supported(it):
    return [f for f in it["key_facts"] if f.get("corpus_support", "supported") == "supported"]


def rater_correct(it, rating):
    """The rater's correct with the single rule croer.evaluation.judge.correct_from_facts
    (supported facts + wrong claims), exactly as for the judges."""
    from croer.evaluation.judge import correct_from_facts

    st = [(rating.get("facts") or {}).get(str(f["br"])) for f in supported(it)]
    return correct_from_facts(st, rating.get("wrong_claims") or 0)


def wc_class(n):
    return "0" if n == 0 else "1" if n == 1 else "2+"


def jcorrect(j):
    return j.get("correct") if j.get("correct") is not None else 0.0


def compare(J, items, rated) -> dict | None:
    # items without any supported fact (1.4) are left out of every kappa (Marija, 9 Dec 2026)
    ids = [i for i in rated if i in J and supported(items[i])]
    if not ids:
        return None
    res = {"n_items": len(ids)}
    for name, partial in (("facts_partial_as_covered", "covered"),
                          ("facts_partial_as_missing", "missing")):
        hf, jf = [], []
        for i in ids:
            st = {c.get("br"): FACT.get(c.get("status"))
                  for c in J[i]["verdict"].get("cinjenice") or []}
            for f in supported(items[i]):
                hv = (rated[i].get("facts") or {}).get(str(f["br"]))
                if hv and st.get(f["br"]):
                    hf.append(partial if hv == "partial" else hv)
                    jf.append(st[f["br"]])
        res[name] = block(hf, jf, ["covered", "missing", "contradicted"])
    variants = {"overall_A": [(HUMAN_SCORE[rated[i]["overall"]], jcorrect(J[i])) for i in ids],
                "overall_B": [(rater_correct(items[i], rated[i]), jcorrect(J[i])) for i in ids]}
    for name, pairs in variants.items():
        pairs = [(h, j) for h, j in pairs if h is not None]
        h, j = [p[0] for p in pairs], [p[1] for p in pairs]
        res[name] = {"three_levels": block(h, j, LEVELS, weighted=True),
                     "correct_ge_0.5": block([x >= 0.5 for x in h], [x >= 0.5 for x in j],
                                             [True, False])}
    hw = [rated[i]["wrong_claims"] for i in ids]
    jw = [J[i].get("wrong_claims") for i in ids]
    if all(x is not None for x in jw):
        res["wrong_claims"] = {
            "classes_0_1_2plus": block([wc_class(x) for x in hw], [wc_class(x) for x in jw],
                                       ["0", "1", "2+"], weighted=True),
            "any_wrong": block([x > 0 for x in hw], [x > 0 for x in jw], [True, False]),
            "rater_mean": sum(hw) / len(hw), "judge_mean": sum(jw) / len(jw)}
    return res


BOOT = 2000  # bootstrap resamples for the round-3 kappa CIs (seed 42)
CI_MEASURES = {
    "Facts (partial = covered)": ("facts_partial_as_covered", "kappa"),
    "Overall A: 3 levels (weighted)": ("overall_A", "three_levels", "kappa_linear"),
    "Overall A: correct ≥ 0.5": ("overall_A", "correct_ge_0.5", "kappa"),
    "Overall B: 3 levels (weighted)": ("overall_B", "three_levels", "kappa_linear"),
    "Overall B: correct ≥ 0.5": ("overall_B", "correct_ge_0.5", "kappa"),
    "Wrong claims 0 / 1 / 2+ (weighted)": ("wrong_claims", "classes_0_1_2plus", "kappa_linear"),
    "Any wrong claim": ("wrong_claims", "any_wrong", "kappa")}


def _get(d, path):
    for k in path:
        d = (d or {}).get(k)
    return d


def bootstrap_ci(J, items, rated, n_boot=BOOT, seed=42) -> dict:
    """95 % percentile CIs for the kappas, resampling items with replacement (Marija, 9 Dec
    2026). A resampled item keeps all its facts (cluster bootstrap). Resamples where a kappa is
    undefined (one class only) are dropped and counted."""
    import random
    ids = [i for i in rated if i in J and supported(items[i])]
    rng = random.Random(seed)
    vals = {m: [] for m in CI_MEASURES}
    for _ in range(n_boot):
        pick = [rng.choice(ids) for _ in ids]
        it, ra, jj = {}, {}, {}
        for n, i in enumerate(pick):
            k = f"{i}#{n}"
            it[k], ra[k], jj[k] = items[i], rated[i], J[i]
        r = compare(jj, it, ra) or {}
        for m, path in CI_MEASURES.items():
            v = _get(r, path)
            if v is not None:
                vals[m].append(v)
    out = {}
    for m, v in vals.items():
        v.sort()
        out[m] = ({"lo": v[int(0.025 * len(v))], "hi": v[min(len(v) - 1, int(0.975 * len(v)))],
                   "n_valid": len(v)} if v else {"lo": None, "hi": None, "n_valid": 0})
    return out


def ci_table(out) -> list[str]:
    names = list(out["judges"])
    lines = [f"## Round 3: 95 % bootstrap CIs for κ ({BOOT} resamples by item, seed 42)", "",
             "| | " + " | ".join(names) + " |", "| --- |" + " --- |" * len(names)]
    for m, path in CI_MEASURES.items():
        cells = []
        for n in names:
            k, ci = _get(out["judges"][n], path), out["ci"][n][m]
            cells.append("–" if k is None or ci["lo"] is None
                         else f"{k:.2f} [{ci['lo']:.2f}, {ci['hi']:.2f}]")
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    return lines


def pct(v):
    return "–" if v is None else f"{100 * v:.0f} %"


def k2(v):
    return "–" if v is None else f"{v:.2f}"


def tables(out) -> list[str]:
    J = out["judges"]
    names = [n for n in ("astra", "luna", "sol", "astra_v3", "sol_v3") if n in J]
    head = "| | " + " | ".join(names) + " |"
    sep = "| --- |" + " --- |" * len(names)
    lines = [f"# Judge check agreement ({out['rated']} of {out['items']} answers rated)", "",
             "Agreement % / Cohen's κ (weighted κ where stated).", "", head, sep]

    def row(label, get):
        lines.append(f"| {label} | " + " | ".join(get(J[n]) for n in names) + " |")
    row("Facts, partial = covered", lambda r: f"{pct(r['facts_partial_as_covered']['agreement'])}"
        f" / {k2(r['facts_partial_as_covered']['kappa'])}")
    row("Facts, partial = missing", lambda r: f"{pct(r['facts_partial_as_missing']['agreement'])}"
        f" / {k2(r['facts_partial_as_missing']['kappa'])}")
    for v, label in (("overall_A", "Overall A (rater overall vs correct)"),
                     ("overall_B", "Overall B (rater facts → correct vs correct)")):
        row(f"{label}: 3 levels", lambda r, v=v: f"{pct(r[v]['three_levels']['agreement'])} / "
            f"weighted {k2(r[v]['three_levels']['kappa_linear'])}")
        row(f"{label}: correct ≥ 0.5", lambda r, v=v: f"{pct(r[v]['correct_ge_0.5']['agreement'])}"
            f" / {k2(r[v]['correct_ge_0.5']['kappa'])}")
    row("Wrong claims 0 / 1 / 2+", lambda r: f"{pct(r['wrong_claims']['classes_0_1_2plus']['agreement'])}"
        f" / {k2(r['wrong_claims']['classes_0_1_2plus']['kappa'])} (weighted "
        f"{k2(r['wrong_claims']['classes_0_1_2plus']['kappa_linear'])})" if "wrong_claims" in r
        else "–")
    row("Any wrong claim", lambda r: f"{pct(r['wrong_claims']['any_wrong']['agreement'])} / "
        f"{k2(r['wrong_claims']['any_wrong']['kappa'])}" if "wrong_claims" in r else "–")
    row("Mean wrong claims (rater / judge)", lambda r: f"{r['wrong_claims']['rater_mean']:.2f} / "
        f"{r['wrong_claims']['judge_mean']:.2f}" if "wrong_claims" in r else "–")
    return lines


def disagreements(items, keys, rated, js, top=20) -> list[str]:
    astra = js.get("astra", {})
    rows = []
    for i, h in rated.items():
        if i not in astra:
            continue
        hs = HUMAN_SCORE[h["overall"]]
        diff = abs(hs - jcorrect(astra[i]))
        st = {c.get("br"): FACT.get(c.get("status"))
              for c in astra[i]["verdict"].get("cinjenice") or []}
        fact_diff = sum(1 for f in supported(items[i])
                        if ((h.get("facts") or {}).get(str(f["br"])) or "") not in
                        (st.get(f["br"]), "partial"))
        rows.append((diff, fact_diff, i))
    rows.sort(key=lambda x: (-x[0], -x[1], x[2]))
    lines = [("# Judge check: largest disagreements (sorted by |rater overall − Astra correct|, "
             "then by fact mismatches)"), "", ("Texts verbatim. \"partial\" is not counted as a "
             "fact mismatch."), ""]
    for diff, fact_diff, i in rows[:top]:
        if diff == 0 and fact_diff == 0:
            break
        it, k, h = items[i], keys[i], rated[i]
        valid = (it["answer_amendments"] or [{}])[-1].get("text") or it["official_answer"]
        lines += [(f"## {it['question_id']} ({k['run']}, {k['model']}, "
                  f"{k['scenario_id'].split('|')[1]})"), "",
                  "**Question:** " + " ".join(it["question"].split()), "",
                  "**Valid official answer:** " + " ".join(valid.split()), "",
                  "**System answer:** " + " ".join(it["system_answer"].split()), "",
                  "| | overall | correct | wrong claims |", "| --- | --- | --- | --- |",
                  (f"| M.P. | {HUMAN_SCORE[h['overall']]:g} | "
                  f"{rater_correct(it, h)} (from facts) | {h['wrong_claims']} |")]
        for name in ("astra", "luna", "sol"):
            j = js.get(name, {}).get(i)
            if j:
                lines.append(f"| {name} | {j['verdict'].get('ocjena')} | {jcorrect(j):g} | "
                             f"{j.get('wrong_claims')} |")
        lines += ["", "| fact (supported) | M.P. | astra | luna | sol |",
                  "| --- | --- | --- | --- | --- |"]
        for f in supported(it):
            cells = []
            for name in ("astra", "luna", "sol"):
                j = js.get(name, {}).get(i)
                st = {c.get("br"): c.get("status")
                      for c in (j or {}).get("verdict", {}).get("cinjenice") or []}
                cells.append(JFACT_HR.get(st.get(f["br"]), st.get(f["br"])))
            lines.append(f"| {f['br']}. {f['cinjenica']} | "
                         f"{FACT_HR.get((h.get('facts') or {}).get(str(f['br'])))} | "
                         + " | ".join(cells) + " |")
        a = astra[i]["verdict"]
        lines += ["", f"Astra's wrong claims: {a.get('krive_tvrdnje')}",
                  f"Astra's rationale: \"{a.get('obrazlozenje')}\"",
                  f"M.P.'s wrong claims: {h.get('wrong_claims_text') or '–'}",
                  f"M.P.'s note: {h.get('note') or '–'}", ""]
    return lines


def corrected(rated: dict, corrections: list[dict]) -> dict:
    """The ratings with the post-discussion corrections laid over them (originals untouched):
    corrected facts replace those facts, overall and wrong claims replace when given."""
    out = json.loads(json.dumps(rated))
    for c in corrections:
        r = out.get(c["item_id"])
        if r is None:
            continue
        r["facts"] = {**(r.get("facts") or {}), **c.get("facts", {})}
        for k in ("overall", "wrong_claims", "wrong_claims_text"):
            if k in c:
                r[k] = c[k]
        r["corrected"] = True
    return out


def main() -> None:
    items = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_sample.jsonl")}
    keys = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_key.jsonl")}
    rated = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_ratings.jsonl")
             if r.get("status") == "done"}
    corrections = load(ANNOTATIONS_DIR / "judge_check_corrections.jsonl")
    js = {name: judge_records(name, keys) for name in JUDGES}
    base = RESULTS_DIR / "pilot"
    all_out, md = {}, []
    rated2 = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_ratings_v2.jsonl")
              if r.get("status") == "done"}
    versions = [("original", rated), ("corrected", corrected(rated, corrections))]
    if rated2:  # second round of ratings (kept apart from the first)
        versions.append(("round2", rated2))
    disc_path = ANNOTATIONS_DIR / "judge_check_discussed_items.json"
    discussed = set(json.loads(disc_path.read_text())["item_ids"]) if disc_path.exists() else set()
    if discussed:  # each version also on the items NOT among the 20 discussed with the judges'
        # ratings (Marija, 9 Dec 2026)
        versions += [(f"{v}_not_discussed", {i: r for i, r in rat.items() if i not in discussed})
                     for v, rat in list(versions)]
    for version, ratings in versions:
        out = {"version": version, "items": len(items), "rated": len(ratings),
               "excluded_no_supported_fact": [items[i]["question_id"] for i in ratings
                                              if not supported(items[i])],
               "corrections": len(corrections) if version == "corrected" else 0,
               "judged_items": {n: len(j) for n, j in js.items()}, "judges": {}}
        for name, J in js.items():
            r = compare(J, items, ratings)
            if r:
                out["judges"][name] = r
        all_out[version] = out
        if out["judges"]:
            t = tables(out)
            t[0] = (f"# Judge check agreement: {version} ratings ({out['rated']} rated; "
                    f"{len(out['excluded_no_supported_fact'])} without supported facts excluded"
                    + (f"; {out['corrections']} corrected" if version == "corrected" else "")
                    + ")")
            md += t + [""]
    # round 3: the independent sample, rated alone, against the v3 verdicts
    items3 = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check3_sample.jsonl")}
    keys3 = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check3_key.jsonl")}
    rated3 = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_ratings_v3.jsonl")
              if r.get("status") == "done"}
    if rated3:
        js3 = {name: judge_records(name, keys3) for name in JUDGES_V3}
        out = {"version": "round3_independent", "items": len(items3), "rated": len(rated3),
               "excluded_no_supported_fact": [items3[i]["question_id"] for i in rated3
                                              if not supported(items3[i])],
               "judges": {n: r for n, J in js3.items() if (r := compare(J, items3, rated3))}}
        out["ci"] = {n: bootstrap_ci(js3[n], items3, rated3) for n in out["judges"]}
        all_out["round3_independent"] = out
        if out["judges"]:
            t = tables(out)
            t[0] = (f"# Judge check agreement: round 3, independent ({out['rated']} of "
                    f"{out['items']} rated alone, no proposals; judges with prompt v3)")
            md += t + [""] + ci_table(out) + [""]
    (base / "judge_agreement.json").write_text(json.dumps(all_out, indent=1, ensure_ascii=False))
    if not md:
        md = [f"No rated answers yet (0 of {len(items)})."]
    (base / "judge_agreement.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (base / "judge_disagreements.md").write_text(
        "\n".join(disagreements(items, keys, corrected(rated, corrections), js)) + "\n",
        encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

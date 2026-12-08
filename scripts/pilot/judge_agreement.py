"""Agreement between the LLM answer judges and M.P.'s blind ratings (judge check, 8 Dec 2026).

Inputs: data/annotations/judge_check_sample.jsonl (what the rater saw), judge_check_key.jsonl
(run, model, scenario of each item), judge_check_ratings.jsonl (the ratings; only "done").
Judges (all with prompt answer-judge-v2):
  astra  gpt-6.2-astra   pilot-v1-c2/judged_astra, pilot-v2/judged
  luna   gpt-6-luna      pilot-v1-c2/judged_v2,    pilot-v2/judged_luna_v2
  sol    gpt-6.2-sol     pilot-v1-c2/judged_sol,   pilot-v2/judged_sol

Measures (Cohen's kappa with accuracy and confusion matrices):
* key facts with corpus support (the ones the rater saw). The rater has 4 levels (covered /
  partial / missing / contradicted), the judge 3, so "partial" is mapped to "missing" (main: the
  judge's "pokrivena" means the whole fact) and, as a sensitivity check, to "covered";
* overall "correct >= 0.5": rater's overall score (1 / 0.5 / 0) vs the judge's score on
  supported facts (judge.correct), plus the 3-level kappa (also linearly weighted);
* wrong claims: Spearman of the counts, exact agreement, kappa on "any wrong claim".
Disagreements between the rater and Astra (overall score difference, then fact-level
contradiction mismatches) are written with full texts for inspection.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_agreement.py
Output: results/pilot/judge_agreement.json and results/pilot/judge_disagreements.md
"""

from __future__ import annotations

import json
from collections import Counter

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR

JUDGES = {"astra": {"pilot-v1-c2": "judged_astra", "pilot-v2": "judged"},
          "luna": {"pilot-v1-c2": "judged_v2", "pilot-v2": "judged_luna_v2"},
          "sol": {"pilot-v1-c2": "judged_sol", "pilot-v2": "judged_sol"}}
FACT = {"pokrivena": "covered", "nedostaje": "missing", "proturjecna": "contradicted"}
HUMAN_SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
FACT_HR = {"covered": "pokrivena", "partial": "djelomično", "missing": "nedostaje",
           "contradicted": "proturječna"}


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


def spearman(x, y):
    import numpy as np
    if len(x) < 3:
        return None
    rx, ry = (np.argsort(np.argsort(v)).astype(float) for v in (x, y))
    return None if rx.std() == 0 or ry.std() == 0 else float(np.corrcoef(rx, ry)[0, 1])


def block(h, j, labels):
    return {"n": len(h), "accuracy": sum(x == y for x, y in zip(h, j)) / len(h) if h else None,
            "kappa": kappa(h, j, labels),
            "confusion_rater_x_judge": {str(a): {str(b): sum(1 for x, y in zip(h, j)
                                                             if x == a and y == b)
                                                 for b in labels} for a in labels}}


def judge_records(judge: str, keys: dict) -> dict:
    cache, out = {}, {}
    for iid, k in keys.items():
        f = RESULTS_DIR / "pilot" / k["run"] / JUDGES[judge][k["run"]] / f"{k['model']}.jsonl"
        if f not in cache:
            cache[f] = {r["scenario_id"]: r for r in load(f)}
        r = cache[f].get(k["scenario_id"])
        j = (r or {}).get("judge") or {}
        if j.get("verdict"):
            out[iid] = j
    return out


def supported(it):
    return [f for f in it["key_facts"] if f.get("corpus_support", "supported") == "supported"]


def compare(name, J, items, rated) -> dict | None:
    ids = [i for i in rated if i in J]
    if not ids:
        return None
    res = {"n_items": len(ids)}
    for mapping, partial in (("partial_as_missing", "missing"), ("partial_as_covered", "covered")):
        hf, jf = [], []
        for i in ids:
            st = {c.get("br"): FACT.get(c.get("status"))
                  for c in J[i]["verdict"].get("cinjenice") or []}
            for f in supported(items[i]):
                hv = (rated[i].get("facts") or {}).get(str(f["br"]))
                if hv and st.get(f["br"]):
                    hf.append(partial if hv == "partial" else hv)
                    jf.append(st[f["br"]])
        res[f"facts_{mapping}"] = block(hf, jf, ["covered", "missing", "contradicted"])
    hs = [HUMAN_SCORE[rated[i]["overall"]] for i in ids]
    jsc = [J[i].get("correct") if J[i].get("correct") is not None else 0.0 for i in ids]
    res["correct_ge_0.5"] = block([x >= 0.5 for x in hs], [x >= 0.5 for x in jsc], [True, False])
    res["overall_3level"] = block(hs, jsc, [1.0, 0.5, 0.0])
    res["overall_3level"]["kappa_linear"] = kappa(hs, jsc, [1.0, 0.5, 0.0], "linear")
    hw = [rated[i]["wrong_claims"] for i in ids]
    jw = [J[i].get("wrong_claims") for i in ids]
    if all(x is not None for x in jw):
        res["wrong_claims"] = {"spearman": spearman(hw, jw),
                               "exact": sum(a == b for a, b in zip(hw, jw)) / len(hw),
                               "rater_mean": sum(hw) / len(hw), "judge_mean": sum(jw) / len(jw),
                               "any_wrong": block([a > 0 for a in hw], [b > 0 for b in jw],
                                                  [True, False])}
    return res


def disagreements(items, keys, rated, astra, top=15) -> list[str]:
    rows = []
    for i, h in rated.items():
        j = astra.get(i)
        if not j:
            continue
        hs = HUMAN_SCORE[h["overall"]]
        js = j.get("correct") if j.get("correct") is not None else 0.0
        st = {c.get("br"): c.get("status") for c in j["verdict"].get("cinjenice") or []}
        contra = sum(1 for f in supported(items[i])
                     if ((h.get("facts") or {}).get(str(f["br"])) == "contradicted")
                     != (st.get(f["br"]) == "proturjecna"))
        rows.append((abs(hs - js), contra, i, hs, js, st))
    rows.sort(key=lambda x: (-x[0], -x[1], x[2]))
    lines = ["# Judge check: largest disagreements between M.P. and gpt-6.2-astra", "",
             ("Sorted by the difference of the overall score, then by fact-level contradiction "
             "mismatches. Texts are verbatim."), ""]
    for diff, contra, i, hs, js, st in rows[:top]:
        if diff == 0 and contra == 0:
            break
        it, k, h, v = items[i], keys[i], rated[i], astra[i]["verdict"]
        valid = (it["answer_amendments"] or [{}])[-1].get("text") or it["official_answer"]
        lines += [(f"## {it['question_id']} ({k['run']}, {k['model']}, "
                  f"{k['scenario_id'].split('|')[1]})"), "",
                  (f"M.P.: overall **{hs:g}**, wrong claims {h['wrong_claims']}; Astra: score "
                  f"**{js:g}** (overall \"{v.get('ocjena')}\"), wrong claims "
                  f"{len(v.get('krive_tvrdnje') or [])}"), "",
                  "**Valid official answer:** " + " ".join(valid.split()), "",
                  "**System answer:** " + " ".join(it["system_answer"].split()), "",
                  "| fact | M.P. | Astra |", "| --- | --- | --- |"]
        for f in supported(it):
            lines.append(f"| {f['br']}. {f['cinjenica']} | "
                         f"{FACT_HR.get((h.get('facts') or {}).get(str(f['br'])), '–')} | "
                         f"{st.get(f['br'], '–')} |")
        lines += ["", f"Astra's wrong claims: {v.get('krive_tvrdnje')}",
                  f"Astra's rationale: \"{v.get('obrazlozenje')}\"",
                  f"M.P.'s note: {h.get('note') or '–'}", ""]
    return lines


def main() -> None:
    items = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_sample.jsonl")}
    keys = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_key.jsonl")}
    rated = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_check_ratings.jsonl")
             if r.get("status") == "done"}
    js = {name: judge_records(name, keys) for name in JUDGES}
    out = {"items": len(items), "rated": len(rated),
           "judged_items": {n: len(j) for n, j in js.items()}, "judges": {}}
    for name, J in js.items():
        r = compare(name, J, items, rated)
        if r:
            out["judges"][name] = r
    (RESULTS_DIR / "pilot" / "judge_agreement.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False))
    print(f"rated {out['rated']} of {out['items']}; judged items per judge {out['judged_items']}")

    def f(v):
        return "–" if v is None else f"{v:.2f}"
    for name, r in out["judges"].items():
        print(f"{name:6} n={r['n_items']}: facts kappa {f(r['facts_partial_as_missing']['kappa'])}"
              f" (partial→covered {f(r['facts_partial_as_covered']['kappa'])}); correct≥0.5 "
              f"kappa {f(r['correct_ge_0.5']['kappa'])} acc {f(r['correct_ge_0.5']['accuracy'])};"
              f" overall linear kappa {f(r['overall_3level']['kappa_linear'])}; wrong-claims "
              f"Spearman {f((r.get('wrong_claims') or {}).get('spearman'))}")
    (RESULTS_DIR / "pilot" / "judge_disagreements.md").write_text(
        "\n".join(disagreements(items, keys, rated, js["astra"])) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

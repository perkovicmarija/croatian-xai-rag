"""Agreement between the LLM answer judge and M.P.'s blind ratings
(data/annotations/judge_validation_ratings.jsonl, items in judge_validation_sample.jsonl, link
to the run in judge_validation_key.jsonl).

Reported per judge version found in the run (judged/ = answer-judge-v1, judged_v2/ = v2, when
present; judged_sol/ = gpt-6.2-sol, judged_astra/ = gpt-6.2-astra, on the sample):
* overall score (correct / partial / incorrect): accuracy, Cohen's kappa, linear weighted kappa,
  confusion matrix;
* binary correct at >= 0.5 (pilot-v2 criterion) and = 1 (strict): accuracy, kappa;
* per key fact (covered / missing / contradicted): accuracy, kappa, confusion matrix;
* wrong claims (judge v2 only): Spearman and exact agreement of the count, and agreement on
  "any wrong claim".
Only items rated "done" are used.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/judge_agreement.py
Output: results/pilot/judge_agreement.json (+ summary on stdout).
"""

from __future__ import annotations

import json
from collections import Counter

from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR

OVERALL = {"tocno": "correct", "djelomicno": "partial", "netocno": "incorrect"}
FACT = {"pokrivena": "covered", "nedostaje": "missing", "proturjecna": "contradicted"}
SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] \
        if path.exists() else []


def kappa(a: list, b: list, labels: list, weights: str | None = None) -> float | None:
    n = len(a)
    if not n:
        return None
    idx = {lab: i for i, lab in enumerate(labels)}
    k = len(labels)

    def w(i, j):
        if weights == "linear":
            return abs(i - j) / (k - 1)
        return 0.0 if i == j else 1.0
    obs = Counter(zip(a, b))
    pa, pb = Counter(a), Counter(b)
    do = sum(w(idx[x], idx[y]) * c for (x, y), c in obs.items()) / n
    de = sum(w(idx[x], idx[y]) * pa[x] * pb[y] for x in labels for y in labels) / n ** 2
    return None if de == 0 else 1 - do / de


def spearman(x, y):
    import numpy as np
    if len(x) < 3:
        return None
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def block(human: list, judge: list, labels: list) -> dict:
    return {"n": len(human), "accuracy": sum(h == j for h, j in zip(human, judge)) / len(human)
            if human else None, "kappa": kappa(human, judge, labels),
            "confusion_human_x_judge": {h: {j: sum(1 for a, b in zip(human, judge)
                                                   if a == h and b == j) for j in labels}
                                        for h in labels}}


def main() -> None:
    items = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_validation_sample.jsonl")}
    keys = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_validation_key.jsonl")}
    ratings = {r["item_id"]: r for r in load(ANNOTATIONS_DIR / "judge_validation_ratings.jsonl")
               if r.get("status") == "done"}
    out = {"items": len(items), "rated": len(ratings), "judges": {}}
    run_dirs = {RESULTS_DIR / "pilot" / k["run"] for k in keys.values()}
    folders = sorted({d.name for rd in run_dirs for d in rd.glob("judged*") if d.is_dir()})
    for folder in folders:
        cache = {}
        pairs = []
        for iid, h in ratings.items():
            k = keys[iid]
            f = RESULTS_DIR / "pilot" / k["run"] / folder / f"{k['model']}.jsonl"
            if f not in cache:
                cache[f] = {r["scenario_id"]: r for r in load(f)}
            r = cache[f].get(k["scenario_id"])
            v = ((r or {}).get("judge") or {}).get("verdict")
            if v:
                pairs.append((h, v, items[iid], k))
        if not pairs:
            continue
        ho = [h["overall"] for h, *_ in pairs]
        jo = [OVERALL.get(v.get("ocjena"), "incorrect") for _, v, *_ in pairs]
        labs = ["correct", "partial", "incorrect"]
        res = {"folder": folder, "overall": block(ho, jo, labs)}
        res["overall"]["kappa_linear"] = kappa(ho, jo, labs, "linear")
        for name, thr in (("correct_ge_0.5", 0.5), ("correct_eq_1", 1.0)):
            hb = [SCORE[x] >= thr for x in ho]
            jb = [SCORE[x] >= thr for x in jo]
            res[name] = block(hb, jb, [True, False])
        hf, jf = [], []
        for h, v, it, _ in pairs:
            st = {c.get("br"): FACT.get(c.get("status")) for c in v.get("cinjenice") or []}
            for f in it["key_facts"]:
                if str(f["br"]) in (h.get("facts") or {}) and st.get(f["br"]):
                    hf.append(h["facts"][str(f["br"])])
                    jf.append(st[f["br"]])
        res["facts"] = block(hf, jf, ["covered", "missing", "contradicted"])
        if all("krive_tvrdnje" in v for _, v, *_ in pairs):
            hw = [h["wrong_claims"] for h, *_ in pairs]
            jw = [len(v["krive_tvrdnje"] or []) for _, v, *_ in pairs]
            res["wrong_claims"] = {
                "spearman": spearman(hw, jw),
                "exact": sum(a == b for a, b in zip(hw, jw)) / len(hw),
                "any_wrong": block([a > 0 for a in hw], [b > 0 for b in jw], [True, False])}
        by_model = Counter()
        for (h, v, it, k), a, b in zip(pairs, ho, jo):
            by_model[(k["model"], a == b)] += 1
        res["overall_accuracy_by_model"] = {
            m: by_model[(m, True)] / (by_model[(m, True)] + by_model[(m, False)])
            for m in {k["model"] for *_, k in pairs}}
        out["judges"][folder] = res
    path = RESULTS_DIR / "pilot" / "judge_agreement.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"rated {out['rated']} of {out['items']}")
    for folder, r in out["judges"].items():
        o = r["overall"]
        print(f"{folder}: overall acc {o['accuracy']:.2f} kappa {o['kappa']} "
              f"(linear {r['overall']['kappa_linear']}); >=0.5 kappa {r['correct_ge_0.5']['kappa']};"
              f" facts acc {r['facts']['accuracy']} kappa {r['facts']['kappa']}")


if __name__ == "__main__":
    main()

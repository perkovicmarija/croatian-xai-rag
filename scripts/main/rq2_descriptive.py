"""RQ2 (descriptive): does retrieval relevance tell how much a passage contributes?

Per context, compares three passage scores over the k passages of the context:
* r    BGE-M3 cosine question-passage (the retrieval relevance; scripts/pilot/analyze.py);
* phi  exact Shapley values of the sufficiency function f (P(DA) of the sufficiency prompt over
       all subsets of the passages; full precision, as rq4_eval.py);
* loo  leave-one-out on the same f: f(all) - f(all without passage i).
The LOO drop of the answer's own mean token log-prob (rule P2 in RQ4) is reported alongside.

Measures, per generator and split (train, validation; the test split is refused):
* Spearman correlation (average ranks) between r, phi and loo within a context, averaged over
  contexts (contexts where one score is constant are counted, not used);
* agreement on the most important passage: argmax r = argmax phi, argmax r = argmax loo,
  argmax phi = argmax loo (over contexts where both are defined; phi and loo argmax are defined
  only when their maximum is positive, as rules P1 and P2);
* hit@1 against the gold passages of the Luna draft (gold_source "draft"; the 30 pilot questions
  use the reviewed pilot annotation, gold_source "reviewed"): share of contexts whose top passage
  is gold, for argmax r, argmax phi, argmax loo, the LOO answer drop and, in E2E, the first
  retrieved passage (hybrid retrieval rank 1); "random" is the share of gold passages.
95 % intervals: cluster bootstrap over questions (10,000 replicates). Descriptive only: no
hypothesis was pre-registered for RQ2.

    PYTHONPATH=src python scripts/main/rq2_descriptive.py
Output: results/main/main-v1/rq2_descriptive.{json,md}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot"))
from analyze import relevance_fn
from xes_main import load_split

from croer.paths import PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash
from croer.xai import explain as E
from croer.xai.shapley import leave_one_out, shapley

GENERATORS = ("qwen", "gemma", "eurollm")
SPLITS = ("train", "validation")
GROUPS = ("controlled", "S0", "S1", "S2 synthetic", "S2 natural", "S3", "S4", "S5", "E2E")
N_BOOT = 10_000
SEED = 42
RUN = RESULTS_DIR / "main" / "main-v1"
JUDGED = "judged_astra_v3"
SCENARIOS = PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl"


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def ranks(a: np.ndarray) -> np.ndarray:
    """Average ranks (ties share the mean rank)."""
    order = np.argsort(a, kind="mergesort")
    r = np.empty(len(a))
    r[order] = np.arange(len(a), dtype=float)
    for v in np.unique(a):
        m = a == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a, b) -> float | None:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return None
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def boot_mean(vals: list[float], q: list[str], seed: list[int]) -> dict | None:
    if not vals:
        return None
    v = np.asarray(vals, float)
    qs, inv = np.unique(np.asarray(q), return_inverse=True)
    sums = np.bincount(inv, weights=v, minlength=len(qs))
    cnts = np.bincount(inv, minlength=len(qs)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(qs), (N_BOOT, len(qs)))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"mean": float(v.mean()), "ci": [float(lo), float(hi)], "n": len(v),
            "n_questions": len(qs)}


def group_of(s: dict) -> str:
    if s["scenario"] == "S2":
        return "S2 synthetic" if s.get("synthetic") else "S2 natural"
    return s["scenario"]


def per_context(r: dict, s: dict, rel) -> dict | None:
    k = len(s["passages"])
    f = {int(m): v for m, v in (r.get("f") or {}).items()}
    if k < 2 or any(f.get(m) is None for m in range(1 << k)):
        return None
    rv = np.array(rel(r["question_id"], s["passages"]), float)
    phi, loo = shapley(f, k), leave_one_out(f, k)
    lp = E.loo_answer_drops(r.get("answer_logprob") or {}, k)
    roles = [p.get("role") for p in s["passages"]]
    top = {"r": int(np.argmax(rv)), "phi": E.passage_phi(phi),
           "loo": E._argmax_positive(loo.tolist()), "loo_answer": E._argmax_positive(lp)}
    if s["scenario"] == "E2E":
        top["rank1"] = 0  # E2E passages are in hybrid retrieval order
    n_gold = sum(x == "gold" for x in roles)
    return {"rho": {"r_phi": spearman(rv, phi), "r_loo": spearman(rv, loo),
                    "phi_loo": spearman(phi, loo)},
            "top": top, "roles": roles, "n_gold": n_gold, "k": k}


def summarise(cs: list[dict], seed: list[int]) -> dict:
    q = [c["qid"] for c in cs]
    out = {"n_contexts": len(cs), "n_questions": len(set(q)), "spearman": {}, "agreement": {},
           "hit1": {}}
    for j, key in enumerate(("r_phi", "r_loo", "phi_loo")):
        keep = [(c["rho"][key], c["qid"]) for c in cs if c["rho"][key] is not None]
        res = boot_mean([x for x, _ in keep], [y for _, y in keep], seed + [0, j])
        if res:
            res["n_undefined"] = len(cs) - len(keep)
        out["spearman"][key] = res
    for j, (a, b) in enumerate((("r", "phi"), ("r", "loo"), ("phi", "loo"),
                                ("r", "loo_answer"), ("phi", "loo_answer"))):
        keep = [(float(c["top"][a] == c["top"][b]), c["qid"]) for c in cs
                if c["top"][a] is not None and c["top"][b] is not None]
        res = boot_mean([x for x, _ in keep], [y for _, y in keep], seed + [1, j])
        if res:
            res["n_undefined"] = len(cs) - len(keep)
        out["agreement"][f"{a}={b}"] = res
    gold = [c for c in cs if c["n_gold"] > 0]
    if gold:
        qg = [c["qid"] for c in gold]
        keys = ["r", "phi", "loo", "loo_answer"] + (["rank1"] if "rank1" in gold[0]["top"]
                                                     else [])
        for j, key in enumerate(keys):
            v = [float(c["top"].get(key) is not None and c["roles"][c["top"][key]] == "gold")
                 for c in gold]
            res = boot_mean(v, qg, seed + [2, j])
            res["n_top_undefined"] = sum(c["top"].get(key) is None for c in gold)
            out["hit1"][key] = res
        out["hit1"]["random"] = boot_mean([c["n_gold"] / c["k"] for c in gold], qg, seed + [2, 9])
    return out


def main() -> None:
    split = load_split(None)
    scen = {s["scenario_id"]: s for s in load(SCENARIOS)}
    rel = relevance_fn()
    out = {"run": str(RUN.relative_to(RESULTS_DIR.parent)), "judged": JUDGED,
           "scenarios": str(SCENARIOS.relative_to(PROCESSED_DIR.parents[1])),
           "n_boot": N_BOOT, "seed": SEED, "git_hash": git_hash(), "descriptive": True,
           "gold_source": {}, "generators": {}}
    for gi, g in enumerate(GENERATORS):
        cs, skipped = [], {"no full f table": 0, "test": 0}
        for r in load(RUN / JUDGED / f"{g}.jsonl"):
            if r.get("record") != "context":
                continue
            sp = split.get(r["question_id"])
            if sp == "test":
                skipped["test"] += 1
                continue
            s = scen[r["scenario_id"]]
            c = per_context(r, s, rel)
            if c is None:
                skipped["no full f table"] += 1
                continue
            c.update(qid=r["question_id"], split=sp, group=group_of(s),
                     gold_source=s.get("gold_source"))
            cs.append(c)
        if skipped["test"]:
            raise SystemExit("test contexts found: RQ2 uses train and validation only")
        res = {"skipped": skipped}
        for si, sp in enumerate(SPLITS):
            res[sp] = {}
            for ki, grp in enumerate(GROUPS):
                sel = [c for c in cs if c["split"] == sp and (
                    c["group"] == grp or (grp == "controlled" and c["group"] not in ("E2E",)))]
                if sel:
                    res[sp][grp] = summarise(sel, [SEED, gi, si, ki])
            if gi == 0:
                out["gold_source"][sp] = {
                    gs: sum(c["gold_source"] == gs for c in cs if c["split"] == sp)
                    for gs in ("draft", "reviewed")}
        out["generators"][g] = res
        print(g, "done", flush=True)
    stem = RUN / "rq2_descriptive"
    stem.with_suffix(".json").write_text(json.dumps(out, indent=1))
    stem.with_suffix(".md").write_text(markdown(out))
    print(markdown(out))


def fm(x: dict | None) -> str:
    if not x:
        return "–"
    return f"{x['mean']:.3f} [{x['ci'][0]:.3f}, {x['ci'][1]:.3f}]"


def markdown(out: dict) -> str:
    md = ["# RQ2 (descriptive): retrieval relevance vs contribution (Shapley, LOO)", "",
          (f"Run `{out['run']}`, judged `{out['judged']}`, git `{out['git_hash']}`. Train and "
          "validation only. Means over contexts with 95 % cluster-bootstrap intervals by "
          f"question ({out['n_boot']} replicates). Descriptive: no pre-registered hypothesis."),
          "", ("r = BGE-M3 relevance; phi = Shapley over the sufficiency function f; loo = "
          "f(all) - f(all without i); loo_answer = drop of the answer's mean log-prob (P2). "
          "`controlled` = S0-S5 pooled (S1 has no gold passage, so it enters Spearman and "
          "agreement but not hit@1). Gold = Luna draft, reviewed annotation for the 30 pilot "
          f"questions (contexts by gold source: {out['gold_source']})."), ""]
    for sp in SPLITS:
        md += [f"## {sp}", "", "### Spearman within context (mean)", "",
               "| Generator | Group | n | r vs phi | r vs loo | phi vs loo |",
               "| --- | --- | --- | --- | --- | --- |"]
        for g, res in out["generators"].items():
            for grp, x in res[sp].items():
                s = x["spearman"]
                md.append(f"| {g} | {grp} | {x['n_contexts']} | {fm(s['r_phi'])} | "
                          f"{fm(s['r_loo'])} | {fm(s['phi_loo'])} |")
        md += ["", "### Agreement on the top passage", "",
               "| Generator | Group | r = phi | r = loo | phi = loo | r = loo_answer |",
               "| --- | --- | --- | --- | --- | --- |"]
        for g, res in out["generators"].items():
            for grp, x in res[sp].items():
                a = x["agreement"]
                md.append(f"| {g} | {grp} | {fm(a['r=phi'])} | {fm(a['r=loo'])} | "
                          f"{fm(a['phi=loo'])} | {fm(a['r=loo_answer'])} |")
        md += ["", "### hit@1 against gold (contexts with a gold passage)", "",
               ("| Generator | Group | n | argmax r | argmax phi | argmax loo | loo_answer | "
               "E2E rank 1 | random |"), "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for g, res in out["generators"].items():
            for grp, x in res[sp].items():
                h = x["hit1"]
                if not h:
                    continue
                n = h["r"]["n"]
                md.append(f"| {g} | {grp} | {n} | {fm(h['r'])} | {fm(h['phi'])} | "
                          f"{fm(h['loo'])} | {fm(h['loo_answer'])} | {fm(h.get('rank1'))} | "
                          f"{fm(h['random'])} |")
        md.append("")
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    main()

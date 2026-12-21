"""Agreement of the Luna evidence draft with Marija's check of 100 random questions.

The main experiment uses the Luna draft (key facts and gold passages) for every question outside
the pilot. Marija checks the draft for 100 questions drawn at random, stratified by call x split
(data/annotations/full_draft_check_sample.json, seed 42), in the review app. This script reads her
decisions and reports how far the draft can be trusted. It changes no annotation, no scenario and
no result.

Test questions: 20 of the 100 are test questions. Their check is used only to estimate the quality
of the draft (the process that produced the labels of every split). The corrected labels are not
used anywhere else: no frozen model, threshold or test result is recomputed (docs/decisions.md).
Every number is reported for all 100, for train + validation (80) and for test (20) separately.

Measures (unit of resampling = question; 95 % intervals: Wilson for question-level shares,
cluster bootstrap over questions, 10,000 resamples, seed 42, for pooled shares):
- key facts: share of draft facts kept unchanged / corrected / dropped; questions with at least one
  missing fact; questions whose fact list needed no change at all;
- gold passages: precision of the gold actually used in the scenarios (draft rule: full support
  first, then partial, by retrieval rank, at most 3; read from the scenario files), recall of the
  human evidence by that gold and by all passages the draft rated full or partial, human evidence
  that the draft rated "nema" or never saw as a candidate, and candidate-level Cohen's kappa
  (draft full/partial vs human evidence);
- benchmark validity: S0 contexts that contain at least one human-confirmed evidence passage, and
  S1 contexts that still contain one (S1 is then not truly "incomplete").

The one pilot question in the sample has reviewed gold in its scenarios: it is left out of the
measures that read the scenario gold (reported n shows this).

    PYTHONPATH=src python scripts/main/draft_check_agreement.py [--allow-incomplete]
Output: results/main/main-v1/draft_check100.{json,md}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from croer.paths import ANNOTATIONS_DIR, PROCESSED_DIR, RESULTS_DIR
from croer.provenance import git_hash

CHECK = ANNOTATIONS_DIR / "full_draft_check100_luna.jsonl"
DECISIONS = ANNOTATIONS_DIR / "full_draft_check100_luna_review_decisions.jsonl"
SCEN = [PROCESSED_DIR / "scenarios" / "main" / "scenarios.jsonl",
        PROCESSED_DIR / "scenarios" / "main_test" / "scenarios.jsonl"]
OUT = RESULTS_DIR / "main" / "main-v1" / "draft_check100"
RELEVANT = ("potpuna", "djelomicna")
SEED, BOOT = 42, 10_000


def load(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if not n:
        return [float("nan")] * 2
    p, d = k / n, 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [c - h, c + h]


def share(flags: list[bool]) -> dict:
    k, n = sum(flags), len(flags)
    return {"k": k, "n": n, "value": k / n if n else float("nan"), "ci": wilson(k, n)}


def pooled(num: np.ndarray, den: np.ndarray) -> dict:
    """sum(num) / sum(den) with a cluster bootstrap over questions (rows)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    keep = den > 0
    num, den = num[keep], den[keep]
    if not len(den):
        return {"value": float("nan"), "ci": [float("nan")] * 2, "n_questions": 0, "n_items": 0}
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(den), size=(BOOT, len(den)))
    b = num[idx].sum(1) / den[idx].sum(1)
    return {"value": num.sum() / den.sum(), "ci": [float(np.quantile(b, 0.025)),
            float(np.quantile(b, 0.975))], "n_questions": len(den), "n_items": int(den.sum())}


def kappa(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def kappa_boot(rows: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    rows = [r for r in rows if len(r[0])]
    if not rows:
        return {"value": float("nan"), "ci": [float("nan")] * 2}
    val = kappa(np.concatenate([r[0] for r in rows]), np.concatenate([r[1] for r in rows]))
    rng = np.random.default_rng(SEED)
    bs = []
    for _ in range(2_000):  # kappa is slower to resample; 2,000 is enough for a 95 % interval
        pick = [rows[i] for i in rng.integers(0, len(rows), len(rows))]
        bs.append(kappa(np.concatenate([r[0] for r in pick]), np.concatenate([r[1] for r in pick])))
    bs = np.array(bs)
    bs = bs[~np.isnan(bs)]
    return {"value": val, "ci": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))],
            "n_candidates": int(sum(len(r[0]) for r in rows))}


def per_question(draft: dict, rec: dict, scen: dict) -> dict:
    facts = rec.get("facts", {})
    dec = [facts.get(str(i), {}).get("decision") for i in range(len(draft["key_facts"]))]
    missing = [x for x in (rec.get("missing_facts") or "").splitlines() if x.strip()]
    human = set(rec.get("evidence", {}))
    cands = draft["candidates"]
    rel_all = {c["passage_id"] for c in cands if c["support"] in RELEVANT}
    cand_ids = {c["passage_id"] for c in cands}
    s = scen.get(draft["question_id"], {})
    out = {
        "question_id": draft["question_id"], "split": draft["split"], "call": draft["call"],
        "n_facts": len(dec), "n_correct": dec.count("correct"), "n_fix": dec.count("fix"),
        "n_drop": dec.count("drop"), "n_missing": len(missing),
        "no_evidence": bool(rec.get("no_evidence")), "n_human": len(human),
        "n_rel_all": len(rel_all), "n_human_in_rel_all": len(human & rel_all),
        "n_human_rated_none": len(human & (cand_ids - rel_all)),
        "n_human_not_candidate": len(human - cand_ids),
        "cand_draft": [c["support"] in RELEVANT for c in cands],
        "cand_human": [c["passage_id"] in human for c in cands],
        "gold_source": s.get("gold_source"),
    }
    if s.get("gold_source") == "draft":
        d3 = set(s["gold"])
        out.update(n_d3=len(d3), n_d3_in_human=len(d3 & human), n_human_in_d3=len(human & d3))
        if "S0" in s["ctx"]:
            out["s0_has_human"] = bool(s["ctx"]["S0"] & human)
        if "S1" in s["ctx"]:
            out["s1_has_human"] = bool(s["ctx"]["S1"] & human)
    return out


def summarise(rows: list[dict]) -> dict:
    a = lambda k: np.array([r.get(k, 0) for r in rows], float)
    d3 = [r for r in rows if "n_d3" in r]
    ev = [r for r in rows if r["n_human"]]
    return {
        "n_questions": len(rows),
        "facts_kept": pooled(a("n_correct"), a("n_facts")),
        "facts_fixed": pooled(a("n_fix"), a("n_facts")),
        "facts_dropped": pooled(a("n_drop"), a("n_facts")),
        "q_missing_fact": share([r["n_missing"] > 0 for r in rows]),
        "q_facts_unchanged": share([r["n_correct"] == r["n_facts"] and not r["n_missing"]
                                    for r in rows]),
        "q_no_evidence_human": share([r["no_evidence"] for r in rows]),
        "gold_precision_used": pooled(np.array([r["n_d3_in_human"] for r in d3]),
                                      np.array([r["n_d3"] for r in d3])),
        "gold_recall_used": pooled(np.array([r["n_human_in_d3"] for r in d3]),
                                   np.array([r["n_human"] for r in d3])),
        "gold_recall_all_rated": pooled(a("n_human_in_rel_all"), a("n_human")),
        "human_rated_none": pooled(a("n_human_rated_none"), a("n_human")),
        "human_not_candidate": pooled(a("n_human_not_candidate"), a("n_human")),
        "q_used_gold_hits_human": share([r["n_d3_in_human"] > 0 for r in d3 if r["n_human"]]),
        "candidate_kappa": kappa_boot([(np.array(r["cand_draft"]), np.array(r["cand_human"]))
                                       for r in rows]),
        "s0_contains_human_evidence": share([r["s0_has_human"] for r in ev if "s0_has_human" in r]),
        "s1_contains_human_evidence": share([r["s1_has_human"] for r in ev if "s1_has_human" in r]),
    }


def fmt(m: dict) -> str:
    if "k" in m:
        return f"{m['value']:.3f} [{m['ci'][0]:.3f}, {m['ci'][1]:.3f}] ({m['k']}/{m['n']})"
    n = m.get("n_items", m.get("n_candidates", ""))
    return f"{m['value']:.3f} [{m['ci'][0]:.3f}, {m['ci'][1]:.3f}] (n = {n})"


LABELS = [
    ("facts_kept", "draft facts kept unchanged (share of facts)"),
    ("facts_fixed", "draft facts corrected"),
    ("facts_dropped", "draft facts dropped"),
    ("q_missing_fact", "questions with at least one missing fact"),
    ("q_facts_unchanged", "questions whose fact list needed no change"),
    ("q_no_evidence_human", "questions with no evidence passage in the corpus (human)"),
    ("gold_precision_used", "precision of the gold used in the scenarios (draft, at most 3)"),
    ("gold_recall_used", "human evidence covered by the gold used"),
    ("gold_recall_all_rated", "human evidence the draft rated full or partial"),
    ("human_rated_none", "human evidence the draft rated 'nema'"),
    ("human_not_candidate", "human evidence outside the draft's candidates"),
    ("q_used_gold_hits_human", "questions whose used gold contains >= 1 human evidence passage"),
    ("candidate_kappa", "candidate-level Cohen's kappa (draft full/partial vs human)"),
    ("s0_contains_human_evidence", "S0 contexts containing >= 1 human evidence passage"),
    ("s1_contains_human_evidence", "S1 contexts still containing human evidence"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions", type=Path, default=DECISIONS)
    ap.add_argument("--out", type=Path, default=OUT, help="output stem")
    ap.add_argument("--allow-incomplete", action="store_true",
                    help="report on the questions marked done so far (marked PARTIAL)")
    a = ap.parse_args()
    drafts = load(CHECK)
    if not a.decisions.exists():
        sys.exit(f"no decisions file yet: {a.decisions}")
    recs = {r["question_id"]: r for r in load(a.decisions)}
    done = [d for d in drafts if recs.get(d["question_id"], {}).get("status") == "done"]
    if len(done) < len(drafts) and not a.allow_incomplete:
        sys.exit(f"{len(done)}/{len(drafts)} questions done; finish the check or pass "
                 "--allow-incomplete")
    ids = {d["question_id"] for d in drafts}
    scen: dict[str, dict] = {}
    for p in SCEN:
        for line in p.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["question_id"] not in ids:
                continue
            s = scen.setdefault(r["question_id"], {"gold_source": r["gold_source"],
                                                   "gold": r["gold_passage_ids"], "ctx": {}})
            if r["status"] == "ok" and r["scenario"] in ("S0", "S1"):
                s["ctx"][r["scenario"]] = {x["passage_id"] for x in r["passages"]}
    rows = [per_question(d, recs[d["question_id"]], scen) for d in done]
    groups = {"all": rows, "train+validation": [r for r in rows if r["split"] != "test"],
              "test": [r for r in rows if r["split"] == "test"]}
    res = {"partial": len(done) < len(drafts), "n_done": len(done), "n_sample": len(drafts),
           "decisions": str(a.decisions), "git_hash": git_hash(), "seed": SEED,
           "groups": {k: summarise(v) for k, v in groups.items() if v},
           "per_question": [{k: v for k, v in r.items() if not k.startswith("cand_")}
                            for r in rows]}
    out = a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    gs = list(res["groups"])
    md = [(f"# Luna draft vs human check ({len(done)}/{len(drafts)} questions"
          f"{', PARTIAL' if res['partial'] else ''})"), "",
          f"git {res['git_hash'][:10]}; 95 % intervals (Wilson / cluster bootstrap, seed {SEED}).",
          "Test questions: used only for this estimate; nothing on test is recomputed.", "",
          "| measure | " + " | ".join(f"{g} (n = {res['groups'][g]['n_questions']})" for g in gs)
          + " |", "|---" * (len(gs) + 1) + "|"]
    for k, lab in LABELS:
        md.append(f"| {lab} | " + " | ".join(fmt(res["groups"][g][k]) for g in gs) + " |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

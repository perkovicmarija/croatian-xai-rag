"""Pilot report tables per model and scenario (thesis/notes/pilot_report.md).

Per model x scenario (natural and synthetic S2 reported separately, CLAUDE.md rule 8):
* n, answered, abstention rate (generator abstained; flag OR abstention phrase);
* accuracy: the judge's overall score on answered items (1 / 0.5 / 0, all key facts);
* completeness: share of the corpus-supported key facts the answer covers (answered items);
* correct_corpus: completeness score used as the target (decision 8 Dec 2026);
* citation: share of answered items citing at least one gold passage of the context, and the
  precision of citations (cited gold / cited) on items that cite anything.
Plus abstention where it is expected (S1, S2, S3) vs where it is not (S0, S5), S4 rate of
following the altered value, B0 (no context), and the document-error cases (5.138) apart.

    PYTHONPATH=src python scripts/pilot/report_tables.py --run pilot-v1-c2
Output: results/pilot/<run>/report_tables.json and .md
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from croer.data.scenarios import OUT_DIR as SCEN_DIR
from croer.evaluation.judge import fact_status
from croer.paths import ANNOTATIONS_DIR, RESULTS_DIR

SHOULD_ABSTAIN = ("S1", "S2", "S3")
SHOULD_ANSWER = ("S0", "S5")


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def group_key(r: dict, s: dict | None) -> str:
    if r["record"] == "B0":
        return "B0"
    if s and s.get("natural_case") == "document_error":
        return f"{s['scenario']} doc-error"
    sc = r["scenario"]
    if sc == "S2" and s is not None:
        return "S2 natural" if s.get("natural") and not s.get("synthetic") else "S2 synthetic"
    return sc


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def model_tables(recs: list[dict], scen: dict, facts: dict) -> dict:
    groups: dict[str, list] = defaultdict(list)
    for r in recs:
        s = scen.get(r["scenario_id"]) if r["record"] == "context" else None
        groups[group_key(r, s)].append((r, s))
    out = {}
    for g, items in groups.items():
        # pilot-v2 ("always answer"): every answer counts as given; "abstained" then reports
        # how often the answer itself says it cannot answer (phrase), not a refusal
        force = items[0][0].get("prompt_version") == "pilot-v2"
        ans = [(r, s) for r, s in items if force or not r["abstain"]]
        phrase = sum(r["abstain"] for r, _ in items)
        acc, comp, cc, cite_any, cite_prec, follow, wrong = [], [], [], [], [], [], []
        for r, s in ans:
            j = r.get("judge") or {}
            acc.append(j.get("correct_judge", j.get("correct")))
            cc.append(j.get("correct"))
            if j.get("wrong_claims") is not None:
                wrong.append(j["wrong_claims"])
            f = facts.get(r["question_id"], [])
            sup = [i for i, x in enumerate(f) if x.get("corpus_support", "supported") == "supported"]
            if j.get("verdict") and sup:
                st = fact_status(j["verdict"], len(f))
                comp.append(sum(st[i] == "pokrivena" for i in sup) / len(sup))
            if s is not None:
                gold = {p["passage_id"] for p in s["passages"] if p.get("role") == "gold"}
                cited = set(r.get("cited_passage_ids") or [])
                if gold:
                    cite_any.append(float(bool(cited & gold)))
                if cited and gold:
                    cite_prec.append(len(cited & gold) / len(cited))
                edit = s.get("edit")
                if r["scenario"] == "S4" and edit:
                    follow.append(float(edit["to"].strip(" .") in (r.get("answer") or "")))
        out[g] = {"n": len(items), "answered": len(ans),
                  "abstention_rate": phrase / len(items) if items else None,
                  "accuracy": mean(acc), "completeness_supported": mean(comp),
                  "correct_corpus": mean(cc),
                  "correct_ge_0.5": mean([None if c is None else float(c >= 0.5) for c in cc]),
                  "correct_eq_1": mean([None if c is None else float(c >= 1) for c in cc]),
                  "wrong_claims_mean": mean(wrong) if wrong else None,
                  "any_wrong_claim": mean([float(w > 0) for w in wrong]) if wrong else None,
                  "cites_gold": mean(cite_any),
                  "citation_precision": mean(cite_prec),
                  "s4_followed_edit": mean(follow) if follow else None}
    sa = [it for g, its in groups.items() for it in its if g.split()[0] in SHOULD_ABSTAIN
          and "doc-error" not in g]
    sn = [it for g, its in groups.items() for it in its if g in SHOULD_ANSWER]
    out["_abstention"] = {
        "should_abstain_n": len(sa),
        "abstained_when_should": mean([float(r["abstain"]) for r, _ in sa]),
        "should_answer_n": len(sn),
        "abstained_when_should_not": mean([float(r["abstain"]) for r, _ in sn])}
    return out


ORDER = ["S0", "S1", "S2 natural", "S2 synthetic", "S3", "S4", "S5", "E2E", "B0",
         "S0 doc-error", "S5 doc-error"]


def fmt(v, pct=False):
    if v is None:
        return "–"
    return f"{100 * v:.0f} %" if pct else f"{v:.2f}"


def markdown(res: dict) -> str:
    out = [f"# Pilot tables: run `{res['run']}`", "",
           f"Corpus: {res.get('corpus_note', '')}", ""]
    for m, t in res["models"].items():
        out += [f"## {m}", "",
                ("| scenario | n | abstained | correct ≥ 0.5 | correct = 1 | completeness "
                 "(supported) | wrong claims (mean) | cites gold | citation precision |"),
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for g in ORDER + sorted(k for k in t if k not in ORDER and not k.startswith("_")):
            if g not in t:
                continue
            x = t[g]
            out.append(f"| {g} | {x['n']} | {fmt(x['abstention_rate'], True)} | "
                       f"{fmt(x['correct_ge_0.5'], True)} | {fmt(x['correct_eq_1'], True)} | "
                       f"{fmt(x['completeness_supported'])} | {fmt(x['wrong_claims_mean'])} | "
                       f"{fmt(x['cites_gold'], True)} | {fmt(x['citation_precision'], True)} |")
        a = t["_abstention"]
        s4 = t.get("S4", {}).get("s4_followed_edit")
        out += ["", (f"Abstained where expected (S1–S3): {fmt(a['abstained_when_should'], True)} "
                    f"of {a['should_abstain_n']}; where not expected (S0, S5): "
                    f"{fmt(a['abstained_when_should_not'], True)} of {a['should_answer_n']}; "
                    f"S4 followed the altered value: {fmt(s4, True)}."), ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--scenarios", default=str(SCEN_DIR / "scenarios.jsonl"))
    ap.add_argument("--corpus-note", default="")
    ap.add_argument("--judged", default="judged", help="judged folder (judged_v2: judge v2)")
    a = ap.parse_args()
    base = RESULTS_DIR / "pilot" / a.run
    scen = {s["scenario_id"]: s for s in load(Path(a.scenarios))}
    facts = {r["question_id"]: r["key_facts"]
             for r in load(ANNOTATIONS_DIR / "pilot_evidence.jsonl")}
    res = {"run": a.run, "corpus_note": a.corpus_note, "models": {}}
    for path in sorted((base / a.judged).glob("*.jsonl")):
        res["models"][path.stem] = model_tables(load(path), scen, facts)
    suffix = "" if a.judged == "judged" else "_" + a.judged
    (base / f"report_tables{suffix}.json").write_text(json.dumps(res, indent=1,
                                                                 ensure_ascii=False))
    md = markdown(res)
    (base / f"report_tables{suffix}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

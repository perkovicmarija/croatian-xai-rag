"""Tables for the data chapter (thesis chapter 3), in English and Croatian, computed from the
data files only (read-only):

- corpus.md: documents, passages, questions, amended / external-only / withdrawn answers and the
  frozen split per call (data/processed/corpus.jsonl, corpus_docs.jsonl, eval.jsonl,
  data/splits/splits.json);
- annotation.md: pilot key facts and gold passages (data/annotations/pilot_evidence.jsonl,
  results/pilot/review_stats.json);
- scenarios.md: built and not applicable scenarios per type, natural vs synthetic
  (data/processed/scenarios/pilot/scenarios.jsonl);
- scenarios_main.md: contexts of the main experiment per scenario and split (train and
  validation: data/processed/scenarios/main/, test: data/processed/scenarios/main_test/; counts
  only, built once under the test pre-registration), with the gold source per split.

    python scripts/thesis/data_tables.py
Output: thesis/tables/data/{en,hr}/*.md and thesis/tables/data/data_stats.json
"""

from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "thesis" / "tables" / "data"
CALLS = ["npoo_ki", "npoo_tranzicija_2022", "npoo_tranzicija_2024"]
SCEN = ["S0", "S1", "S2", "S3", "S4", "S5", "E2E"]


def jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def num(v, lang: str) -> str:
    """Thousands separator: comma in English, dot in Croatian; decimal point / comma."""
    if isinstance(v, float):
        s = f"{v:,.1f}"
    else:
        s = f"{v:,}"
    if lang == "hr":
        s = s.replace(",", "\u0000").replace(".", ",").replace("\u0000", ".")
    return s


def table(head: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join(["---"] * len(head)) + " |"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def stats() -> dict:
    P = jsonl(ROOT / "data/processed/corpus.jsonl")
    D = jsonl(ROOT / "data/processed/corpus_docs.jsonl")
    E = jsonl(ROOT / "data/processed/eval.jsonl")
    S = json.loads((ROOT / "data/splits/splits.json").read_text())["counts"]
    s: dict = {"calls": {}, "doc_types": dict(Counter(d["doc_type"] for d in D)),
               "passage_kinds": dict(Counter(p["kind"] for p in P)),
               "words_median": statistics.median(p["n_words"] for p in P),
               "n_docs": len(D), "n_passages": len(P), "n_questions": len(E)}
    for c in CALLS:
        e = [q for q in E if q["call"] == c]
        s["calls"][c] = {
            "docs": sum(d["call"] == c for d in D),
            "passages": sum(p["call"] == c for p in P),
            "questions": len(e),
            "amended": sum(bool(q["answer_amendments"]) for q in e),
            "external_only": sum(bool(q["external_only"]) for q in e),
            "withdrawn": sum(bool(q["withdrawn"]) for q in e),
            "topics": len({q["topic_id"] for q in e}),
            "split": [S[f"{c}:{k}"] for k in ("train", "validation", "test")],
            "version_status": dict(Counter(q["valid_version_status"] for q in e)),
            "categories": dict(Counter(q["category_name"] for q in e)),
            "answer_verbatim_in_docs": sum(bool(q["answer_verbatim_in_docs"]) for q in e),
        }
    A = jsonl(ROOT / "data/annotations/pilot_evidence.jsonl")
    R = json.loads((ROOT / "results/pilot/review_stats.json").read_text())
    gold = [len(a["gold_passage_ids"]) for a in A]
    s["annotation"] = {
        "questions": len(A), "draft_facts": R["draft_facts"], **R["fact_decisions"],
        "final_facts": R["final_facts"],
        "support": dict(Counter(f["corpus_support"] for a in A for f in a["key_facts"])),
        "gold": sum(gold), "gold_median": statistics.median(gold), "gold_max": max(gold),
        "no_evidence": sum(bool(a["no_evidence"]) or not a["gold_passage_ids"] for a in A),
        "gold_by_source": R["gold_by_source"], "gold_by_draft_label": R["gold_by_draft_label"]}
    sc = jsonl(ROOT / "data/processed/scenarios/pilot/scenarios.jsonl")
    cnt = Counter()
    for x in sc:
        kind = ("synthetic" if x.get("synthetic") else "natural") if x["status"] == "ok" else "na"
        cnt[(x["scenario"], kind)] += 1
    s["scenarios"] = {k: {t: cnt[(k, t)] for t in ("natural", "synthetic", "na")} for k in SCEN}
    split = {q: v if isinstance(v, str) else v.get("split") for q, v in json.loads(
        (ROOT / "data/splits/splits.json").read_text()).get("questions", {}).items()}
    main = (jsonl(ROOT / "data/processed/scenarios/main/scenarios.jsonl")
            + jsonl(ROOT / "data/processed/scenarios/main_test/scenarios.jsonl"))
    cnt, gold, qs = Counter(), Counter(), {}
    for x in main:
        sp = split[x["question_id"]]
        qs.setdefault(sp, set()).add(x["question_id"])
        if x["status"] != "ok":
            cnt[(sp, x["scenario"], "na")] += 1
            continue
        kind = "synthetic" if x.get("synthetic") else "natural"
        cnt[(sp, x["scenario"], kind)] += 1
        gold[(sp, x.get("gold_source"))] += 1
    s["scenarios_main"] = {
        sp: {"questions": len(qs.get(sp, ())),
             "gold_source": {g: gold[(sp, g)] for g in ("reviewed", "draft")},
             **{k: {t: cnt[(sp, k, t)] for t in ("natural", "synthetic", "na")} for k in SCEN}}
        for sp in ("train", "validation", "test")}
    return s


LBL = {
    "en": {
        "call": {"npoo_ki": "KI (pilot)", "npoo_tranzicija_2022": "Tranzicija 2022",
                 "npoo_tranzicija_2024": "Tranzicija 2024"},
        "total": "Total", "corpus_head": "",
        "rows": ["Documents (all versions)", "Passages", "Official questions", "Topics",
                 "Answers amended later", "Answers citing only external acts",
                 "Withdrawn answers", "Split train / validation / test"],
        "ann_head": ["", "Count"],
        "ann": ["Pilot questions", "Key facts in the draft", "kept / fixed / dropped / added",
                "Final key facts", "supported / unsupported / contradicted by the corpus",
                "Gold passages", "Gold passages per question, median (max)",
                "Questions with no evidence in the corpus",
                ("Gold passages found among the retrieval candidates / via the answer text / "
                "by free search")],
        "sc_head": ["Scenario", "Built, official text only", "Built, with a synthetic edit",
                    "Not applicable"],
        "main_head": ["Scenario", "Train", "Validation", "Test"],
        "questions": "Questions", "contexts": "Contexts (built)",
        "nat_syn": "{} natural, {} synthetic",
        "sc_name": {"S0": "S0 full evidence", "S1": "S1 incomplete", "S2": "S2 contradictory",
                    "S3": "S3 outdated", "S4": "S4 misleading", "S5": "S5 distractors",
                    "E2E": "E2E retrieved top 5"},
    },
    "hr": {
        "call": {"npoo_ki": "KI (pilot)", "npoo_tranzicija_2022": "Tranzicija 2022",
                 "npoo_tranzicija_2024": "Tranzicija 2024"},
        "total": "Ukupno", "corpus_head": "",
        "rows": ["Dokumenti (sve verzije)", "Odlomci", "Službena pitanja", "Teme",
                 "Odgovori naknadno izmijenjeni", "Odgovori koji se pozivaju samo na vanjske akte",
                 "Povučeni odgovori", "Podjela učenje / validacija / test"],
        "ann_head": ["", "Broj"],
        "ann": ["Pitanja u pilotu", "Ključne činjenice u nacrtu",
                "zadržane / ispravljene / odbačene / dodane", "Konačne ključne činjenice",
                "podržane / nepodržane / proturječene korpusom", "Referentni odlomci",
                "Referentnih odlomaka po pitanju, medijan (maksimum)",
                "Pitanja bez dokaza u korpusu",
                ("Referentni odlomci pronađeni među kandidatima dohvata / preko teksta odgovora / "
                "slobodnom pretragom")],
        "sc_head": ["Scenarij", "Izgrađen, samo službeni tekst", "Izgrađen, s umjetnom izmjenom",
                    "Nije primjenjiv"],
        "main_head": ["Scenarij", "Učenje", "Validacija", "Test"],
        "questions": "Pitanja", "contexts": "Konteksti (izgrađeni)",
        "nat_syn": "{} prirodnih, {} umjetnih",
        "sc_name": {"S0": "S0 potpuni dokazi", "S1": "S1 nepotpuni", "S2": "S2 proturječni",
                    "S3": "S3 zastarjeli", "S4": "S4 obmanjujući", "S5": "S5 ometači",
                    "E2E": "E2E dohvaćenih prvih 5"},
    },
}


def write(s: dict, lang: str) -> None:
    L = LBL[lang]
    n = lambda v: num(v, lang)
    c = s["calls"]
    head = [L["corpus_head"]] + [L["call"][k] for k in CALLS] + [L["total"]]
    keys = ["docs", "passages", "questions", "topics", "amended", "external_only", "withdrawn"]
    rows = [[L["rows"][i]] + [n(c[k][f]) for k in CALLS] + [n(sum(c[k][f] for k in CALLS))]
            for i, f in enumerate(keys)]
    rows.append([L["rows"][-1]] + [" / ".join(n(x) for x in c[k]["split"]) for k in CALLS]
                + [" / ".join(n(sum(c[k]["split"][j] for k in CALLS)) for j in range(3))])
    d = OUT / lang
    d.mkdir(parents=True, exist_ok=True)
    (d / "corpus.md").write_text(table(head, rows), encoding="utf-8")

    a = s["annotation"]
    sup = a["support"]
    src = a["gold_by_source"]
    ann = [str(a["questions"]), str(a["draft_facts"]),
           f"{a['correct']} / {a['fix']} / {a['drop']} / {a['added']}", str(a["final_facts"]),
           (f"{sup.get('supported', 0)} / {sup.get('unsupported', 0)} / "
           f"{sup.get('contradicted', 0)}"), str(a["gold"]),
           f"{n(float(a['gold_median']))} ({a['gold_max']})", str(a["no_evidence"]),
           f"{src.get('candidate', 0)} / {src.get('answer_match', 0)} / {src.get('search', 0)}"]
    (d / "annotation.md").write_text(
        table(L["ann_head"], [[L["ann"][i], v] for i, v in enumerate(ann)]), encoding="utf-8")

    sc = s["scenarios"]
    rows = [[L["sc_name"][k], str(sc[k]["natural"]), str(sc[k]["synthetic"]), str(sc[k]["na"])]
            for k in SCEN]
    rows.append([L["total"]] + [str(sum(sc[k][t] for k in SCEN))
                                for t in ("natural", "synthetic", "na")])
    (d / "scenarios.md").write_text(table(L["sc_head"], rows), encoding="utf-8")

    m = s["scenarios_main"]
    sps = ("train", "validation", "test")

    def cell(sp, k):
        x = m[sp][k]
        ok = x["natural"] + x["synthetic"]
        if x["natural"] and x["synthetic"]:
            return f"{n(ok)} ({L['nat_syn'].format(n(x['natural']), n(x['synthetic']))})"
        return n(ok)
    rows = [[L["questions"]] + [n(m[sp]["questions"]) for sp in sps]]
    rows += [[L["sc_name"][k]] + [cell(sp, k) for sp in sps] for k in SCEN]
    rows.append([L["contexts"]] + [n(sum(m[sp][k]["natural"] + m[sp][k]["synthetic"]
                                         for k in SCEN)) for sp in sps])
    (d / "scenarios_main.md").write_text(table(L["main_head"], rows), encoding="utf-8")


def main() -> None:
    s = stats()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data_stats.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    for lang in ("en", "hr"):
        write(s, lang)
    print(json.dumps(s, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

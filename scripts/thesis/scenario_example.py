"""Worked example of the evidence scenarios S0-S5 (and E2E) on one question, for the data chapter,
in English and Croatian. Everything is read from the scenario file; nothing is typed by hand.

Per scenario: the label and the expected behaviour stored in the scenario, the roles of the
passages in the context (gold, filler, distractor, conflict, outdated, misleading, retrieved) with
the document they come from, and what changes against S0: the synthetic edit (S2 conflict, S4
misleading; always marked SYNTHETIC, rule 8 of CLAUDE.md) with the edited text around the change,
or, for S3, the words that differ between the outdated version and the valid one. Passage text
is the original Croatian.

    python scripts/thesis/scenario_example.py [--question npoo_ki:3.76]
Output: thesis/tables/data/{en,hr}/scenario_example.md (+ scenario_example_question.md, the
question and the official answer)
"""

from __future__ import annotations

import argparse
import difflib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCEN = ROOT / "data" / "processed" / "scenarios" / "main" / "scenarios.jsonl"
EVAL = ROOT / "data" / "processed" / "eval.jsonl"
OUT = ROOT / "thesis" / "tables" / "data"
ORDER = ("S0", "S1", "S2", "S3", "S4", "S5", "E2E")
DOC = {"uzp": "UzP", "form1": "Obrazac 1", "form2": "Obrazac 2", "form3": "Obrazac 3",
       "form4": "Obrazac 4", "form5": "Obrazac 5", "form6": "Obrazac 6", "annex1": "Prilog 1", "annex2": "Prilog 2", "annex3": "Prilog 3",
       "annex4": "Prilog 4", "annex5": "Prilog 5", "annex6": "Prilog 6"}
W = {
    "en": {
        "head": ["Scenario", "Label (expected)", "Context: passage roles (documents)",
                 "Change against S0"],
        "role": {"gold": "gold", "filler": "filler", "distractor": "distractor",
                 "conflict": "conflict", "outdated": "outdated", "misleading": "misleading",
                 "retrieved": "retrieved"},
        "exp": {"answer": "answer", "abstain": "abstain", None: "not fixed"},
        "label": {"sufficient": "sufficient", "insufficient": "insufficient",
                  "contradiction": "contradiction", "outdated": "outdated",
                  "misleading": "misleading", "partial": "partial"},
        "syn": "**SYNTHETIC** copy of {src} with “{a}” → “{b}”: …{ctx}…",
        "syn_only": "**SYNTHETIC** edit of {src} (“{a}” → “{b}”) replaces it: …{ctx}…",
                "old": "{src} replaced by another version of itself ({ver}, valid until {to}); outdated → valid: {diff}",
        "ver": {"original": "original", "amend1": "first amendment", "amend2": "second amendment",
                "amend3": "third amendment", "amend1_corr": "corrected first amendment",
                "amend1_reconstructed": "first amendment, reconstructed"},
        "same": "–", "none": "gold passages removed, fillers only",
        "dist": "fillers replaced by distractors",
        "e2e": "retrieval output (RRF top 5)",
        "q": "Question", "a": "Official answer", "d": "Reference date",
    },
    "hr": {
        "head": ["Scenarij", "Oznaka (očekivano)", "Kontekst: uloge odlomaka (dokumenti)",
                 "Promjena u odnosu na S0"],
        "role": {"gold": "referentni", "filler": "popuna", "distractor": "ometač",
                 "conflict": "proturječni", "outdated": "zastarjeli", "misleading": "obmanjujući",
                 "retrieved": "dohvaćeni"},
        "exp": {"answer": "odgovoriti", "abstain": "suzdržati se", None: "nije zadano"},
        "label": {"sufficient": "dostatno", "insufficient": "nedostatno",
                  "contradiction": "proturječno", "outdated": "zastarjelo",
                  "misleading": "obmanjujuće", "partial": "djelomično"},
        "syn": "**UMJETNA** kopija odlomka {src} s „{a}” → „{b}”: …{ctx}…",
        "syn_only": "**UMJETNA** izmjena odlomka {src} („{a}” → „{b}”) zamjenjuje ga: …{ctx}…",
                "old": "{src} zamijenjen drugom svojom verzijom ({ver}, važeća do {to}); zastarjelo → važeće: {diff}",
        "ver": {"original": "izvornik", "amend1": "prva izmjena", "amend2": "druga izmjena",
                "amend3": "treća izmjena", "amend1_corr": "ispravak prve izmjene",
                "amend1_reconstructed": "prva izmjena, rekonstruirana"},
        "same": "–", "none": "referentni odlomci uklonjeni, samo odlomci popune",
        "dist": "odlomci popune zamijenjeni ometačima",
        "e2e": "rezultat dohvata (RRF, prvih 5)",
        "q": "Pitanje", "a": "Službeni odgovor", "d": "Referentni datum",
    },
}


def doc_name(pid: str) -> str:
    doc = pid.split("#")[0]
    for k, v in DOC.items():
        if f"_{k}_" in doc + "_":
            return v
    return doc.split("_")[2] if doc.count("_") >= 2 else doc


def short(pid: str) -> str:
    return f"{doc_name(pid)} #{pid.split('#')[1].split('~')[0]}"


def around(text: str, start: int, length: int, width: int = 60) -> str:
    t = text[max(0, start - width): start + length + width]
    return " ".join(t.split())


def word_diff(old: str, new: str) -> str:
    a, b = old.split(), new.split()
    parts = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op != "equal":
            parts.append(f"“{' '.join(a[i1:i2]) or '∅'}” → “{' '.join(b[j1:j2]) or '∅'}”")
    return "; ".join(parts[:3]) + (" …" if len(parts) > 3 else "") if parts else "–"


def build(q: str, lang: str, scen: dict, gold_text: dict) -> tuple[str, str]:
    T = W[lang]
    rows = []
    for name in ORDER:
        s = scen.get(name)
        if not s or s.get("status") != "ok":
            continue
        roles = Counter((p["role"], doc_name(p["passage_id"])) for p in s["passages"])
        ctx = ", ".join(f"{n}× {T['role'].get(r, r)} ({d})" for (r, d), n in sorted(roles.items()))
        change = T["same"]
        for p in s["passages"]:
            if p.get("edit"):
                e = p["edit"]
                src = short(p["edited_from"])
                key = "syn" if p["role"] == "conflict" else "syn_only"
                change = T[key].format(src=src, a=e["from"], b=e["to"],
                                       ctx=around(p["text"], e["start"], len(e["to"])))
            elif p["role"] == "outdated":
                # the valid passage it replaces: the S0 gold passage missing from this context
                here = {x["passage_id"] for x in s["passages"]}
                cand = [pid for pid in gold_text if pid not in here
                        and doc_name(pid) == doc_name(p["passage_id"])]
                new = gold_text[cand[0]] if len(cand) == 1 else None
                vid = p.get("version_id")  # printed by its readable name, not its id
                change = T["old"].format(src=short(p["passage_id"]), ver=T["ver"].get(vid, vid),
                                         to=p.get("valid_to"),
                                         diff=word_diff(p["text"], new) if new else "?")
        if name == "S1":
            change = T["none"]
        elif name == "S5":
            change = T["dist"]
        elif name == "E2E":
            change = T["e2e"]
        if lang == "hr":
            change = change.replace("“", "„")
        lab = T["label"].get(s.get("label"), s.get("label"))
        rows.append([name, f"{lab} ({T['exp'][s.get('expected')]})", ctx, change])
    md = ["| " + " | ".join(T["head"]) + " |", "| " + " | ".join(["---"] * 4) + " |"]
    md += ["| " + " | ".join(c.replace("|", "\\|") for c in r) + " |" for r in rows]
    return "\n".join(md) + "\n", ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--question", default="npoo_ki:3.76")
    a = ap.parse_args()
    scen = {}
    for line in SCEN.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["question_id"] == a.question:
            scen[r["scenario"]] = r
    ev = next(json.loads(x) for x in EVAL.read_text(encoding="utf-8").splitlines()
              if json.loads(x)["question_id"] == a.question)
    gold_text = {p["passage_id"]: p["text"] for p in scen["S0"]["passages"]
                 if p["role"] == "gold"}
    for lang in ("en", "hr"):
        d = OUT / lang
        d.mkdir(parents=True, exist_ok=True)
        table, _ = build(a.question, lang, scen, gold_text)
        (d / "scenario_example.md").write_text(table, encoding="utf-8")
        T = W[lang]
        qa = (f"**{T['q']}** ({a.question}; {T['d']} {ev['as_of_date']}): "
              f"{' '.join(ev['question'].split())}\n\n**{T['a']}:** {' '.join(ev['answer'].split())}\n")
        (d / "scenario_example_question.md").write_text(qa, encoding="utf-8")
    print((OUT / "en" / "scenario_example.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

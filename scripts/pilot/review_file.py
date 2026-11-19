"""Write data/interim/pilot_review.md from the evidence draft (for Marija's ticks).

SUPERSEDED (19 Nov 2026) by the review app (`python -m croer.review`, docs/review_app.md); kept
for a quick read-only overview.

Per question, in pilot order: question, official answer, proposed key facts and proposed
evidence passages (text + source), each with a checkbox. Passages judged "potpuna" or
"djelomicna" come first and are pre-proposed; the "nema" ones follow in a folded list (they can
still be ticked). After Marija's review the ticks are read back into the final annotations
(`read` step, later).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/review_file.py
"""

from __future__ import annotations

import json

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, DATA_DIR, EVAL_PATH, SPLITS_DIR

OUT = DATA_DIR / "interim" / "pilot_review.md"
ORDER = {"potpuna": 0, "djelomicna": 1, "nema": 2, None: 3}
LABEL = {"potpuna": "potpuna", "djelomicna": "djelomična", "nema": "nema", None: "?"}


def main() -> None:
    pilot = json.loads((SPLITS_DIR / "pilot.json").read_text(encoding="utf-8"))
    ev = {q["question_id"]: q for q in map(json.loads, EVAL_PATH.read_text(encoding="utf-8")
                                            .splitlines())}
    passages = {p["passage_id"]: p for p in map(json.loads, CORPUS_PATH.read_text(
        encoding="utf-8").splitlines())}
    draft = {r["question_id"]: r for r in map(json.loads, (
        ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl").read_text(encoding="utf-8").splitlines())}
    L = ["# Pilot: provjera dokaza i ključnih činjenica (nacrt)", "",
         ("Za svako pitanje označi [x] ključne činjenice koje su točne i potpune te odlomke koji su "
         "stvarni dokaz za službeni odgovor. Činjenicu ili odlomak koji nije točan ostavi [ ]. "
         "Ispravak činjenice upiši u istom retku iza `→`. Prijedloge je napravio gpt-6-luna "
         "(nacrt, `data/annotations/pilot_evidence_draft.jsonl`)."), "",
         ("Oznake uz odlomak: ocjena modela (potpuna / djelomična / nema), rang BM25 i BGE-M3, "
         "verzija dokumenta. `rekonstruirano` = tekst prije 2. izmjene KI vraćen iz oznaka."), ""]
    for n, qid in enumerate(pilot["questions"], 1):
        q, d = ev[qid], draft[qid]
        nat = pilot["natural_cases"].get(qid)
        L += [f"## {n}. {qid} ({q['category_name']}, odgovor {q['as_of_date']})", ""]
        if nat:
            L += [f"**Prirodni slučaj izmjene:** {nat}", ""]
        if q["valid_version_status"] != "exact":
            L += [f"Verzija dokumentacije: `{q['valid_version_status']}`", ""]
        L += ["**Pitanje:**", "", "> " + " ".join(q["question"].split()), "",
              "**Službeni odgovor:**", "", "> " + " ".join((q["answer"] or "").split()), ""]
        if q["answer_amendments"]:
            for a in q["answer_amendments"]:
                L += [f"> *Nadopuna odgovora ({a.get('date')}):* " + " ".join(a["text"].split())]
            L += [""]
        L += ["**Ključne činjenice (prijedlog):**", ""]
        for f in d["key_facts"] or []:
            L += [f"- [ ] ({f.get('vrsta', '?')}) {f.get('cinjenica', '')} →"]
        if not d["key_facts"]:
            L += ["- (model nije vratio činjenice; upiši ih ručno)"]
        L += ["- [ ] (dodaj ako nešto nedostaje) →", "", "**Dokazni odlomci (prijedlog):**", ""]
        cands = sorted(d["candidates"], key=lambda c: (ORDER.get(c["support"], 3),
                                                       min(c["rank_bm25"] or 99,
                                                           c["rank_dense"] or 99)))
        rest = [c for c in cands if c["support"] not in ("potpuna", "djelomicna")]
        for c in [c for c in cands if c["support"] in ("potpuna", "djelomicna")]:
            L += _passage(c, passages[c["passage_id"]])
        if not [c for c in cands if c["support"] in ("potpuna", "djelomicna")]:
            L += ["- (model nije našao dokaz među kandidatima)", ""]
        if rest:
            L += [(f"<details><summary>Ostali kandidati, ocijenjeni kao bez dokaza ({len(rest)})"
                  "</summary>"), ""]
            for c in rest:
                L += _passage(c, passages[c["passage_id"]])
            L += ["</details>", ""]
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(pilot['questions'])} questions -> {OUT}")


def _passage(c: dict, p: dict) -> list[str]:
    ver = p["version_id"] + (" (rekonstruirano)" if p.get("reconstructed_from_markup") else "")
    src = (f"`{p['doc_id']}` str. {p['page'] or '-'}, {' > '.join(p['section'][-2:]) or '-'}; "
           f"verzija {ver}")
    tags = (f"model: **{LABEL.get(c['support'], '?')}**; BM25 #{c['rank_bm25'] or '–'}, "
            f"BGE-M3 #{c['rank_dense'] or '–'}")
    text = " ".join(p["text"].split())
    out = [f"- [ ] `{c['passage_id']}` | {src} | {tags}"]
    if c.get("rationale"):
        out += [f"  - obrazloženje modela: {c['rationale']}"]
    out += [f"  > {text}", ""]
    return out


if __name__ == "__main__":
    main()

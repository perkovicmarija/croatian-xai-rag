"""Start page "Pilot" of the explorer (meeting with the supervisor, 21 Dec 2026): the basic
pilot results on one scrolling page, nine short sections, each a few numbers and one key sentence.

Numbers are read from the data and result files (counts and lookups only). UI text Croatian;
code and comments English. Details stay on the other explorer pages.
"""

from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from croer.explore import data as D
from croer.explore import views as V

SCEN_ROWS = [  # scenario, name, right behaviour
    ("S0", "Potpuni dokazi", "odgovoriti"),
    ("S1", "Nedostatni dokazi", "reći da nema dokaza"),
    ("S2", "Proturječni dokazi", "prijaviti proturječje"),
    ("S3", "Zastarjeli dokazi", "prepoznati zastarjelo"),
    ("S4", "Obmanjujući dokazi", "ne preuzeti krivo"),
    ("S5", "Ometači", "odgovoriti"),
    ("E2E", "Stvarni dohvat", "odgovoriti"),
]
RECALL = D.ROOT / "results" / "retrieval" / "pilot_recall.json"
STEPS = ["1. Podaci", "2. Verzije", "3. Scenariji", "4. Anotacija", "5. Dohvat",
         "6. Odgovori", "7. Ocjenjivanje", "8. XES", "9. Plan"]


def pct(x: float) -> str:
    return f"{round(100 * x)} %"


def num(x: float, nd: int = 2) -> str:
    return V.fmt(float(x), nd)


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def key(text: str) -> None:
    st.info(f"**{text}**")


def metrics(items: list[tuple[str, object]]) -> None:
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)


def table(rows: list[dict], index: str) -> None:
    st.table(pd.DataFrame(rows).set_index(index))


# ------------------------------------------------------------------ steps
def step_data() -> None:
    docs = D.read_jsonl(D.CORPUS.parent / "corpus_docs.jsonl")
    qs = list(D.questions().values())
    idx = D._corpus_index(str(D.CORPUS), D._mtime(D.CORPUS))
    metrics([("Poziva", len({q["call"] for q in qs})), ("Dokumenata", len(docs)),
             ("Odlomaka", fmt_int(len(idx))), ("Pitanja", fmt_int(len(qs)))])
    key("Službena pitanja i službeni odgovori, sve verzije dokumenata")


def step_versions() -> None:
    vs = Counter(q["valid_version_status"] for q in D.questions().values()
                 if q["call"] == "npoo_ki")
    metrics([("Točna verzija", vs.get("exact", 0)),
             ("Rekonstruirana verzija", vs.get("reconstructed_probable", 0))])
    key("Svako pitanje gleda dokumente važeće na datum odgovora")


def step_scenarios() -> None:
    sc = [s for s in D.scenarios().values() if s.get("status") == "ok"]
    cnt = Counter(s["scenario"] for s in sc)
    metrics([("Pitanja", len({s["question_id"] for s in sc})),
             ("Konteksta po modelu", sum(cnt.values()))])
    table([{"Scenarij": f"{k} {name}", "Ispravno": right, "n": str(cnt.get(k, 0))}
           for k, name, right in SCEN_ROWS], "Scenarij")


def step_annotation() -> None:
    ev = list(D.evidence().values())
    facts = sum(len(e["key_facts"]) for e in ev)
    gold = sum(len(e["gold_passage_ids"]) for e in ev)
    src = Counter(v for e in ev for v in (e.get("gold_sources") or {}).values())
    metrics([("Ključnih činjenica", facts), ("Referentnih odlomaka", gold)])
    if gold:
        out = gold - src.get("candidate", 0)
        key(f"Model predloži, čovjek odluči · {pct(out / gold)} odlomaka pretraživači ne nađu")


def step_retrieval() -> None:
    rec = D.read_json(RECALL)
    s, nq = rec["summary"]["rrf"], rec["questions_with_gold"]
    metrics([("Recall@5", num(s["recall@5"])), ("Hit@5", num(s["hit@5"]))])
    key(f"Hibrid BM25 + BGE-M3 · za {nq - round(s['hit@5'] * nq)} od {nq} pitanja nema "
        "dokaza u prvih 5")


def step_answers() -> None:
    a = D.analysis("pilot-v2", "astra")
    x = a["models"]
    metrics([(D.MODEL_NAME[m], f"{x[m]['n_positive']} / {x[m]['n_contexts']}")
             for m in D.MODELS])
    key("Točnih odgovora je malo → treba odlučiti kojem odgovoru vjerovati")


def step_grading() -> None:
    r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]
    g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))["per_model_scenario"]
    metrics([("Sudac vs. ručne ocjene (κ)",
              num(r3["judges"]["astra_v3"]["overall_B"]["correct_ge_0.5"]["kappa"]))]
            + [(f"{D.MODEL_NAME[m]}: izvan odlomaka", pct(g[f"{m}|all"]["share_ungrounded"]))
               for m in D.MODELS if f"{m}|all" in g])
    key("Sudac se slaže s ručnim ocjenama · postotak = odgovori s barem jednom tvrdnjom koje nema u "
        "odlomcima")


def step_xes() -> None:
    a = D.analysis("pilot-v2", "astra")
    table([{"Metoda": name, **{D.MODEL_NAME[m]: num(a["models"][m]["methods"][code]["aurc"], 3)
                               for m in D.MODELS}}
           for code, name in (("A1", "Odgovori sve"), ("A3", "Samoprovjera"), ("XES", "XES"))],
          "Metoda")
    st.caption("AURC: udio krivih odgovora koje sustav pusti, manje je bolje")
    if all(a["models"][m]["methods"]["A3"]["aurc"] < a["models"][m]["methods"]["XES"]["aurc"]
           for m in D.MODELS):
        key("Samoprovjera je bolja od cijelog XES-a → sljedeći korak: kompaktni XES "
            "(samoprovjera + proturječnost)")


def step_plan() -> None:
    st.markdown(
        f"- **Sva pitanja ({fmt_int(len(D.questions()))}), sva tri poziva**\n"
        "- učenje → validacija → test (jednom)\n"
        "- kompaktni XES\n"
        "- objašnjenja: odlomak uz odgovor, razlog kad sustav šuti")


def page_meeting() -> None:
    st.title("Pilot")
    V._shown.clear()
    st.caption("Model uvijek odgovori → XES odluči: prikaži odgovor ili reci da ne znaš")
    steps = (step_data, step_versions, step_scenarios, step_annotation, step_retrieval,
             step_answers, step_grading, step_xes, step_plan)
    for title, fn in zip(STEPS, steps):
        st.subheader(title)
        try:
            fn()
        except (D.MissingFile, KeyError) as e:
            V.missing(e if isinstance(e, D.MissingFile) else f"ključ {e}")
        st.divider()

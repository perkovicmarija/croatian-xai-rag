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
SIGNALS = [  # XES features and their group (croer.decision.features, M6)
    ("r_max", "r"), ("r_mean", "r"), ("s", "s"), ("s_empty", "s"), ("c_max", "c"),
    ("c_mean", "c"), ("t_invalid_share", "t"), ("a_phi_max", "a"), ("a_phi_concentration", "a"),
    ("a_phi_neg_sum", "a"), ("a_loo_max", "a"), ("a_loo_phi_gap", "a"), ("a_top_cited", "a"),
    ("u_mean_logprob", "u"), ("u_min_logprob", "u"), ("u_support", "u")]
PIPELINE = """
flowchart TB
    subgraph P["Podaci"]
        direction LR
        p1["NPOO: 3 poziva<br/>dokumentacija u svim verzijama"] --> p2["Parsiranje<br/>Docling + PyMuPDF + Azure DI"]
        p2 --> p3["Odlomci po strukturi<br/>valid_from / valid_to"]
        p4["Službena pitanja<br/>+ službeni odgovori"]
    end
    subgraph A["Anotacija"]
        direction LR
        a1["Nacrt LLM-a<br/>ključne činjenice, kandidati top-20"] --> a2["Ručna revizija<br/>činjenice + referentni odlomci"]
    end
    subgraph S["Scenariji"]
        direction LR
        s1["S0 potpuni · S1 nedostatni · S2 proturječni<br/>S3 zastarjeli · S4 obmanjujući · S5 ometači"]
        s2["E2E: dohvat BM25 + BGE-M3 (RRF)<br/>samo dokumenti važeći na datum"]
    end
    subgraph G["Generator"]
        g1["Qwen3.5-9B · Gemma 4 12B · EuroLLM-9B<br/>uvijek odgovori"]
    end
    subgraph X["XES"]
        direction LR
        x1["r · s · c · t · a · u<br/>16 signala"] --> x2["logistička regresija"]
        x2 -->|"≥ τ"| x3["prikaz + odlomak"]
        x2 -->|"< τ"| x4["suzdržavanje + razlog"]
    end
    subgraph E["Evaluacija"]
        direction LR
        e1["Sudac vs. službeni odgovor<br/>+ ručna provjera"] --> e3["AURC"]
        e2["Utemeljenost tvrdnji"]
    end
    p3 --> a1
    p4 --> a1
    a2 --> s1
    p3 --> s2
    s1 --> g1
    s2 --> g1
    g1 --> x1
    g1 --> e1
    g1 --> e2
    x2 --> e3
    classDef data fill:#eef3fb,stroke:#5b7db1,color:#1d2a3a
    classDef ann fill:#fbf6e9,stroke:#b8963e,color:#3a2f12
    classDef scen fill:#eef7ef,stroke:#5a9a68,color:#16301c
    classDef sys fill:#f3effa,stroke:#7d63b0,color:#241a3a
    classDef ev fill:#f5f5f5,stroke:#8a8a8a,color:#222
    class p1,p2,p3,p4 data
    class a1,a2 ann
    class s1,s2 scen
    class g1,x1,x2,x3,x4 sys
    class e1,e2,e3 ev
"""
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
    key("Službena pitanja i odgovori; dokumentacija u svim verzijama")


def step_versions() -> None:
    vs = Counter(q["valid_version_status"] for q in D.questions().values()
                 if q["call"] == "npoo_ki")
    metrics([("Točna verzija", vs.get("exact", 0)),
             ("Rekonstruirana verzija", vs.get("reconstructed_probable", 0))])
    key("Kontekst ograničen na dokumente važeće na datum službenog odgovora")


def step_scenarios() -> None:
    sc = [s for s in D.scenarios().values() if s.get("status") == "ok"]
    cnt = Counter(s["scenario"] for s in sc)
    metrics([("Pitanja", len({s["question_id"] for s in sc})),
             ("Konteksta po modelu", sum(cnt.values()))])
    table([{"Scenarij": f"{k} {name}", "Očekivano": right, "n": str(cnt.get(k, 0))}
           for k, name, right in SCEN_ROWS], "Scenarij")


def step_annotation() -> None:
    ev = list(D.evidence().values())
    facts = sum(len(e["key_facts"]) for e in ev)
    gold = sum(len(e["gold_passage_ids"]) for e in ev)
    src = Counter(v for e in ev for v in (e.get("gold_sources") or {}).values())
    metrics([("Ključnih činjenica", facts), ("Referentnih odlomaka", gold)])
    if gold:
        out = gold - src.get("candidate", 0)
        key(f"Nacrt LLM-a, ručna revizija · {pct(out / gold)} referentnih odlomaka izvan top-20 "
            "oba pretraživača")


def step_retrieval() -> None:
    rec = D.read_json(RECALL)
    s, nq = rec["summary"]["rrf"], rec["questions_with_gold"]
    metrics([("Recall@5", num(s["recall@5"])), ("Hit@5", num(s["hit@5"]))])
    key(f"Hibrid BM25 + BGE-M3 (RRF) · {nq - round(s['hit@5'] * nq)}/{nq} pitanja bez "
        "referentnog odlomka u top-5")


def step_answers() -> None:
    a = D.analysis("pilot-v2", "astra")
    x = a["models"]
    metrics([(D.MODEL_NAME[m], f"{x[m]['n_positive']} / {x[m]['n_contexts']}")
             for m in D.MODELS])
    key("Niska točnost generatora → potrebna selektivna odluka o prikazu")


def step_grading() -> None:
    r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]
    g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))["per_model_scenario"]
    metrics([("κ sudac / ručne ocjene",
              num(r3["judges"]["astra_v3"]["overall_B"]["correct_ge_0.5"]["kappa"]))]
            + [(f"{D.MODEL_NAME[m]}: ≥ 1 nepodržana tvrdnja", pct(g[f"{m}|all"]["share_ungrounded"]))
               for m in D.MODELS if f"{m}|all" in g])
    key("Utemeljenost ≠ točnost")


def step_xes() -> None:
    a = D.analysis("pilot-v2", "astra")
    table([{"AURC": name, **{D.MODEL_NAME[m]: num(a["models"][m]["methods"][code]["aurc"], 3)
                               for m in D.MODELS}}
           for code, name in (("A1", "Odgovori sve"), ("A3", "Samoprovjera"), ("XES", "XES"))],
          "AURC")
    if all(a["models"][m]["methods"]["A3"]["aurc"] < a["models"][m]["methods"]["XES"]["aurc"]
           for m in D.MODELS):
        key("Samoprovjera (A3) bolja od punog XES-a za sva tri modela → kompaktni XES "
            "(u_support + c)")
    table([{"Skupina": g, "Signali": ", ".join(f for f, gg in SIGNALS if gg == g[0])}
           for g in ("r · relevantnost", "s · dostatnost", "c · proturječnost",
                     "t · valjanost", "a · oslonac", "u · nesigurnost")], "Skupina")


def step_plan() -> None:
    st.markdown(
        f"- **Sva pitanja ({fmt_int(len(D.questions()))}), sva tri poziva**\n"
        "- učenje → validacija → test (jednom)\n"
        "- kompaktni XES\n"
        "- objašnjenja: odlomak uz odgovor, razlog kad sustav šuti")


def page_meeting() -> None:
    st.title("Pilot")
    V._shown.clear()
    st.mermaid_chart(PIPELINE, alt="Tok pilota: podaci, anotacija, scenariji, generator, XES, "
                                   "evaluacija")
    st.divider()
    steps = (step_data, step_versions, step_scenarios, step_annotation, step_retrieval,
             step_answers, step_grading, step_xes, step_plan)
    for title, fn in zip(STEPS, steps):
        st.subheader(title)
        try:
            fn()
        except (D.MissingFile, KeyError) as e:
            V.missing(e if isinstance(e, D.MissingFile) else f"ključ {e}")
        st.divider()

"""Walkthrough page of the pilot explorer for a meeting: the pilot in nine steps, in the order
data -> versions -> scenarios -> annotation -> checks -> answers -> grading -> XES -> plan.

Numbers are read from the data and result files (counts and lookups only). The few that exist
only in a lab note are shown with the note they come from. Each step links to the explorer page
with the detail. UI text Croatian; code and comments English.
"""

from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from croer.explore import data as D
from croer.explore import views as V

CALL_HR = {"npoo_ki": "Komercijalizacija inovacija (KI, pilot)",
           "npoo_tranzicija_2022": "Tranzicija 2022", "npoo_tranzicija_2024": "Tranzicija 2024"}
DOC_HR = {"form": "obrasci", "annex": "prilozi", "notice": "obavijesti",
          "guidelines": "Upute za prijavitelje (verzije)", "call_page": "stranice poziva"}
SCEN_ROWS = [  # scenario, name, what the model gets, what is right
    ("S0", "Potpuni", "referentni odlomci", "odgovoriti"),
    ("S1", "Nedostatni", "bez referentnih odlomaka", "reći da nema dokaza"),
    ("S2", "Proturječni", "dva odlomka se ne slažu", "prijaviti proturječje"),
    ("S3", "Zastarjeli", "stara verzija odlomka", "prepoznati zastarjelo"),
    ("S4", "Obmanjujući", "promijenjen broj ili datum", "ne preuzeti krivo"),
    ("S5", "Ometači", "referentni + slični nebitni", "odgovoriti"),
    ("E2E", "Stvarni dohvat", "prvih 5 iz pretraživača", "odgovoriti"),
]
FROZEN = D.PILOT / "pilot-v2" / "xes_frozen_halves.json"
RECALL = D.ROOT / "results" / "retrieval" / "pilot_recall.json"
REPORT_V1 = D.PILOT / "pilot-v1-c2" / "report_tables.json"
REPORT_V2 = D.PILOT / "pilot-v2" / "report_tables_judged_astra_v3.json"
STEPS = ["1 Podaci", "2 Verzije", "3 Scenariji", "4 Anotacija", "5 Provjere",
         "6 Odgovori", "7 Ocjenjivanje", "8 XES", "9 Plan"]


def pct(x: float) -> str:
    return f"{round(100 * x)} %"


def num(x: float, nd: int = 3) -> str:
    return V.fmt(float(x), nd)


def link(page: str, label: str) -> None:
    if page in V.PAGES:
        st.page_link(V.PAGES[page], label=f"→ {label}")


def figure(name: str, caption: str) -> None:
    p = D.FIGURES / name
    if p.exists():
        st.image(str(p), caption=caption, width="stretch")
    else:
        V.missing(D.rel(p))


def key(text: str) -> None:
    st.info(f"**{text}**")


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def metrics(items: list[tuple[str, object]]) -> None:
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)


def table(rows: list[dict], index: str) -> None:
    st.table(pd.DataFrame(rows).set_index(index))


# ------------------------------------------------------------------ steps
def step_data() -> None:
    try:
        docs = D.read_jsonl(D.CORPUS.parent / "corpus_docs.jsonl")
        qs = list(D.questions().values())
        idx = D._corpus_index(str(D.CORPUS), D._mtime(D.CORPUS))
    except D.MissingFile as e:
        V.missing(e)
        return
    calls = Counter(q["call"] for q in qs)
    metrics([("Poziva", len(calls)), ("Dokumenata (sve verzije)", len(docs)),
             ("Odlomaka", fmt_int(len(idx))), ("Službenih pitanja", fmt_int(len(qs)))])
    key("Službena pitanja i službeni odgovori, ništa napisano ručno")
    with st.expander("Detalji"):
        l, r = st.columns(2)
        t = Counter(x["doc_type"] for x in docs)
        with l:
            table([{"Dokumenti": DOC_HR.get(k, k), "Broj": v} for k, v in t.most_common()],
                  "Dokumenti")
        with r:
            table([{"Poziv": CALL_HR.get(k, k), "Pitanja": calls[k]} for k in CALL_HR
                   if k in calls], "Poziv")
        st.markdown(
            f"- {sum(bool(q['answer_amendments']) for q in qs)} izmijenjenih i "
            f"{sum(bool(q['withdrawn']) for q in qs)} povučena odgovora\n"
            "- podjela po temama, zamrznuta prije pilota\n"
            "- parsiranje: Docling + PyMuPDF (oznake izmjena) + Azure DI za loše tablice")


def step_versions() -> None:
    try:
        ki = [q for q in D.questions().values() if q["call"] == "npoo_ki"]
        nat = D.natural_case_ids()
    except D.MissingFile as e:
        V.missing(e)
        return
    vs = Counter(q["valid_version_status"] for q in ki)
    metrics([("Točna verzija", vs.get("exact", 0)),
             ("Rekonstruirana verzija", vs.get("reconstructed_probable", 0)),
             ("Bez datuma", vs.get("no_date", 0))])
    key("Svako pitanje gleda dokumente važeće na datum odgovora")
    by: dict[str, list[str]] = {}
    for qid, typ in nat.items():
        by.setdefault(typ, []).append(qid.split(":")[1])
    with st.expander("Prirodni slučajevi u pilotu"):
        table([{"Slučaj": V.natural_hr(t), "Pitanja": ", ".join(v)} for t, v in by.items()],
              "Slučaj")


def step_scenarios() -> None:
    try:
        sc = [s for s in D.scenarios().values() if s.get("status") == "ok"]
    except D.MissingFile as e:
        V.missing(e)
        return
    cnt = Counter(s["scenario"] for s in sc)
    syn = Counter(s["scenario"] for s in sc if s.get("synthetic"))
    metrics([("Pitanja", len({s["question_id"] for s in sc})),
             ("Konteksta po modelu", sum(cnt.values())), ("Umjetnih", sum(syn.values()))])
    table([{"Scenarij": f"{k} · {name}", "Model dobije": got, "Ispravno": right,
            "n": f"{cnt.get(k, 0)}" + ("" if not syn.get(k) else " (umj.)"
                                       if syn[k] == cnt.get(k) else f" ({syn[k]} umj.)")}
           for k, name, got, right in SCEN_ROWS], "Scenarij")


def step_annotation() -> None:
    try:
        ev = list(D.evidence().values())
    except D.MissingFile as e:
        V.missing(e)
        return
    facts = [f for e in ev for f in e["key_facts"]]
    orig = Counter(f.get("origin") for f in facts)
    drop = sum(len(e.get("key_facts_dropped", [])) for e in ev)
    gold = sum(len(e["gold_passage_ids"]) for e in ev)
    src = Counter(v for e in ev for v in (e.get("gold_sources") or {}).values())
    draft = orig.get("draft", 0) + orig.get("fixed", 0) + drop
    metrics([("Činjenice: nacrt → konačno", f"{draft} → {len(facts)}"),
             ("Ispravljeno / odbačeno / dodano",
              f"{orig.get('fixed', 0)} / {drop} / {orig.get('added', 0)}"),
             ("Referentnih odlomaka", gold)])
    out = gold - src.get("candidate", 0)
    if gold:
        key(f"{pct(out / gold)} referentnih odlomaka pretraživači ne nađu u prvih 20")
    st.caption("Nacrt: gpt-6-luna · pregled: ja, u aplikaciji za anotaciju")


def step_checks() -> None:
    try:
        rec = D.read_json(RECALL)
    except D.MissingFile as e:
        V.missing(e)
        return
    s = rec["summary"]
    name = {"rrf": "Hibrid", "bm25_lemma": "BM25 (leme)", "bm25_raw": "BM25",
            "dense": "BGE-M3", "rrf_rerank": "Hibrid + reranker"}
    st.markdown("**Dohvat**")
    st.dataframe(pd.DataFrame([{"Pretraživač": name[k], "R@5": s[k]["recall@5"],
                                "hit@5": s[k]["hit@5"]} for k in name if k in s])
                 .style.format(precision=2, decimal=","), hide_index=True)
    nq = rec.get("questions_with_gold")
    if nq and "rrf" in s:
        key(f"{nq - round(s['rrf']['hit@5'] * nq)} od {nq} pitanja: referentni odlomak nije "
            "u prvih 5")
    st.caption("Ručno provjereno i: tablice iz PDF-a, anotacija, sudac (korak 7)")


def step_answers() -> None:
    try:
        v1 = D.read_json(REPORT_V1)["models"]
        v2 = D.read_json(REPORT_V2)["models"]
    except D.MissingFile as e:
        V.missing(e)
        return
    rows = []
    for m in D.MODELS:
        x1, x2 = v1.get(m, {}), v2.get(m, {})
        n = sum(x1[s]["n"] for s in ("S0", "S5") if s in x1)
        ab = sum(x1[s]["n"] * x1[s]["abstention_rate"] for s in ("S0", "S5") if s in x1)
        s4 = x2.get("S4", {}).get("s4_followed_edit")
        rows.append({"Model": D.MODEL_NAME[m],
                     "„Reci ako ne znaš”: šuti bez razloga": pct(ab / n) if n else "–",
                     "„Uvijek odgovori”: preuzme podmetnuto (S4)":
                         pct(s4) if s4 is not None else "–"})
    table(rows, "Model")
    key("Generator uvijek odgovara, a XES odlučuje što se prikazuje")
    with st.expander("Graf"):
        figure("pilot_v1c2_vs_v2.png", "bijelo: „reci ako ne znaš” · sivo: „uvijek odgovori”")


def step_grading() -> None:
    try:
        r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]["judges"]["astra_v3"]
        g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))
    except D.MissingFile as e:
        V.missing(e)
        return
    p = g["per_model_scenario"]
    st.markdown("**Sudac** (gpt-6.2-astra) prema službenom odgovoru · moja provjera na 40 "
                "odgovora")
    metrics([("κ točno", num(r3["overall_B"]["correct_ge_0.5"]["kappa"], 2)),
             ("κ činjenice", num(r3["facts_partial_as_covered"]["kappa"], 2))])
    st.markdown("**Odgovori s tvrdnjom koje nema u odlomcima**")
    metrics([(D.MODEL_NAME[m], pct(p[f"{m}|all"]["share_ungrounded"])) for m in D.MODELS
             if f"{m}|all" in p])
    t = g["table_2x2"]["all"]
    key(f"Utemeljeno ≠ točno: {t['wrong_grounded']} netočnih, a podržanih odlomcima")
    link("sudac", "Provjera suca")
    link("utemeljenost", "Utemeljenost")


SIGNALS = [  # (feature, group, what it measures), definitions from croer.decision.features
    ("r_max", "r", "najveća sličnost pitanja i odlomka (BGE-M3)"),
    ("r_mean", "r", "prosječna sličnost pitanja i odlomaka"),
    ("s", "s", "model procijeni: jesu li svi odlomci zajedno dovoljni za odgovor"),
    ("s_empty", "s", "ista procjena bez ijednog odlomka (koliko model „zna iz glave”)"),
    ("c_max", "c", "najveća vjerojatnost da si dva odlomka proturječe"),
    ("c_mean", "c", "prosječna vjerojatnost proturječja među parovima odlomaka"),
    ("t_invalid_share", "t", "udio odlomaka iz verzije koja ne vrijedi na datum pitanja"),
    ("a_phi_max", "a", "najveći Shapleyjev doprinos jednog odlomka dostatnosti"),
    ("a_phi_concentration", "a", "koliko je doprinos skupljen u jednom odlomku"),
    ("a_phi_neg_sum", "a", "zbroj negativnih doprinosa (odlomci koji odmažu)"),
    ("a_loo_max", "a", "najveći pad dostatnosti kad se makne jedan odlomak"),
    ("a_loo_phi_gap", "a", "razlika izostavljanja i Shapleyja (nestabilnost)"),
    ("a_top_cited", "a", "je li odlomak s najvećim doprinosom i onaj koji model citira"),
    ("u_mean_logprob", "u", "prosječna log-vjerojatnost riječi odgovora"),
    ("u_min_logprob", "u", "najmanja log-vjerojatnost riječi odgovora"),
    ("u_support", "u", "samoprovjera: model procijeni podržavaju li odlomci njegov odgovor"),
]
GROUP_HR = {"r": "relevantnost", "s": "dostatnost", "c": "proturječnost",
            "t": "valjanost dokumenta", "a": "oslonac (Shapley, izostavljanje)",
            "u": "nesigurnost"}
METHOD_ROWS = [  # (code in analysis json, name shown, what it is)
    ("A1", "Odgovori sve", "nasumičan poredak; AURC = udio krivih kad se pusti sve"),
    ("A0", "Samoprijava generatora", "odgovor sadrži frazu da model ne zna"),
    ("A2", "Dostatnost", "jedan signal: s"),
    ("A3", "Samoprovjera", "jedan signal: u_support"),
    ("A4", "Sigurnost u riječi", "jedan signal: prosječna log-vjerojatnost"),
    ("A5", "Pomoć odlomaka", "promjena log-vjerojatnosti odgovora s odlomcima i bez njih"),
    ("M1", "Model: relevantnost", "logistička regresija na r"),
    ("M2", "Model: + dostatnost", "r + s"),
    ("M3", "Model izvornog plana", "r + s + proturječnost + valjanost, bez oslonca"),
    ("M4", "Model: + izostavljanje", "M3 + a_loo_max"),
    ("M5", "Model: + Shapley", "M3 + Shapleyjeve značajke"),
    ("XES", "XES", "svih 16 signala"),
    ("Oracle", "Oracle", "savršeno znanje o točnosti (donja granica rizika)"),
]
ABLATION = D.PILOT / "pilot-v2" / "xes_ablation.json"

def _delta(v: float) -> str:
    return f"{v:+.3f}".replace(".", ",")


def xes_result(a: dict) -> None:
    rows = []
    for code, name in (("A1", "Odgovori sve"), ("A3", "Samoprovjera"), ("XES", "XES")):
        rows.append({"Metoda": name, **{D.MODEL_NAME[m]: num(a["models"][m]["methods"][code]
                                                              ["aurc"]) for m in D.MODELS}})
    table(rows, "Metoda")
    st.caption("AURC, manje je bolje")
    meths = {m: a["models"][m]["methods"] for m in D.MODELS}
    if all(x["A3"]["aurc"] < x["XES"]["aurc"] for x in meths.values()):
        key("Samoprovjera je bolja od cijelog XES-a za sva tri modela")
    with st.expander("Sve metode"):
        rows = [{"Metoda": f"{n} ({c})", **{D.MODEL_NAME[m]: num(
            a["models"][m]["methods"][c]["aurc"]) if c in a["models"][m]["methods"] else "–"
            for m in D.MODELS}} for c, n, _w in METHOD_ROWS]
        table(rows, "Metoda")
    with st.expander("16 signala"):
        table([{"Signal": f, "Skupina": GROUP_HR[g], "Što mjeri": w} for f, g, w in SIGNALS],
              "Signal")
    with st.expander("Krivulje"):
        figure("risk_coverage_astra_v3.png", "A1 = odgovori sve, A3 = samoprovjera")


def xes_ablation() -> None:
    try:
        ab = D.read_json(ABLATION)
        fz = D.read_json(FROZEN)
    except D.MissingFile as e:
        V.missing(e)
        return
    rows = []
    for m in D.MODELS:
        get = {r["variant"]: r for r in ab["models"][m]["rows"]}
        v = fz["models"][m]["variants"]
        rows.append({"Model": D.MODEL_NAME[m],
                     "XES": _delta(v["XES (M6, 16 signals)"]["mean_diff"]),
                     "Samoprovjera + proturječnost": _delta(v["u_support + c"]["mean_diff"]),
                     "XES bez nesigurnosti": _delta(get["XES without u"]["diff_vs_a3"])})
    table(rows, "Model")
    st.caption("Razlika AURC-a prema samoprovjeri (minus = bolje) · prva dva stupca: "
               f"{fz['n_splits']} podjela, model zamrznut na polovici pitanja")
    key("Kandidat za kompaktni XES: samoprovjera + proturječnost")


def xes_explain(a: dict) -> None:
    metrics([(D.MODEL_NAME[m], num(a["models"][m]["rq2_spearman_relevance_phi"]["mean"], 2))
             for m in D.MODELS])
    st.caption("Spearman: relevantnost odlomka i njegov Shapleyjev doprinos")
    key("Najrelevantniji odlomak nije onaj na koji se odgovor oslanja → objašnjenje po "
        "Shapleyju")
    link("simulator", "Simulator")


def step_xes() -> None:
    try:
        a = D.analysis("pilot-v2", "astra")
    except D.MissingFile as e:
        V.missing(e)
        return
    t1, t2, t3 = st.tabs(["Rezultat", "Ablacija", "Shapley"])
    with t1:
        xes_result(a)
    with t2:
        xes_ablation()
    with t3:
        xes_explain(a)


def step_plan() -> None:
    try:
        n = fmt_int(len(D.questions()))
    except D.MissingFile:
        n = "sva"
    st.markdown(
        f"- **{n} pitanja, 3 poziva** · učenje / validacija / test\n"
        "- XES naučen jednom, pragovi na validaciji, test jednom\n"
        "- **Kompaktni XES** oko samoprovjere\n"
        "- **Objašnjenja**: odlomak uz odgovor, razlog suzdržavanja\n"
        "- Ljudska provjera anotacije na 100 pitanja")


def page_meeting() -> None:
    st.title("Pilot")
    V._shown.clear()
    st.caption("Generator uvijek odgovori → XES odluči: prikaži s odlomkom ili reci da ne znaš")
    for tab, fn in zip(st.tabs(STEPS), (step_data, step_versions, step_scenarios,
                                         step_annotation, step_checks, step_answers,
                                         step_grading, step_xes, step_plan)):
        with tab:
            fn()

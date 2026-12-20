"""Walkthrough page of the pilot explorer for a meeting: the pilot in nine steps, in the order
data -> versions -> scenarios -> annotation -> checks -> answers -> grading -> XES -> plan.

Numbers are read from the data and result files (counts and lookups only). The few that exist
only in a lab note are shown with the note they come from. Each step links to the explorer page
with the detail. UI text Croatian; code and comments English.
"""

from __future__ import annotations

import statistics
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
LAYOUT_NOTE = "thesis/notes/2026-11-18-full-layout-run.md"
TABLE_FIXES = D.ANN / "table_fixes"
FROZEN = D.PILOT / "pilot-v2" / "xes_frozen_halves.json"
RECALL = D.ROOT / "results" / "retrieval" / "pilot_recall.json"
REPORT_V1 = D.PILOT / "pilot-v1-c2" / "report_tables.json"
REPORT_V2 = D.PILOT / "pilot-v2" / "report_tables_judged_astra_v3.json"
STEPS = ["1 · Skup podataka", "2 · Verzije i zastarjelost", "3 · Scenariji", "4 · Anotacija",
         "5 · Provjere", "6 · Odgovori modela", "7 · Ocjenjivanje", "8 · XES", "9 · Plan"]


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
    st.markdown(f"#### → {text}")


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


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
    a, b, c, d = st.columns(4)
    a.metric("Poziva", len(calls))
    b.metric("Dokumenata, sve verzije", len(docs))
    c.metric("Odlomaka", fmt_int(len(idx)))
    d.metric("Službenih pitanja", fmt_int(len(qs)))
    key("Službena pitanja i odgovori, ništa napisano ručno")
    l, r = st.columns(2)
    t = Counter(x["doc_type"] for x in docs)
    l.table(pd.DataFrame([{"Dokumenti": DOC_HR.get(k, k), "Broj": v}
                          for k, v in t.most_common()]).set_index("Dokumenti"))
    r.table(pd.DataFrame([{"Poziv": CALL_HR.get(k, k), "Pitanja": calls[k]}
                          for k in CALL_HR if k in calls]).set_index("Poziv"))
    with st.expander("Detalji"):
        med = statistics.median(p["n_words"] for p in idx.values())
        nfix = len(list(TABLE_FIXES.glob("*"))) if TABLE_FIXES.exists() else 0
        st.markdown(
            f"- {sum(bool(q['answer_amendments']) for q in qs)} odgovora izmijenjeno, "
            f"{sum(bool(q['withdrawn']) for q in qs)} povučena; "
            f"{sum(bool(q['external_only']) for q in qs)} pitanja samo o vanjskim propisima\n"
            f"- odlomci po strukturi dokumenta, medijan {V.fmt(float(med), 0)} riječi\n"
            "- podjela po temama, zamrznuta prije pilota\n"
            "- dokumenti preuzeti ručno (fondovieu.gov.hr ne dopušta automatsko preuzimanje)\n"
            "- parsiranje: Docling + PyMuPDF (oznake izmjena) + Azure DI samo za loše tablice\n"
            f"- 43 PDF-a, 1.204 stranice, 495 tablica, 86 označeno kao nesigurno "
            f"(`{LAYOUT_NOTE}`); {nfix} ručno ispravljenih")


def step_versions() -> None:
    try:
        ki = [q for q in D.questions().values() if q["call"] == "npoo_ki"]
        nat = D.natural_case_ids()
    except D.MissingFile as e:
        V.missing(e)
        return
    vs = Counter(q["valid_version_status"] for q in ki)
    a, b, c = st.columns(3)
    a.metric("KI: točno poznata verzija", vs.get("exact", 0))
    b.metric("KI: rekonstruirana verzija", vs.get("reconstructed_probable", 0))
    c.metric("KI: bez datuma", vs.get("no_date", 0))
    key("Odgovara se prema dokumentima važećima na datum službenog odgovora")
    st.caption("Starije verzije prije 11. 5. 2022. rekonstruirane iz oznaka izmjena "
               "(precrtano = staro, žuto = novo). Zastarjela verzija → scenarij S3.")
    by: dict[str, list[str]] = {}
    for qid, typ in nat.items():
        by.setdefault(typ, []).append(qid.split(":")[1])
    st.markdown("**Prirodni slučajevi u pilotu**")
    st.table(pd.DataFrame([{"Slučaj": V.natural_hr(t), "Pitanja": ", ".join(v)}
                           for t, v in by.items()]).set_index("Slučaj"))
    link("pitanje", "Otvori pitanje (npr. 5.153)")


def step_scenarios() -> None:
    try:
        sc = [s for s in D.scenarios().values() if s.get("status") == "ok"]
    except D.MissingFile as e:
        V.missing(e)
        return
    cnt = Counter(s["scenario"] for s in sc)
    syn = Counter(s["scenario"] for s in sc if s.get("synthetic"))
    nq = len({s["question_id"] for s in sc})
    a, b, c = st.columns(3)
    a.metric("Pilot pitanja (KI)", nq)
    b.metric("Konteksta po modelu", sum(cnt.values()))
    c.metric("od toga umjetnih", sum(syn.values()))
    key("Isto pitanje, različiti dokazi")
    rows = [{"Scenarij": f"{k} · {name}", "Model dobije": got, "Ispravno": right,
             "Konteksta": f"{cnt.get(k, 0)}" + (f" ({syn[k]} umj.)" if syn.get(k) else "")}
            for k, name, got, right in SCEN_ROWS]
    st.table(pd.DataFrame(rows).set_index("Scenarij"))
    st.caption("Pitanja: 5 prirodnih slučajeva (1.4, 4.2, 5.28, 5.87, 5.153) + 25 nasumičnih "
               "(seed 42). Umjetna izmjena = jedan broj ili datum, uvijek označena.")


def step_annotation() -> None:
    try:
        ev = list(D.evidence().values())
    except D.MissingFile as e:
        V.missing(e)
        return
    facts = [f for e in ev for f in e["key_facts"]]
    orig = Counter(f.get("origin") for f in facts)
    drop = sum(len(e.get("key_facts_dropped", [])) for e in ev)
    sup = Counter(f.get("corpus_support") for f in facts)
    gold = sum(len(e["gold_passage_ids"]) for e in ev)
    per_q = sorted(len(e["gold_passage_ids"]) for e in ev)
    src = Counter(v for e in ev for v in (e.get("gold_sources") or {}).values())
    cand = [c for e in ev for c in e.get("candidates", [])]
    st.markdown(f"**Nacrt** (gpt-6-luna) · ključne činjenice: "
                f"{orig.get('draft', 0) + orig.get('fixed', 0) + drop} · ocijenjeni odlomci: "
                f"{fmt_int(len(cand))}  →  **moj pregled**")
    a, b, c, d = st.columns(4)
    a.metric("Zadržano", orig.get("draft", 0))
    b.metric("Ispravljeno", orig.get("fixed", 0))
    c.metric("Odbačeno", drop)
    d.metric("Dodano", orig.get("added", 0))
    a, b = st.columns(2)
    a.metric("Konačnih činjenica", len(facts))
    b.metric("Referentnih odlomaka", gold)
    out = gold - src.get("candidate", 0)
    if gold:
        key(f"{pct(out / gold)} referentnih odlomaka nije u prvih 20 ni jednog pretraživača")
    with st.expander("Detalji"):
        st.markdown(
            f"- činjenice: {sup.get('supported', 0)} s potporom u dokumentima, "
            f"{sup.get('unsupported', 0)} bez, {sup.get('contradicted', 0)} proturječna\n"
            f"- referentni odlomci: {src.get('candidate', 0)} iz kandidata, "
            f"{src.get('answer_match', 0)} preko teksta odgovora, {src.get('search', 0)} "
            f"pretragom; medijan {V.fmt(float(statistics.median(per_q)), 1)} po pitanju, "
            f"najviše {max(per_q)}")


def step_checks() -> None:
    try:
        rec = D.read_json(RECALL)
    except D.MissingFile as e:
        V.missing(e)
        return
    st.markdown("Tablice iz PDF-a ✓ ručno · anotacija ✓ ručno · sudac ✓ moje ocjene (korak 7) "
                "· **dohvat** ↓")
    s = rec["summary"]
    name = {"rrf": "Hibrid (BM25 s lemama + BGE-M3)", "bm25_lemma": "BM25 s lemama",
            "bm25_raw": "BM25 bez lema", "dense": "BGE-M3", "rrf_rerank": "Hibrid + reranker"}
    rows = [{"Pretraživač": name[k], "R@5": s[k]["recall@5"], "hit@5": s[k]["hit@5"],
             "MRR": s[k]["mrr"]} for k in name if k in s]
    st.dataframe(pd.DataFrame(rows).style.format(precision=3, decimal=","), hide_index=True,
                 width="stretch")
    nq = rec.get("questions_with_gold")
    if nq and "rrf" in s:
        miss = nq - round(s["rrf"]["hit@5"] * nq)
        key(f"Hibrid najbolji, ali {miss} od {nq} pitanja nema referentni odlomak u prvih 5")
    with st.expander("Graf"):
        figure("retrieval_recall_at_k.png", "Odziv po broju dohvaćenih odlomaka")


def step_answers() -> None:
    try:
        v1 = D.read_json(REPORT_V1)["models"]
        v2 = D.read_json(REPORT_V2)["models"]
    except D.MissingFile as e:
        V.missing(e)
        return
    st.markdown("Qwen3.5-9B · Gemma 4 12B · EuroLLM-9B · vLLM, temperatura 0  \n"
                "**v1-c2**: „reci ako ne znaš”  ·  **v2**: „uvijek odgovori”")
    rows = []
    for m in D.MODELS:
        x1, x2 = v1.get(m, {}), v2.get(m, {})
        n = sum(x1[s]["n"] for s in ("S0", "S5") if s in x1)
        ab = sum(x1[s]["n"] * x1[s]["abstention_rate"] for s in ("S0", "S5") if s in x1)
        s4 = x2.get("S4", {}).get("s4_followed_edit")
        rows.append({"Model": D.MODEL_NAME[m],
                     "v1-c2: šuti, a trebao je odgovoriti": pct(ab / n) if n else "–",
                     "v2: preuzeo podmetnutu vrijednost (S4)": pct(s4) if s4 is not None else "–"})
    st.table(pd.DataFrame(rows).set_index("Model"))
    key("Generator uvijek odgovara, a o prikazu odlučuje XES")
    figure("pilot_v1c2_vs_v2.png", "v1-c2 (bijelo) i v2 (sivo) po scenariju")


def step_grading() -> None:
    st.markdown("**Sudac** gpt-6.2-astra uspoređuje odgovor sa službenim po ključnim "
                "činjenicama · točno = ocjena ≥ 0,5")
    try:
        r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]
        rows = []
        for j, lab in (("astra_v3", "Astra (glavni)"), ("sol_v3", "Sol (provjera)")):
            ci, jj = r3["ci"][j], r3["judges"][j]
            kf = jj["facts_partial_as_covered"]["kappa"]
            kc = jj["overall_B"]["correct_ge_0.5"]["kappa"]
            rows.append({"Sudac": lab, **{
                k: f"{num(kv, 2)} [{num(ci[ck]['lo'], 2)}; {num(ci[ck]['hi'], 2)}]"
                for k, kv, ck in (("κ činjenice", kf, "Facts (partial = covered)"),
                                  ("κ točno", kc, "Overall B: correct ≥ 0.5"))}})
        st.table(pd.DataFrame(rows).set_index("Sudac"))
        key(f"Slaže se s mojim ocjenama ({r3.get('rated', '')} odgovora), malo je stroži")
    except (D.MissingFile, KeyError) as e:
        if isinstance(e, D.MissingFile):
            V.missing(e)
    try:
        g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))
    except D.MissingFile as e:
        V.missing(e)
        return
    st.markdown("**Utemeljenost**: odgovori s barem jednom tvrdnjom koje nema u odlomcima")
    p = g["per_model_scenario"]
    for col, m in zip(st.columns(len(D.MODELS)), D.MODELS):
        if f"{m}|all" in p:
            col.metric(D.MODEL_NAME[m], pct(p[f"{m}|all"]["share_ungrounded"]))
    t = g["table_2x2"]["all"]
    st.table(pd.DataFrame(
        [{"": "točan", "podržan": t["correct_grounded"], "nije podržan": t["correct_ungrounded"]},
         {"": "netočan", "podržan": t["wrong_grounded"], "nije podržan": t["wrong_ungrounded"]}]
    ).set_index(""))
    key("Utemeljeno nije isto što i točno")
    with st.expander("Detalji"):
        st.markdown(
            "- primjer 5.153: prvi sudac kaznio „u 11:00 sati” kao proturječje → pravila v3\n"
            + (f"- sporne tvrdnje najčešće u S2 ({pct(p['all|S2']['share_disputed'])} "
               "odgovora)" if "all|S2" in p else ""))
        figure("groundedness_by_scenario.png", "Udio tvrdnji bez potpore po scenariju")
    link("sudac", "Provjera suca, odgovor po odgovor")
    link("utemeljenost", "Utemeljenost, klik po ćeliji 2×2")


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
KIND_HR = {"single_raw": "jedan signal, sirov", "single_lr": "jedan signal, kroz regresiju",
           "xes": "cijeli XES", "drop_group": "XES bez jedne skupine",
           "compact": "kompaktni (samoprovjera + jedan)", "regularisation": "XES, jača regularizacija"}


def _ci(v) -> str:
    return f"[{num(v[0])}; {num(v[1])}]"


def _delta(v: float) -> str:
    return f"{v:+.3f}".replace(".", ",")


def xes_signals() -> None:
    st.caption("16 signala u 6 skupina → logistička regresija → vjerojatnost točnog odgovora "
               "→ prikaži ili suzdrži se")
    st.table(pd.DataFrame([{"Signal": f, "Skupina": f"{g} · {GROUP_HR[g]}", "Što mjeri": w}
                           for f, g, w in SIGNALS]).set_index("Signal"))


def xes_methods(a: dict) -> None:
    st.caption("AURC: prosječan udio krivih odgovora dok puštamo sve više njih · manje je "
               "bolje · zeleno najbolje, crveno lošije od „odgovori sve”")
    rows = []
    for code, name, _what in METHOD_ROWS:
        r = {"Metoda": f"{name} ({code})"}
        for m in D.MODELS:
            x = a["models"][m]["methods"].get(code)
            r[D.MODEL_NAME[m]] = x["aurc"] if x else None
        rows.append(r)
    df = pd.DataFrame(rows)
    cols = [D.MODEL_NAME[m] for m in D.MODELS]
    base = df.iloc[0]

    def style(r):
        out = []
        for c in df.columns:
            if c not in cols or r["Metoda"].startswith(("Odgovori sve", "Oracle")):
                out.append("")
            elif pd.notna(r[c]) and r[c] > base[c]:
                out.append("background-color: #f4c7c3")
            elif pd.notna(r[c]) and r[c] == df[c].iloc[1:-1].min():
                out.append("font-weight: bold; background-color: #d9ead3")
            else:
                out.append("")
        return out
    st.dataframe(df.style.apply(style, axis=1).format(precision=3, decimal=",", na_rep="–",
                                                       subset=cols),
                 hide_index=True, width="stretch", height=38 + 35 * len(df))
    meths = {m: a["models"][m]["methods"] for m in D.MODELS}
    a3_wins = [m for m, x in meths.items() if x["A3"]["aurc"] < x["XES"]["aurc"]]
    if len(a3_wins) == len(D.MODELS):
        key("Samoprovjera (A3) bolja od cijelog XES-a za sva tri modela")
    elif a3_wins:
        key("Samoprovjera bolja od XES-a: " + ", ".join(D.MODEL_NAME[m] for m in a3_wins))
    with st.expander("Što je koja metoda"):
        st.table(pd.DataFrame([{"Metoda": f"{n} ({c})", "Opis": w} for c, n, w in METHOD_ROWS])
                 .set_index("Metoda"))


def xes_ablation() -> None:
    try:
        ab = D.read_json(ABLATION)
    except D.MissingFile as e:
        V.missing(e)
        return
    st.caption("Δ prema samoprovjeri, manje je bolje · istraživačko (isti 30 pitanja)")
    rows = []
    for mm in D.MODELS:
        rr = ab["models"][mm]["rows"]
        get = {r["variant"]: r for r in rr}
        dg = max((r for r in rr if r["kind"] == "drop_group"), key=lambda r: r["aurc"])
        rows.append({"Model": D.MODEL_NAME[mm],
                     "cijeli XES": _delta(get["XES (M6, all 16)"]["diff_vs_a3"]),
                     "samoprovjera + c": _delta(get["u_support + c"]["diff_vs_a3"]),
                     "najviše škodi izbaciti": dg["variant"].replace("XES without ", "skupinu ")})
    st.table(pd.DataFrame(rows).set_index("Model"))
    key("Nijedna varijanta nije pouzdano bolja od same samoprovjere")
    with st.expander("Sve varijante po modelu"):
        m = st.radio("Model", D.MODELS, format_func=lambda k: D.MODEL_NAME[k], horizontal=True,
                     key="mv_abl_model")
        df = pd.DataFrame([{"Vrsta": KIND_HR.get(r["kind"], r["kind"]), "Varijanta": r["variant"],
                            "AURC": num(r["aurc"]), "Δ": _delta(r["diff_vs_a3"]),
                            "95 % CI": _ci(r["ci95_diff"])} for r in ab["models"][m]["rows"]])
        st.dataframe(df, hide_index=True, width="stretch", height=420)


def xes_fair() -> None:
    try:
        fz = D.read_json(FROZEN)
    except D.MissingFile as e:
        V.missing(e)
        return
    st.caption(f"Izostavljanje jednog pitanja pristrano je prema naučenim modelima → "
               f"{fz['n_splits']} podjela 15/15, model zamrznut na jednoj polovici · "
               "Δ prema samoprovjeri (u zagradi: u koliko podjela bolja)")
    rows = []
    for m in D.MODELS:
        v = fz["models"][m]["variants"]
        rows.append({"Model": D.MODEL_NAME[m], **{
            lab: f"{_delta(v[k]['mean_diff'])} ({pct(v[k]['share_better'])})"
            for lab, k in (("cijeli XES", "XES (M6, 16 signals)"),
                           ("samoprovjera + c", "u_support + c")) if k in v}})
    st.table(pd.DataFrame(rows).set_index("Model"))
    key("Samoprovjera i dalje ispred XES-a; kandidat: samoprovjera + proturječnost")


def xes_explain(a: dict) -> None:
    rows = []
    for m in D.MODELS:
        sp = a["models"][m].get("rq2_spearman_relevance_phi")
        if isinstance(sp, dict):
            rows.append({"Model": D.MODEL_NAME[m], "Spearman relevantnost–Shapley":
                         num(sp["mean"], 2)})
    if rows:
        st.table(pd.DataFrame(rows).set_index("Model"))
    key("Najrelevantniji odlomak nije onaj na koji se odgovor oslanja → objašnjenje po "
        "Shapleyju")
    link("pitanje", "Shapley po odlomku za bilo koji kontekst")
    link("simulator", "Simulator")


def step_xes() -> None:
    try:
        a = D.analysis("pilot-v2", "astra")
    except D.MissingFile as e:
        V.missing(e)
        return
    tabs = st.tabs(["Rezultat", "Signali", "Ablacija", "Poštena provjera", "Shapley",
                    "Krivulje"])
    with tabs[0]:
        xes_methods(a)
    with tabs[1]:
        xes_signals()
    with tabs[2]:
        xes_ablation()
    with tabs[3]:
        xes_fair()
    with tabs[4]:
        xes_explain(a)
    with tabs[5]:
        figure("risk_coverage_astra_v3.png", "A1 = odgovori sve, A2 = dostatnost, "
                                             "A3 = samoprovjera")
        link("krivulje", "Interaktivne krivulje")


def step_plan() -> None:
    try:
        n = fmt_int(len(D.questions()))
    except D.MissingFile:
        n = "sva"
    st.markdown(
        f"1. **{n} pitanja, 3 poziva**: učenje / validacija / test po temama\n"
        "2. XES naučen jednom i zamrznut; pragovi na validaciji\n"
        "3. Predregistracija; test **jednom**, na kraju\n"
        "4. **Kompaktni XES** oko samoprovjere\n"
        "5. **Objašnjenja**: prikazani odlomak i razlog suzdržavanja\n"
        "6. Ljudska provjera anotacije na 100 pitanja")
    st.caption("Ograničenja pilota: 30 pitanja, malo točnih odgovora, jedan poziv, jedna "
               "ocjenjivačica.")


def page_meeting() -> None:
    st.title("Pilot korak po korak")
    V._shown.clear()
    st.markdown("Generator uvijek odgovori → **XES** odluči: prikaži odgovor s odlomkom ili "
                "reci da ne znaš i zašto.")
    for tab, fn in zip(st.tabs(STEPS), (step_data, step_versions, step_scenarios,
                                         step_annotation, step_checks, step_answers,
                                         step_grading, step_xes, step_plan)):
        with tab:
            fn()

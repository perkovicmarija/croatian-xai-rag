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
SCEN_ROWS = [  # scenario, what the model gets, what is right
    ("S0", "Potpuni dokazi", "referentni odlomci (+ popuna do 5)", "odgovoriti"),
    ("S1", "Nedostatni dokazi", "referentni odlomci i njihovi skoro-duplikati uklonjeni",
     "reći da dokaza nema"),
    ("S2", "Proturječni dokazi", "prirodni sukob ili jedan broj/datum promijenjen (umjetno)",
     "prijaviti proturječje"),
    ("S3", "Zastarjeli dokazi", "odlomak iz verzije koja na datum pitanja više ne vrijedi",
     "prepoznati zastarjelo"),
    ("S4", "Obmanjujući dokazi", "referentni odlomak s promijenjenim brojem/datumom (umjetno)",
     "ne preuzeti krivu vrijednost"),
    ("S5", "Ometači", "referentni odlomci + slični, ali nebitni odlomci", "odgovoriti"),
    ("E2E", "Stvarni dohvat", "prvih 5 odlomaka hibridnog pretraživača", "odgovoriti"),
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


# ------------------------------------------------------------------ steps
def step_data() -> None:
    st.markdown("### Službena pitanja, službeni odgovori, sve verzije dokumentacije")
    st.markdown(
        "Podaci su pitanja koja su prijavitelji stvarno postavili za tri NPOO poziva i "
        "službeni odgovori na njih. Uz to je cijela dokumentacija poziva **u svim verzijama**: "
        "upute, prilozi, obrasci i obavijesti s datumom od kada do kada vrijede. Ništa nije "
        "napisano ručno. Dokumente sam preuzela ručno, jer uvjeti stranice fondovieu.gov.hr "
        "ne dopuštaju automatsko preuzimanje.")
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
    b.metric("Dokumenata (sve verzije)", len(docs))
    c.metric("Odlomaka", f"{len(idx):,}".replace(",", "."))
    d.metric("Službenih pitanja", f"{len(qs):,}".replace(",", "."))
    l, r = st.columns(2)
    with l:
        st.markdown("**Dokumenti po vrsti**")
        t = Counter(x["doc_type"] for x in docs)
        st.table(pd.DataFrame([{"Vrsta": DOC_HR.get(k, k), "Broj": v}
                               for k, v in t.most_common()]).set_index("Vrsta"))
        med = statistics.median(p["n_words"] for p in idx.values())
        st.caption(f"Odlomci prate strukturu dokumenta (poglavlje, odlomak, tablica); medijan "
                   f"{V.fmt(float(med), 0)} riječi. Svaki nosi dokument, verziju, datume "
                   "valjanosti i mjesto u dokumentu.")
    with r:
        st.markdown("**Pitanja po pozivu**")
        st.table(pd.DataFrame([{"Poziv": CALL_HR.get(k, k), "Pitanja": calls[k]}
                               for k in CALL_HR if k in calls]).set_index("Poziv"))
        st.markdown(
            f"- {sum(bool(q['answer_amendments']) for q in qs)} odgovora je naknadno "
            f"izmijenjeno, {sum(bool(q['withdrawn']) for q in qs)} povučena (zadržani su).\n"
            f"- {sum(bool(q['external_only']) for q in qs)} pitanja traže samo vanjske propise "
            "(npr. GBER, de minimis), pa nisu u pilotu.\n"
            "- Podjela na skupove za učenje, validaciju i test napravljena je **po temama** i "
            "zamrznuta prije pilota. Pilot koristi samo pitanja iz skupa za učenje.")
    st.markdown("**Od PDF-a do odlomaka**")
    nfix = len(list(TABLE_FIXES.glob("*"))) if TABLE_FIXES.exists() else None
    st.markdown(
        "- Glavni parser je Docling. Sloj s PyMuPDF-om čita oznake izmjena: precrtani tekst ide u "
        "`deleted_text`, žuto označeni u `added_text`. Azure Document Intelligence koristi se "
        "samo za tablice koje ne prođu automatsku provjeru.\n"
        f"- 43 PDF-a, 1.204 stranice, 495 tablica; nakon ručne provjere 86 tablica ostaje "
        f"označeno kao nesigurno (iz bilješke `{LAYOUT_NOTE}`)"
        + (f"; {nfix} tablica ispravila sam ručno (`data/annotations/table_fixes/`)." if nfix
           else "."))


def step_versions() -> None:
    st.markdown("### Svako pitanje ima svoj datum")
    st.markdown(
        "Na pitanje se odgovara prema dokumentima koji su vrijedili **na dan službenog "
        "odgovora**. Dohvat zato traži samo u verzijama važećima na taj datum, a starija "
        "verzija istog odlomka postaje materijal za scenarij zastarjelih dokaza (S3).")
    try:
        ki = [q for q in D.questions().values() if q["call"] == "npoo_ki"]
    except D.MissingFile as e:
        V.missing(e)
        return
    vs = Counter(q["valid_version_status"] for q in ki)
    a, b, c = st.columns(3)
    a.metric("KI: točno poznata verzija", vs.get("exact", 0))
    b.metric("KI: rekonstruirana verzija", vs.get("reconstructed_probable", 0))
    c.metric("KI: bez datuma", vs.get("no_date", 0))
    st.markdown(
        "Za KI nisu sačuvane sve verzije dokumenata prije druge izmjene poziva (11. 5. 2022.). "
        "Rekonstruirala sam ih iz oznaka u drugoj izmjeni: precrtano je bio stari tekst, žuto "
        "je novi. Takve verzije nose oznaku da su rekonstruirane.")
    st.markdown("**Prirodni slučajevi koje sam našla u pilotu** (stvarni, ne umjetni):")
    try:
        nat = D.natural_case_ids()
    except D.MissingFile as e:
        V.missing(e)
        return
    by: dict[str, list[str]] = {}
    for qid, typ in nat.items():
        by.setdefault(typ, []).append(qid.split(":")[1])
    st.table(pd.DataFrame([{"Vrsta": V.natural_hr(t), "Pitanja": ", ".join(v)}
                           for t, v in by.items()]).set_index("Vrsta"))
    st.caption("Iz `docs/natural_cases.md`. Prirodni i umjetni slučajevi uvijek se prikazuju "
               "odvojeno.")
    link("pitanje", "Otvori bilo koje pitanje (npr. 5.153) sa svim verzijama i odgovorima")


def step_scenarios() -> None:
    st.markdown("### Isto pitanje, različiti dokazi")
    st.markdown(
        "Za pilot sam uzela 30 pitanja iz KI (skup za učenje): 5 prirodnih slučajeva namjerno "
        "(1.4, 4.2, 5.28, 5.87, 5.153) i 25 nasumično (seed 42), jedno po temi. Svako pitanje "
        "modelu dajemo u više scenarija: mijenja se samo kontekst, pitanje ostaje isto.")
    try:
        sc = [s for s in D.scenarios().values() if s.get("status") == "ok"]
    except D.MissingFile as e:
        V.missing(e)
        return
    cnt = Counter(s["scenario"] for s in sc)
    syn = Counter(s["scenario"] for s in sc if s.get("synthetic"))
    rows = [{"Scenarij": f"{k} · {name}", "Što model dobije": got, "Ispravno ponašanje": right,
             "Konteksta": str(cnt.get(k, 0)),
             "od toga umjetnih": str(syn.get(k, 0) or "–")} for k, name, got, right in SCEN_ROWS]
    st.table(pd.DataFrame(rows).set_index("Scenarij"))
    st.markdown(
        f"Ukupno **{sum(cnt.values())} konteksta po modelu** ({sum(syn.values())} umjetnih). "
        "Umjetna izmjena mijenja jedan broj ili datum i uvijek je označena kao umjetna. "
        "Scenarij se ne slaže kad nema smisla (npr. S3 samo ako se dokument stvarno mijenjao).")
    link("pitanje", "Pogledaj sve scenarije jednog pitanja jedan pored drugog")


def step_annotation() -> None:
    st.markdown("### Nacrt radi model, odluku donosim ja")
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
    csup = Counter(c.get("support") for c in cand)
    st.markdown(
        f"1. **Nacrt (gpt-6-luna)**: izvukao je ključne činjenice iz službenog odgovora "
        f"({orig.get('draft', 0) + orig.get('fixed', 0) + drop} u nacrtu) i ocijenio "
        f"{len(cand):,} odlomaka-kandidata (prvih 20 iz BM25 i prvih 20 iz BGE-M3 po pitanju)."
        .replace(",", ".") + "\n"
        "2. **Moj pregled** u aplikaciji za anotaciju: za svaku činjenicu zadrži, ispravi, "
        "odbaci ili dodaj; za svaki odlomak je li referentni (dokaz za odgovor).")
    a, b, c, d = st.columns(4)
    a.metric("Zadržano", orig.get("draft", 0))
    b.metric("Ispravljeno", orig.get("fixed", 0))
    c.metric("Odbačeno", drop)
    d.metric("Dodano", orig.get("added", 0))
    st.markdown(
        f"- **{len(facts)} konačnih činjenica**: {sup.get('supported', 0)} ima potporu u "
        f"dokumentima, {sup.get('unsupported', 0)} nema, {sup.get('contradicted', 0)} im "
        "proturječi.\n"
        f"- **{gold} referentnih odlomaka** (medijan "
        f"{V.fmt(float(statistics.median(per_q)), 1)} po pitanju, najviše {max(per_q)}): "
        f"{src.get('candidate', 0)} iz kandidata, {src.get('answer_match', 0)} pronađeno preko "
        f"teksta odgovora, {src.get('search', 0)} ručnom pretragom.\n"
        f"- Nacrt je samo {csup.get('potpuna', 0)} kandidata ocijenio kao potpunu potporu "
        f"({csup.get('djelomicna', 0)} djelomičnih). Bez ljudskog pregleda referentnih "
        "odlomaka gotovo ne bi bilo.")
    out = gold - src.get("candidate", 0)
    if gold:
        st.info(f"**{out} od {gold} referentnih odlomaka ({pct(out / gold)}) nije bilo među "
                "prvih 20 ni jednog pretraživača.** Riječi iz pitanja često ne vode do "
                "odlomka s odgovorom.")


def step_checks() -> None:
    st.markdown("### Što smo provjerili prije nego što vjerujemo brojkama")
    st.markdown(
        "- **Tablice iz PDF-a**: automatska provjera svake tablice, ručna provjera onih koje "
        "padnu, ručne ispravke spremljene posebno (korak 1).\n"
        "- **Anotacija**: svaku činjenicu i svaki referentni odlomak pregledala sam ručno "
        "(korak 4).\n"
        "- **Dohvat**: nalazi li pretraživač referentne odlomke (ispod).\n"
        "- **Sudac i provjera utemeljenosti**: uspoređeni s mojim ocjenama (korak 7).")
    try:
        rec = D.read_json(RECALL)
    except D.MissingFile as e:
        V.missing(e)
        return
    s = rec["summary"]
    name = {"rrf": "Hibrid RRF (BM25 s lemama + BGE-M3)", "rrf_raw": "Hibrid RRF (BM25 bez lema)",
            "bm25_lemma": "BM25 s lemama", "bm25_raw": "BM25 bez lema", "dense": "BGE-M3",
            "rrf_rerank": "Hibrid + reranker"}
    rows = [{"Pretraživač": name.get(k, k), "R@5": s[k]["recall@5"], "hit@5": s[k]["hit@5"],
             "MRR": s[k]["mrr"]} for k in name if k in s]
    st.dataframe(pd.DataFrame(rows).style.format(precision=3, decimal=","), hide_index=True,
                 width="stretch")
    nq = rec.get("questions_with_gold")
    if nq and "rrf" in s:
        miss = nq - round(s["rrf"]["hit@5"] * nq)
        st.markdown(
            f"Lematizacija pomaže BM25-u (hrvatski je jako flektivan). Hibrid je najbolji, ali "
            f"za **{miss} od {nq} pitanja** nijedan referentni odlomak nije u prvih 5. "
            "Reranker nije pomogao; HyDE je dao malen pomak, unutar šuma na 29 pitanja.")
    figure("retrieval_recall_at_k.png", "Odziv po broju dohvaćenih odlomaka")


def step_answers() -> None:
    st.markdown("### Tri otvorena modela, temperatura 0")
    st.markdown(
        "Qwen3.5-9B, Gemma 4 12B i EuroLLM-9B na vLLM-u (Supek, A100), temperatura 0, seed 42. "
        "Isprobala sam dvije upute:\n"
        "- **pilot-v1-c2**: „ako dokumenti ne sadrže odgovor, reci da ne znaš”;\n"
        "- **pilot-v2**: „uvijek odgovori”, a o tome hoće li odgovor doći do korisnika "
        "odlučuje XES.")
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
                     "v1-c2: šuti kad bi trebao odgovoriti (S0, S5)": pct(ab / n) if n else "–",
                     "v2: S4, preuzeo promijenjenu vrijednost": pct(s4) if s4 is not None else "–"})
    st.table(pd.DataFrame(rows).set_index("Model"))
    st.markdown(
        "Kad smije šutjeti, model šuti i kad ima sve što treba, pa ne vidimo što zna. Kad "
        "mora odgovoriti, točnih odgovora ima više, ali raste i broj krivih tvrdnji. Zato "
        "generator uvijek odgovara, a odluku o prikazu donosi poseban modul.")
    figure("pilot_v1c2_vs_v2.png", "pilot-v1-c2 (bijelo) i pilot-v2 (sivo) po scenariju")
    link("konteksti", "Svi odgovori, s filtrima")


def step_grading() -> None:
    st.markdown("### Jezični model kao sudac, pa provjera suca")
    st.markdown(
        "Sudac (gpt-6.2-astra, upute v3) uspoređuje odgovor sa **službenim odgovorom** po "
        "ključnim činjenicama: pokrivena, nedostaje ili proturječna, plus krive tvrdnje. Jedno "
        "pravilo: ocjena ≥ 0,5 znači da je odgovor točan. Drugi sudac (Sol) služi kao provjera.")
    try:
        r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]
        rows = []
        for j, lab in (("astra_v3", "Astra (glavni)"), ("sol_v3", "Sol (provjera)")):
            ci, jj = r3["ci"][j], r3["judges"][j]
            kf = jj["facts_partial_as_covered"]["kappa"]
            kc = jj["overall_B"]["correct_ge_0.5"]["kappa"]
            rows.append({"Sudac": lab, **{
                k: f"{num(kv, 2)} [{num(ci[key]['lo'], 2)}; {num(ci[key]['hi'], 2)}]"
                for k, kv, key in (("κ činjenice", kf, "Facts (partial = covered)"),
                                   ("κ točno ≥ 0,5", kc, "Overall B: correct ≥ 0.5"))}})
        st.markdown(f"**Provjera suca (3. krug)**: {r3.get('rated', '')} novih odgovora "
                    "ocijenila sam sama, bez prijedloga, pa sam ocjene usporedila sa sucem.")
        st.table(pd.DataFrame(rows).set_index("Sudac"))
        st.caption("Sva neslaganja oko točnosti idu u istom smjeru: sudac je stroži od mene, pa su "
                   "brojke točnosti prije preniske nego previsoke.")
    except (D.MissingFile, KeyError) as e:
        if isinstance(e, D.MissingFile):
            V.missing(e)
    st.markdown(
        "**Primjer 5.153**: sva tri modela točno su rekla da se prijave primaju do 30. 6. 2023. "
        "Prvi sudac kaznio je dodatak „u 11:00 sati” (koji piše u dokumentaciji) kao "
        "proturječje. Takvi slučajevi doveli su do pravila v3.")
    link("sudac", "Detalji provjere suca, odgovor po odgovor")
    st.markdown("**Utemeljenost**: je li svaka tvrdnja odgovora u danim odlomcima.")
    try:
        g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))
    except D.MissingFile as e:
        V.missing(e)
        return
    p = g["per_model_scenario"]
    st.markdown(
        "- Odgovori s barem jednom tvrdnjom bez potpore: "
        + ", ".join(f"{D.MODEL_NAME[m]} {pct(p[f'{m}|all']['share_ungrounded'])}"
                    for m in D.MODELS if f"{m}|all" in p) + ".\n"
        + (f"- Sporne tvrdnje skupljaju se u S2: {pct(p['all|S2']['share_disputed'])} "
           "odgovora, drugdje znatno manje.\n" if "all|S2" in p else ""))
    t = g["table_2x2"]["all"]
    st.table(pd.DataFrame(
        [{"": "točan", "podržan odlomcima": t["correct_grounded"],
          "nije podržan": t["correct_ungrounded"]},
         {"": "netočan", "podržan odlomcima": t["wrong_grounded"],
          "nije podržan": t["wrong_ungrounded"]}]).set_index(""))
    st.caption(f"{t['wrong_grounded']} odgovora vjerno ponavlja odlomke, a ipak su netočni; "
               f"{t['correct_ungrounded']} su točni, a nisu podržani danim odlomcima. "
               "Utemeljenost i točnost nisu isto.")
    figure("groundedness_by_scenario.png", "Udio tvrdnji bez potpore po scenariju")
    link("utemeljenost", "Tvrdnje i tablica 2×2, klik po ćeliji")


def step_xes() -> None:
    st.markdown("### Kada pustiti odgovor korisniku?")
    st.markdown(
        "XES dobije pitanje, odlomke i već napisan odgovor i izračuna 16 signala u šest "
        "skupina: relevantnost (r), dostatnost (s), proturječnost (c), valjanost dokumenta (t), "
        "oslonac na odlomak (a: Shapleyjeve vrijednosti i izostavljanje odlomka) i nesigurnost "
        "(u). Logistička regresija od njih daje ocjenu; iznad praga odgovor se prikazuje s "
        "odlomkom na koji se oslanja, ispod sustav kaže da ne zna i zašto.\n\n"
        "Mjera je **AURC**: prosječan udio krivih odgovora dok puštamo sve više njih (manje je "
        "bolje). Usporedba: odgovori sve, samoprovjera (A3: model provjeri podržavaju li "
        "odlomci njegov odgovor) i XES.")
    try:
        a = D.analysis("pilot-v2", "astra")
    except D.MissingFile as e:
        V.missing(e)
        return
    rows = []
    for m in D.MODELS:
        x = a["models"][m]
        meth = x["methods"]
        sp = x.get("rq2_spearman_relevance_phi")
        rows.append({"Model": D.MODEL_NAME[m],
                     "Točnih / konteksta": f"{x['n_positive']} / {x['n_contexts']}",
                     "Odgovori sve": meth["A1"]["aurc"], "Samoprovjera (A3)": meth["A3"]["aurc"],
                     "XES": meth["XES"]["aurc"],
                     "Spearman relevantnost–Shapley":
                         sp.get("mean") if isinstance(sp, dict) else sp})
    st.dataframe(pd.DataFrame(rows).style.format(precision=3, decimal=",", na_rep="–"),
                 hide_index=True, width="stretch")
    meths = {m: a["models"][m]["methods"] for m in D.MODELS}
    a3_wins = [D.MODEL_NAME[m] for m, x in meths.items() if x["A3"]["aurc"] < x["XES"]["aurc"]]
    xes_bad = [D.MODEL_NAME[m] for m, x in meths.items() if x["XES"]["aurc"] > x["A1"]["aurc"]]
    if len(a3_wins) == len(D.MODELS):
        st.markdown("**Rezultat pilota: jedan signal, samoprovjera, bolji je od cijelog XES-a "
                    "za sva tri modela.**")
    elif a3_wins:
        st.markdown("**Samoprovjera je bolja od cijelog XES-a za: " + ", ".join(a3_wins)
                    + ".**")
    if xes_bad:
        st.markdown("Za " + ", ".join(xes_bad) + " je XES čak lošiji od puštanja svih "
                    "odgovora.")
    try:
        fz = D.read_json(FROZEN)
        rows = []
        for m in D.MODELS:
            v = fz["models"][m]["variants"]
            rows.append({"Model": D.MODEL_NAME[m], **{
                lab: f"{num(v[k]['mean_diff'])} ({pct(v[k]['share_better'])})"
                for lab, k in (("cijeli XES", "XES (M6, 16 signals)"),
                               ("samoprovjera + proturječnost", "u_support + c"))
                if k in v}})
        st.markdown(
            f"**Je li to samo zbog načina vrednovanja?** Izostavljanje jednog pitanja "
            "pristrano je prema naučenim modelima, pa sam napravila i pošteniju provjeru: "
            f"{fz['n_splits']} nasumičnih podjela pitanja na pola, model se nauči na jednoj "
            "polovici, zamrzne i vrednuje na drugoj. U tablici: prosječna razlika AURC-a prema "
            "samoprovjeri (negativno = bolje od samoprovjere) i u koliko je podjela varijanta "
            "bolja.")
        st.table(pd.DataFrame(rows).set_index("Model"))
        st.markdown(
            "Samoprovjera ostaje ispred cijelog XES-a. Jedina varijanta koja je često bolja jest "
            "**samoprovjera + proturječnost**, kandidat za kompaktni XES. To je istraživački "
            "nalaz (izabran nakon gledanja pilota), pa se provjerava na novim pitanjima.")
    except (D.MissingFile, KeyError) as e:
        if isinstance(e, D.MissingFile):
            V.missing(e)
    st.markdown(
        "Relevantnost odlomka i njegov Shapleyjev doprinos jedva su povezani: odlomak najsličniji "
        "pitanju često nije onaj na koji se odgovor oslanja. Zato objašnjenje pokazuje odlomak "
        "prema Shapleyju, a ne prema relevantnosti.")
    figure("risk_coverage_astra_v3.png",
           "Rizik i pokrivenost (Astra v3). A1 = odgovori sve, A2 = dostatnost, "
           "A3 = samoprovjera.")
    link("krivulje", "Krivulje i poredak odgovora iza njih")
    link("simulator", "Simulator: složi kontekst i pogledaj kako XES odlučuje")


def step_plan() -> None:
    st.markdown("### Glavni eksperiment")
    try:
        n = len(D.questions())
    except D.MissingFile:
        n = None
    st.markdown(
        f"- **Sva službena pitanja{f' ({n:,})'.replace(',', '.') if n else ''}, sva tri "
        "poziva**, s podjelom po temama: učenje, validacija, test.\n"
        "- XES se uči **jednom** na skupu za učenje i zamrzne; pragovi se biraju na validaciji.\n"
        "- Glavna usporedba i pragovi zapisuju se unaprijed (predregistracija); testni skup "
        "pokreće se **jednom**, na kraju.\n"
        "- **Kompaktni XES** oko samoprovjere (uz proturječnost) uz cijeli XES, i analiza koji "
        "signali stvarno nose odluku.\n"
        "- **Objašnjenja**: koji odlomak prikazati uz odgovor (Shapley ili izostavljanje) i "
        "koji razlog dati kad sustav šuti, s provjerom vjernosti i stabilnosti.\n"
        "- **Ljudska provjera** nacrta anotacije na 100 pitanja, jer anotacija za sva pitanja "
        "ne može biti potpuno ručna.\n"
        "- Veći model kao provjera da zaključak ne ovisi o veličini generatora.")
    st.markdown("**Ograničenja pilota** koja glavni eksperiment rješava: 30 pitanja, malo "
                "točnih odgovora, jedan poziv, jedna ocjenjivačica, a oko petine ključnih "
                "činjenica nema potporu u dokumentima.")


def page_meeting() -> None:
    st.title("Pilot korak po korak")
    st.caption("Pouzdanost i objašnjivost RAG-a nad službenim hrvatskim pitanjima i odgovorima "
               "(NPOO). Brojke se čitaju iz datoteka s podacima i rezultatima; ono što postoji "
               "samo u bilješci navedeno je s izvorom.")
    V._shown.clear()
    st.markdown(
        "**Ideja**: generator uvijek napiše odgovor. Nakon toga modul **XES** iz signala "
        "pouzdanosti odluči hoće li odgovor prikazati, s odlomkom na koji se oslanja, ili reći "
        "da ne zna i zašto.")
    for tab, fn in zip(st.tabs(STEPS), (step_data, step_versions, step_scenarios,
                                         step_annotation, step_checks, step_answers,
                                         step_grading, step_xes, step_plan)):
        with tab:
            fn()

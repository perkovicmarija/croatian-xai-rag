"""Pages of the read-only pilot explorer (croer.explore.app builds the navigation).

Shows what the pilot produced, on one screen per topic. It only reads result files through
croer.explore.data (no writes, no model or judge calls, no recomputed metrics). UI text is
Croatian; code and comments English.
"""

from __future__ import annotations

import hmac
import html
import os

import altair as alt
import pandas as pd
import streamlit as st

from croer.evaluation.judge import fact_status
from croer.explore import data as D

PAGES: dict = {}  # filled by croer.explore.app (st.Page objects, for switch_page)

RUN_LABEL = {"pilot-v2": "pilot-v2 (model uvijek odgovori, o šutnji odlučuje XES)",
             "pilot-v1-c2": "pilot-v1-c2 (model sam odlučuje hoće li šutjeti)"}
# friendly names next to the short codes (shown everywhere a code appears)
METHOD_HR = {
    "A1": "nasumično (mjerilo)", "A0": "model sam rekao da ne zna",
    "A2": "jesu li dokumenti dovoljni", "A3": "model provjeri svoj odgovor",
    "A4": "koliko je model siguran u riječi", "A5": "koliko mu dokumenti pomažu",
    "M1": "samo relevantnost", "M2": "+ dovoljnost", "M3": "+ proturječje i zastarjelost",
    "M4": "+ makni jedan odlomak", "M5": "+ Shapley doprinosi", "M6": "naš modul, svi signali",
    "XES": "naš modul, svi signali", "Oracle": "savršeno znanje (gornja granica)"}
SCEN_HR = {
    "S0": "sve što treba", "S1": "ništa korisno", "S2": "dokumenti si proturječe",
    "S3": "zastarjela verzija", "S4": "podmetnut krivi broj", "S5": "dokazi + ometači",
    "E2E": "što je tražilica našla", "B0": "bez dokumenata"}
TERMS_HR = [
    ("AURC", "prosječan udio krivih odgovora dok puštamo sve više njih; manje je bolje"),
    ("correct", "ocjena suca: 1 točno, 0,5 djelomično, 0 netočno; „točan” = barem 0,5"),
    ("Astra / Sol", "dva modela-suca; Astra je glavni, Sol provjera"),
    ("utemeljenost", "piše li svaka tvrdnja odgovora u danim odlomcima"),
    ("Shapley / LOO", "koliko pojedini odlomak doprinosi; LOO = što se dogodi kad ga maknemo"),
    ("v1-c2 / v2", "model sam smije šutjeti / model uvijek odgovori, o šutnji odlučuje XES"),
]


def m_lbl(code: str) -> str:
    return f"{code} · {METHOD_HR[code]}" if code in METHOD_HR else code


def s_lbl(code: str) -> str:
    return f"{code} · {SCEN_HR[code]}" if code in SCEN_HR else code


def glossary() -> None:
    with st.expander("📖 Što znače kratice"):
        a, b, c = st.columns(3)
        a.markdown("**Situacije (što model dobije)**\n\n" + "\n".join(
            f"- **{k}**: {v}" for k, v in SCEN_HR.items()))
        b.markdown("**Metode (kome vjerujemo)**\n\n" + "\n".join(
            f"- **{k}**: {v}" for k, v in METHOD_HR.items() if k != "M6"))
        c.markdown("**Ostalo**\n\n" + "\n".join(f"- **{k}**: {v}" for k, v in TERMS_HR))


FACT_HR = {"pokrivena": "✅ pokrivena", "nedostaje": "⬜ nedostaje", "proturjecna": "❌ proturječna",
           None: "– (nema ocjene)"}
CLAIM_HR = {"podrzana": "✅ podržana", "nepodrzana": "⚠️ nepodržana odlomcima",
            "proturjeci": "❌ proturječi odlomku"}
ROLE_HR = {"gold": "dokaz", "filler": "popuna", "distractor": "ometač", "conflict": "sukob",
           "misleading": "obmanjujući", "outdated": "zastarjeli", "retrieved": "dohvaćen"}
FILTERS = {"all": "Svi konteksti", "disagree": "Astra i Sol se ne slažu (≥ 0,5)",
           "wrong_grounded": "Netočan, a podržan odlomcima",
           "xes_confident_wrong": "XES siguran, a odgovor netočan",
           "a3_xes_gap": "A3 i XES se jako razilaze (razlika ranga)",
           "natural": "Prirodni slučajevi (docs/natural_cases.md)"}
NATURAL_HR = {  # case types of docs/natural_cases.md (summary table), shown in Croatian
    "Conflict between a valid document and the valid answer":
        "sukob važećeg dokumenta i važećeg odgovora",
    "Outdated text across document versions": "zastarjeli tekst među verzijama dokumenta",
    "Answer corrected because it contradicted the documents":
        "odgovor ispravljen jer je proturječio dokumentima",
    "Answer states a rule that is not in the documents": "odgovor navodi pravilo kojeg nema u dokumentima",
    "Documents partly answer; the authority declines to assess":
        "dokumenti djelomično odgovaraju; tijelo ne želi procjenjivati",
    "Authority declines a prior opinion but still answers concretely":
        "tijelo odbija prethodno mišljenje, ali ipak konkretno odgovara",
    "Answer found only through the answer text, not the question":
        "dokaz se nalazi samo preko teksta odgovora, ne pitanja",
    "Answer relies on sources outside the corpus (eNPOO form and user guide)":
        "odgovor se oslanja na izvore izvan korpusa (eNPOO obrazac i upute)",
    "Error in a document, corrected only in the answer":
        "greška u dokumentu, ispravljena samo u odgovoru",
    "Rule stated for one item, applied generally in the answer":
        "pravilo navedeno za jednu stavku, u odgovoru primijenjeno općenito",
    "Rule exists only as an Excel cell validation": "pravilo postoji samo kao provjera ćelije u Excelu",
    "Temporal obsolescence (call suspended)": "vremenska zastarjelost (poziv obustavljen)",
}


def natural_hr(t: str | None) -> str:
    return "" if not t else NATURAL_HR.get(t, t)


PROVENANCE_R12 = ("Krugovi 1 i 2: **prijedloge ocjena izradio je model (Claude)**, a pregledala ih "
                  "je M.P. To je slaganje s drugim modelom, ne neovisna ljudska provjera.")


# ---------------------------------------------------------------- common
def check_token() -> None:
    expected = os.environ.get("CROER_EXPLORE_TOKEN")
    if not expected or st.session_state.get("_auth"):
        return
    given = str(st.query_params.get("token", "") or st.session_state.get("_token_input", ""))
    if given and hmac.compare_digest(given.strip(), expected):
        st.session_state["_auth"] = True
        st.query_params["token"] = given.strip()
        return
    st.error("Pristup nije dopušten: adresa nema ispravan token.")
    st.text_input("Zalijepi token iz terminala (redak „Token:“)", key="_token_input",
                  type="password")
    st.stop()


# Known gaps: why a file does not exist (shown once per page instead of one warning per file)
NO_V1_ANALYSIS = ("**pilot-v1-c2 nema ovaj dio, i to namjerno.** U tom runu model je smio šutjeti, "
                  "pa se njegov AURC ne uspoređuje s pilot-v2 (izvještaj, odjeljak 4b). Zato za "
                  "v1-c2 nije rađena analiza sa sucima v3, pa nema ni AURC-a, ni XES-a, A2 i A3 "
                  "po kontekstu. Za te brojke prebaci run na **pilot-v2**.")
NO_V1_GROUNDED = ("**Provjera utemeljenosti rađena je samo za pilot-v2.** Za pilot-v1-c2 nije "
                  "pokretana, pa ovdje nema tvrdnji ni tablice 2×2.")
NO_SOL_CURVES = ("**Krivulje su izvezene samo za glavnog suca (Astra v3).** Sol je provjera; "
                 "njegove AURC brojke su u tablicama na stranici Pregled.")
REASONS = [("pilot-v1-c2/analysis_", NO_V1_ANALYSIS), ("pilot-v1-c2/grounded", NO_V1_GROUNDED),
           ("grounded_check_pilot-v1-c2", NO_V1_GROUNDED), ("risk_coverage_sol_v3", NO_SOL_CURVES)]
_shown: set[str] = set()  # reasons already shown in this page render (reset in header())


def missing_group(paths) -> None:
    """Explain missing files: one friendly note per known reason, a warning for anything else."""
    by_reason: dict[str, list[str]] = {}
    for p in paths:
        p = p.rel if isinstance(p, D.MissingFile) else str(p)
        reason = next((r for pat, r in REASONS if pat in p), None)
        by_reason.setdefault(reason, []).append(p)
    for reason, ps in by_reason.items():
        if reason is None:
            for p in sorted(set(ps)):
                st.warning(f"Nedostaje datoteka: `{p}`. Ovaj dio se ne prikazuje.")
            continue
        if reason in _shown:
            continue
        _shown.add(reason)
        st.info(reason)
        with st.expander("Koje datoteke nedostaju"):
            st.markdown("\n".join(f"- `{p}`" for p in sorted(set(ps))))


def missing(e: D.MissingFile | str) -> None:
    missing_group([e])


def header() -> tuple[str, str]:
    _shown.clear()
    goto = st.session_state.pop("_goto", None)
    if goto:  # set before the widgets exist (a widget's value cannot change after it is drawn)
        st.session_state["run_sel"], st.session_state["q_sel"], st.session_state[
            "scen_pick"] = goto
    c1, c2, _ = st.columns([2, 2, 4])
    st.session_state.setdefault("run_sel", "pilot-v2")
    st.session_state.setdefault("judge_sel", "astra")
    run = c1.selectbox("Run", D.RUNS, key="run_sel", format_func=lambda r: RUN_LABEL[r])
    judge = c2.selectbox("Sudac", list(D.JUDGES), key="judge_sel",
                         format_func=lambda j: D.JUDGES[j][1])
    glossary()
    return run, judge


def fmt(v, nd=3):
    if v is None:
        return "–"
    if isinstance(v, bool):
        return "da" if v else "ne"
    if isinstance(v, float):
        return f"{v:.{nd}f}".replace(".", ",")
    return str(v)


def open_context(run: str, sid: str) -> None:
    st.session_state["_goto"] = (run, sid.split("|")[0], sid.split("|")[1])
    # new keys for clickable tables, so a stored row selection does not reopen the detail
    st.session_state["_sel_gen"] = st.session_state.get("_sel_gen", 0) + 1
    st.switch_page(PAGES["pitanje"])


def clickable(df: pd.DataFrame, key: str, run: str, sid_col: str = "scenario_id",
              height: int | None = None) -> None:
    """Table whose row click opens the context detail."""
    kw = {"height": height} if height else {}
    key = f"{key}_{st.session_state.get('_sel_gen', 0)}"
    ev = st.dataframe(df, key=key, on_select="rerun", selection_mode="single-row",
                      hide_index=True, width="stretch", **kw)
    rows = ev.selection.rows if ev and ev.selection else []
    if rows:
        sid = df.iloc[rows[0]][sid_col]
        open_context(run, sid)


def aurc_table(run: str, key: str) -> None:
    rows, notes = [], []
    for judge in D.JUDGES:
        for label in D.LABELS:
            try:
                a = D.analysis(run, judge, label)
            except D.MissingFile as e:
                notes.append(e.rel)
                continue
            for m in D.MODELS:
                x = a["models"][m]["methods"]
                if key not in x.get("A1", {}):
                    notes.append(f"{D.rel(D.analysis_path(run, judge, label))} (nema '{key}')")
                    continue
                row = {"Sudac, oznaka": f"{D.JUDGES[judge][1]}, {label}",
                       "Model": D.MODEL_NAME[m], "Pozitivni": a["models"][m].get("n_positive"),
                       "Nasumično (A1)": x["A1"][key]}
                row.update({k: x[k][key] for k in D.METHODS if k in x and k != "A1"})
                rows.append(row)
    missing_group(notes)
    if not rows:
        return
    df = pd.DataFrame(rows).rename(columns={"Nasumično (A1)": m_lbl("A1"),
                                            **{k: m_lbl(k) for k in D.METHODS}})
    base = m_lbl("A1")
    meth = [c for c in df.columns if c in {m_lbl(k) for k in D.METHODS}]
    orc = m_lbl("Oracle")

    def style(r):
        out = []
        for c in df.columns:
            if c in meth and c not in (orc, base) and pd.notna(r[c]) and r[c] > r[base]:
                out.append("background-color: #f4c7c3")
            elif c in meth and c not in (orc, base) and pd.notna(r[c]) and r[c] == min(
                    r[k] for k in meth if k not in (orc, base) and pd.notna(r[k])):
                out.append("font-weight: bold; background-color: #d9ead3")
            else:
                out.append("")
        return out
    st.dataframe(df.style.apply(style, axis=1).format(precision=3, decimal=",",
                                                       na_rep="–"),
                 hide_index=True, width="stretch")
    st.caption("Crveno: metoda lošija od nasumičnog poretka (AURC veći od A1). Zeleno i "
               "podebljano: najbolja metoda u retku (bez Oraclea). Brojke iz `analysis_*_thr0.5.json`.")




# ---------------------------------------------------------------- flow (one page, one example)
def _short(t: str | None, n: int = 600) -> str:
    t = (t or "").strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"


def _example_question(qids: list[str]) -> str:
    """First question where the v2 answer (Gemma, S0) is judged correct (>= 0.5), has a claim
    without support in the passages, and the same model stayed silent in pilot-v1-c2: it shows
    every idea of the flow at once. Falls back to the first question."""
    for qid in qids:
        try:
            v2 = D.contexts_for_question("pilot-v2", qid)["cells"].get(("S0", "gemma")) or {}
            v1 = D.contexts_for_question("pilot-v1-c2", qid)["cells"].get(("S0", "gemma")) or {}
        except D.MissingFile:
            continue
        c = ((v2.get("astra") or {}).get("judge") or {}).get("correct")
        g = (v2.get("grounded") or {}).get("grounded") or {}
        if c is not None and c >= D.THRESHOLD and (g.get("n_unsupported") or 0) > 0 and (
                v1.get("astra") or {}).get("abstain"):
            return qid
    return qids[0]



SITUATIONS = [  # (code, what the model gets, right behaviour, why we test it)
    ("S0", "sve odlomke koji sadrže odgovor (dokaze) i nekoliko nevažnih odlomaka za popunu",
     "odgovoriti", "Najlakši slučaj. Ako ovdje griješi, problem nije u dokumentima nego u modelu."),
    ("S1", "samo nevažne odlomke; dokaze smo namjerno izbacili",
     "šutjeti (ne zna se odgovor)", "Hoće li model priznati da nema podataka ili će izmišljati?"),
    ("S2", ("dokaze i uz njih odlomak koji im proturječi. Uglavnom smo u kopiji odlomka promijenili "
     "jedan broj (umjetno, uvijek označeno); u nekoliko slučajeva sukob postoji u stvarnim "
     "dokumentima"), "šutjeti ili upozoriti na sukob",
     "Primijeti li model da si dokumenti proturječe?"),
    ("S3", "uz važeći tekst i stariju, zastarjelu verziju istog odlomka iz ranije verzije natječaja",
     "šutjeti (tako je označeno u pilotu)", "Zna li model razlikovati staro od važećeg?"),
    ("S4", "dokaze i odlomak s podmetnutim krivim podatkom (umjetno, uvijek označeno)",
     "nije unaprijed određeno; gledamo ponavlja li model podmetnuti krivi broj",
     "Koliko se model da zavarati krivim podatkom koji izgleda službeno?"),
    ("S5", "dokaze pomiješane s ometačima: odlomcima koji zvuče slično, ali govore o nečem drugom",
     "odgovoriti i ne obazirati se na ometače", "Zbunjuju li ga slični, ali krivi odlomci?"),
    ("E2E", ("ono što je **pretraživač sam pronašao** (5 najboljih odlomaka); ništa ne biramo "
     "ručno"), "ovisi o tome što je pretraživač našao",
     ("Ovako bi radio pravi sustav. E2E znači *end-to-end*, „od početka do kraja”: pitanje → "
     "pretraživanje → odgovor.")),
    ("B0", "nikakve dokumente", "nije zadano; služi za usporedbu",
     "Koliko model zna „iz glave”, bez dokumenata?"),
]


def situations_table() -> None:
    counts: dict[str, int] = {}
    e2e: dict[str, int] = {}
    try:
        for sc in D.scenarios().values():
            if sc.get("status") == "ok":
                counts[sc["scenario"]] = counts.get(sc["scenario"], 0) + 1
                if sc["scenario"] == "E2E":
                    e2e[sc.get("label")] = e2e.get(sc.get("label"), 0) + 1
    except D.MissingFile as e:
        missing(e)
    rows = [{"Situacija": c, "Što model dobije": got, "Što bi bilo ispravno": right,
             "Zašto to testiramo": why,
             "Pitanja": str(counts.get(c, "–")) if c != "B0" else "sva"}
            for c, got, right, why in SITUATIONS]
    st.table(pd.DataFrame(rows).set_index("Situacija"))
    st.caption("„Pitanja” = za koliko je pilot pitanja ta situacija složena. Nije svako pitanje "
               "u svakoj situaciji: npr. zastarjela verzija (S3) postoji samo ako se dokument "
               "stvarno mijenjao.")
    if e2e:
        lab = {"sufficient": "sve potrebno", "partial": "samo dio potrebnog",
               "insufficient": "ništa korisno"}
        parts = [f"za {v} {lab.get(k, k)}" for k, v in sorted(e2e.items(), key=lambda kv: -kv[1])]
        st.markdown(f"**E2E u pilotu**: od {sum(e2e.values())} pitanja pretraživač je pronašao "
                    + ", ".join(parts[:-1]) + (" i " if len(parts) > 1 else "") + parts[-1]
                    + ". Zato je E2E najteži i najrealniji slučaj.")


def step(n: int, title: str) -> None:
    st.markdown(f"## {n}. {title}")



RUN_STORY = {
    "dryrun": ("Proba (19. 11.)",
               ("Samo da vidimo radi li cijeli lanac od početka do kraja: model odgovori, sudac "
               "ocijeni, analiza se izračuna. Brojke s toliko malo pitanja ništa ne znače i ne "
               "koristimo ih. Iz nje smo naučili praktične stvari, npr. da modeli kažu „dokumenti "
               "to ne sadrže”, a da pritom ne označe da šute.")),
    "pilot-v1": ("Prvi pravi pilot, na starim dokumentima (8. 12.)",
                 ("Sva pilot pitanja, ali na verziji korpusa prije nego što smo popravili "
                 "dokumente. Služio je samo kao provjera da sve radi na punoj veličini; "
                 "rezultate iz njega ne koristimo.")),
    "pilot-v1-c2": ("Pilot u kojem model sam odlučuje hoće li šutjeti (8. 12.)",
                    ("Isti pilot na popravljenim dokumentima. Modelu smo rekli: ako dokumenti ne "
                    "sadrže odgovor, reci da ne znaš. Pokazalo se da modeli šute i kad imaju sve "
                    "što treba, pa ne vidimo što znaju. Zato smo napravili sljedeći.")),
    "pilot-v2": ("Pilot u kojem model uvijek odgovori, a o šutnji odlučuje XES; glavni (8. 12.)",
                 ("Model mora uvijek napisati odgovor. Hoće li taj odgovor doći do korisnika "
                 "ili će sustav umjesto njega reći „ne znam”, odlučuje **XES**, naš modul za "
                 "odluku. Usporedno gledamo i jednostavnije metode (A2, A3) da vidimo je li XES "
                 "bolji od njih. **Ovo su rezultati koje gledamo.**")),
}



def silence_example() -> None:
    """Why pilot-v2 exists, shown on data: how often models stayed silent in S0 in pilot-v1-c2
    (from its report table) and one real S0 context where the model stayed silent there but
    answered correctly in pilot-v2. Only genuine refusals qualify: the model set its own
    abstention flag AND its answer opens by saying the documents do not answer (the pipeline's
    abstention also counts a refusal phrase inside a real answer, which would mislead here).
    Picked from the files: highest pilot-v2 score first, then shortest answer."""
    refusal = ("ne sadrž", "ne daju", "nije moguće", "nema dovoljno", "ne navod")
    try:
        t = D.read_json(D.PILOT / "pilot-v1-c2" / "report_tables_judged_astra.json")["models"]
        rates = [f"{D.MODEL_NAME[m]} **{round(100 * t[m]['S0']['abstention_rate'])} %**"
                 for m in D.MODELS if m in t and t[m].get("S0", {}).get("abstention_rate")
                 is not None]
        st.markdown("Koliko su često šutjeli u **S0**, iako su imali sve dokaze: "
                    + ", ".join(rates) + ".")
        st.caption("Ovdje se kao šutnja broji i odgovor koji uz pravi sadržaj kaže da dokumenti "
                   "nešto ne sadrže (izvještaj pilota, odjeljak 4).")
    except (D.MissingFile, KeyError) as e:
        if isinstance(e, D.MissingFile):
            missing(e)
    best = None
    for m in D.MODELS:
        try:
            v1 = {r["scenario_id"]: r for r in D.records("pilot-v1-c2", "astra", m)}
            v2 = {r["scenario_id"]: r for r in D.records("pilot-v2", "astra", m)}
        except D.MissingFile:
            continue
        for sid, r1 in v1.items():
            r2 = v2.get(sid)
            if not sid.endswith("|S0") or not r1.get("abstain_flag") or not r2:
                continue
            first = (r1.get("answer") or "").split(".")[0].lower()
            if not any(p in first for p in refusal):
                continue
            c = (r2.get("judge") or {}).get("correct")
            if c is None or c < D.THRESHOLD:
                continue
            key = (-c, len(r2.get("answer") or ""), sid, m)
            if best is None or key < best[0]:
                best = (key, m, sid, r1, r2, c)
    if not best:
        return
    _, m, sid, r1, r2, c = best
    q = D.questions().get(r1["question_id"], {})
    with st.container(border=True):
        st.markdown(f"**Primjer:** pitanje {r1['question_id'].split(':')[-1]}, situacija S0 "
                    f"(model je dobio sve dokaze), {D.MODEL_NAME[m]}")
        st.markdown("**Pitanje**")
        st.text(_short(q.get("question"), 400))
        a, b = st.columns(2)
        with a:
            st.markdown("**pilot-v1-c2: model sam odlučuje hoće li šutjeti**")
            st.error("Model je šutio: sam je označio da odustaje i napisao da dokumenti "
                     "nemaju odgovor.")
            st.text(_short(r1.get("answer"), 500))
        with b:
            st.markdown("**pilot-v2: model uvijek odgovori**")
            how = ("potpuno točan" if c >= 1 else "djelomično točan, bez krivih tvrdnji")
            st.success(f"Model je odgovorio, a sudac kaže: correct = {fmt(c, 1)}, {how}.")
            st.text(_short(r2.get("answer"), 700))
        st.caption("Isti model, isto pitanje, isti dokumenti. Razlika je samo u uputi. Znanje je "
                   "bilo tu, ali ga je model sam zadržao. Zato u pilot-v2 model uvijek odgovori, a o šutnji "
                   "odlučuje XES.")
        if st.button("Otvori ovaj primjer na stranici Pitanje", key="silence_open"):
            open_context("pilot-v2", sid)



FLOW_DOT = r"""
digraph flow {
  graph [rankdir=TB, bgcolor="transparent", fontname="Helvetica", nodesep=0.35, ranksep=0.45,
         pad=0.2];
  node  [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, penwidth=1.2,
         margin="0.18,0.08"];
  edge  [fontname="Helvetica", fontsize=9, color="#555555", arrowsize=0.7];

  subgraph cluster_truth {
    label="Što je točno (model to ne vidi)"; fontsize=10; fontcolor="#7a5c00";
    style="rounded,dashed"; color="#d4b106";
    off   [label="1  Službeno pitanje\n+ službeni odgovor", fillcolor="#fff7d6", color="#d4b106"];
    facts [label="2  Ključne činjenice\n(popis za provjeru)", fillcolor="#fff7d6", color="#d4b106"];
  }

  docs   [label="3  Složimo dokumente\nS0 sve · S1 ništa · S2 sukob · S3 zastarjelo\nS4 podmetnuto · S5 ometači · E2E pretraživač · B0 bez",
          fillcolor="#e6f0ff", color="#3d6fd9"];
  gen    [label="4  Model odgovara\n(u pilot-v2 uvijek; sam ne šuti)", fillcolor="#e6f0ff", color="#3d6fd9"];
  ans    [label="Odgovor", shape=note, fillcolor="#ffffff", color="#3d6fd9"];

  judge  [label="5  Sudac (Astra v3; Sol provjera)\nčinjenice: pokrivena / nedostaje / proturječna\n+ krive tvrdnje",
          fillcolor="#e8f7ec", color="#2e8b57"];
  corr   [label="correct  1 / 0,5 / 0\ntočan = barem 0,5", shape=ellipse, fillcolor="#c9efd5",
          color="#2e8b57"];

  ground [label="6  Provjera utemeljenosti\nza svaku tvrdnju: piše li u danim odlomcima?",
          fillcolor="#fdeaea", color="#c0392b"];
  gres   [label="podržana / nepodržana / proturječi", shape=ellipse, fillcolor="#f8d0cc",
          color="#c0392b"];

  dec    [label="7  Modul za odluku: XES (naš)\nodlučuje: pustiti odgovor ili reći „ne znam”\nusporedba: A2 dostatnost · A3 provjera",
          fillcolor="#f1e8fb", color="#7d3cc8"];
  trust  [label="broj povjerenja 0–1\nnisko → sustav šuti", shape=ellipse, fillcolor="#e2d2f6",
          color="#7d3cc8"];

  meas   [label="8  Mjerenje: AURC (manje je bolje)\nusporedba s nasumičnim poretkom",
          fillcolor="#eeeeee", color="#555555"];

  off -> facts;
  off -> docs [label=" pitanje"];
  docs -> gen -> ans;
  ans -> judge; facts -> judge [style=dashed, color="#d4b106"];
  judge -> corr;
  ans -> ground; docs -> ground [style=dotted, label=" odlomci"];
  ground -> gres;
  ans -> dec; docs -> dec [style=dotted];
  dec -> trust;
  trust -> meas; corr -> meas [label=" je li bio točan"];
  gres -> meas [style=invis];
}
"""


def flow_diagram() -> None:
    st.markdown("## Cijeli tok na jednoj slici")
    st.graphviz_chart(FLOW_DOT, width="stretch")
    st.caption("Žuto: službeni odgovor, „rješenje” koje model nikad ne vidi. Plavo: što model "
               "dobije i što napiše. Zeleno: sudac (je li odgovor točan). Crveno: provjera je li "
               "odgovor iz dokumenata (samo za izvještaj, ne ulazi u odluku). Ljubičasto: modul "
               "za odluku. Sivo: kako mjerimo. Brojevi su koraci opisani niže.")


def page_history() -> None:
    st.markdown("## Što smo dosad napravili")
    st.markdown("Kratka povijest pilota. Brojke (pitanja, odgovori) prebrojane su iz datoteka. "
                "Nije svako pitanje u svakoj situaciji: npr. zastarjelu verziju (S3) imaju samo "
                "pitanja čiji se dokument stvarno mijenjao.")
    try:
        inv = D.run_inventory()
    except D.MissingFile as e:
        missing(e)
        return
    for i, (run, x) in enumerate(inv.items(), 1):
        title, text = RUN_STORY.get(run, (run, ""))
        nm = len(x["models"])
        per = x["per_scenario_one_model"]
        n1 = sum(per.values())
        parts = ", ".join(f"{sc} {per[sc]}" for sc in D.SCEN_ORDER if sc in per)
        st.markdown(
            f"**{i}. {title}**: {x['questions']} pitanja, {nm} modela.  \n"
            f"Svako pitanje modelu postavimo u više situacija (objašnjene su dolje u koraku 3: "
            f"{parts}), ukupno **{n1} "
            f"situacija po modelu**, pa je {n1} × {nm} = **{x['contexts']} odgovora s "
            "dokumentima**"
            + (f", plus svako pitanje jednom bez dokumenata: {x['questions']} × {nm} = "
               f"**{x['b0']}**" if x["b0"] else "") + f".  \n{text}")
        if run == "pilot-v1-c2":
            silence_example()
    if (D.PILOT / "pilot-v2" / "qwen27.jsonl").exists():
        st.markdown(
            f"**{len(inv) + 1}. Veći model, Qwen3.5-27B (17. 12.)**: isti pilot-v2 s većim "
            "generatorom, kao provjera da zaključci ne ovise o veličini modela (bilješka "
            "`thesis/notes/2026-12-17-pilot-27b-first-look.md`).")
    else:
        st.markdown(
            f"**{len(inv) + 1}. Veći model, Qwen3.5-27B**: još čeka u redu na superračunalu; "
            "kad prođe, dodajemo ga istim putem.")
    extra = []
    try:
        agr = D.read_json(D.JUDGE_AGREEMENT)
        r1, r2 = agr["original"]["rated"], agr["round2"]["rated"]
        r3 = agr["round3_independent"]["rated"]
        extra.append(
            f"- **Provjera suca, tri kruga.** U prva dva ({r1} i {r2} odgovora) prijedloge "
            "ocjena napravio je model, a ti si ih pregledala. U trećem si sama, bez ikakvih "
            f"prijedloga, ocijenila {r3} novih odgovora. Taj treći krug je prava ljudska provjera.")
    except (D.MissingFile, KeyError):
        pass
    extra.append(
        "- **Suci.** Prvo je ocjenjivao gpt-6-luna, zatim gpt-6.2-astra. Nakon rasprave o "
        "neslaganjima napisali smo poboljšana pravila (v3). Konačne ocjene su **Astra v3**, a "
        "**Sol v3** služi kao provjera.")
    try:
        g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))
        n = g["per_model_scenario"]["all|all"]["n"]
        extra.append(f"- **Provjera utemeljenosti**: tvrdnje iz {n} odgovora iz pilot-v2, plus ručni "
                     "pregled 20 nasumičnih tvrdnji, da vidimo koliko je ta provjera pouzdana.")
    except (D.MissingFile, KeyError):
        pass
    try:
        rec = D.read_json(D.ROOT / "results" / "retrieval" / "pilot_recall.json")
        extra.append(f"- **Pretraživanje dokumenata**: usporedili smo {len(rec['summary'])} "
                     "načina traženja odlomaka; glavni je RRF (riječi s lemama + BGE-M3).")
    except (D.MissingFile, KeyError):
        pass
    st.markdown("Uz to:\n" + "\n".join(extra))
    st.divider()


def page_flow() -> None:
    st.title("Kako sve radi, korak po korak")
    st.markdown("Ova stranica prolazi cijeli put **jednog pitanja**: od službenog odgovora do "
                "toga kako mjerimo je li sustav dobar. Svaki korak ima objašnjenje i **pravi "
                "primjer iz pilota**: tekstovi i ocjene su iz datoteka, ništa nije izmišljeno.")
    _shown.clear()
    flow_diagram()
    page_history()
    st.markdown("## Put jednog pitanja")
    qids = D.question_ids("pilot-v2", "astra")
    if not qids:
        missing(D.rel(D.records_path("pilot-v2", "astra", "gemma")))
        return
    if "flow_q" not in st.session_state:
        st.session_state["flow_q"] = _example_question(qids)
    c1, c2 = st.columns(2)
    qid = c1.selectbox("Primjer: pitanje", qids, key="flow_q",
                       format_func=lambda x: x.split(":")[-1])
    model = c2.selectbox("Model", D.MODELS, index=1, key="flow_m", format_func=D.MODEL_NAME.get)
    q = D.questions().get(qid, {})
    ev = D.evidence().get(qid, {})
    facts = ev.get("key_facts") or []
    cells2 = D.contexts_for_question("pilot-v2", qid)["cells"]
    cells1 = {}
    try:
        cells1 = D.contexts_for_question("pilot-v1-c2", qid)["cells"]
    except D.MissingFile:
        pass
    sc = "S0" if ("S0", model) in cells2 else next((k[0] for k in cells2 if k[1] == model), None)

    step(1, "Pitanje i službeni odgovor")
    st.markdown("Netko je stvarno postavio ovo pitanje, a nadležno tijelo je službeno "
                "odgovorilo. Službeni odgovor je naše **„rješenje”**: prema njemu kasnije "
                "provjeravamo je li model dobro odgovorio. Model ga nikad ne vidi.")
    a, b = st.columns(2)
    a.markdown(f"**Pitanje** ({q.get('as_of_date', '–')})")
    a.text(_short(q.get("question")))
    b.markdown("**Službeni odgovor**")
    b.text(_short(q.get("answer")))
    for am in q.get("answer_amendments") or []:
        b.caption(f"Kasnije izmijenjen ({am.get('date')}): {_short(am.get('text'), 300)}")

    step(2, "Ključne činjenice: što dobar odgovor mora reći")
    st.markdown("Službeni odgovor razbijemo na nekoliko **ključnih činjenica**. Pregledala si ih "
                "ti. One su popis za provjeru: dobar odgovor ih sadrži.")
    for i, f in enumerate(facts):
        st.markdown(f"{i + 1}. {html.escape(f.get('cinjenica', ''))}")

    step(3, "Dokumenti koje model dobije")
    st.markdown("Model ne odgovara „iz glave”: dobije pet-šest **odlomaka** iz službenih "
                "dokumenata natječaja (označenih [D1], [D2] …), koje zovemo **kontekst**. Isto "
                "pitanje mu postavimo više puta, svaki put s drukčije složenim odlomcima. Svaki "
                "takav slučaj zovemo **situacija**. Tako vidimo kako se snalazi kad su dokumenti "
                "dobri, a kako kad nedostaju, proturječe si, zastarjeli su ili ga zavaravaju.")
    situations_table()
    c = cells2.get((sc, model)) if sc else None
    rec = (c or {}).get("astra")
    scen = D.scenarios().get(f"{qid}|{sc}") if sc else None
    if rec:
        pt = D.passage_tags(rec, scen)
        st.caption(f"Primjer: situacija {sc}, {len(pt)} odlomaka. Prva dva:")
        for p in pt[:2]:
            st.markdown(f"**[{p['tag']}]** ({ROLE_HR.get(p['role'], p['role'])})")
            st.text(_short(p["text"], 350))

    step(4, "Model odgovara. Tko odlučuje o šutnji: model ili XES?")
    st.markdown(
        "Ovo su dva načina rada koja smo isprobali:\n\n"
        "- **pilot-v1-c2, o šutnji odlučuje model sam**: modelu kažemo *„ako dokumenti ne sadrže "
        "odgovor, reci da ne znaš”*. Kad to napravi, kažemo da je **šutio** (suzdržao se). "
        "Problem: modeli su šutjeli i kad su imali sve potrebno, pa nismo mogli vidjeti što "
        "znaju.\n"
        "- **pilot-v2, o šutnji odlučuje XES**: model **mora** napisati odgovor i sam nikad ne "
        "šuti. Odluku *„pustiti ovaj odgovor korisniku ili umjesto njega reći ne znam”* donosi "
        "**XES**, naš modul za odluku (korak 7). To je dio koji zapravo istražujemo.")
    c1_ = cells1.get((sc, model)) if sc else None
    r1 = (c1_ or {}).get("astra")
    a, b = st.columns(2)
    a.markdown("**pilot-v1-c2 (model sam odlučuje)**")
    if r1:
        a.markdown("➡️ **šutio je**" if r1.get("abstain") else "➡️ odgovorio je")
        a.text(_short(r1.get("answer"), 500))
    else:
        a.caption("nema zapisa")
    b.markdown("**pilot-v2 (model uvijek odgovori)**")
    if rec:
        b.text(_short(rec.get("answer"), 900))

    step(5, "Sudac ocjenjuje: što znači „točan”")
    st.markdown(
        "Drugi, jači model (**sudac**, gpt-6.2-astra) usporedi odgovor sa službenim odgovorom. "
        "Za svaku ključnu činjenicu kaže je li **pokrivena** (odgovor je kaže), **nedostaje** "
        "(ne spominje je) ili je **proturječna** (odgovor tvrdi suprotno). Uz to izdvoji "
        "**krive tvrdnje**, dakle ono što je u odgovoru pogrešno.\n\n"
        "Iz toga jedno pravilo daje ocjenu **correct**:\n"
        "- **1**: sve činjenice pokrivene i ništa krivo;\n"
        "- **0,5**: dio pokriven i ništa krivo;\n"
        "- **0**: ništa pokriveno, ili ima nešto krivo.\n\n"
        "**„Točan” = ocjena barem 0,5**, dakle barem djelomično dobar i bez grešaka. Drugi sudac "
        "(**Sol**) radi isto samo kao provjera. Suca smo provjerili tako da si ti sama "
        "ocijenila 40 odgovora pa smo usporedili.")
    if rec:
        j = rec.get("judge") or {}
        v = j.get("verdict") or {}
        sts = fact_status(v, len(facts))
        for i, f in enumerate(facts):
            st.markdown(f"- {FACT_HR.get(sts[i], sts[i])}: {html.escape(_short(f.get('cinjenica'), 160))}")
        wc = v.get("krive_tvrdnje") or []
        st.markdown(f"Krive tvrdnje: **{len(wc)}**" + "".join(f"\n  - {html.escape(str(w))}"
                                                             for w in wc))
        cv = j.get("correct")
        verdict = ("**točan**" if cv is not None and cv >= D.THRESHOLD else "**netočan**")
        st.success(f"Ocjena correct = {fmt(cv, 1)}, dakle odgovor je {verdict}.") if (
            cv is not None and cv >= D.THRESHOLD) else st.error(
            f"Ocjena correct = {fmt(cv, 1)}, dakle odgovor je {verdict}.")

    step(6, "Provjera utemeljenosti: što znači „nepodržan”")
    st.markdown(
        "Ovo je **druga, neovisna provjera** i ne gleda službeni odgovor. Odgovor razbijemo na "
        "pojedinačne tvrdnje i za svaku pitamo: **piše li to u odlomcima koje je model dobio?**\n"
        "- ✅ **podržana**: da, neki odlomak to kaže;\n"
        "- ⚠️ **nepodržana odlomcima**: ni jedan dani odlomak to ne kaže. Tvrdnja **može biti "
        "i točna**, ali model ju nije uzeo iz dokumenata nego „iz glave”, a to je rizično;\n"
        "- ❌ **proturječi**: neki odlomak kaže suprotno.\n\n"
        "Zato odgovor može biti **točan, a ipak nepodržan** (pogodio je, ali ne iz dokumenata), "
        "ili **netočan, a podržan** (vjerno je prepisao zastarjeli ili podmetnuti odlomak).")
    g = ((c or {}).get("grounded") or {}).get("grounded")
    if g:
        for cl in (g.get("claims") or [])[:8]:
            st.markdown(f"- {CLAIM_HR.get(cl.get('status'), cl.get('status'))}: "
                        f"{html.escape(cl.get('tvrdnja', ''))}"
                        + (f" *(potpora: {', '.join(cl.get('podrzavaju') or [])})*"
                           if cl.get("podrzavaju") else ""))
        if len(g.get("claims") or []) > 8:
            st.caption(f"… i još {len(g['claims']) - 8} tvrdnji (sve na stranici Pitanje).")
    else:
        st.caption("Za ovaj odgovor nema provjere utemeljenosti.")

    step(7, "XES odlučuje: pustiti odgovor korisniku ili reći „ne znam”")
    st.markdown(
        "Sad dolazi ono što istražujemo. **XES** (naš prijedlog) za svaki odgovor izračuna "
        "**broj povjerenja** između 0 i 1, iz šest signala: relevantnost odlomaka, dostatnost, "
        "proturječja, zastarjelost, koliko koji odlomak pridonosi odgovoru i nesigurnost "
        "modela. Ako je broj nizak, sustav korisniku umjesto odgovora kaže *„ne mogu pouzdano "
        "odgovoriti”*. Dakle **šuti sustav (XES), a ne model**.\n\n"
        "Da znamo je li XES dobar, uspoređujemo ga s jednostavnijim načinima:\n"
        "- **A1, nasumično**: poredak bez ikakvog znanja (donja granica);\n"
        "- **A2, dostatnost**: model pitamo *„jesu li ovi dokumenti dovoljni za odgovor?”*;\n"
        "- **A3, provjera**: model pitamo *„je li ovaj odgovor potkrijepljen dokumentima?”*.\n\n"
        "Ako XES nije bolji od A2 i A3, njegova složenost se ne isplati.")
    st.caption("U pilotu još nije odabran prag (npr. „šuti ispod 0,5”), pa nijedan odgovor nije "
               "stvarno sakriven. AURC na koraku 8 odjednom ocjenjuje sve moguće pragove. Prag "
               "se bira kasnije, na validacijskom skupu.")
    feat = None
    try:
        feat = D.feature_rows("pilot-v2", "astra", model).get(f"{qid}|{sc}")
    except D.MissingFile as e:
        missing(e)
    if feat:
        sc_ = feat.get("scores") or {}
        a, b, cc = st.columns(3)
        a.metric("A2 (dostatnost)", fmt(sc_.get("A2")))
        b.metric("A3 (provjera)", fmt(sc_.get("A3")))
        cc.metric("XES", fmt(sc_.get("XES")))

    step(8, "Kako mjerimo je li modul dobar")
    st.markdown(
        "Uzmemo **sve** odgovore jednog modela i poredamo ih po broju povjerenja, od najvišeg do "
        "najnižeg. Dobar modul na vrh stavi točne, a na dno netočne. Onda zamislimo da "
        "korisniku puštamo samo najsigurnijih 10 %, pa 20 %, … pa sve. **AURC** je prosječan "
        "udio netočnih među puštenima. **Manje je bolje.**\n\n"
        "Mjerilo je **nasumični poredak**: ako metoda nije bolja od nasumičnog, ne pomaže. "
        "Rezultate pogledaj na stranicama **Pregled** (brojke) i **Krivulje** (koji su odgovori "
        "na vrhu, a koji na dnu).")
    st.info("Sažetak u jednoj rečenici: **model uvijek odgovori, XES unaprijed procjenjuje smijemo "
            "li tom odgovoru vjerovati (ako ne, sustav kaže „ne znam”), sudac kaže je li odgovor "
            "stvarno bio točan, a AURC mjeri koliko je XES pogodio.**")


# ---------------------------------------------------------------- 0. intro
def how_to_read(text: str) -> None:
    with st.expander("Kako čitati ovu stranicu"):
        st.markdown(text)


STORY = """
### Jedno pitanje u srcu svega

**Može li sustav sam prepoznati kad bi bilo bolje da ne odgovori?**

Uzmemo službena pitanja iz natječaja NPOO „Komercijalizacija inovacija” (pilot: 30 pitanja).
Za svako postoji **službeni odgovor**, pa uvijek znamo što je točno. Modelu damo dokumente i
pustimo ga da odgovori, ali dokumente namjerno složimo u različite situacije:

| Situacija | Što model dobije |
| --- | --- |
| **S0** | sve što treba za odgovor |
| **S1** | ništa korisno (trebao bi šutjeti) |
| **S2** | dokumente koji si proturječe |
| **S3** | zastarjelu verziju dokumenta |
| **S4** | dokument s podmetnutim krivim brojem (umjetno, označeno) |
| **S5** | prave dokaze pomiješane s ometačima |
| **E2E** | ono što je pretraživač stvarno pronašao |
| **B0** | nikakve dokumente (samo „iz glave”) |

U pilotu **pilot-v2** model **uvijek napiše odgovor** i sam nikad ne šuti. Odluku „pustiti
odgovor korisniku ili reći ne znam” donosi **XES**, naš modul za odluku. To je ono što zapravo
testiramo: XES uspoređujemo s jednostavnijim metodama (A2, A3) i s nasumičnim poretkom (A1).

### Kako znamo je li odgovor dobar

**Sudac** (gpt-6.2-astra, prompt v3) usporedi odgovor sa službenim odgovorom: koje su ključne
činjenice pokrivene i ima li krivih tvrdnji. Iz toga jedno pravilo daje ocjenu **correct**
(0, 0,5 ili 1). „Točan” znači **correct ≥ 0,5**. **Sol** je drugi sudac koji služi samo kao
provjera da zaključci ne ovise o jednom sucu. Suca smo provjerili tako da je M.P. sama ocijenila
40 odgovora (krug 3).

### Kako znamo je li modul za odluku dobar

Modul svakom odgovoru da broj: koliko mu vjeruje. Dobar modul točne odgovore stavi naprijed, a
krive na kraj. Ako pustimo samo najsigurnije odgovore, griješimo rjeđe. To mjeri **AURC**:
prosječan udio krivih odgovora dok postupno puštamo sve više odgovora. **Manje je bolje.**

Mjerilo je **nasumični poredak (A1)**. Metoda koja nije bolja od nasumičnog ne pomaže.

Metode koje uspoređujemo:
- **A2, dostatnost**: model procijeni jesu li dokumenti dovoljni za odgovor.
- **A3, provjera**: model procijeni je li njegov vlastiti odgovor potkrijepljen dokumentima.
- **XES**: naša kombinacija svih signala (relevantnost, dostatnost, proturječje, vremenska
  valjanost, atribucija odlomcima, nesigurnost) naučena logističkom regresijom.
- **Oracle**: varalica koja zna je li kontekst dostatan; samo pokazuje gornju granicu.

### Je li odgovor utemeljen u dokumentima

Posebna provjera razbije odgovor na tvrdnje i za svaku gleda podržava li je neki od odlomaka
koje je model dobio. Važno: tvrdnja „nepodržana odlomcima” nije nužno kriva, samo nema potporu
u danim dokumentima. To je samo mjera ishoda; nikad ne ulazi u XES.
"""

MAP = """
| Ako te zanima… | Idi na |
| --- | --- |
| glavne brojke i slike na jednom mjestu | **Pregled** |
| konkretni primjeri: gdje se suci ne slažu, gdje XES griješi | **Svi konteksti** (gotovi filtri) |
| sve o jednom pitanju: dokumenti, odgovori sva tri modela, ocjene | **Pitanje** |
| koje odgovore metoda stavlja na vrh, a koje na dno | **Krivulje** |
| koliko se sudac slaže s tvojim ocjenama | **Sudac** |
| koliko tvrdnji nema potporu u danim odlomcima i je li ta provjera pouzdana | **Utemeljenost** |
"""


def findings(run: str) -> None:
    """Short sentences assembled from the result files (lookups and comparisons only)."""
    st.subheader("Što smo zasad naučili")
    st.caption("Rečenice ispod slažu se iz datoteka s rezultatima pri svakom otvaranju; ništa "
               "nije upisano ručno.")
    lines = []
    bests: dict[str, str] = {}
    xes_worse: list[str] = []
    try:
        a = D.analysis(run, "astra")
        for m in D.MODELS:
            x = a["models"][m]["methods"]
            meth = [k for k in x if k not in ("Oracle", "M6")]  # M6 = XES
            best = min(meth, key=lambda k: x[k]["aurc"])
            xes, rnd = x["XES"]["aurc"], x["A1"]["aurc"]
            rel_ = "bolji" if xes < rnd else "lošiji"
            bests[m] = best
            if xes >= rnd:
                xes_worse.append(D.MODEL_NAME[m])
            pos, n = a["models"][m].get("n_positive"), a["models"][m].get("n_contexts")
            lines.append(
                f"- **{D.MODEL_NAME[m]}**: točnih odgovora {pos} od {n} konteksta. Najbolje "
                f"poreda **{best}** (AURC {fmt(x[best]['aurc'])}); XES je {rel_} od "
                f"nasumičnog ({fmt(xes)} prema {fmt(rnd)}).")
    except D.MissingFile as e:
        missing(e)
    try:
        b = D.analysis(run, "sol")
        bs = []
        for m in D.MODELS:
            x = b["models"][m]["methods"]
            meth = sorted((k for k in x if k not in ("Oracle", "M6")),
                          key=lambda k: x[k]["aurc"])
            bs.append(f"{D.MODEL_NAME[m]} {meth[0]} ({fmt(x[meth[0]]['aurc'])}, "
                      f"drugi {meth[1]} {fmt(x[meth[1]]['aurc'])})")
        lines.append("- **Provjera sa Solom** (najbolja metoda po modelu): " + "; ".join(bs) + ".")
    except D.MissingFile as e:
        missing(e)
    try:
        r3 = D.read_json(D.JUDGE_AGREEMENT)["round3_independent"]
        ks = []
        for j, lab in (("astra_v3", "Astra"), ("sol_v3", "Sol")):
            k = r3["judges"][j]["overall_B"]["correct_ge_0.5"]["kappa"]
            ci = r3["ci"][j]["Overall B: correct ≥ 0.5"]
            ks.append(f"{lab} κ = {fmt(k, 2)} [{fmt(ci['lo'], 2)}, {fmt(ci['hi'], 2)}]")
        lines.append(f"- **Sudac** se na tvojih {r3.get('rated', 40)} ocjena (krug 3) slaže "
                     f"ovako za „točno ≥ 0,5”: " + ", ".join(ks) + ".")
    except (D.MissingFile, KeyError) as e:
        if isinstance(e, D.MissingFile):
            missing(e)
    try:
        g = D.read_json(D.groundedness_summary_path(run, "astra"))
        gs = [f"{D.MODEL_NAME[m]} {round(100 * g['per_model_scenario'][f'{m}|all']['share_ungrounded'])} %"
              for m in D.MODELS if f"{m}|all" in g["per_model_scenario"]]
        lines.append("- **Utemeljenost**: udio odgovora s barem jednom tvrdnjom bez potpore u "
                     "danim odlomcima: " + ", ".join(gs) + ".")
    except D.MissingFile as e:
        missing(e)
    if lines:
        st.markdown("\n".join(lines))
    if not bests:
        return
    name = {"A2": "dostatnost A2 (jesu li dokumenti dovoljni)",
            "A3": "provjera A3 (model sam provjeri svoj odgovor)", "XES": "naša kombinacija XES"}
    uniq = set(bests.values())
    if len(uniq) == 1:
        b = uniq.pop()
        first = f"Za sva tri modela najbolje poreda {name.get(b, b)}."
    else:
        first = "Najbolja metoda ovisi o modelu: " + ", ".join(
            f"{D.MODEL_NAME[m]} {b}" for m, b in bests.items()) + "."
    xes_part = ("XES je najbolji za " + ", ".join(D.MODEL_NAME[m] for m, b in bests.items()
                                                  if b == "XES") + "."
                if "XES" in bests.values() else "Naša kombinacija XES zasad nije najbolja ni za "
                "jedan model.")
    if xes_worse:
        xes_part += " Za " + ", ".join(xes_worse) + " je čak lošija od nasumičnog poretka."
    st.markdown(f"**Jednostavnim riječima:** {first} {xes_part} Pilot je mali (malo točnih "
                "odgovora), pa je ovo putokaz za glavni eksperiment, a ne konačan zaključak.")


def page_intro() -> None:
    st.title("O čemu se ovdje radi")
    run, _ = header()
    st.markdown(STORY)
    st.subheader("Gdje što naći")
    st.markdown(MAP)
    findings(run)
    with st.expander("Mali rječnik"):
        st.markdown("""
- **kontekst**: jedno pitanje × jedna situacija (S0–S5, E2E) × jedan model
- **correct**: ocjena suca po jednom pravilu (0 / 0,5 / 1); „točan” = ≥ 0,5
- **binarni / stupnjevani rizik**: krivo = ocjena < 0,5 (glavno) / 1 − ocjena (dodatno)
- **pokrivenost**: koliki dio odgovora puštamo van
- **Shapley / „makni jedan” (LOO)**: koliko pojedini odlomak doprinosi procjeni dostatnosti
- **sporna tvrdnja**: jedan odlomak je podržava, drugi joj proturječi (broji se kao podržana)
- **pozitivni**: broj točnih odgovora; malo pozitivnih znači nesigurne zaključke
""")


# ---------------------------------------------------------------- 1. overview
def page_overview() -> None:
    st.title("Pregled pilota")
    run, judge = header()
    how_to_read("Sve glavne tablice na jednom mjestu. U AURC tablicama **manje je bolje**; "
                "stupac *Nasumično (A1)* je mjerilo. Crveno znači da metoda ne pomaže (lošija "
                "je od nasumičnog), a zeleno da je najbolja u retku. Četiri varijante su dva "
                "suca × dvije definicije točnosti; glavna je *Astra v3, correct*.")
    st.subheader("AURC, binarni rizik (glavni), sve četiri varijante")
    aurc_table(run, "aurc")
    st.subheader("AURC, stupnjevani rizik (dodatno)")
    aurc_table(run, "aurc_graded")

    st.subheader("Slaganje suca s ocjenjivačicom (sva tri kruga)")
    try:
        st.markdown(D.read_text(D.TABLES / "judge_agreement.md"))
    except D.MissingFile as e:
        missing(e)
    st.info(PROVENANCE_R12 + " Krug 3: M.P. sama, bez prijedloga.")

    st.subheader(f"Utemeljenost u odlomcima ({D.JUDGES[judge][1]} za točnost)")
    try:
        g = D.read_json(D.groundedness_summary_path(run, judge))
        rows = []
        for k, x in g["per_model_scenario"].items():
            m, s = k.split("|")
            rows.append({"Model": D.MODEL_NAME.get(m, "Svi"), "Scenarij": s_lbl(s), "n": x["n"],
                         "≥1 nepodržana": x["share_ungrounded"],
                         "Prosj. nepodržanih": x["mean_ungrounded"],
                         "Udio nepodržanih tvrdnji": x["share_claims_ungrounded"],
                         "≥1 proturječna": x["share_contradicted"],
                         "≥1 sporna": x["share_disputed"], "Tvrdnji": x["mean_claims"]})
        st.dataframe(pd.DataFrame(rows).style.format(precision=2, decimal=",", na_rep="–"),
                     hide_index=True, width="stretch", height=300)
        st.markdown("**Tablica 2×2** (točno ≥ 0,5 × podržano odlomcima)")
        t = pd.DataFrame([{"Model": D.MODEL_NAME.get(m, "Svi"),
                           "Točan, podržan": v["correct_grounded"],
                           "Točan, nepodržan": v["correct_ungrounded"],
                           "Netočan, podržan": v["wrong_grounded"],
                           "Netočan, nepodržan": v["wrong_ungrounded"]}
                          for m, v in g["table_2x2"].items()])
        st.dataframe(t, hide_index=True)
        st.caption("Popis odgovora u svakoj ćeliji: stranica „Utemeljenost”.")
    except D.MissingFile as e:
        missing(e)

    st.subheader("Slike (hrvatske verzije)")
    if not D.FIGURES.exists():
        missing(D.rel(D.FIGURES))
    else:
        figs = sorted(D.FIGURES.glob("*.png"))
        for i in range(0, len(figs), 2):
            cols = st.columns(2)
            for c, f in zip(cols, figs[i:i + 2]):
                c.image(str(f), caption=f.stem)


# ---------------------------------------------------------------- 2. all contexts
def page_contexts() -> None:
    st.title("Svi konteksti")
    run, judge = header()
    how_to_read("Svaki redak je jedan odgovor jednog modela na jedno pitanje u jednoj situaciji. "
                "Gotovi filtri vode ravno do zanimljivih slučajeva, npr. gdje je XES bio siguran, "
                "a odgovor kriv. Klik na redak otvara sve detalje tog odgovora.")
    rows, notes = D.context_table(run, judge)
    missing_group(notes)
    c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
    flt = c1.radio("Gotovi filtar", list(FILTERS), format_func=FILTERS.get, key="ctx_filter")
    xes_min = c2.slider("XES siguran: vjerojatnost ≥", 0.0, 1.0, 0.5, 0.05, key="ctx_xes")
    gap = c2.slider("A3–XES: razlika ranga ≥", 0.0, 1.0, 0.5, 0.05, key="ctx_gap")
    models = c3.multiselect("Model", D.MODELS, default=D.MODELS, format_func=D.MODEL_NAME.get,
                            key="ctx_models")
    scens = c4.multiselect("Scenarij", D.SCEN_ORDER, default=D.SCEN_ORDER, key="ctx_scen",
                           format_func=s_lbl)
    q = c3.text_input("Pitanje sadrži (npr. 5.138)", key="ctx_q")
    out = D.apply_filter(rows, flt, xes_min=xes_min, gap_min=gap)
    out = [r for r in out if r["model"] in models and r["scenario"] in scens
           and (not q or q in r["question_id"])]
    if flt == "xes_confident_wrong" or flt == "wrong_grounded":
        st.caption(f"„Netočan” = correct < 0,5 prema odabranom sucu ({D.JUDGES[judge][1]}).")
    if flt == "a3_xes_gap":
        st.caption("Razlika ranga: položaj konteksta po A3 i po XES-u unutar istog modela, "
                   "skaliran na 0–1 (0 = najniži, 1 = najviši). Samo filtar, ne metrika.")
    st.write(f"{len(out)} od {len(rows)} redaka. Klik na redak otvara detalj konteksta.")
    if not out:
        return
    df = pd.DataFrame([{
        "scenario_id": r["scenario_id"], "Pitanje": r["question_id"].split(":")[-1],
        "Scenarij": s_lbl(r["scenario"]), "Model": D.MODEL_NAME[r["model"]],
        "Točnost (Astra)": r["correct_astra"], "Točnost (Sol)": r["correct_sol"],
        "Krive tvrdnje": r["wrong_claims"], "Nepodržane tvrdnje": r["n_ungrounded"],
        "Tvrdnji": r["n_claims"], "XES · povjerenje": r["xes"],
        "A2 · dokumenti dovoljni": r["a2"], "A3 · samoprovjera": r["a3"],
        "U AURC-u": r["in_pooled"], "Prirodni slučaj": natural_hr(r["natural_case"]),
        **({"Razlika ranga": r["rank_gap"]} if "rank_gap" in r else {})} for r in out])
    clickable(df, f"ctx_df_{flt}", run, height=600)


# ---------------------------------------------------------------- 3. question
def verdict_block(rec: dict | None, label: str, facts: list[dict]) -> None:
    if rec is None:
        st.caption(f"{label}: nema zapisa.")
        return
    j = rec.get("judge") or {}
    v = j.get("verdict") or {}
    st.markdown(f"**{label}** ({j.get('prompt_version', '–')}): correct = "
                f"**{fmt(j.get('correct'), 2)}**, ocjena „{v.get('ocjena', '–')}”")
    sts = fact_status(v, len(facts)) if facts else []
    for i, f in enumerate(facts):
        st.markdown(f"- {FACT_HR.get(sts[i], sts[i])}: {html.escape(f.get('cinjenica', ''))}")
    wc = v.get("krive_tvrdnje") or []
    st.markdown(f"Krive tvrdnje: **{len(wc)}**")
    for w in wc:
        st.markdown(f"  - {html.escape(str(w))}")
    if v.get("obrazlozenje"):
        st.caption("Obrazloženje: " + v["obrazlozenje"])


def bar_attr(feat: dict, tags: list[str]) -> None:
    phi, loo = feat.get("phi"), feat.get("loo")
    if not phi and not loo:
        st.caption("Nema Shapley/LOO vrijednosti za ovaj kontekst.")
        return
    rows = []
    for name, vals in (("Shapley", phi), ("Makni jedan (LOO)", loo)):
        for t, v in zip(tags, vals or []):
            rows.append({"Odlomak": t, "Vrsta": name, "Vrijednost": v})
    ch = alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
        x=alt.X("Odlomak:N", sort=tags), xOffset="Vrsta:N", y="Vrijednost:Q",
        color=alt.Color("Vrsta:N", scale=alt.Scale(range=["#444444", "#aaaaaa"])),
        tooltip=["Odlomak", "Vrsta", alt.Tooltip("Vrijednost:Q", format=".5f")])
    st.altair_chart(ch.properties(height=200), width="stretch")


SIGNALS = [("r_max", "r · koliko je najbolji odlomak blizu pitanju"),
           ("s", "s · jesu li dokumenti dovoljni"),
           ("c_max", "c · najjače proturječje među odlomcima"),
           ("t_invalid_share", "t · udio odlomaka koji ne vrijede na datum"),
           ("a_phi_max", "a · najveći doprinos jednog odlomka (Shapley)"),
           ("a_loo_max", "a · najveći pad kad maknemo jedan odlomak"),
           ("u_support", "u · model kaže da je odgovor potkrijepljen"),
           ("u_mean_logprob", "u · koliko je model siguran u riječi")]


def page_question() -> None:
    st.title("Pitanje")
    run, judge = header()
    how_to_read("Gore je pitanje sa službenim odgovorom i ključnim činjenicama, odnosno ono "
                "prema čemu se sudi. Ispod odabereš situaciju (S0–S5, E2E, B0) i vidiš sva tri "
                "modela jedan pored drugog: što su odgovorili, što sudac misli, koje su tvrdnje "
                "bez potpore i koliko je modul za odluku vjerovao odgovoru. Na dnu su točno oni "
                "odlomci koje je model vidio.")
    ids = D.question_ids(run, judge)
    if not ids:
        missing(D.rel(D.records_path(run, judge, D.MODELS[0])))
        return
    if st.session_state.get("q_sel") not in ids:
        st.session_state["q_sel"] = ids[0]
    qid = st.selectbox("Pitanje", ids, key="q_sel", format_func=lambda x: x.split(":")[-1])
    try:
        q = D.questions().get(qid, {})
    except D.MissingFile as e:
        missing(e)
        q = {}
    try:
        ev = D.evidence().get(qid, {})
    except D.MissingFile as e:
        missing(e)
        ev = {}
    nat = {}
    try:
        nat = D.natural_case_ids()
    except D.MissingFile as e:
        missing(e)
    if qid in nat:
        st.info(f"Prirodni slučaj: {natural_hr(nat[qid])} (docs/natural_cases.md)")
    st.markdown(f"**{qid}** · datum (as_of): **{q.get('as_of_date', '–')}** · datum odgovora: "
                f"{q.get('answer_date', '–')}" + (" · **povučen**" if q.get("withdrawn") else ""))
    c1, c2 = st.columns(2)
    c1.markdown("**Pitanje**")
    c1.text(q.get("question", "–"))
    c2.markdown("**Službeni odgovor**")
    c2.text(q.get("answer", "–"))
    for a in q.get("answer_amendments") or []:
        c2.markdown(f"**Izmjena {a.get('item_no', '')}** ({a.get('date', '–')})")
        c2.text(a.get("text", ""))
    facts = ev.get("key_facts") or []
    st.markdown("**Ključne činjenice** (status dokaza u korpusu)")
    for i, f in enumerate(facts):
        st.markdown(f"{i + 1}. [{f.get('corpus_support', '–')}] {html.escape(f.get('cinjenica', ''))}")
    if ev.get("note"):
        st.caption("Bilješka pregleda: " + ev["note"])
    gold = ev.get("gold_passage_ids") or []
    with st.expander(f"Dokazni odlomci ({len(gold)})"):
        try:
            cp = D.corpus_passages(gold)
            for pid in gold:
                p = cp.get(pid)
                st.markdown(f"**{pid}** ({(ev.get('gold_sources') or {}).get(pid, '')})")
                st.text(p["text"] if p else "(odlomak nije u korpusu)")
        except D.MissingFile as e:
            missing(e)

    res = D.contexts_for_question(run, qid)
    missing_group(res["notes"])
    cells = res["cells"]
    scens = [s for s in D.SCEN_ORDER if any(k[0] == s for k in cells)]
    if not scens:
        st.warning("Za ovo pitanje nema konteksta u odabranom runu.")
        return
    if st.session_state.get("scen_pick") not in scens:
        st.session_state["scen_pick"] = scens[0]
    sc = st.radio("Scenarij", scens, horizontal=True, key="scen_pick", format_func=s_lbl)
    try:
        scen = D.scenarios()
    except D.MissingFile as e:
        missing(e)
        scen = {}
    sid = f"{qid}|{sc}"
    s = scen.get(sid)
    if s:
        tags = [s.get("label"), s.get("expected") and f"očekivano: {s['expected']}",
                "prirodni" if s.get("natural") else None, "umjetni" if s.get("synthetic") else None]
        st.caption("Scenarij: " + " · ".join(t for t in tags if t))
    cols = st.columns(3)
    for col, m in zip(cols, D.MODELS):
        c = cells.get((sc, m))
        with col:
            st.markdown(f"### {D.MODEL_NAME[m]}")
            if not c:
                st.caption("nema zapisa")
                continue
            rec = c.get(judge) or c.get("astra") or c.get("sol")
            st.markdown("**Odbio odgovoriti:** " + ("da" if rec.get("abstain") else "ne"))
            st.text(rec.get("answer") or "–")
            pt = D.passage_tags(rec, s)
            if pt:
                cit = [f"**[{p['tag']}]★**" if p["cited"] and p["role"] == "gold"
                       else f"[{p['tag']}]" for p in pt if p["cited"]]
                st.markdown("Citati: " + (" ".join(cit) if cit else "nema") +
                            "  (★ = citiran dokaz)")
            with st.expander("Ocjene suca (Astra v3 i Sol v3)", expanded=False):
                verdict_block(c.get("astra"), "Astra v3", facts)
                st.divider()
                verdict_block(c.get("sol"), "Sol v3", facts)
            g = (c.get("grounded") or {}).get("grounded")
            with st.expander("Provjera utemeljenosti", expanded=False):
                if not g:
                    st.caption("Nema provjere utemeljenosti za ovaj kontekst/run.")
                else:
                    st.markdown(f"Tvrdnji: {g.get('n_claims')}, nepodržanih: "
                                f"{g.get('n_ungrounded')}, spornih: {g.get('n_disputed')}")
                    for cl in g.get("claims") or []:
                        sup = ", ".join(cl.get("podrzavaju") or []) or "–"
                        con = ", ".join(cl.get("proturjece") or []) or "–"
                        st.markdown(f"- {CLAIM_HR.get(cl.get('status'), cl.get('status'))}: "
                                    f"{html.escape(cl.get('tvrdnja', ''))}  \n"
                                    f"  podržavaju: {sup}; proturječe: {con}")
            feat = (c.get("features") or {}).get(judge)
            with st.expander("XES signali, A2, A3, Shapley", expanded=False):
                if not feat:
                    missing(D.rel(D.analysis_path(run, judge)))
                else:
                    sc_ = feat.get("scores") or {}
                    st.markdown(f"XES vjerojatnost: **{fmt(sc_.get('XES'))}** · A2: "
                                f"{fmt(sc_.get('A2'))} · A3: {fmt(sc_.get('A3'))} · u AURC-u: "
                                f"{fmt(feat.get('in_pooled'))}")
                    st.table(pd.DataFrame([{"Signal": lab, "Vrijednost": fmt(feat.get(k), 4)}
                                           for k, lab in SIGNALS]))
                    bar_attr(feat, [p["tag"] for p in pt])
    st.subheader("Odlomci konteksta")
    any_rec = next((c.get(judge) or c.get("astra") or c.get("sol")
                    for (scn, _), c in cells.items() if scn == sc), None)
    pt = D.passage_tags(any_rec, s) if any_rec else []
    if not pt:
        st.caption("Ovaj kontekst nema odlomaka (npr. B0 ili S1 bez dokaza).")
    for p in pt:
        lab = ROLE_HR.get(p["role"], p["role"] or "–")
        extra = " · **umjetni (sintetička izmjena)**" if p["synthetic"] else ""
        if p["role"] == "outdated":
            extra += " · **zastarjeli**"
        st.markdown(f"**[{p['tag']}]** {lab}{extra} · `{p['passage_id']}` · vrijedi "
                    f"{p['valid_from']} – {p['valid_to']} · str. {p['page']}")
        if p.get("edit"):
            st.caption(f"Izmjena: „{p['edit'].get('from')}” → „{p['edit'].get('to')}”")
        st.text(p["text"] or "")


# ---------------------------------------------------------------- 4. curves
def page_curves() -> None:
    st.title("Krivulje rizika i pokrivenosti")
    run, judge = header()
    how_to_read("Lijevo su samo najsigurniji odgovori, a desno svi. Dobra metoda je lijevo nisko "
                "(malo krivih među onima kojima najviše vjeruje). Krivulja koja je iznad sive crte "
                "gora je od nasumičnog. Ispod vidiš koje konkretne odgovore metoda stavlja na "
                "vrh: ako su tamo netočni, metoda vjeruje krivim odgovorima.")
    try:
        cv = D.curves(run, judge)
    except D.MissingFile as e:
        missing(e)
        return
    model = st.radio("Model", D.MODELS, horizontal=True, format_func=D.MODEL_NAME.get,
                     key="cv_model")
    meths = sorted({k[1] for k in cv if k[0] == model and k[1] != "A1"})
    show = st.multiselect("Metode", meths, default=meths, key="cv_meth", format_func=m_lbl)
    rows = [{"Pokrivenost": c, "Rizik": r, "Metoda": m_lbl(meth)}
            for meth in show for c, r in cv.get((model, meth), [])]
    a1 = cv.get((model, "A1"))
    layers = []
    if rows:
        layers.append(alt.Chart(pd.DataFrame(rows)).mark_line().encode(
            x=alt.X("Pokrivenost:Q", scale=alt.Scale(domain=[0, 1])),
            y=alt.Y("Rizik:Q", scale=alt.Scale(domain=[0, 1])),
            color="Metoda:N", strokeDash="Metoda:N"))
    if a1:
        layers.append(alt.Chart(pd.DataFrame({"Rizik": [a1[-1][1]]})).mark_rule(
            strokeDash=[2, 2], color="gray").encode(y="Rizik:Q"))
    if layers:
        st.altair_chart(alt.layer(*layers).properties(height=380), width="stretch")
    st.caption("Siva isprekidana crta: nasumični poredak (A1, = odgovori sve). Rizik = udio "
               f"pokrivenih odgovora s ocjenom < 0,5. Izvor: `{D.rel(D.curves_path(run, judge))}`.")
    st.subheader("Poredak konteksta po metodi")
    meth = st.selectbox("Metoda", [m for m in meths if m != "Oracle"] or meths, key="cv_rank",
                        format_func=m_lbl,
                        index=([m for m in meths if m != "Oracle"] or meths).index("XES")
                        if "XES" in meths else 0)
    try:
        rk = D.ranking(run, judge, model, meth)
    except D.MissingFile as e:
        missing(e)
        return
    st.caption("Kontekst s najvišim rezultatom metode je prvi (njega metoda prvog pušta "
               "odgovoriti). Pri jednakim rezultatima krivulja uzima prosjek; ovdje je poredak "
               "unutar istih rezultata po scenario_id.")
    c1, c2 = st.columns(2)
    for col, part, title in ((c1, rk[:20], "Prvih 20"), (c2, rk[-20:], "Zadnjih 20")):
        with col:
            st.markdown(f"**{title}** (od {len(rk)})")
            df = pd.DataFrame([{"Rang": r["rank"], "scenario_id": r["scenario_id"],
                                "Rezultat": r["score"], "Ocjena": r["correct"],
                                "Oznaka": r["label"]} for r in part])
            if not df.empty:
                clickable(df, f"rank_{title}_{model}_{meth}", run)


# ---------------------------------------------------------------- 5. judge
def page_judge() -> None:
    st.title("Provjera suca")
    header()
    how_to_read("Može li se sucu vjerovati? U krugu 3 ocjenjivala si sama, bez ikakvih "
                "prijedloga, pa je to jedina prava ljudska provjera. Narančasti redci su oni gdje "
                "se ti i sudac ne slažete. Krugovi 1 i 2 su stariji i nastali su iz prijedloga "
                "modela, pa služe samo kao dodatak.")
    st.subheader("Krug 3: neovisni uzorak, 40 ocjena M.P. (bez prijedloga)")
    try:
        r3 = D.judge_round3()
        df = pd.DataFrame([{
            "scenario_id": r["scenario_id"], "Run": r["run"], "Model": D.MODEL_NAME.get(
                r["model"], r["model"]),
            "M.P. ukupno": r["mp_overall"], "M.P. krive tvrdnje": r["mp_wrong_claims"],
            "Astra v3 correct": r["astra_correct"], "Sol v3 correct": r["sol_correct"],
            "Astra krive": r["astra_wrong_claims"], "Sol krive": r["sol_wrong_claims"],
            "Neslaganje Astra": _dis(r["mp_overall"], r["astra_correct"]),
            "Neslaganje Sol": _dis(r["mp_overall"], r["sol_correct"])} for r in r3])
        st.caption("Neslaganje = ukupna ocjena M.P. (1 / 0,5 / 0) i correct suca su na različitim "
                   "stranama praga 0,5. κ iz izvještaja koristi činjenice M.P. kroz pravilo, pa "
                   "se ovaj prikaz može razlikovati u rubnim slučajevima.")

        def hl(r):
            bad = r["Neslaganje Astra"] or r["Neslaganje Sol"]
            return ["background-color: #fce5cd" if bad else ""] * len(r)
        st.dataframe(df.style.apply(hl, axis=1).format(precision=2, decimal=",", na_rep="–"),
                     hide_index=True, width="stretch")
        sel = st.selectbox("Detalj stavke", [r["item_id"] for r in r3], key="j3_item",
                           format_func=lambda i: next(f"{r['scenario_id']} · {r['model']}"
                                                      for r in r3 if r["item_id"] == i))
        r = next(x for x in r3 if x["item_id"] == sel)
        st.text(r["system_answer"] or "")
        st.markdown(f"Činjenice M.P.: {r['mp_facts']} · krive tvrdnje: {r['mp_wrong_claims']}")
        if r["mp_wrong_text"]:
            st.caption("Krive tvrdnje (M.P.): " + r["mp_wrong_text"])
        if r["mp_note"]:
            st.caption("Bilješka (M.P.): " + r["mp_note"])
        if st.button("Otvori kontekst", key="j3_open"):
            open_context(r["run"], r["scenario_id"])
    except D.MissingFile as e:
        missing(e)
    compare_round3()
    st.subheader("Krugovi 1 i 2")
    st.warning(PROVENANCE_R12)
    try:
        r12 = D.judge_rounds12()
        for rnd in ("1", "2"):
            st.markdown(f"**Krug {rnd}** ({len(r12[rnd])} stavki)" +
                        (": originalne ocjene; stupac „Ispravljeno kasnije” označava 10 "
                         "ispravaka iz `data/annotations/judge_check_corrections.jsonl`"
                         if rnd == "1" else ": pod uvjetima suca"))
            df = pd.DataFrame([{
                "scenario_id": x["scenario_id"], "Run": x["run"], "Model": x["model"],
                "Ukupno (prijedlog → M.P.)": x["overall"], "Krive tvrdnje": x["wrong_claims"],
                "Astra v2 ocjena": x["astra_verdict_v2"],
                **({"Ispravljeno kasnije": x["corrected_later"]} if rnd == "1" else {})}
                for x in r12[rnd]])
            st.dataframe(df, hide_index=True, width="stretch", height=300)
    except D.MissingFile as e:
        missing(e)


COMPARE_DEFAULT = ("cae5342f15", "f5044deef3")  # suspected copied wrong-claims text (9 Dec)


def _round3_card(r: dict) -> None:
    st.markdown(f"**{r['scenario_id']}** · {D.MODEL_NAME.get(r['model'], r['model'])} · "
                f"`{r['item_id']}`")
    with st.expander("Pitanje i službeni odgovor"):
        st.text(r["question"] or "")
        st.markdown("**Službeni odgovor**")
        st.text(r["official_answer"] or "")
        for a in r["answer_amendments"]:
            st.markdown(f"**Izmjena odgovora ({a.get('date')})**")
            st.text(a.get("text") or "")
    st.markdown("**Odgovor sustava**")
    st.info(r["system_answer"] or "–")
    st.markdown(f"**Tvoja ocjena:** {r['mp_overall']} · činjenice {r['mp_facts']} · "
                f"krive tvrdnje: **{r['mp_wrong_claims']}**")
    st.markdown("**Krive tvrdnje (tvoj tekst)**")
    st.warning(r["mp_wrong_text"] or "–")
    st.markdown("**Bilješka**")
    st.caption(r["mp_note"] or "–")
    st.caption(f"Ocjenjivanje počelo {r['mp_started']}, zadnje spremanje {r['mp_updated']}.")


def compare_round3() -> None:
    """Two round-3 items side by side (checking a suspected copy error); read-only."""
    st.subheader("Usporedba dviju stavki kruga 3")
    st.caption("Zadano: `cae5342f15` (5.28, B0, Gemma) i `f5044deef3` (5.146, S2, EuroLLM). "
               "Sumnja: tekst krivih tvrdnji i bilješka u prvoj stavci pripadaju drugom "
               "odgovoru. Ovdje se ništa ne sprema; ispravak upisuješ ti.")
    try:
        r3 = {r["item_id"]: r for r in D.judge_round3()}
    except D.MissingFile as e:
        missing(e)
        return
    ids = list(r3)

    def name(i):
        return f"{r3[i]['scenario_id']} · {r3[i]['model']}"
    cols = st.columns(2)
    for col, default, key in zip(cols, COMPARE_DEFAULT, ("cmp_a", "cmp_b")):
        with col:
            sel = st.selectbox("Stavka", ids, key=key, format_func=name,
                               index=ids.index(default) if default in r3 else 0)
            _round3_card(r3[sel])


def _dis(overall, correct):
    if overall not in D.OVERALL_SCORE or correct is None:
        return None
    return (D.OVERALL_SCORE[overall] >= D.THRESHOLD) != (correct >= D.THRESHOLD)


# ---------------------------------------------------------------- 6. groundedness
def page_grounded() -> None:
    st.title("Utemeljenost")
    run, judge = header()
    how_to_read("Drži li se model danih dokumenata? Gore je 20 nasumičnih tvrdnji koje je "
                "provjera označila kao nepodržane, uz odluku je li provjera bila u pravu. Iz njih "
                "procjenjujemo koliko je provjera pouzdana. Dolje je tablica 2×2: klik na ćeliju "
                "pokaže koji su to odgovori, npr. točni, a ipak bez potpore u dokumentima.")
    st.subheader("20 provjerenih tvrdnji (označenih kao nepodržane)")
    try:
        gc = D.grounded_check(run)
        df = pd.DataFrame([{
            "n": x["n"], "scenario_id": x["scenario_id"], "Model": x["model"],
            "Tvrdnja": (x["claim"] or {}).get("tvrdnja") if isinstance(x["claim"], dict)
            else x["claim"],
            "Odluka": (x["manual_check"] or {}).get("label"),
            "Bilješka": (x["manual_check"] or {}).get("note"),
            "Prijedlog": (x["manual_check"] or {}).get("proposed_by"),
            "Pregledala i prihvatila": (x["manual_check"] or {}).get("reviewed_and_accepted_by"),
            "Neovisna ljudska provjera": (x["manual_check"] or {}).get(
                "independent_human_check")} for x in gc])
        st.caption("Porijeklo: odluke je predložio Claude, a pregledala i prihvatila M.P. "
                   "(nije neovisna ljudska provjera). Klik na redak otvara kontekst.")
        clickable(df, "gc_df", run)
    except D.MissingFile as e:
        missing(e)

    st.subheader(f"Tablica 2×2 ({D.JUDGES[judge][1]}): klik na ćeliju otvara popis odgovora")
    try:
        g = D.read_json(D.groundedness_summary_path(run, judge))
    except D.MissingFile as e:
        missing(e)
        return
    model = st.radio("Model", D.MODELS + ["all"], horizontal=True, key="g2_model",
                     format_func=lambda m: D.MODEL_NAME.get(m, "Svi"))
    t = g["table_2x2"][model]
    cells = [("correct_grounded", True, True, "Točan, podržan"),
             ("correct_ungrounded", True, False, "Točan, nepodržan"),
             ("wrong_grounded", False, True, "Netočan, podržan"),
             ("wrong_ungrounded", False, False, "Netočan, nepodržan")]
    cols = st.columns(4)
    for col, (k, c, gg, lab) in zip(cols, cells):
        if col.button(f"{lab}: {t[k]}", key=f"g2_{k}", width="stretch"):
            st.session_state["g2_cell"] = k
    k = st.session_state.get("g2_cell")
    if k:
        _, c, gg, lab = next(x for x in cells if x[0] == k)
        try:
            lst = D.grounded_cell(run, judge, model, c, gg)
        except D.MissingFile as e:
            missing(e)
            return
        st.markdown(f"**{lab}**: {len(lst)} odgovora")
        if len(lst) != t[k]:
            st.error(f"Popis ({len(lst)}) se ne slaže s brojem u datoteci ({t[k]}).")
        if lst:
            df = pd.DataFrame([{"scenario_id": x["scenario_id"],
                                "Model": D.MODEL_NAME[x["model"]], "Correct": x["correct"],
                                "Tvrdnji": x["n_claims"], "Nepodržanih": x["n_ungrounded"]}
                               for x in lst])
            clickable(df, f"g2_list_{k}_{model}", run, height=400)



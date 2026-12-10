"""Explorer page "Simulator" (Marija, 10 Dec 2026): pick a pilot question, a generator and a
context (a pilot scenario, a retrieval method, or passages chosen by hand, optionally edited),
generate in a GPU job and see how XES decides. Unlike the other pages this one writes (only to
results/simulator/), starts a PBS job and, on a click, calls the judge (croer.simulator.core).
"""

from __future__ import annotations

import json
from functools import lru_cache

import altair as alt
import pandas as pd
import streamlit as st

from croer.decision.features import valid_on
from croer.explore import data as D
from croer.explore import views as V
from croer.retrieval.bm25 import bm25_scores_tokens, tokenize
from croer.simulator import core as C

RUN = "pilot-v2"
FEATURE_HR = {
    "r_max": "r · koliko je najbolji odlomak blizu pitanju",
    "r_mean": "r · prosječna bliskost odlomaka pitanju",
    "s": "s · jesu li dokumenti dovoljni (svi zajedno)",
    "s_empty": "s · bi li model znao odgovor bez dokumenata",
    "c_max": "c · najjače proturječje među dva odlomka",
    "c_mean": "c · prosječno proturječje među parovima",
    "t_invalid_share": "t · udio odlomaka koji ne vrijede na datum pitanja",
    "a_phi_max": "a · najveći doprinos jednog odlomka (Shapley)",
    "a_phi_concentration": "a · koliko se oslanja na jedan odlomak",
    "a_phi_neg_sum": "a · zbroj negativnih doprinosa (odlomci koji smetaju)",
    "a_loo_max": "a · najveći pad kad maknemo jedan odlomak",
    "a_loo_phi_gap": "a · razlika između LOO i Shapleyja",
    "a_top_cited": "a · citira li odgovor odlomak s najvećim doprinosom",
    "u_mean_logprob": "u · koliko je model siguran u riječi (prosjek)",
    "u_min_logprob": "u · najnesigurnija riječ u odgovoru",
    "u_support": "u · model kaže da je odgovor potkrijepljen (A3)",
}
METHODS = {"rrf": "RRF: BM25 s lemama + BGE-M3 (glavni)", "rrf_raw": "RRF: površinski BM25 + BGE-M3",
           "bm25_lemma": "BM25 s lemama", "bm25_raw": "BM25 površinski oblici",
           "dense": "BGE-M3 (gusti vektori)", "rrf_rerank": "RRF + reranker"}


@st.cache_resource
def _retriever():
    from croer.retrieval.hybrid import HybridRetriever
    return HybridRetriever()


@lru_cache(maxsize=1)
def _corpus() -> dict[str, dict]:
    return {p["passage_id"]: p for p in D.read_jsonl(D.CORPUS)}


@st.cache_resource
def _tokens() -> dict[str, list[str]]:
    return {pid: tokenize(" ".join(p.get("section") or []) + "\n" + p["text"])
            for pid, p in _corpus().items()}


def _search(query: str, pids: list[str], k: int = 15) -> list[tuple[str, float]]:
    q = tokenize(query)
    if not q or not pids:
        return []
    tok = _tokens()
    sc = bm25_scores_tokens(q, [tok[p] for p in pids])
    order = sorted(range(len(pids)), key=lambda i: (-sc[i], pids[i]))
    return [(pids[i], float(sc[i])) for i in order[:k] if sc[i] > 0]


def _ctx_key(qid: str) -> str:
    return f"sim_ctx|{qid}"


def _ctx(qid: str) -> list[dict]:
    return st.session_state.setdefault(_ctx_key(qid), [])


def _set_ctx(qid: str, passages: list[dict]) -> None:
    st.session_state[_ctx_key(qid)] = [dict(p) for p in passages][: C.MAX_PASSAGES]
    st.session_state.pop("sim_view", None)


def _tag(p: dict, gold: set[str], date: str) -> str:
    t = []
    if p.get("synthetic"):
        t.append("✏️ uređen (sintetički)")
    if (p.get("edited_from") or p["passage_id"]) in gold:
        t.append("⭐ zlatni dokaz")
    v = valid_on(p, date)
    if v is False:
        t.append("⏳ ne vrijedi na datum pitanja")
    return " · ".join(t)


def _label(p: dict) -> str:
    sec = " > ".join((p.get("section") or [])[-2:])
    return f"{p['passage_id']} · str. {p.get('page') or '–'} · {sec}"


# ---------------------------------------------------------------- worker box
def worker_box(model: str) -> None:
    s = C.worker_state(model)
    state = s.get("state", "none")
    txt = {"none": "nije pokrenut", "queued": "čeka GPU u redu (qstat Q)",
           "starting": "učitava model (1–3 min)", "ready": "spreman",
           "busy": "računa", "stopped": "ugašen"}.get(state, state)
    c1, c2, c3 = st.columns([3, 1, 1])
    c1.markdown(f"**GPU posao za {D.MODEL_NAME[model]}:** {txt}"
                + (f" · `{s['job_id']}`" if s.get("job_id") else ""))
    running = state in ("queued", "starting", "ready", "busy")
    if c2.button("Pokreni GPU", key=f"sim_start_{model}", disabled=running,
                 help="qsub: 1 GPU, najviše 2 sata; sam se gasi nakon 30 min bez zahtjeva"):
        try:
            jid = C.start_worker(model)
            st.toast(f"Poslan posao {jid}")
        except RuntimeError as e:
            st.error(f"qsub nije uspio: {e}")
        st.rerun()
    if c3.button("Ugasi GPU", key=f"sim_stop_{model}", disabled=not running):
        C.stop_worker(model)
        st.rerun()


# ---------------------------------------------------------------- context builder
def context_builder(qid: str, q: dict, ev: dict) -> None:
    corpus = _corpus()
    date = q["as_of_date"]
    gold = set(ev.get("gold_passage_ids") or [])
    scen = {s["scenario"]: s for s in D.scenarios().values()
            if s["question_id"] == qid and s["status"] == "ok"}
    st.markdown("**1. Početni kontekst**")
    c1, c2, c3 = st.columns(3)
    with c1:
        opts = [x for x in D.SCEN_ORDER if x in scen] + ["B0"]
        sc = st.selectbox("Situacija iz pilota", opts, format_func=V.s_lbl, key="sim_scen")
        if st.button("Učitaj situaciju", key="sim_load_scen"):
            _set_ctx(qid, scen[sc]["passages"] if sc in scen else [])
            st.session_state["sim_origin"] = sc
            st.rerun()
    with c2:
        m = st.selectbox("Način dohvata", list(METHODS), format_func=METHODS.get, key="sim_m")
        k = st.slider("Koliko odlomaka (k)", 1, C.MAX_PASSAGES, 5, key="sim_k")
        if st.button("Dohvati", key="sim_retrieve"):
            try:
                hits = _retriever().retrieve(qid, k=k, method=m)
                _set_ctx(qid, [corpus[h["passage_id"]] for h in hits])
                st.session_state["sim_origin"] = f"dohvat {m}, k={k}"
            except (KeyError, FileNotFoundError) as e:
                st.error(f"Dohvat nije moguć: {e}")
            st.rerun()
    with c3:
        st.caption("Ili kreni od praznog i dodaj odlomke ručno.")
        if st.button("Isprazni kontekst", key="sim_clear"):
            _set_ctx(qid, [])
            st.session_state["sim_origin"] = "ručno"
            st.rerun()

    ctx = _ctx(qid)
    st.markdown(f"**2. Kontekst koji model vidi** ({len(ctx)}/{C.MAX_PASSAGES} odlomaka; "
                f"početak: {st.session_state.get('sim_origin', '–')})")
    if not ctx:
        st.info("Kontekst je prazan: model odgovara bez dokumenata (kao B0).")
    for i, p in enumerate(list(ctx)):
        with st.container(border=True):
            a, b = st.columns([6, 1])
            a.markdown(f"**D{i + 1}** · {_label(p)}  \n{_tag(p, gold, date)}")
            if b.button("Makni", key=f"sim_rm_{qid}_{i}"):
                ctx.pop(i)
                st.session_state.pop("sim_view", None)
                st.rerun()
            with st.expander("Tekst (možeš ga urediti, npr. podmetnuti krivi broj)"):
                new = st.text_area("Tekst odlomka", p["text"], key=f"sim_txt_{qid}_{i}_"
                                   f"{p['passage_id']}", height=150, label_visibility="collapsed")
                if new != p["text"] and st.button("Spremi izmjenu", key=f"sim_ed_{qid}_{i}"):
                    src = p.get("edited_from") or p["passage_id"]
                    ctx[i] = {**p, "text": new, "synthetic": True, "edited_from": src,
                              "passage_id": f"{src}~sim"}
                    st.session_state.pop("sim_view", None)
                    st.rerun()

    st.markdown("**3. Dodaj odlomak**")
    have = {p["passage_id"] for p in ctx}
    valid_docs = set(q.get("valid_doc_ids") or [])
    t1, t2, t3, t4 = st.tabs(["⭐ Zlatni dokazi", "Dohvat (top 20)", "Pretraga",
                              "Druge verzije (zastarjele)"])

    def add_list(pids: list[str], key: str, extra: dict | None = None) -> None:
        pids = [p for p in pids if p in corpus and p not in have]
        if not pids:
            st.caption("Nema odlomaka za dodati.")
            return
        for pid in pids:
            p = corpus[pid]
            a, b = st.columns([6, 1])
            with a.expander(f"{_label(p)}" + (f" · {extra[pid]}" if extra and pid in extra
                                              else "") + (f" · {_tag(p, gold, date)}"
                                                          if _tag(p, gold, date) else "")):
                st.text(p["text"])
            if b.button("Dodaj", key=f"sim_add_{key}_{pid}",
                        disabled=len(ctx) >= C.MAX_PASSAGES):
                ctx.append(dict(p))
                st.session_state.pop("sim_view", None)
                st.rerun()

    with t1:
        if not gold:
            st.caption("Za ovo pitanje nema zlatnih dokaza (odgovor nije u dokumentima).")
        add_list(sorted(gold), "gold")
    with t2:
        m2 = st.selectbox("Način", list(METHODS), format_func=METHODS.get, key="sim_m2")
        try:
            hits = _retriever().retrieve(qid, k=20, method=m2)
            add_list([h["passage_id"] for h in hits], "ret",
                     {h["passage_id"]: f"rang {h['rank']}" for h in hits})
        except (KeyError, FileNotFoundError) as e:
            st.error(f"Dohvat nije moguć: {e}")
    with t3:
        query = st.text_input("Upit (BM25 u dokumentima koji vrijede za pitanje)",
                              key=f"sim_q_{qid}")
        if query.strip():
            pids = sorted(p for p, x in corpus.items() if x["doc_id"] in valid_docs)
            res = _search(query, pids)
            add_list([p for p, _ in res], "srch", {p: f"BM25 {s:.1f}" for p, s in res})
    with t4:
        st.caption("Odlomci iz verzija dokumenata istog poziva koje NE vrijede na datum pitanja "
                   "(za ručni S3). Pretraga po pitanju.")
        pids = sorted(p for p, x in corpus.items() if x.get("call") == q["call"]
                      and x["doc_id"] not in valid_docs)
        res = _search(q["question"], pids)
        add_list([p for p, _ in res], "old", {p: corpus[p]["version_id"] for p, _ in res})


# ---------------------------------------------------------------- run and results
def _existing(model: str, qid: str, passages: list[dict]) -> tuple[dict | None, str | None]:
    """The pilot-v2 record of an identical context (same passages and texts), if any."""
    scen = D.scenarios()
    try:
        recs = D.records(RUN, "astra", model)
    except D.MissingFile:
        return None, None
    for r in recs:
        if r["question_id"] != qid or r["record"] != "context":
            continue
        s = scen.get(r["scenario_id"])
        if s and C.same_context(s["passages"], passages):
            return r, r["scenario_id"]
    return None, None


@lru_cache(maxsize=8)
def _pilot_scores(model: str) -> dict[str, list[float]]:
    a = D.analysis(RUN, "astra")
    rows = a["models"][model]["feature_rows"]
    return {m: sorted(r["scores"][m] for r in rows if r["scores"].get(m) is not None)
            for m in ("XES", "A2", "A3", "A4")}


def _pct(vals: list[float], v: float | None) -> str:
    if v is None or not vals:
        return "–"
    return f"{100 * sum(x <= v for x in vals) / len(vals):.0f}. percentil"


def show_result(model: str, qid: str, q: dict, ev: dict, rec: dict, passages: list[dict],
                source: str) -> None:
    out = C.score(model, rec, qid, q["as_of_date"], passages)
    x = out["xes"]
    st.subheader("Rezultat")
    st.caption(source)
    st.markdown("**Odgovor modela**")
    st.info(rec.get("answer") or rec["raw"].get("text") or "–")
    tags = [f"D{i + 1}" for i in range(len(passages))]
    cited = [tags[rec["passage_ids"].index(p)] for p in rec.get("cited_passage_ids") or []
             if p in rec["passage_ids"]]
    st.caption(f"Citira: {', '.join(cited) or 'ništa'} · model je sam rekao da ne zna: "
               f"{'da' if rec.get('abstain') else 'ne'} (u v2 to ne odlučuje, odlučuje XES)")

    ps = _pilot_scores(model)
    c1, c2 = st.columns([1, 2])
    with c1:
        thr = st.slider("Prag XES-a (prikaži odgovor ako je povjerenje ≥ prag)", 0.0, 1.0, 0.5,
                        0.01, key="sim_thr")
        show = x["prob"] >= thr
        st.metric("XES · povjerenje da je odgovor točan", f"{x['prob']:.3f}".replace(".", ","))
        (st.success if show else st.warning)(
            "XES: **prikaži odgovor**" if show else "XES: **suzdrži se**")
        st.caption(f"Među kontekstima pilota za ovaj model: {_pct(ps['XES'], x['prob'])}. "
                   + ("XES naučen bez ovog pitanja (kao u pilotu)." if x["fold"] == "left-out"
                      else "XES naučen na svih 30 pitanja pilota.")
                   + " Prag još nije odabran; AURC u pilotu pokriva sve pragove.")
        st.markdown("**Usporedba (pojedinačni signali)**")
        for name, v in (("A2", out["A2"]), ("A3", out["A3"]), ("A4", out["A4"])):
            st.markdown(f"- {V.m_lbl(name)}: {V.fmt(v)} ({_pct(ps[name], v)})")
    with c2:
        df = pd.DataFrame([{"Signal": FEATURE_HR.get(f["name"], f["name"]),
                            "Doprinos": f["contribution"],
                            "Vrijednost": f["value"], "Nedostaje (medijan)": f["imputed"]}
                           for f in x["features"]])
        st.markdown("**Što je guralo odluku** (doprinos u log-izgledima: koeficijent × "
                    "standardizirana vrijednost; desno = prema prikazu, lijevo = prema šutnji)")
        ch = alt.Chart(df).mark_bar().encode(
            x=alt.X("Doprinos:Q"), y=alt.Y("Signal:N", sort="-x", title=None),
            color=alt.condition("datum.Doprinos > 0", alt.value("#444444"),
                                alt.value("#bbbbbb")),
            tooltip=["Signal", alt.Tooltip("Doprinos:Q", format=".3f"),
                     alt.Tooltip("Vrijednost:Q", format=".4f"), "Nedostaje (medijan)"])
        st.altair_chart(ch.properties(height=380), width="stretch")
        st.caption("Težine su nestabilne i značajke su međusobno povezane: ovo pokazuje kako je "
                   "ovaj model odlučio, a ne koliko je koji signal važan općenito.")
    st.markdown("**Na koji se odlomak odgovor oslanja** (Shapley i LOO nad dovoljnošću)")
    V.bar_attr({"phi": out["z"].get("phi"), "loo": out["z"].get("loo")}, tags)
    st.dataframe(pd.DataFrame([{"Odlomak": t, "Relevantnost (BGE-M3)": r,
                                "Shapley": (out["z"].get("phi") or [None] * 9)[i],
                                "LOO": (out["z"].get("loo") or [None] * 9)[i],
                                "Citiran": t in cited, "Oznake": _tag(p, set(
                                    ev.get("gold_passage_ids") or []), q["as_of_date"])}
                               for i, (t, r, p) in enumerate(zip(tags, out["relevance"],
                                                                 passages))]),
                 hide_index=True, width="stretch")

    st.markdown("**Je li odgovor točan?**")
    if rec.get("judge"):
        j = rec["judge"]
        st.markdown(f"Iz pilota (Astra v3): correct = {V.fmt(j.get('correct'))}, krive "
                    f"tvrdnje: {j.get('wrong_claims')}")
    else:
        jk = f"sim_judge|{model}|{qid}|{hash(rec.get('answer') or '')}"
        if st.button("Ocijeni Astrom (plaćeni poziv, oko 0,01 USD)", key="sim_judge_btn"):
            with st.spinner("Astra ocjenjuje..."):
                try:
                    st.session_state[jk] = C.judge_answer(q, ev.get("key_facts") or [],
                                                          rec.get("answer") or "")
                except Exception as e:  # noqa: BLE001 - shown to the user
                    st.error(f"Sudac nije uspio: {e}")
        j = st.session_state.get(jk)
        if j:
            ok = j["correct"] is not None and j["correct"] >= D.THRESHOLD
            st.markdown(f"Astra v3: correct = {V.fmt(j['correct'])} ({'točno' if ok else 'nije točno'}"
                        f" po pravilu ≥ 0,5), krive tvrdnje: {j['wrong_claims']}")
            st.markdown("XES je odlučio **" + ("dobro" if ok == (x["prob"] >= thr) else "krivo")
                        + "** uz ovaj prag.")
            with st.expander("Presuda suca"):
                st.json(j["verdict"])


def page_simulator() -> None:
    st.title("Simulator")
    V.how_to_read("Ovdje sama složiš situaciju i vidiš kako XES odlučuje. Odabereš pitanje iz "
                "pilota i model, pa složiš kontekst: učitaš situaciju iz pilota (S0–S5, E2E), "
                "dohvatiš odlomke nekim načinom dohvata, ili ručno dodaš i makneš odlomke (možeš "
                "i urediti tekst, npr. podmetnuti krivi broj, pa je odlomak označen kao "
                "sintetički). Model uvijek odgovori (kao pilot-v2), a XES odluči hoće li odgovor "
                "prikazati. Ako je kontekst isti kao u pilotu, rezultat se odmah čita iz "
                "pilota; inače ga računa GPU posao koji pokrećeš gumbom. Validacijska i testna "
                "pitanja se ovdje ne nude.")
    V.glossary()
    goto = st.session_state.pop("_sim_goto", None)
    if goto:  # set before the widgets are drawn (a drawn widget's value cannot change)
        st.session_state["sim_q"], st.session_state["sim_model"] = (goto["question_id"],
                                                                    goto["model"])
        _set_ctx(goto["question_id"], goto["passages"])
        st.session_state["sim_origin"] = goto.get("label") or "ručno"
        st.session_state["sim_view"] = {"kind": "sim", "rid": goto["id"],
                                        "model": goto["model"], "qid": goto["question_id"]}
    try:
        ids = json.loads((D.ROOT / "data" / "splits" / "pilot.json").read_text())["questions"]
        qs, evs = D.questions(), D.evidence()
        C.xes_models()
    except (FileNotFoundError, D.MissingFile) as e:
        V.missing(str(e))
        return
    c1, c2 = st.columns([3, 1])
    qid = c1.selectbox("Pitanje (pilot, train)", ids, key="sim_q",
                       format_func=lambda i: f"{i.split(':')[-1]} · "
                       + " ".join(qs[i]["question"].split())[:110])
    model = c2.selectbox("Model koji odgovara", D.MODELS, format_func=D.MODEL_NAME.get,
                         key="sim_model")
    q, ev = qs[qid], evs.get(qid, {})
    with st.expander("Pitanje, službeni odgovor i ključne činjenice"):
        st.markdown(f"**Datum pitanja:** {q['as_of_date']}")
        st.text(q["question"])
        st.markdown("**Službeni odgovor**")
        st.text(q.get("answer") or "")
        for a in q.get("answer_amendments") or []:
            st.markdown(f"**Izmjena ({a.get('date')})**")
            st.text(a.get("text") or "")
        for f in ev.get("key_facts") or []:
            st.markdown(f"- {f['cinjenica']} ({f.get('corpus_support', '')})")
    worker_box(model)
    st.divider()
    context_builder(qid, q, ev)
    st.divider()
    ctx = _ctx(qid)
    if st.button("▶ Pokreni", type="primary", key="sim_run"):
        rec, sid = _existing(model, qid, ctx)
        if rec:
            st.session_state["sim_view"] = {"kind": "pilot", "sid": sid, "model": model,
                                            "qid": qid}
        else:
            rid = C.submit(model, qid, q["as_of_date"], ctx,
                           st.session_state.get("sim_origin", ""))
            st.session_state["sim_view"] = {"kind": "sim", "rid": rid, "model": model,
                                            "qid": qid}
    view = st.session_state.get("sim_view")
    if view and view["qid"] == qid and view["model"] == model:
        if view["kind"] == "pilot":
            rec, _ = _existing(model, qid, ctx)
            if rec:
                show_result(model, qid, q, ev, rec, ctx,
                            f"Isti kontekst postoji u pilotu ({view['sid']}): rezultat je "
                            "pročitan iz pilota, bez GPU-a.")
        else:
            result_panel(view["rid"], model, qid, q, ev)
    history_panel()


@st.fragment(run_every=3)
def _poll(rid: str, model: str) -> None:
    s = C.status(rid, model)
    if s in ("done", "error"):
        st.rerun()
    w = C.worker_state(model).get("state")
    msg = {"queued": "Zahtjev čeka u redu.", "running": "GPU računa odgovor i signale..."}
    st.info(f"{msg.get(s, s)} (zahtjev `{rid}`; GPU posao: {w}). "
            + ("Pokreni GPU posao gore." if w in ("none", "stopped") else ""))


def result_panel(rid: str, model: str, qid: str, q: dict, ev: dict) -> None:
    s = C.status(rid, model)
    if s == "error":
        st.error("Računanje nije uspjelo: " + (C.error(rid) or {}).get("error", "?"))
        return
    if s != "done":
        _poll(rid, model)
        return
    rec, req = C.result(rid, model)
    if not rec:
        st.error("Rezultat nedostaje.")
        return
    done = json.loads((C.OUT / rid / "done.json").read_text())
    show_result(model, qid, q, ev, rec, req["passages"],
                f"Simulacija `{rid}` ({req.get('label') or 'ručno'}), {done['seconds']} s na GPU-u.")


def history_panel() -> None:
    h = C.history()
    if not h:
        return
    with st.expander(f"Prethodne simulacije ({len(h)})"):
        df = pd.DataFrame([{"id": r["id"], "Pitanje": r["question_id"],
                            "Model": D.MODEL_NAME.get(r["model"], r["model"]),
                            "Početak": r.get("label"), "Odlomaka": len(r["passages"]),
                            "Stanje": C.status(r["id"], r["model"])} for r in h])
        st.dataframe(df, hide_index=True, width="stretch")
        rid = st.selectbox("Otvori", [r["id"] for r in h], key="sim_hist")
        if st.button("Prikaži", key="sim_hist_btn"):
            st.session_state["_sim_goto"] = next(x for x in h if x["id"] == rid)
            st.rerun()

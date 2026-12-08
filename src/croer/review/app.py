"""Streamlit UI for reviewing evidence annotations (key facts and gold passages). Started by
`python -m croer.review <draft.jsonl>` (see croer/review/__main__.py and docs/review_app.md),
which passes the configuration in CROER_REVIEW_CONFIG and an access token in CROER_REVIEW_TOKEN.

Every widget writes through a callback straight into the decisions file (DecisionStore); each
run re-reads that file, so closing and reopening the app shows exactly what was saved.
UI text is Croatian (the annotator's language); code and comments are English.
"""

from __future__ import annotations

import hmac
import html
import json
import os
import subprocess
import threading
from pathlib import Path

import streamlit as st

from croer.review.store import (
    RELEVANT,
    DecisionStore,
    PassageSearch,
    load_jsonl,
    now,
    problems,
    sort_candidates,
    status,
    valid_answer,
)

CFG = json.loads(os.environ.get("CROER_REVIEW_CONFIG", "{}"))
SUPPORT_LABEL = {"potpuna": "potpuna", "djelomicna": "djelomična", "nema": "nema", None: "?"}
DECISION_LABEL = {"correct": "Točno", "drop": "Izbaci", "fix": "Ispravi"}
LABEL_DECISION = {v: k for k, v in DECISION_LABEL.items()}
ICON = {"not_started": "⚪", "in_progress": "🟡", "done": "✅"}
STATUS_HR = {"not_started": "nije početo", "in_progress": "u tijeku", "done": "gotovo"}
SHORT_TEXT = 450

st.set_page_config(page_title="Pregled anotacija", page_icon="📝", layout="wide")


# ---------------------------------------------------------------- access and data

def check_token() -> None:
    expected = os.environ.get("CROER_REVIEW_TOKEN")
    if not expected:
        return
    if st.session_state.get("_auth"):
        return
    given = str(st.query_params.get("token", "") or st.session_state.get("_token_input", ""))
    if given and hmac.compare_digest(given.strip(), expected):
        st.session_state["_auth"] = True
        st.query_params["token"] = given.strip()
        return
    st.error("Pristup nije dopušten: adresa nema ispravan token (npr. otvorena je iz kartice "
             "„Ports“ bez dijela ?token=...).")
    st.text_input("Zalijepi token iz terminala (redak „Token:“)", key="_token_input",
                  type="password")
    st.stop()


@st.cache_resource(show_spinner="Učitavam podatke…")
def load_data(input_path: str, eval_path: str, corpus_path: str, notes_path: str | None):
    drafts = load_jsonl(Path(input_path))
    qids = [d["question_id"] for d in drafts]
    want = set(qids)
    questions = {q["question_id"]: q for q in load_jsonl(Path(eval_path))
                 if q["question_id"] in want}
    corpus = load_jsonl(Path(corpus_path))
    notes = {}
    if notes_path and Path(notes_path).exists():
        notes = json.loads(Path(notes_path).read_text(encoding="utf-8")).get("natural_cases", {})
    docs = {}
    for p in corpus:
        docs.setdefault(p["doc_id"], {"call": p.get("call"), "valid_from": p.get("valid_from"),
                                      "valid_to": p.get("valid_to")})
    return {"drafts": {d["question_id"]: d for d in drafts}, "order": qids, "docs": docs,
            "questions": questions, "passages": {p["passage_id"]: p for p in corpus},
            "search": PassageSearch(corpus), "notes": notes}


@st.cache_resource
def git_state() -> dict:
    return {"lock": threading.Lock(), "last": None}


def git_commit_push(path: Path, message: str) -> None:
    """Commit only the decisions file and push, in a background thread (rule: annotations are
    committed and pushed immediately). The result is shown in the sidebar on the next run."""
    gs = git_state()

    def run():
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        repo = path.resolve().parent
        steps = [["git", "add", "--", str(path)],
                 ["git", "commit", "-q", "-m", message, "--", str(path)],
                 ["git", "push", "-q"]]
        with gs["lock"]:
            msg = "ok"
            for cmd in steps:
                r = subprocess.run(cmd, check=False, cwd=repo, env=env, capture_output=True,
                                   text=True, timeout=120)
                out = (r.stdout + r.stderr).strip()
                if r.returncode and not (cmd[1] == "commit" and "nothing" in out):
                    msg = f"{cmd[1]} nije uspio: {out[-300:]}"
                    break
            gs["last"] = {"time": now(), "message": message, "result": msg}

    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- callbacks

def store() -> DecisionStore:
    d = load_data(CFG["input"], CFG["eval"], CFG["corpus"], CFG.get("notes"))
    return DecisionStore(Path(CFG["decisions"]), CFG["annotator"], Path(CFG["input"]),
                         d["order"])


def draft_of(qid: str) -> dict:
    return load_data(CFG["input"], CFG["eval"], CFG["corpus"], CFG.get("notes"))["drafts"][qid]


def cb_fact(qid: str, i: int, key: str) -> None:
    label = st.session_state.get(key)
    if label is None:
        # a click on the already selected button deselects it in st.segmented_control; ignore
        # it (the next run shows the saved decision again). Clearing is the separate button.
        return
    f = (draft_of(qid).get("key_facts") or [])[i]

    def fn(r):
        cur = r["facts"].get(str(i), {})
        r["facts"][str(i)] = {"draft_text": f.get("cinjenica", ""),
                              "decision": LABEL_DECISION.get(label),
                              "text": cur.get("text") or f.get("cinjenica", "")}
    store().update(qid, draft_of(qid), fn)


def cb_fact_clear(qid: str, i: int) -> None:
    def fn(r):
        if str(i) in r["facts"]:
            r["facts"][str(i)]["decision"] = None
    store().update(qid, draft_of(qid), fn)


def cb_fact_text(qid: str, i: int, key: str) -> None:
    def fn(r):
        r["facts"].setdefault(str(i), {"decision": "fix"})["text"] = st.session_state.get(key)
    store().update(qid, draft_of(qid), fn)


def cb_evidence(qid: str, pid: str, source: str, key: str) -> None:
    on = bool(st.session_state.get(key))

    def fn(r):
        if on:
            r["evidence"].setdefault(pid, source)
        else:
            r["evidence"].pop(pid, None)
    store().update(qid, draft_of(qid), fn)


def cb_field(qid: str, name: str, key: str) -> None:
    store().update(qid, draft_of(qid), lambda r: r.update({name: st.session_state.get(key)}))


def cb_done(qid: str) -> None:
    s = store()
    probs = s.mark_done(qid, draft_of(qid))
    if probs:
        st.session_state["_flash"] = probs
        return
    st.session_state["_flash"] = None
    if CFG.get("git", True):
        git_commit_push(s.path, f"Review decisions ({CFG['annotator']}): {qid} done")
    recs = s.load()
    order = s.order
    i = order.index(qid)
    nxt = [q for q in order[i + 1:] + order[:i] if status(recs.get(q)) != "done"]
    if nxt:
        st.session_state["nav"] = nxt[0]


def cb_git_now() -> None:
    git_commit_push(store().path, f"Review decisions ({CFG['annotator']}): save")


# ---------------------------------------------------------------- rendering helpers

def bind(key: str, value) -> str:
    """Widgets show the saved value: set their state from the record before they are drawn."""
    st.session_state[key] = value
    return key


def text_block(text: str, color: str | None = None) -> None:
    t = html.escape(text or "").replace("\n", "<br>")
    style = f"color:{color};" if color else ""
    if len(text or "") <= SHORT_TEXT:
        st.markdown(f"<div style='{style}font-size:0.92em'>{t}</div>", unsafe_allow_html=True)
        return
    head = html.escape(" ".join((text or "")[:SHORT_TEXT].split()))
    st.markdown(f"<details style='{style}font-size:0.92em'><summary>{head}… "
                f"<i>(prikaži cijeli tekst)</i></summary>{t}</details>", unsafe_allow_html=True)


def version_line(p: dict) -> str:
    ver = p.get("version_id") or "?"
    rng = f"{p.get('valid_from') or '?'} – {p.get('valid_to') or 'danas'}"
    out = f"verzija `{ver}` (vrijedi {rng})"
    if p.get("reconstructed_from_markup"):
        conf = p.get("reconstruction_confidence")
        out += " · ⚠️ **rekonstruirano**" + (f" ({conf})" if conf else "")
    return out


def passage(qid: str, rec: dict, p: dict, source: str, prefix: str, c: dict | None = None,
            extra: str = "") -> None:
    pid = p["passage_id"]
    key = bind(f"ev|{prefix}|{qid}|{pid}", pid in (rec.get("evidence") or {}))
    left, right = st.columns([1, 11])
    left.checkbox("dokaz", key=key, on_change=cb_evidence, args=(qid, pid, source, key))
    with right:
        tags = []
        if c is not None:
            tags.append(f"model: **{SUPPORT_LABEL.get(c.get('support'), '?')}**")
            if "support_superseded" in c:
                tags.append(f"prema zamijenjenom odgovoru: "
                            f"{SUPPORT_LABEL.get(c['support_superseded'], '?')}")
            tags.append(f"BM25 #{c.get('rank_bm25') or '–'} · BGE-M3 #{c.get('rank_dense') or '–'}")
        if extra:
            tags.append(extra)
        sec = " > ".join((p.get("section") or [])[-2:]) or "–"
        st.markdown(" · ".join(tags) + f"  \n`{pid}` · str. {p.get('page') or '–'} · {sec} · "
                    + version_line(p))
        if c is not None and c.get("rationale"):
            st.caption(f"Obrazloženje modela: {c['rationale']}")
        text_block(p["text"])
    st.divider()


# ---------------------------------------------------------------- page

def sidebar(data: dict, recs: dict) -> str:
    order = data["order"]
    st.sidebar.title("Pregled anotacija")
    st.sidebar.caption(f"Anotator: **{CFG['annotator']}**  \nUlaz: `{Path(CFG['input']).name}`"
                       f"  \nOdluke: `{Path(CFG['decisions']).name}`")
    counts = {s: sum(status(recs.get(q)) == s for q in order) for s in ICON}
    st.sidebar.progress(counts["done"] / max(len(order), 1),
                        text=f"Gotovo {counts['done']}/{len(order)} · u tijeku "
                             f"{counts['in_progress']} · nije početo {counts['not_started']}")
    if "nav" not in st.session_state:
        q = st.query_params.get("q")
        st.session_state["nav"] = q if q in order else next(
            (x for x in order if status(recs.get(x)) != "done"), order[0])

    def fmt(qid: str) -> str:
        q = data["questions"].get(qid, {})
        txt = " ".join((q.get("question") or "").replace("Poštovani,", "").split())
        n = order.index(qid) + 1
        return f"{ICON[status(recs.get(qid))]} {n}. {q.get('item_no', qid)} · {txt[:38]}…"

    qid = st.sidebar.radio("Pitanja", order, key="nav", format_func=fmt)
    st.query_params["q"] = qid
    st.sidebar.divider()
    if CFG.get("git", True):
        st.sidebar.button("Commit i push odluka sada", on_click=cb_git_now,
                          help="Odluke se spremaju u datoteku nakon svake promjene; commit i "
                               "push rade se automatski na „Gotovo“, a ovim gumbom odmah.")
        last = git_state()["last"]
        if last:
            (st.sidebar.success if last["result"] == "ok" else st.sidebar.error)(
                f"git {last['time'][11:19]}: {last['result']}")
    else:
        st.sidebar.caption("git isključen (--no-git)")
    return qid


def question_header(data: dict, qid: str, rec: dict | None, n: int) -> dict:
    q = data["questions"][qid]
    st.header(f"{n}. {q.get('item_no', qid)} · {q.get('category_name', '')}")
    st.caption(f"`{qid}` · datum odgovora {q.get('as_of_date')} · tema `{q.get('topic_id')}` · "
               f"status: **{STATUS_HR[status(rec)]}**")
    if q.get("withdrawn"):
        st.error(f"Odgovor je POVUČEN ({q.get('withdrawn_date') or 'datum nepoznat'}).")
    note = data["notes"].get(qid)
    if note:
        st.info(f"**Prirodni slučaj:** {note}")
    valid = q.get("valid_doc_ids") or []
    vers = sorted({data["passages"][p]["version_id"] for p in data["passages"]
                   if data["passages"][p]["doc_id"] in set(valid)} - {None})
    st.markdown(f"**Verzija dokumentacije:** `{q.get('valid_version_status')}` · verzije u "
                f"valid_doc_ids: " + ", ".join(f"`{v}`" for v in vers))
    if any("reconstructed" in v for v in vers):
        st.caption("`rekonstruirano` = tekst prije 2. izmjene vraćen iz oznaka izmjena "
                   "(precrtano/žuto) u dokumentima 2. izmjene.")
    with st.expander(f"Dokumenti koji vrijede za ovo pitanje ({len(valid)})"):
        st.write(", ".join(f"`{d}`" for d in valid))
    am = q.get("answer_amendments") or []
    if am and am[-1].get("date"):
        date = am[-1]["date"]
        on_date = {d for d, m in data["docs"].items() if m["call"] == q.get("call")
                   and m["valid_from"] and m["valid_from"] <= date
                   and (not m["valid_to"] or date < m["valid_to"])}
        new = sorted(on_date - set(valid))
        if new:
            st.warning(f"Važeći odgovor (izmjena od {date}) dan je kad su vrijedili i dokumenti "
                       f"kojih nema u valid_doc_ids (datum za valid_doc_ids: "
                       f"{q.get('as_of_date')}): " + ", ".join(f"`{d}`" for d in new)
                       + ". Kandidati i pretraga su samo iz valid_doc_ids; ako je dokaz u "
                         "novijoj verziji, zapiši to u napomenu.")
    if "prijavni" in (q.get("doc_refs") or []):
        st.warning("Odgovor upućuje na Prijavni obrazac (eNPOO), koji nije dokument u korpusu.")
    if q.get("external_refs"):
        st.warning("Odgovor upućuje na vanjske propise (nisu u korpusu ovog poziva): "
                   + "; ".join(map(str, q["external_refs"])))
    st.subheader("Pitanje")
    text_block(q.get("question", ""))
    st.subheader("Službeni odgovor")
    if am:
        last = am[-1]
        st.success(f"**Važeći odgovor** (izmjena {last.get('item_no')}, "
                   f"{last.get('date') or '?'}):\n\n" + " ".join(valid_answer(q).split()))
        st.markdown("<span style='color:gray'>Zamijenjeni odgovor "
                    f"({q.get('answer_date') or q.get('as_of_date')}):</span>", unsafe_allow_html=True)
        text_block(q.get("answer", ""), color="gray")
        for a in am[:-1]:
            st.markdown(f"<span style='color:gray'>Zamijenjena izmjena {a.get('item_no')} "
                        f"({a.get('date') or '?'}):</span>", unsafe_allow_html=True)
            text_block(a.get("text", ""), color="gray")
    else:
        st.markdown("> " + " ".join((q.get("answer") or "").split()))
    return q


def facts_section(qid: str, draft: dict, rec: dict) -> None:
    st.subheader("Ključne činjenice")
    facts = draft.get("key_facts") or []
    if not facts:
        st.info("Model nije vratio činjenice; upiši ih u „Nedostaje činjenica“.")
    for i, f in enumerate(facts):
        d = (rec.get("facts") or {}).get(str(i), {})
        a, b, c = st.columns([7, 4, 1])
        a.markdown(f"**{i + 1}.** ({f.get('vrsta', '?')}) {f.get('cinjenica', '')}")
        key = bind(f"fact|{qid}|{i}", DECISION_LABEL.get(d.get("decision")))
        b.segmented_control(f"Odluka {i + 1}", list(DECISION_LABEL.values()), key=key,
                            on_change=cb_fact, args=(qid, i, key),
                            label_visibility="collapsed")
        if d.get("decision"):
            c.button("↺", key=f"factclear|{qid}|{i}", on_click=cb_fact_clear, args=(qid, i),
                     help="Poništi odluku za ovu činjenicu")
        if d.get("decision") == "fix":
            tkey = bind(f"factfix|{qid}|{i}", d.get("text") or f.get("cinjenica", ""))
            st.text_input(f"Ispravak činjenice {i + 1}", key=tkey, on_change=cb_fact_text,
                          args=(qid, i, tkey))
    old = draft.get("key_facts_superseded")
    if old:
        st.markdown("<span style='color:gray'><b>Iz zamijenjenog odgovora</b> (samo za "
                    "usporedbu, ne ocjenjuje se):</span>", unsafe_allow_html=True)
        for f in old:
            st.markdown(f"<span style='color:gray'>– ({html.escape(f.get('vrsta', '?'))}) "
                        f"{html.escape(f.get('cinjenica', ''))}</span>", unsafe_allow_html=True)
    mkey = bind(f"missing|{qid}", rec.get("missing_facts", ""))
    st.text_area("Nedostaje činjenica", key=mkey, on_change=cb_field,
                 args=(qid, "missing_facts", mkey), height=80,
                 help="Jedna činjenica po retku. Vrsta se može navesti na početku, npr. "
                      "„rok: 30. 6. 2022.“ (rok, iznos, da_ne, uvjet, dokument, ostalo). "
                      "Sprema se kad klikneš izvan polja.")


def evidence_section(data: dict, qid: str, q: dict, draft: dict, rec: dict) -> None:
    P = data["passages"]
    ev = rec.get("evidence") or {}
    st.subheader("Dokazni odlomci")
    if ev:
        st.caption("Označeni dokazi: " + ", ".join(f"`{p}` ({s})" for p, s in ev.items()))
    cands = [c for c in sort_candidates(draft.get("candidates") or []) if c["passage_id"] in P]
    top = [c for c in cands if c.get("support") in RELEVANT]
    rest = [c for c in cands if c.get("support") not in RELEVANT]
    if not top:
        st.info("Model nije našao dokaz među kandidatima. Pogledaj ostale kandidate, prijedloge "
                "po tekstu odgovora ili pretragu.")
    for c in top:
        passage(qid, rec, P[c["passage_id"]], "candidate", "top", c)
    with st.expander(f"Ostali kandidati ({len(rest)})"):
        for c in rest:
            passage(qid, rec, P[c["passage_id"]], "other_candidate", "rest", c)
    valid = set(q.get("valid_doc_ids") or [])
    cand_ids = {c["passage_id"] for c in cands}
    with st.expander("Prijedlozi po tekstu službenog odgovora (BM25; model ih nije ocijenio)"):
        st.caption("Odlomci koji leksički najviše nalikuju važećem odgovoru, a nisu među "
                   "kandidatima (dohvat ih nije našao preko pitanja).")
        hits = data["search"].search(valid_answer(q), valid, k=5, exclude=cand_ids)
        for p, sc in hits:
            passage(qid, rec, p, "answer_match", "ans", extra=f"BM25 po odgovoru {sc:.1f}")
        if not hits:
            st.write("Nema prijedloga.")
    with st.expander("Pretraga (BM25) u dokumentima koji vrijede za ovo pitanje"):
        query = st.text_input("Upit", key=f"search|{qid}")
        if query.strip():
            hits = data["search"].search(query, valid, k=10)
            for p, sc in hits:
                c = next((x for x in cands if x["passage_id"] == p["passage_id"]), None)
                passage(qid, rec, p, "search", "srch", c,
                        extra=f"BM25 {sc:.1f}" + ("" if c else " · nije kandidat"))
            if not hits:
                st.write("Nema rezultata.")
    # ticked passages that are in none of the lists above (e.g. from an earlier search)
    shown = cand_ids | {p["passage_id"] for p, _ in
                        data["search"].search(valid_answer(q), valid, k=5, exclude=cand_ids)}
    orphan = [p for p in ev if p not in shown and p in P]
    if orphan:
        st.markdown("**Označeni dokazi izvan gornjih popisa** (npr. iz ranije pretrage):")
        for pid in orphan:
            passage(qid, rec, P[pid], ev[pid], "orph")


def finish_section(qid: str, draft: dict, rec: dict) -> None:
    st.subheader("Završetak")
    nkey = bind(f"noev|{qid}", bool(rec.get("no_evidence")))
    st.checkbox("Nijedan odlomak ne sadrži odgovor", key=nkey, on_change=cb_field,
                args=(qid, "no_evidence", nkey))
    tkey = bind(f"note|{qid}", rec.get("note", ""))
    st.text_area("Napomena", key=tkey, on_change=cb_field, args=(qid, "note", tkey), height=90)
    probs = problems(rec, draft)
    flash = st.session_state.pop("_flash", None)
    if probs:
        st.warning("Prije „Gotovo“:\n\n" + "\n".join(f"- {p}" for p in probs))
    elif flash:
        st.warning("\n".join(f"- {p}" for p in flash))
    st.button("Gotovo → sljedeće", type="primary", disabled=bool(probs), on_click=cb_done,
              args=(qid,))
    if rec.get("updated_at"):
        st.caption(f"Spremljeno {rec['updated_at']} ({rec.get('verified_by')}) u "
                   f"`{CFG['decisions']}`")


def main() -> None:
    if not CFG:
        st.error("Pokreni s: python -m croer.review <ulazna datoteka>")
        st.stop()
    check_token()
    data = load_data(CFG["input"], CFG["eval"], CFG["corpus"], CFG.get("notes"))
    s = store()
    recs = s.load()
    qid = sidebar(data, recs)
    rec = recs.get(qid) or {}
    draft = data["drafts"][qid]
    q = question_header(data, qid, recs.get(qid), data["order"].index(qid) + 1)
    facts_section(qid, draft, rec)
    evidence_section(data, qid, q, draft, rec)
    finish_section(qid, draft, rec)


main()

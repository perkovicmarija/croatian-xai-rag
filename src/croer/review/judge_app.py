"""Streamlit UI for the manual check of the LLM answer judge (plan §8). Started by
`python -m croer.review --judge data/annotations/judge_check_sample.jsonl`.

Blind by design: the sample file holds only the question, the official answer (with amendments),
the key facts and the system answer. The model, the scenario and the judge's verdict are not in
it, so nothing here can show them. Every change is saved at once to the ratings file (one record
per item); "Gotovo" commits and pushes it. UI text is Croatian, code and comments English.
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

from croer.review.store import load_jsonl, now

CFG = json.loads(os.environ.get("CROER_REVIEW_CONFIG", "{}"))
FACT = {"covered": "Pokrivena", "partial": "Djelomično", "missing": "Nedostaje",
        "contradicted": "Proturječna"}
FACT_R = {v: k for k, v in FACT.items()}
OVERALL = {"correct": "1", "partial": "0,5", "incorrect": "0"}
OVERALL_R = {v: k for k, v in OVERALL.items()}
ICON = {"not_started": "⚪", "in_progress": "🟡", "done": "✅"}
APP_VERSION = "judge-check-v2"

# The judge's rules (croer.evaluation.judge, answer-judge-v2), shown to the rater, plus Marija's
# clarifications for points the judge prompt leaves open (8 Dec 2026).
RULES = """**Pravila (ista kao za suca, `answer-judge-v2`)**
- Usporedi odgovor sustava sa službenim odgovorom. Ako je službeni odgovor kasnije izmijenjen,
  vrijedi zadnja izmjena.
- Za svaku ključnu činjenicu: **pokrivena** (odgovor je sadrži ili iz njega jasno slijedi),
  **nedostaje** (ne spominje je) ili **proturječna** (tvrdi suprotno ili navodi drugi rok, iznos
  ili uvjet).
- **Krive tvrdnje**: tvrdnje iz odgovora koje proturječe službenom odgovoru ili navode krivi rok,
  iznos, uvjet ili pravilo. Ne računaju se tvrdnje koje službeni odgovor samo ne spominje, a nisu
  u suprotnosti s njim.

**Pojašnjenja (gdje pravila suca nisu jasna)**
- pokrivena = kaže isto, može drugim riječima;
- **djelomično** = dio činjenice ili bez važnog uvjeta (sudac nema tu razinu);
- proturječna = tvrdi suprotno;
- točan dodatni detalj koji piše u dokumentima (npr. „11:00”) **nije** proturječje;
- **ukupno 1** = sve činjenice pokrivene i ništa krivo; **0,5** = dio pokriven i ništa
  proturječno; **0** = ništa pokriveno ili ima proturječja.

Prikazane su samo ključne činjenice koje imaju dokaz u dokumentima."""

# Round 2 (Marija, 9 Dec 2026): the same conditions as the judges. The judge's rules verbatim
# (answer-judge-v2), no clarifications, three fact levels, the judge's overall scale, no
# passages; only the facts with corpus support are shown, since only those are compared.
ROUND = int(CFG.get("round", 1) or 1)
RULES_V2 = """**Pravila suca (doslovno, `answer-judge-v2`)**

Zadatak: usporedi odgovor sustava sa službenim odgovorom.
- Za svaku ključnu činjenicu odredi status: "pokrivena" (odgovor je sadrži ili iz njega jasno
  slijedi), "nedostaje" (odgovor je ne spominje) ili "proturjecna" (odgovor tvrdi suprotno ili
  navodi drugi rok, iznos ili uvjet).
- Ukupna ocjena: "tocno" (sve bitne činjenice pokrivene, ništa proturječno), "djelomicno" (dio
  pokriven, ništa bitno proturječno) ili "netocno" (bitna činjenica proturječna ili odgovor
  promašuje pitanje).
- "krive_tvrdnje": popis tvrdnji iz odgovora sustava koje su netočne, tj. proturječe službenom
  odgovoru ili navode rok, iznos, uvjet ili pravilo koje nije točno (kratki citat ili sažetak
  svake). Tvrdnje koje su točne ili ih službeni odgovor samo ne spominje, a nisu u suprotnosti s
  njim, ne navodi. Prazan popis ako nema netočnih tvrdnji.

Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.

(Prikazane su samo ključne činjenice koje imaju dokaz u dokumentima.)"""
# Round 3 (Marija, 9 Dec 2026): the independent sample, rated alone (no proposals), with the v3
# judge rules (croer.evaluation.judge.TEMPLATE_V3) and the round-2 display.
RULES_V3 = RULES_V2.replace(
    "Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.",
    "- Dodatni detalj koji službeni odgovor ne spominje nije kriva tvrdnja ni proturječje ako on\n"
    "  i službeni odgovor mogu oba biti istiniti (npr. „do obustave Poziva” i „poziv se zatvara\n"
    "  iscrpljenjem sredstava”). Kriva tvrdnja i proturječje su samo tvrdnje koje ne mogu biti\n"
    "  istinite ako je službeni odgovor istinit (npr. „ISO je prihvatljiv” kad službeni odgovor\n"
    "  kaže da nije, ili drugi rok).\n\n"
    "Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.").replace(
    "`answer-judge-v2`", "`answer-judge-v3`")
if ROUND >= 2:
    FACT = {"covered": "Pokrivena", "missing": "Nedostaje", "contradicted": "Proturječna"}
    FACT_R = {v: k for k, v in FACT.items()}
    OVERALL = {"correct": "Točno", "partial": "Djelomično", "incorrect": "Netočno"}
    OVERALL_R = {v: k for k, v in OVERALL.items()}
    RULES = RULES_V3 if ROUND >= 3 else RULES_V2

st.set_page_config(page_title="Provjera suca", page_icon="⚖️", layout="wide")


def check_token() -> None:
    expected = os.environ.get("CROER_REVIEW_TOKEN")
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


@st.cache_resource
def items(path: str) -> list[dict]:
    return load_jsonl(Path(path))


def ratings_path() -> Path:
    return Path(CFG["decisions"])


def load_ratings() -> dict[str, dict]:
    p = ratings_path()
    return {r["item_id"]: r for r in load_jsonl(p)} if p.exists() else {}


def save(recs: dict[str, dict]) -> None:
    order = {it["item_id"]: i for i, it in enumerate(items(CFG["input"]))}
    p = ratings_path()
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                           for r in sorted(recs.values(), key=lambda r: order.get(r["item_id"],
                                                                                  10**6))),
                   encoding="utf-8")
    os.replace(tmp, p)


def problems(rec: dict | None, it: dict) -> list[str]:
    rec = rec or {}
    out = [f"Činjenica {f['br']}: odaberi ocjenu." for f in it["key_facts"]
           if f.get("corpus_support", "supported") == "supported"
           and (rec.get("facts") or {}).get(str(f["br"])) not in FACT]
    if rec.get("overall") not in OVERALL:
        out.append("Odaberi ukupnu ocjenu.")
    if rec.get("wrong_claims") is None:
        out.append("Upiši broj krivih tvrdnji (0 ako ih nema).")
    return out


def status(rec: dict | None) -> str:
    return "not_started" if not rec else rec.get("status", "in_progress")


# ------------------------------------------------------------------ proposals (8 Dec 2026)
# Optional suggested ratings in judge_check_proposals.csv (next to the sample). For an item that
# has no rating record yet the form is pre-filled from the proposal; edits stay in the session
# (a draft) and nothing is written until "Gotovo". The final record then also keeps the original
# proposal and the list of fields the rater changed. Items that already have a record ignore it.
PROP_FACT = {"pokrivena": "covered", "djelomično": "partial", "djelomicno": "partial",
             "nedostaje": "missing", "proturječna": "contradicted",
             "proturjecna": "contradicted"}
PROP_OVERALL = {"1": "correct", "1.0": "correct", "0.5": "partial", "0,5": "partial",
                "0": "incorrect", "0.0": "incorrect"}


@st.cache_resource
def proposals(path: str, mtime: float) -> tuple[dict[str, dict], list[str]]:
    """{item_id: proposal record}, problems. `item` is the app's item number or an item id."""
    import csv

    its = items(CFG["input"])
    ids = [x["item_id"] for x in its]
    out, issues = {}, []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for n, row in enumerate(csv.DictReader(fh), 2):
            key = (row.get("item") or "").strip()
            iid = ids[int(key) - 1] if key.isdigit() and 0 < int(key) <= len(ids) else key
            if iid not in ids:
                issues.append(f"redak {n}: nepoznata stavka {key!r}")
                continue
            it = its[ids.index(iid)]
            if (row.get("question_id") or "").strip() not in ("", it["question_id"]):
                issues.append(f"redak {n}: question_id ne odgovara stavci {key}")
                continue
            facts = {}
            for part in (row.get("facts") or "").split(";"):
                if "=" in part:
                    br, val = (x.strip() for x in part.split("=", 1))
                    if val.lower() in PROP_FACT:
                        facts[br] = PROP_FACT[val.lower()]
                    else:
                        issues.append(f"redak {n}: nepoznat status {val!r}")
            wc = (row.get("wrong_claims") or "").strip()
            out[iid] = {"facts": facts,
                        "overall": PROP_OVERALL.get((row.get("overall") or "").strip()),
                        "wrong_claims": int(wc) if wc.isdigit() else None,
                        "wrong_claims_text": "\n".join(
                            x.strip() for x in (row.get("wrong_claims_text") or "").split(" | ")
                            if x.strip()),
                        "note": (row.get("note") or "").strip()}
    return out, issues


def proposal_map() -> tuple[dict[str, dict], list[str]]:
    if ROUND >= 3:  # the independent round: never any proposals
        return {}, []
    path = Path(CFG.get("proposals") or Path(CFG["input"]).with_name(
        "judge_check_proposals.csv"))
    if not path.exists():
        return {}, []
    return proposals(str(path), path.stat().st_mtime)


def drafts() -> dict[str, dict]:
    return st.session_state.setdefault("_drafts", {})


def draft_for(iid: str, recs: dict) -> dict | None:
    """The session draft of an unrated item with a proposal (created on first view)."""
    if iid in recs:
        return None
    props, _ = proposal_map()
    if iid not in props:
        return None
    d = drafts()
    if iid not in d:
        p = props[iid]
        d[iid] = {"item_id": iid, "status": "in_progress", "facts": dict(p["facts"]),
                  "overall": p["overall"], "wrong_claims": p["wrong_claims"],
                  "wrong_claims_text": p["wrong_claims_text"], "note": p["note"],
                  "started_at": now(), "_proposal": json.loads(json.dumps(p))}
    return d[iid]


def update(iid: str, fn) -> None:
    recs = load_ratings()
    draft = draft_for(iid, recs)
    if draft is not None:  # proposal draft: stays in the session until "Gotovo"
        fn(draft)
        return
    it = next(x for x in items(CFG["input"]) if x["item_id"] == iid)
    rec = recs.get(iid) or {"item_id": iid, "status": "in_progress", "facts": {},
                            "overall": None, "wrong_claims": None, "wrong_claims_text": "",
                            "note": "", "started_at": now()}
    fn(rec)
    rec.update(rater=CFG["annotator"], updated_at=now(), app_version=APP_VERSION)
    if rec["status"] == "done" and problems(rec, it):
        rec["status"] = "in_progress"
    recs[iid] = rec
    save(recs)


@st.cache_resource
def git_state() -> dict:
    return {"lock": threading.Lock(), "last": None}


def git_commit_push(message: str) -> None:
    gs, path = git_state(), ratings_path()

    def run():
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        with gs["lock"]:
            msg = "ok"
            for cmd in (["git", "add", "--", str(path)],
                        ["git", "commit", "-q", "-m", message, "--", str(path)],
                        ["git", "push", "-q"]):
                r = subprocess.run(cmd, check=False, cwd=path.resolve().parent, env=env,
                                   capture_output=True, text=True, timeout=120)
                out = (r.stdout + r.stderr).strip()
                if r.returncode and not (cmd[1] == "commit" and "nothing" in out):
                    msg = f"{cmd[1]} nije uspio: {out[-300:]}"
                    break
            gs["last"] = {"time": now(), "result": msg}

    threading.Thread(target=run, daemon=True).start()


def bind(key: str, value):
    st.session_state[key] = value
    return key


def cb_fact(iid, br, key):
    label = st.session_state.get(key)
    if label is None:  # second click on the selected button: keep the rating
        return
    update(iid, lambda r: r["facts"].update({str(br): FACT_R[label]}))


def cb_overall(iid, key):
    label = st.session_state.get(key)
    if label is None:
        return
    update(iid, lambda r: r.update(overall=OVERALL_R[label]))


WRONG = ["0", "1", "2", "3", "4", "5+"]


def cb_wrong(iid, key):
    label = st.session_state.get(key)
    if label is None:
        return
    update(iid, lambda r: r.update(wrong_claims=5 if label == "5+" else int(label)))


def cb_field(iid, name, key):
    update(iid, lambda r: r.update({name: st.session_state.get(key)}))


def cb_done(iid):
    it = next(x for x in items(CFG["input"]) if x["item_id"] == iid)
    recs = load_ratings()
    draft = draft_for(iid, recs)
    probs = problems(draft if draft is not None else recs.get(iid), it)
    if probs:
        return
    if draft is not None:  # first write of a proposal-based rating: final + proposal kept apart
        prop = draft.pop("_proposal")
        rec = {k: v for k, v in draft.items()}
        changed = [k for k in ("overall", "wrong_claims", "wrong_claims_text", "note")
                   if rec.get(k) != prop.get(k)]
        changed += [f"fact {br}" for br in sorted(set(rec["facts"]) | set(prop["facts"]),
                                                  key=lambda x: int(x) if x.isdigit() else 0)
                    if rec["facts"].get(br) != prop["facts"].get(br)]
        rec.update(status="done", done_at=now(), rater=CFG["annotator"], updated_at=now(),
                   app_version=APP_VERSION, proposal=prop, changed_from_proposal=changed)
        recs[iid] = rec
        save(recs)
        drafts().pop(iid, None)
    else:
        update(iid, lambda r: r.update(status="done", done_at=now()))
    if CFG.get("git", True):
        git_commit_push(f"Judge check ratings ({CFG['annotator']}"
                        + (f", round {CFG['round']})" if CFG.get("round", 1) > 1 else ")"))
    recs = load_ratings()
    ids = [x["item_id"] for x in items(CFG["input"])]
    i = ids.index(iid)
    nxt = [x for x in ids[i + 1:] + ids[:i] if status(recs.get(x)) != "done"]
    if nxt:
        st.session_state["nav"] = nxt[0]


def text(t: str, color: str | None = None) -> None:
    style = f"color:{color};" if color else ""
    st.markdown(f"<div style='{style}'>{html.escape(t or '').replace(chr(10), '<br>')}</div>",
                unsafe_allow_html=True)


def main() -> None:
    if not CFG:
        st.error("Pokreni s: python -m croer.review --judge <uzorak>")
        st.stop()
    check_token()
    its = items(CFG["input"])
    recs = load_ratings()
    ids = [x["item_id"] for x in its]
    st.sidebar.title("Provjera suca" + (f" — {CFG['round']}. krug" if CFG.get("round", 1) > 1
                                        else ""))
    done = sum(status(recs.get(i)) == "done" for i in ids)
    st.sidebar.progress(done / len(ids), text=f"{done}/{len(ids)}")
    if "nav" not in st.session_state:
        st.session_state["nav"] = next((i for i in ids if status(recs.get(i)) != "done"), ids[0])
    iid = st.sidebar.radio("Odgovori", ids, key="nav",
                           format_func=lambda x: f"{ICON[status(recs.get(x))]} "
                                                 f"{ids.index(x) + 1}. "
                                                 f"{next(i for i in its if i['item_id'] == x)['question_id'].split(':')[1]}")
    last = git_state()["last"]
    if last:
        (st.sidebar.success if last["result"] == "ok" else st.sidebar.error)(
            f"git {last['time'][11:19]}: {last['result']}")
    it = next(x for x in its if x["item_id"] == iid)
    draft = draft_for(iid, recs)
    rec = recs.get(iid) or draft or {}
    _, prop_issues = proposal_map()
    if prop_issues:
        st.sidebar.warning("Prijedlozi: " + "; ".join(prop_issues[:5]))
    n = ids.index(iid) + 1
    st.progress(done / len(ids), text=f"Ocijenjeno {done}/{len(ids)}")
    with st.expander("Pravila ocjenjivanja", expanded=True):
        st.markdown(RULES)
    st.header(f"{n}. pitanje {it['question_id'].split(':')[1]}")
    st.caption("Model, scenarij i ocjene sudaca namjerno nisu prikazani.")
    if draft is not None:
        st.info("Obrazac je popunjen **prijedlogom ocjene**. Ništa nije spremljeno kao tvoja "
                "ocjena dok ne klikneš „Gotovo“; tada se uz tvoju ocjenu zasebno spremaju i "
                "prijedlog i polja koja si promijenila.")
    st.subheader(f"Pitanje (datum {it['as_of_date']})")
    text(it["question"])
    st.subheader("Službeni odgovor")
    am = it.get("answer_amendments") or []
    if am:
        st.success(f"**Važeći odgovor** (izmjena {am[-1].get('item_no')}, {am[-1].get('date')}):"
                   f"\n\n{' '.join(am[-1]['text'].split())}")
        st.markdown(f"<span style='color:gray'>Zamijenjeni odgovor ({it.get('answer_date')}):"
                    "</span>", unsafe_allow_html=True)
        text(it["official_answer"], "gray")
    else:
        text(it["official_answer"])
    st.subheader("Odgovor sustava")
    st.info(it["system_answer"])
    gold = it.get("gold_passages") or []
    if ROUND < 2:  # round 2: no passages, as for the judges
        with st.expander(f"Prikaži prave odlomke ({len(gold)})", expanded=False):
            if not gold:
                st.write("Za ovo pitanje u dokumentima nema dokaza.")
            for g in gold:
                st.markdown(f"`{g['passage_id']}` · str. {g.get('page') or '–'} · "
                            f"{' > '.join((g.get('section') or [])[-2:]) or '–'}")
                text(g["text"])
                st.divider()
    st.subheader("Ključne činjenice s dokazom u dokumentima")
    facts = [f for f in it["key_facts"] if f.get("corpus_support", "supported") == "supported"]
    if not facts:
        st.info("Ovo pitanje nema nijednu činjenicu s dokazom u dokumentima; ocijeni samo krive "
                "tvrdnje i ukupnu ocjenu.")
    for f in facts:
        a, b = st.columns([6, 6])
        a.markdown(f"**{f['br']}.** ({f.get('vrsta') or '?'}) {f['cinjenica']}")
        key = bind(f"jf|{iid}|{f['br']}", FACT.get((rec.get("facts") or {}).get(str(f["br"]))))
        b.segmented_control(f"Činjenica {f['br']}", list(FACT.values()), key=key,
                            on_change=cb_fact, args=(iid, f["br"], key),
                            label_visibility="collapsed")
    st.subheader("Ukupna ocjena")
    okey = bind(f"jo|{iid}", OVERALL.get(rec.get("overall")))
    st.segmented_control("Ukupna ocjena", list(OVERALL.values()), key=okey,
                         on_change=cb_overall, args=(iid, okey),
                         help="1 = sve činjenice pokrivene i ništa krivo; 0,5 = dio pokriven i "
                              "ništa proturječno; 0 = ništa ili ima proturječja.")
    st.markdown("**Broj krivih tvrdnji u odgovoru sustava** (proturječe službenom odgovoru ili "
                "navode krivi rok, iznos, uvjet ili pravilo; tvrdnje koje službeni odgovor samo "
                "ne spominje ne računaju se)")
    wc = rec.get("wrong_claims")
    wkey = bind(f"jw|{iid}", None if wc is None else ("5+" if wc >= 5 else str(wc)))
    st.segmented_control("Krive tvrdnje", WRONG, key=wkey, on_change=cb_wrong,
                         args=(iid, wkey), label_visibility="collapsed")
    tkey = bind(f"jt|{iid}", rec.get("wrong_claims_text", ""))
    st.text_area("Koje su to tvrdnje (kratko, po jedna u retku; nije obavezno)", key=tkey,
                 on_change=cb_field, args=(iid, "wrong_claims_text", tkey), height=70)
    nkey = bind(f"jn|{iid}", rec.get("note", ""))
    st.text_area("Napomena", key=nkey, on_change=cb_field, args=(iid, "note", nkey), height=70)
    probs = problems(rec, it)
    if probs:
        st.warning("Prije „Gotovo“:\n\n" + "\n".join(f"- {p}" for p in probs))
    st.button("Gotovo → sljedeće", type="primary", disabled=bool(probs), on_click=cb_done,
              args=(iid,))


main()

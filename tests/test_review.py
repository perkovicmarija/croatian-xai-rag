"""Review app: decisions store, final annotations, and (when Streamlit is installed, i.e. in the
review venv) the UI itself through Streamlit's AppTest."""

import json
from pathlib import Path

import pytest

from croer.review import finalize
from croer.review.store import (
    DecisionStore,
    PassageSearch,
    build_final,
    default_decisions_path,
    parse_missing,
    problems,
    sort_candidates,
    status,
    valid_answer,
)

APP = Path(__file__).resolve().parents[1] / "src" / "croer" / "review" / "app.py"


def _write(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8")
    return path


@pytest.fixture
def files(tmp_path):
    corpus = [
        {"passage_id": "d1#0", "doc_id": "d1", "version_id": "v1", "valid_from": "2022-01-01",
         "valid_to": None, "page": 1, "section": ["Rokovi"], "text": "Rok za prijavu je 30. 6."},
        {"passage_id": "d1#1", "doc_id": "d1", "version_id": "v1", "valid_from": "2022-01-01",
         "valid_to": None, "page": 2, "section": ["Troškovi"], "text": "Prihvatljivi troškovi."},
        {"passage_id": "d2#0", "doc_id": "d2", "version_id": "v0", "valid_from": "2021-01-01",
         "valid_to": "2022-01-01", "page": 1, "section": [], "text": "Stari rok je 1. 1."},
    ]
    questions = [
        {"question_id": "c:1", "item_no": "1", "question": "Koji je rok za prijavu?",
         "answer": "Rok je 1. 1.", "as_of_date": "2022-02-01", "category_name": "Rokovi",
         "topic_id": "t1", "valid_doc_ids": ["d1"], "valid_version_status": "exact",
         "answer_amendments": [{"item_no": "1.1", "text": "Rok je 30. 6.",
                                "date": "2022-03-01"}], "doc_refs": [], "external_refs": []},
        {"question_id": "c:2", "item_no": "2", "question": "Što je prihvatljivo?",
         "answer": "Prihvatljivi troškovi.", "as_of_date": "2022-02-01", "category_name": "T",
         "topic_id": "t2", "valid_doc_ids": ["d1"], "valid_version_status": "exact",
         "answer_amendments": [], "doc_refs": ["prijavni"], "external_refs": []},
    ]
    drafts = [
        {"question_id": "c:1", "key_facts": [{"vrsta": "rok", "cinjenica": "Rok je 30. 6."},
                                             {"vrsta": "ostalo", "cinjenica": "Pointer."}],
         "key_facts_superseded": [{"vrsta": "rok", "cinjenica": "Rok je 1. 1."}],
         "key_facts_source": "latest_amendment",
         "candidates": [{"passage_id": "d1#1", "support": "nema", "rank_bm25": 1,
                         "rank_dense": 2},
                        {"passage_id": "d1#0", "support": "djelomicna", "rank_bm25": 3,
                         "rank_dense": None, "rationale": "Navodi rok."}]},
        {"question_id": "c:2", "key_facts": [{"vrsta": "ostalo", "cinjenica": "Prihvatljivo."}],
         "candidates": []},
    ]
    return {"corpus": _write(tmp_path / "corpus.jsonl", corpus),
            "eval": _write(tmp_path / "eval.jsonl", questions),
            "draft": _write(tmp_path / "x_evidence_draft.jsonl", drafts),
            "decisions": tmp_path / "x_review_decisions.jsonl",
            "drafts": drafts, "questions": {q["question_id"]: q for q in questions},
            "corpus_docs": {p["passage_id"]: p["doc_id"] for p in corpus}, "tmp": tmp_path}


def _store(files):
    return DecisionStore(files["decisions"], "M.P.", files["draft"], ["c:1", "c:2"])


def test_default_paths_and_helpers(tmp_path):
    assert default_decisions_path(Path("a/pilot_evidence_draft.jsonl"), "M.P.", tmp_path) == \
        tmp_path / "pilot_review_decisions.jsonl"
    assert default_decisions_path(Path("pilot_evidence_draft.jsonl"), "A.B.", tmp_path) == \
        tmp_path / "pilot_review_decisions_ab.jsonl"
    assert parse_missing("rok: 30. 6. 2022.\n\n- Treba Obrazac 2\nxyz: abc") == [
        {"vrsta": "rok", "cinjenica": "30. 6. 2022."},
        {"vrsta": "ostalo", "cinjenica": "Treba Obrazac 2"},
        {"vrsta": "ostalo", "cinjenica": "xyz: abc"}]
    assert valid_answer({"answer": "a", "answer_amendments": [{"text": "b"}, {"text": "c"}]}) \
        == "c"
    assert valid_answer({"answer": "a", "answer_amendments": []}) == "a"
    cands = [{"passage_id": "x", "support": "nema", "rank_bm25": 1, "rank_dense": 1},
             {"passage_id": "y", "support": "djelomicna", "rank_bm25": 9, "rank_dense": None},
             {"passage_id": "z", "support": "potpuna", "rank_bm25": None, "rank_dense": 20},
             {"passage_id": "w", "support": "djelomicna", "rank_bm25": 4, "rank_dense": 30}]
    assert [c["passage_id"] for c in sort_candidates(cands)] == ["z", "w", "y", "x"]


def test_store_persists_every_change_and_reopens(files):
    s = _store(files)
    d1 = files["drafts"][0]
    assert status(s.get("c:1")) == "not_started"
    s.update("c:1", d1, lambda r: r["evidence"].update({"d1#0": "candidate"}))
    rec = s.get("c:1")
    assert rec["status"] == "in_progress" and rec["verified_by"] == "M.P."
    assert rec["input"]["sha256"] and rec["updated_at"]
    # a new store object (app closed and reopened) sees the same state
    s2 = _store(files)
    assert s2.get("c:1")["evidence"] == {"d1#0": "candidate"}
    lines = files["decisions"].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1  # one record per question


def test_done_requires_complete_review_and_reverts_when_broken(files):
    s = _store(files)
    d1 = files["drafts"][0]
    assert s.mark_done("c:1", d1)  # nothing decided yet
    s.update("c:1", d1, lambda r: r["facts"].update({
        "0": {"draft_text": "Rok je 30. 6.", "decision": "correct", "text": None},
        "1": {"draft_text": "Pointer.", "decision": "fix", "text": "  "}}))
    probs = problems(s.get("c:1"), d1)
    assert any("ispravak" in p for p in probs) and any("dokaz" in p for p in probs)
    s.update("c:1", d1, lambda r: r["facts"]["1"].update(decision="drop"))
    s.update("c:1", d1, lambda r: r.update(no_evidence=True))
    assert s.mark_done("c:1", d1) == []
    assert s.get("c:1")["status"] == "done" and s.get("c:1")["done_at"]
    # evidence and "no evidence" together is a problem: the question goes back to in_progress
    s.update("c:1", d1, lambda r: r["evidence"].update({"d1#0": "candidate"}))
    assert s.get("c:1")["status"] == "in_progress"
    s.update("c:1", d1, lambda r: r.update(no_evidence=False))
    assert s.mark_done("c:1", d1) == []
    # every fact dropped and none added is not a valid review
    s.update("c:1", d1, lambda r: r["facts"]["0"].update(decision="drop"))
    assert any("činjenice" in p for p in problems(s.get("c:1"), d1))


def _review_both(files, evidence_c1=("d1#0",)):
    s = _store(files)
    d1, d2 = files["drafts"]
    s.update("c:1", d1, lambda r: r["facts"].update({
        "0": {"draft_text": "Rok je 30. 6.", "decision": "fix", "text": "Rok je 30. 6. 2022."},
        "1": {"draft_text": "Pointer.", "decision": "drop", "text": None}}))
    s.update("c:1", d1, lambda r: r.update(
        evidence={p: "candidate" for p in evidence_c1}, missing_facts="uvjet: Prijava online",
        note="provjereno"))
    assert s.mark_done("c:1", d1) == []
    s.update("c:2", d2, lambda r: r["facts"].update({
        "0": {"draft_text": "Prihvatljivo.", "decision": "correct", "text": None}}))
    s.update("c:2", d2, lambda r: r.update(no_evidence=True))
    assert s.mark_done("c:2", d2) == []
    return s


def test_build_final_format(files):
    s = _review_both(files)
    recs, errors = build_final(files["drafts"], s.load(), files["questions"],
                               files["corpus_docs"], {"draft": "x"}, "abc")
    assert errors == []
    r1, r2 = recs
    assert r1["gold_passage_ids"] == ["d1#0"] and r1["status"] == "reviewed"
    assert r1["key_facts"] == [
        {"vrsta": "rok", "cinjenica": "Rok je 30. 6. 2022.", "origin": "fixed",
         "draft_text": "Rok je 30. 6.", "ref": "draft:1", "corpus_support": "supported"},
        {"vrsta": "uvjet", "cinjenica": "Prijava online", "origin": "added", "ref": "added:1",
         "corpus_support": "supported"}]
    assert r1["key_facts_dropped"] == [{"vrsta": "ostalo", "cinjenica": "Pointer."}]
    assert r1["key_facts_reference"] == "latest_amendment"
    assert r1["candidates"] == files["drafts"][0]["candidates"]
    assert r1["verified_by"] == "M.P." and r1["note"] == "provjereno" and r1["git_hash"] == "abc"
    assert r2["gold_passage_ids"] == [] and r2["no_evidence"] is True


def test_build_final_fact_support(files):
    s = _review_both(files)
    support = {"c:1": {"default": "supported", "facts": [
        {"ref": "draft:1", "corpus_support": "contradicted", "note": "doc says 1. 1."},
        {"ref": "added:1", "corpus_support": "unsupported", "note": ""}]}}
    recs, errors = build_final(files["drafts"], s.load(), files["questions"],
                               files["corpus_docs"], {}, fact_support=support)
    assert errors == []
    f = recs[0]["key_facts"]
    assert [x["corpus_support"] for x in f] == ["contradicted", "unsupported"]
    assert f[0]["corpus_support_note"] == "doc says 1. 1." and "corpus_support_note" not in f[1]
    assert recs[1]["key_facts"][0]["corpus_support"] == "supported"
    # a reference to a dropped fact (draft:2) or a bad label is an error
    bad = {"c:1": {"facts": [{"ref": "draft:2", "corpus_support": "unsupported"},
                             {"ref": "draft:1", "corpus_support": "maybe"}]}}
    _, errors = build_final(files["drafts"], s.load(), files["questions"], files["corpus_docs"],
                            {}, fact_support=bad)
    assert any("draft:2" in e for e in errors) and any("maybe" in e for e in errors)


def test_build_final_rejects_incomplete_changed_or_invalid(files):
    s = _store(files)
    recs, errors = build_final(files["drafts"], s.load(), files["questions"],
                               files["corpus_docs"], {})
    assert len(errors) == 2 and all("not done" in e for e in errors)
    s = _review_both(files, evidence_c1=("d1#0", "d2#0"))  # d2 is not valid for c:1
    recs, errors = build_final(files["drafts"], s.load(), files["questions"],
                               files["corpus_docs"], {})
    assert any("valid_doc_ids" in e for e in errors)
    s.update("c:1", files["drafts"][0], lambda r: r["evidence"].pop("d2#0"))
    assert s.mark_done("c:1", files["drafts"][0]) == []
    changed = json.loads(json.dumps(files["drafts"]))
    changed[0]["key_facts"][0]["cinjenica"] = "Drukčije."
    _, errors = build_final(changed, s.load(), files["questions"], files["corpus_docs"], {})
    assert any("changed after the review" in e for e in errors)
    # allow_incomplete writes only the done questions
    s.update("c:2", files["drafts"][1], lambda r: r.update(no_evidence=False))
    recs, errors = build_final(files["drafts"], s.load(), files["questions"],
                               files["corpus_docs"], {}, allow_incomplete=True)
    assert errors == [] and [r["question_id"] for r in recs] == ["c:1"]


def test_finalize_cli_writes_once_and_protects_existing(files, capsys):
    _review_both(files)
    out = files["tmp"] / "final.jsonl"
    args = ["--input", str(files["draft"]), "--decisions", str(files["decisions"]),
            "--eval", str(files["eval"]), "--corpus", str(files["corpus"]), "--out", str(out)]
    assert finalize.main(args) == 0
    recs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["question_id"] for r in recs] == ["c:1", "c:2"]
    assert recs[0]["sources"]["decisions"]["sha256"]
    assert finalize.main(args) == 0  # same content: fine
    out.write_text("edited by hand\n", encoding="utf-8")
    assert finalize.main(args) == 1 and out.read_text(encoding="utf-8") == "edited by hand\n"
    assert finalize.main(args + ["--force"]) == 0
    assert finalize.main(["--input", str(files["draft"]), "--decisions",
                          str(files["decisions"]), "--allow-incomplete"]) == 2


def test_final_records_work_with_scenario_builder(files):
    """The scenario builder takes reviewed gold as is (no draft ranking or cap)."""
    from croer.data.scenarios import Builder

    s = _review_both(files)
    recs, _ = build_final(files["drafts"], s.load(), files["questions"], files["corpus_docs"],
                          {})
    assert Builder.gold(None, recs[0], ranking=["d1#1", "d1#0"]) == ["d1#0"]
    assert Builder.gold(None, recs[1], ranking=["d1#1"]) == []


def test_passage_search_restricted_to_valid_docs(files):
    corpus = [json.loads(x) for x in files["corpus"].read_text(encoding="utf-8").splitlines()]
    ps = PassageSearch(corpus)
    hits = ps.search("rok", {"d1"})
    assert [p["passage_id"] for p, _ in hits] == ["d1#0"]
    assert ps.search("rok", {"d1"}, exclude={"d1#0"}) == []
    assert ps.search("", {"d1"}) == []


# ---------------------------------------------------------------- UI (review venv only)

def _app(files, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    cfg = {"input": str(files["draft"]), "decisions": str(files["decisions"]),
           "annotator": "M.P.", "eval": str(files["eval"]), "corpus": str(files["corpus"]),
           "notes": None, "git": False}
    monkeypatch.setenv("CROER_REVIEW_CONFIG", json.dumps(cfg))
    monkeypatch.setenv("CROER_REVIEW_TOKEN", "tok")
    at = st_testing.AppTest.from_file(str(APP), default_timeout=30)
    at.query_params["token"] = "tok"
    return at.run()


def test_app_rejects_missing_token(files, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    _app(files, monkeypatch)  # sets the environment
    at = st_testing.AppTest.from_file(str(APP), default_timeout=30).run()
    assert at.error and "token" in at.error[0].value
    assert not at.checkbox
    at.text_input(key="_token_input").input("wrong").run()
    assert at.error and not at.checkbox
    at.text_input(key="_token_input").input("tok").run()
    assert not at.error and at.checkbox


def test_app_saves_clicks_and_reopens(files, monkeypatch):
    at = _app(files, monkeypatch)
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Iz zamijenjenog odgovora" in text  # superseded facts shown
    assert any("Važeći odgovor" in m.value for m in at.success)
    at.checkbox(key="ev|top|c:1|d1#0").check().run()
    assert _store(files).get("c:1")["evidence"] == {"d1#0": "candidate"}
    at.text_area(key="note|c:1").input("napomena").run()
    assert _store(files).get("c:1")["note"] == "napomena"
    at.segmented_control(key="fact|c:1|0").set_value("Točno").run()
    at.segmented_control(key="fact|c:1|1").set_value("Ispravi").run()
    at.text_input(key="factfix|c:1|1").input("Ispravljeno.").run()
    facts = _store(files).get("c:1")["facts"]
    assert facts["0"]["decision"] == "correct"
    # clicking the selected button again (the widget deselects) keeps the decision
    at.segmented_control(key="fact|c:1|0").set_value(None).run()
    assert _store(files).get("c:1")["facts"]["0"]["decision"] == "correct"
    assert at.segmented_control(key="fact|c:1|0").value == "Točno"
    # the separate clear button removes it; then decide again
    at.button(key="factclear|c:1|0").click().run()
    assert _store(files).get("c:1")["facts"]["0"]["decision"] is None
    at.segmented_control(key="fact|c:1|0").set_value("Točno").run()
    assert facts["1"] == {"draft_text": "Pointer.", "decision": "fix", "text": "Ispravljeno."}
    done = next(b for b in at.button if "Gotovo" in b.label)
    assert not done.disabled
    done.click().run()
    assert _store(files).get("c:1")["status"] == "done"
    assert at.session_state["nav"] == "c:2"
    assert any("Prijavni obrazac" in w.value for w in at.warning)
    # reopen: a fresh app shows the saved ticks
    at2 = _app(files, monkeypatch)
    at2.session_state["nav"] = "c:1"
    at2.run()
    assert at2.checkbox(key="ev|top|c:1|d1#0").value is True
    assert at2.text_area(key="note|c:1").value == "napomena"


def test_finalize_applies_passage_id_map(files):
    """After a corpus rebuild the reviewed passage ids are mapped; decisions stay as reviewed."""
    _review_both(files)
    corpus = [json.loads(x) for x in files["corpus"].read_text(encoding="utf-8").splitlines()]
    for p in corpus:  # the rebuild renamed d1#0 to d1#5
        if p["passage_id"] == "d1#0":
            p["passage_id"] = "d1#5"
    _write(files["corpus"], corpus)
    idmap = _write(files["tmp"] / "map.jsonl",
                   [{"old": "d1#0", "new": "d1#5", "method": "exact", "score": 1.0}])
    out = files["tmp"] / "final.jsonl"
    args = ["--input", str(files["draft"]), "--decisions", str(files["decisions"]),
            "--eval", str(files["eval"]), "--corpus", str(files["corpus"]), "--out", str(out)]
    assert finalize.main(args + ["--id-map", str(idmap)]) == 0
    r1 = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert r1["gold_passage_ids"] == ["d1#5"] and r1["gold_passage_ids_reviewed"] == ["d1#0"]
    assert {c["passage_id"] for c in r1["candidates"]} == {"d1#1", "d1#5"}
    assert "d1#0" in _store(files).get("c:1")["evidence"]  # decisions untouched

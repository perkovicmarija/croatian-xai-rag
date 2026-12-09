"""Blind judge-check app (croer.review.judge_app): ratings are saved per click, "Gotovo" needs a
complete rating, and nothing identifies the model, the scenario or the judge's verdict."""

import json
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "src" / "croer" / "review" / "judge_app.py"


def _items(tmp_path):
    rows = [{"item_id": "a1", "question_id": "c:1", "as_of_date": "2022-05-31",
             "question": "Može li se prijaviti?", "answer_date": "2022-05-31",
             "official_answer": "Do 30.06.2023.", "answer_amendments": [],
             "key_facts": [{"br": 1, "vrsta": "rok", "cinjenica": "Do 30.06.2023.",
                            "corpus_support": "supported"},
                           {"br": 2, "vrsta": "uvjet", "cinjenica": "Do obustave.",
                            "corpus_support": "supported"},
                           {"br": 3, "vrsta": "ostalo", "cinjenica": "Iz eNPOO uputa.",
                            "corpus_support": "unsupported"}],
             "gold_passages": [{"passage_id": "d#1", "doc_id": "d", "page": 3,
                                "section": ["Rokovi"], "text": "Rok je 30.06.2023."}],
             "system_answer": "Da, do 30. lipnja 2023. u 11:00."},
            {"item_id": "b2", "question_id": "c:2", "as_of_date": "2022-05-01",
             "question": "Q2", "answer_date": "2022-04-01", "official_answer": "Staro.",
             "answer_amendments": [{"item_no": "2.1", "text": "Novo.", "date": "2022-05-01"}],
             "key_facts": [{"br": 1, "vrsta": "ostalo", "cinjenica": "Novo."}],
             "system_answer": "Novo."}]
    p = tmp_path / "sample.jsonl"
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    return p


def test_judge_app_saves_and_is_blind(tmp_path, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    ratings = tmp_path / "ratings.jsonl"
    monkeypatch.setenv("CROER_REVIEW_CONFIG", json.dumps(
        {"input": str(_items(tmp_path)), "decisions": str(ratings), "annotator": "M.P.",
         "git": False}))
    monkeypatch.setenv("CROER_REVIEW_TOKEN", "tok")
    at = st_testing.AppTest.from_file(str(APP), default_timeout=30)
    at.query_params["token"] = "tok"
    at.run()
    assert not at.exception
    shown = " ".join(str(e.value) for e in list(at.markdown) + list(at.info) + list(at.caption)
                     + list(at.header) + list(at.subheader))
    for leak in ("qwen", "gemma", "eurollm", "S0", "E2E", "luna", "tocno", "netocno"):
        assert leak not in shown.lower()
    done = next(b for b in at.button if "Gotovo" in b.label)
    assert done.disabled
    at.segmented_control(key="jf|a1|1").set_value("Pokrivena").run()
    at.segmented_control(key="jf|a1|2").set_value("Djelomično").run()
    assert not [w for w in at.segmented_control if w.key == "jf|a1|3"]  # unsupported: hidden
    assert any("Iz eNPOO" in m.value for m in at.markdown) is False
    at.segmented_control(key="jo|a1").set_value("0,5").run()
    at.segmented_control(key="jw|a1").set_value("0").run()
    rec = json.loads(ratings.read_text().splitlines()[0])
    assert rec["facts"] == {"1": "covered", "2": "partial"} and rec["overall"] == "partial"
    assert rec["wrong_claims"] == 0 and rec["rater"] == "M.P."
    # a second click on the selected button keeps the rating
    at.segmented_control(key="jo|a1").set_value(None).run()
    assert json.loads(ratings.read_text().splitlines()[0])["overall"] == "partial"
    next(b for b in at.button if "Gotovo" in b.label).click().run()
    assert json.loads(ratings.read_text().splitlines()[0])["status"] == "done"
    assert at.session_state["nav"] == "b2"
    assert any("Važeći odgovor" in s.value for s in at.success)  # amended answer highlighted
    assert any("Pravila" in e.label for e in at.expander)
    assert any("Prikaži prave odlomke" in e.label for e in at.expander)


def test_proposals_prefill_without_saving_until_done(tmp_path, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    sample = _items(tmp_path)
    ratings = tmp_path / "ratings.jsonl"
    # item a1 already has the rater's own (in-progress) record: the proposal must not touch it
    ratings.write_text(json.dumps({"item_id": "a1", "status": "in_progress",
                                   "facts": {"1": "missing"}, "overall": None,
                                   "wrong_claims": None, "wrong_claims_text": "",
                                   "note": ""}) + "\n", encoding="utf-8")
    (tmp_path / "judge_check_proposals.csv").write_text(
        "item,question_id,facts,wrong_claims,wrong_claims_text,overall,note\n"
        "1,c:1,1=pokrivena;2=pokrivena,0,,1,should be ignored\n"
        "2,c:2,1=djelomično,2,tvrdnja A | tvrdnja B,0.5,prijedlog\n", encoding="utf-8")
    monkeypatch.setenv("CROER_REVIEW_CONFIG", json.dumps(
        {"input": str(sample), "decisions": str(ratings), "annotator": "M.P.", "git": False}))
    monkeypatch.setenv("CROER_REVIEW_TOKEN", "tok")
    at = st_testing.AppTest.from_file(str(APP), default_timeout=30)
    at.query_params["token"] = "tok"
    at.run()
    assert at.segmented_control(key="jf|a1|1").value == "Nedostaje"  # own record wins
    at.session_state["nav"] = "b2"
    at.run()
    assert not at.exception
    assert any("prijedlogom" in i.value for i in at.info)
    assert at.segmented_control(key="jf|b2|1").value == "Djelomično"
    assert at.segmented_control(key="jo|b2").value == "0,5"
    assert at.segmented_control(key="jw|b2").value == "2"
    assert at.text_area(key="jt|b2").value == "tvrdnja A\ntvrdnja B"
    before = ratings.read_text(encoding="utf-8")
    at.segmented_control(key="jf|b2|1").set_value("Pokrivena").run()  # rater changes a fact
    assert ratings.read_text(encoding="utf-8") == before  # nothing saved before "Gotovo"
    next(b for b in at.button if "Gotovo" in b.label).click().run()
    recs = {json.loads(x)["item_id"]: json.loads(x) for x in
            ratings.read_text(encoding="utf-8").splitlines()}
    r = recs["b2"]
    assert r["status"] == "done" and r["facts"] == {"1": "covered"}
    assert r["proposal"]["facts"] == {"1": "partial"} and r["changed_from_proposal"] == ["fact 1"]
    assert r["overall"] == "partial" and r["wrong_claims"] == 2
    assert recs["a1"]["facts"] == {"1": "missing"} and "proposal" not in recs["a1"]


def test_round2_uses_its_own_files(tmp_path, monkeypatch):
    """--round 2: ratings and proposals live in their own files; round 1 is never touched."""
    from croer.review.__main__ import parse

    a = parse(["x.jsonl", "--judge", "--round", "2"])
    assert a.round == 2 and a.judge


def test_round3_independent_no_proposals_v3_rules(tmp_path, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    sample = _items(tmp_path)
    (tmp_path / "judge_check_proposals.csv").write_text(
        "item,question_id,facts,wrong_claims,wrong_claims_text,overall,note\n"
        "1,c:1,1=pokrivena;2=pokrivena,0,,1,x\n", encoding="utf-8")
    monkeypatch.setenv("CROER_REVIEW_CONFIG", json.dumps(
        {"input": str(sample), "decisions": str(tmp_path / "r3.jsonl"), "annotator": "M.P.",
         "git": False, "round": 3, "proposals": str(tmp_path / "judge_check_proposals.csv")}))
    monkeypatch.setenv("CROER_REVIEW_TOKEN", "tok")
    at = st_testing.AppTest.from_file(str(APP), default_timeout=30)
    at.query_params["token"] = "tok"
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "answer-judge-v3" in text and "mogu oba biti istiniti" in text
    assert "Pojašnjenja" not in text  # no clarifications beyond the judge's rules
    assert not any("prijedlogom" in i.value for i in at.info)  # proposals ignored
    assert at.segmented_control(key="jf|a1|1").value is None
    assert at.segmented_control(key="jf|a1|1").options == ["Pokrivena", "Nedostaje", "Proturječna"]
    assert not any("odlomke" in e.label for e in at.expander)  # no passages

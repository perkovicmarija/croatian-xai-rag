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

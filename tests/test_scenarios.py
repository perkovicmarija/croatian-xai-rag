"""Scenario builder: synthetic edits, deterministic order, scenario composition."""

from croer.data.scenarios import Builder, det_shuffle, numeric_edit, version_counterpart


def test_numeric_edit_prefers_numbers_in_the_answer():
    e = numeric_edit("Rok je 30.06.2023. a iznos 1.000.000,00 EUR uz 40% potpore.", "40%")
    assert e["rule"] == "percent" and e["from"].startswith("40") and e["to"] == "50%"
    assert "1.000.000,00" in e["text"] and e["in_answer"]


def test_numeric_edit_date_and_amount():
    assert numeric_edit("do 30.06.2023. godine")["to"] == "30.06.2024."
    assert numeric_edit("najviše 1.500.000,00 EUR")["to"] == "3.000.000,00"
    assert numeric_edit("bez brojeva") is None


def test_det_shuffle_is_deterministic():
    a = det_shuffle(list(range(5)), "q1", "S0")
    assert a == det_shuffle(list(range(5)), "q1", "S0")
    assert sorted(a) == list(range(5))


def _p(pid, doc, text, sec="A", vf="2022-05-11"):
    return {"passage_id": pid, "doc_id": doc, "doc_type": "guidelines", "version_id": doc[-1],
            "valid_from": vf, "valid_to": None, "page": 1, "section": [sec], "text": text,
            "source_url": None}


def test_version_counterpart_requires_content_change():
    p = _p("d_2#0", "d_2", "Troškovi se priznaju od dana objave Poziva.")
    same = {"d_1": [_p("d_1#0", "d_1", "Troškovi se  priznaju od dana objave Poziva.")]}
    diff = {"d_1": [_p("d_1#0", "d_1", "Troškovi se priznaju od dana predaje prijedloga.")]}
    assert version_counterpart(p, same) is None
    assert version_counterpart(p, diff)["passage_id"] == "d_1#0"


class _Ret:
    def __init__(self, order):
        self.order = order

    def rank(self, qid, method):
        return [{"passage_id": p, "rank_bm25_lemma": i + 1} for i, p in enumerate(self.order)]


def test_build_scenarios():
    texts = {f"x_2#{i}": f"Odlomak broj {i} o nečemu drugom." for i in range(1, 10)}
    passages = {pid: _p(pid, "x_2", t, sec=f"S{pid[-1]}") for pid, t in texts.items()}
    passages["x_2#0"] = _p("x_2#0", "x_2", "Rok za prijavu je 30.06.2023. godine.")
    passages["x_1#0"] = _p("x_1#0", "x_1", "Rok za prijavu je 30.09.2023. godine.",
                           vf="2022-04-20")
    docs = {"x_2": {"version_id": "2"}, "x_1": {"version_id": "1"}}
    q = {"question_id": "q", "call": "c", "item_no": "1", "as_of_date": "2022-06-01",
         "valid_version_status": "exact", "answer": "Rok je 30.06.2023.",
         "answer_amendments": []}
    ann = {"question_id": "q", "key_facts": [],
           "candidates": [{"passage_id": "x_2#0", "support": "potpuna"},
                          {"passage_id": "x_2#1", "support": "nema"}]}
    order = ["x_2#1", "x_2#0"] + [f"x_2#{i}" for i in range(2, 10)]
    b = Builder(passages, docs, {"q": q}, _Ret(order))
    recs = {r["scenario"]: r for r in b.build("q", ann)}
    assert set(recs) == {"S0", "S1", "S2", "S3", "S4", "S5", "E2E"}
    ids = {s: [p["passage_id"] for p in r["passages"]] for s, r in recs.items()}
    assert all(len(v) == 5 for v in ids.values())
    assert "x_2#0" in ids["S0"] and "x_2#0" not in ids["S1"]
    assert "x_2#0~syn" in ids["S2"] and "x_2#0" in ids["S2"]
    assert "x_2#0~syn" in ids["S4"] and "x_2#0" not in ids["S4"]
    assert recs["S3"]["by"] == "x_1#0" and recs["S3"]["direction"] == "older"
    assert "x_2#0" not in ids["S3"]
    assert recs["S2"]["natural"] is False and recs["S2"]["synthetic"]
    assert all(p["synthetic"] == p["passage_id"].endswith("~syn")
               for r in recs.values() for p in r["passages"])
    assert recs["S0"]["gold_source"] == "draft"


def test_numeric_edit_skips_references():
    assert numeric_edit("5.: Prijavitelj ne smije imati dugova.") is None
    assert numeric_edit("sukladno članku 12 i točki 3 Priloga 6") is None
    assert numeric_edit("DOH (pozicija 4.3.1.)") is None
    e = numeric_edit("Točka 2. Rok je 30 dana, a potpora 40%.")
    assert e["rule"] == "percent"

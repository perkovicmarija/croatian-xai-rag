"""Pure parts of the pilot chain: Shapley, selective metrics, features, parsing, cache."""

import math

import numpy as np

from croer.decision.features import features, valid_on
from croer.evaluation.judge import correctness, numeric_fact_match
from croer.evaluation.selective import abstention_prf, aurc, selective_accuracy
from croer.generation.cache import LLMCache, cache_key
from croer.generation.parsing import parse_answer
from croer.retrieval.hybrid import lemma_tokens, rrf
from croer.xai.shapley import leave_one_out, shapley


def test_shapley_additive_and_efficient():
    w = [0.5, 0.2, 0.0, -0.1, 0.3]
    f = {m: sum(w[i] for i in range(5) if m >> i & 1) for m in range(32)}
    phi = shapley(f, 5)
    assert np.allclose(phi, w)
    assert math.isclose(phi.sum(), f[31] - f[0])
    assert np.allclose(leave_one_out(f, 5), w)


def test_shapley_interaction_split():
    f = {m: 1.0 if (m & 3) == 3 else 0.0 for m in range(4)}  # needs both passages
    assert np.allclose(shapley(f, 2), [0.5, 0.5])


def test_rrf_and_lemmas():
    fused = rrf([["a", "b", "c"], ["b", "a", "d"]])
    assert [p for p, _ in fused][:2] == ["a", "b"] or [p for p, _ in fused][:2] == ["b", "a"]
    assert {p for p, _ in fused} == {"a", "b", "c", "d"}
    assert lemma_tokens([["rok", "NOUN"], ["za", "ADP"], [",", "PUNCT"], ["30", "NUM"],
                         ["biti", "AUX"], ["poštovan", "ADJ"]]) == ["rok", "30"]


def test_selective_metrics():
    scores = [0.9, 0.8, 0.1, -np.inf]
    correct = [1, 1, 0, 0]
    assert aurc(scores, correct) < 0.2
    sa = selective_accuracy(scores, correct, 0.5)
    assert sa["accuracy"] == 1.0 and sa["coverage"] == 0.5
    prf = abstention_prf([True, False, True], [True, True, False])
    assert prf["precision"] == 0.5 and prf["recall"] == 0.5


def test_parse_answer():
    r = parse_answer('```json\n{"odgovor": "Da, prihvatljivo [D2].", "citirani_id": ["D2"], '
                     '"suzdrzavanje": false}\n```')
    assert r["parse_ok"] and r["cited"] == ["D2"] and not r["abstain"]
    r = parse_answer("Nažalost, dokumenti ne sadrže dovoljno informacija.")
    assert not r["parse_ok"] and r["abstain"]


def test_judge_helpers():
    assert correctness({"ocjena": "tocno", "cinjenice": [{"status": "pokrivena"}]}) == 1.0
    assert correctness({"ocjena": "tocno", "cinjenice": [{"status": "proturjecna"}]}) == 0.0
    facts = [{"cinjenica": "Rok je 30.06.2023., najviše 40%."}]
    assert numeric_fact_match(facts, "Rok je 30.06.2023.") == 0.5
    assert numeric_fact_match([{"cinjenica": "Da."}], "x") is None


def test_cache_roundtrip(tmp_path):
    c = LLMCache("org/model", tmp_path)
    k = cache_key(model="m", prompt=[1, 2], params={"t": 0})
    c.put_many({k: {"text": "x"}})
    assert LLMCache("org/model", tmp_path).get_many([k, "missing"]) == {k: {"text": "x"}}


def test_features_temporal_and_attribution():
    ps = [{"passage_id": f"p{i}", "valid_from": "2022-05-11", "valid_to": None}
          for i in range(4)]
    ps.append({"passage_id": "p4", "valid_from": "2022-04-20", "valid_to": "2022-05-11"})
    w = [0.4, 0, 0, 0, 0.1]
    rec = {"f": {str(m): sum(w[i] for i in range(5) if m >> i & 1) for m in range(32)},
           "contradiction": {"0-1": 0.2, "1-2": 0.7}, "passage_ids": [p["passage_id"] for p in ps],
           "cited_passage_ids": ["p0"], "answer_logprob": {}, "raw": {}, "support": 0.9}
    z = features(rec, {"passages": ps, "as_of_date": "2022-06-01"}, [0.5, 0.4, 0.3, 0.2, 0.1])
    assert z["t_invalid_share"] == 0.2 and z["c_max"] == 0.7
    assert z["a_top_cited"] == 1.0 and math.isclose(z["a_phi_max"], 0.4)
    assert valid_on(ps[4], "2022-05-11") is False

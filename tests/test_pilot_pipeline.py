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


def test_corpus_scores_only_supported_facts():
    from croer.evaluation.judge import corpus_scores

    facts = [{"cinjenica": "a", "ref": "draft:1"},
             {"cinjenica": "b", "ref": "draft:2", "corpus_support": "unsupported"},
             {"cinjenica": "c", "ref": "draft:3", "corpus_support": "contradicted"}]

    def v(*st, ocjena="djelomicno"):
        return {"cinjenice": [{"br": i + 1, "status": s} for i, s in enumerate(st)],
                "ocjena": ocjena}

    r = corpus_scores(v("pokrivena", "nedostaje", "nedostaje"), facts)
    assert r["correct_corpus"] == 1.0  # the only supported fact is covered
    assert r["out_of_corpus"]["n"] == 2 and r["out_of_corpus"]["covered"] == 0
    r = corpus_scores(v("nedostaje", "pokrivena", "pokrivena"), facts)
    assert r["correct_corpus"] == 0.0 and r["out_of_corpus"]["covered"] == 2
    assert corpus_scores(v("proturjecna", "pokrivena", "pokrivena"), facts)["correct_corpus"] == 0
    # all facts supported: the same fact rule (not the judge's overall verdict)
    allsup = [{"cinjenica": "a"}, {"cinjenica": "b"}]
    r = corpus_scores(v("pokrivena", "nedostaje", ocjena="tocno"), allsup)
    assert r["correct_corpus"] == 0.5 and r["out_of_corpus"] is None
    # no supported fact: nothing to score
    assert corpus_scores(v("pokrivena"), [facts[1]])["correct_corpus"] is None
    assert corpus_scores(None, facts) == {"correct_corpus": None, "correct_facts_only": None,
                                          "out_of_corpus": None}
    # a wrong claim makes the answer incorrect even when the supported facts are covered
    wrong = v("pokrivena", "nedostaje", "nedostaje")
    wrong["krive_tvrdnje"] = ["krivi rok"]
    assert corpus_scores(wrong, facts)["correct_corpus"] == 0.0
    assert corpus_scores(wrong, facts)["correct_facts_only"] == 1.0  # sensitivity: facts only
    wrong["krive_tvrdnje"] = []
    assert corpus_scores(wrong, facts)["correct_corpus"] == 1.0


def test_correct_from_facts_single_rule():
    from croer.evaluation.judge import correct_from_facts

    assert correct_from_facts(["pokrivena", "pokrivena"], 0) == 1.0
    assert correct_from_facts(["pokrivena", "nedostaje"], 0) == 0.5
    assert correct_from_facts(["nedostaje"], 0) == 0.0
    assert correct_from_facts(["pokrivena", "proturjecna"], 0) == 0.0
    assert correct_from_facts(["pokrivena"], 1) == 0.0
    assert correct_from_facts(["partial", "missing"], 0) == 0.5  # rater's 4-level scale
    assert correct_from_facts(["covered", "contradicted"], 0) == 0.0
    assert correct_from_facts([], 0) is None



def test_aurc_ties_constant_score_equals_full_coverage_risk():
    import numpy as np

    from croer.evaluation.selective import aurc, risk_coverage
    correct = np.array([1, 0, 0, 1, 0, 0, 0, 1, 0, 0], float)
    _cov, risk = risk_coverage(np.ones(10), correct)
    full = 1 - correct.mean()
    assert np.allclose(risk, full)
    assert abs(aurc(np.ones(10), correct) - full) < 1e-12


def test_aurc_ties_row_order_does_not_matter():
    import numpy as np

    from croer.evaluation.selective import aurc, risk_coverage
    rng = np.random.default_rng(42)
    correct = (rng.random(60) < 0.3).astype(float)
    graded = rng.choice([0.0, 0.5, 1.0], 60)
    methods = {"constant": np.ones(60), "binary": (rng.random(60) < 0.5).astype(float),
               "few levels": rng.integers(0, 4, 60).astype(float),
               "continuous": rng.random(60),
               "with abstentions": np.where(rng.random(60) < 0.2, -np.inf, rng.integers(0, 3, 60))}
    for name, sc in methods.items():
        for y in (correct, graded):
            for perm in (np.arange(60)[::-1], rng.permutation(60)):
                assert abs(aurc(sc, y) - aurc(sc[perm], y[perm])) < 1e-12, name
                c1, r1 = risk_coverage(sc, y)
                c2, r2 = risk_coverage(sc[perm], y[perm])
                assert np.allclose(c1, c2) and np.allclose(r1, r2), name


def test_aurc_ties_two_groups_exact():
    from croer.evaluation.selective import risk_coverage
    # group A (score 2): correct 1, 0; group B (score 1): correct 1, 1
    cov, risk = risk_coverage([2, 2, 1, 1], [1, 0, 1, 1])
    assert list(cov) == [0.25, 0.5, 0.75, 1.0]
    # k=1: expected correct 0.5 -> risk 0.5; k=2: 1 -> 0.5; k=3: 2 -> 1/3; k=4: 3 -> 0.25
    assert [round(x, 6) for x in risk] == [0.5, 0.5, round(1 / 3, 6), 0.25]

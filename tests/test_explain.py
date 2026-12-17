import numpy as np

from croer.xai import explain as E


def test_passage_rules():
    assert E.passage_phi([0.1, 0.3, -0.2]) == 1
    assert E.passage_phi([-0.1, 0.0]) is None
    lp = {"full": {"mean": -0.2}, "loo0": {"mean": -0.5}, "loo1": {"mean": -0.1},
          "loo2": {"mean": None}}
    assert E.loo_answer_drops(lp, 3)[0] == 0.3
    assert E.passage_loo_answer(lp, 3) == 0
    assert E.passage_cited(["a", "b"], ["x", "b"]) == 1
    assert E.passage_retrieval([0.2, 0.9, 0.5]) == 1


def test_reason_r1_deficit_direction():
    ref = [{"s": v, "c_max": 0.1, "t_invalid_share": 0.0, "r_max": 0.8, "u_support": 0.9}
           for v in (0.6, 0.7, 0.8, 0.9)]
    r1 = E.ReasonR1().fit(ref)
    z = {"s": 0.5, "c_max": 0.1, "t_invalid_share": 0.0, "r_max": 0.8, "u_support": 0.9}
    assert r1.deficits(z)["s"] == 1.0
    assert r1.reason(z) == "s"
    z2 = dict(z, s=0.95, t_invalid_share=0.2)  # any invalid passage beats an all-valid reference
    assert r1.deficits(z2)["t"] == 1.0 and r1.reason(z2) == "t"
    z3 = dict(z, s=0.95, c_max=0.9)
    assert r1.reason(z3) == "c"


def test_chrf_and_numbers():
    assert E.chrf("isti odgovor", "isti odgovor") == 1.0
    assert E.chrf("", "nesto") == 0.0
    assert 0 < E.chrf("iznos je 100.000 eura", "iznos je 200.000 eura") < 1
    assert E.numeric_facts("do 1.000.000,00 EUR, 31. 12. 2023., 40 %") == {
        "1000000,00", "31.12.2023", "40%"}
    assert E.jaccard_distance({"1"}, {"1"}) == 0.0
    assert E.jaccard_distance({"1"}, {"2"}) == 1.0


def test_reason_r3_separable():
    rng = np.random.default_rng(0)
    zs, ys = [], []
    centers = {"s": (0.1, 0.1, 0.0), "c": (0.9, 0.9, 0.0), "t": (0.9, 0.1, 0.6),
               "ok": (0.9, 0.1, 0.0)}
    for lab, (s, c, t) in centers.items():
        for _ in range(40):
            zs.append({"s": s + rng.normal(0, 0.03), "c_max": c + rng.normal(0, 0.03),
                       "t_invalid_share": t + rng.normal(0, 0.03), "r_max": None})
            ys.append(lab)
    r3 = E.ReasonR3(["s", "c_max", "t_invalid_share", "r_max"]).fit(zs, ys)
    assert r3.reasons(zs) == ys
    assert np.allclose(r3.proba(zs[:3]).sum(1), 1.0)
    assert r3.reasons([]) == []

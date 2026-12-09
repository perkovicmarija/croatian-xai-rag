from croer.evaluation import groundedness as G

PASSAGES = [{"passage_id": "p1", "doc_id": "uzp", "doc_type": "uzp", "valid_from": "2022-01-01",
             "text": "Rok za prijavu je 30. lipnja 2022."},
            {"passage_id": "p2", "doc_id": "faq", "doc_type": "uzp", "valid_from": "2022-01-01",
             "text": "Najviši iznos potpore je 200.000 EUR."}]


def test_prompt_has_no_reference_and_uses_generator_tags():
    msgs = G.grounded_messages("Koji je rok?", "2022-05-09", PASSAGES, "Rok je 30. lipnja.")
    user = msgs[1]["content"]
    assert "[D1]" in user and "[D2]" in user and "Rok je 30. lipnja." in user
    assert "Službeni odgovor" not in user and "Ključne činjenice" not in user


def test_normalise_and_summary():
    v = {"tvrdnje": [
        {"br": 1, "tvrdnja": "rok 30. 6.", "status": "podrzana", "podrzavaju": ["[D1]", "D9"],
         "proturjece": ["D2"]},
        {"br": 2, "tvrdnja": "iznos 300.000", "status": "proturjeci", "proturjece": ["d2"]},
        {"br": 3, "tvrdnja": "ISO je uvjet", "status": "nepodrzana"},
        {"br": 4, "tvrdnja": "?", "status": "možda"}]}
    cl = G.normalise(v, k=2)
    assert cl[0]["podrzavaju"] == ["D1"]  # D9 is outside D1..D2
    assert G.summary(cl)["n_disputed"] == 1
    assert cl[1]["proturjece"] == ["D2"]
    assert cl[3]["status"] is None
    s = G.summary(cl)
    assert (s["n_claims"], s["n_supported"], s["n_unsupported"], s["n_contradicted"],
            s["n_invalid"], s["n_ungrounded"], s["grounded"]) == (4, 1, 1, 1, 1, 2, False)


def test_summary_edge_cases():
    assert G.normalise(None, 2) is None and G.summary(None)["grounded"] is None
    assert G.summary(G.normalise({"tvrdnje": []}, 2))["grounded"] is None
    ok = G.normalise({"tvrdnje": [{"status": "podrzana", "podrzavaju": ["D1"]}]}, 2)
    assert G.summary(ok)["grounded"] is True
    # only an invalid status: not counted as grounded
    bad = G.normalise({"tvrdnje": [{"status": "x"}, {"status": "podrzana"}]}, 2)
    assert G.summary(bad)["grounded"] is None

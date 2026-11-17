"""Tests for duplicate grouping, manual fixes and the group-based split."""

from croer.data.checks import check_splits_disjoint
from croer.data.splits import split_by_group
from croer.ingestion.qa_duplicates import assign_groups, normalize_question, similar_pairs
from croer.ingestion.qa_parser import Event, ManualFixes, load_fixes, parse_events

Q1 = "Je li trošak certificiranja proizvoda prihvatljiv u okviru ovog poziva?"
Q1_DUP = "Poštovani, je li trošak certificiranja proizvoda prihvatljiv u okviru ovog Poziva? Hvala."
Q2 = "Koliko iznosi najniži iznos bespovratnih sredstava po projektu?"


def test_normalize_drops_greetings_and_punctuation():
    assert normalize_question(Q1_DUP) == normalize_question(Q1)


def test_near_duplicates_share_group_and_others_do_not():
    texts = [normalize_question(q) for q in (Q1, Q1_DUP, Q2)]
    groups = assign_groups(["c1", "c2", "c3"], similar_pairs(texts))
    assert groups == ["dg_c1", "dg_c1", "dg_c3"]


def test_manual_link_and_unlink_override_automatic_grouping():
    texts = [normalize_question(q) for q in (Q1, Q1_DUP, Q2)]
    pairs = similar_pairs(texts)
    groups = assign_groups(["c1", "c2", "c3"], pairs, links=[["c1", "c3"]], unlinks=[["c1", "c2"]])
    assert groups == ["dg_c1", "dg_c2", "dg_c1"]


def _block(no, code, answered="27.04.2022", question=Q2):
    L = lambda t: Event("label", t, 1)
    V = lambda t: Event("value", t, 1)
    return [
        L("Redni broj"), V(f"{no}."), L("Oznaka"), V(code), L("Pitanje"), V(question),
        L("Datum zaprimanja pitanja"), V("20.04.2022"), L("Odgovor"), V("Da."),
        L("Datum odgovora"), V(answered),
    ]  # fmt: skip


HEADER = [Event("category", "1. kategorija - Test (1)", 1)]


def test_set_field_fix_makes_invalid_block_clean(tmp_path):
    path = tmp_path / "fixes.jsonl"
    path.write_text(
        '{"action": "set_field", "item_no": "1.1", "code": "abc12345", '
        '"field": "answer_date", "value": null, "note": "Invalid DateTime u PDF-u"}\n',
        encoding="utf-8",
    )
    events = HEADER + _block("1.1", "abc12345", answered="Invalid DateTime")
    assert parse_events(events).items == []  # without the fix: invalid
    res = parse_events(events, load_fixes(path))
    assert [i["problem"] for i in res.issues] == []
    assert res.items[0].answer_date is None
    assert res.items[0].manual_fixes[0]["note"] == "Invalid DateTime u PDF-u"


def test_fix_for_unknown_item_is_reported():
    fixes = ManualFixes(set_fields={("9.9", "zzz99999"): [{"field": "answer_date", "value": None}]})
    res = parse_events(HEADER + _block("1.1", "abc12345"), fixes)
    assert any(r["problem"] == "unused_manual_fix" for r in res.issues)


def test_split_keeps_groups_together_and_is_reproducible():
    items = [
        {
            "qid": f"q{i}",
            "dup_group": f"dg{i // 2}",
            "topic_id": f"tg{i // 4}",  # a topic spans two dup_groups
            "category": "standard" if i < 40 else "outdated",
        }
        for i in range(80)
    ]
    a = split_by_group(items, seed=42, stratify=lambda r: r["category"])
    assert a == split_by_group(items, seed=42, stratify=lambda r: r["category"])
    for it in items:
        it["split"] = a[it["topic_id"]]
    assert check_splits_disjoint(items) == []
    counts = {s: sum(it["split"] == s for it in items) for s in ("train", "validation", "test")}
    assert counts == {"train": 48, "validation": 16, "test": 16}  # 0.6 / 0.2 / 0.2


def test_split_rejects_bad_fractions():
    import pytest

    with pytest.raises(ValueError):
        split_by_group([{"topic_id": "t"}], {"train": 0.5, "test": 0.4})


def test_split_check_catches_shared_dup_group():
    items = [
        {"qid": "a", "question": "A?", "split": "train", "dup_group": "dg_x"},
        {"qid": "b", "question": "B?", "split": "test", "dup_group": "dg_x"},
    ]
    assert check_splits_disjoint(items) == ["dup_group in both train and test: dg_x"]


def test_topic_group_merges_whole_dup_groups_and_defaults_to_own_group():
    from croer.ingestion.qa_parser import QAItem, add_topic_groups

    def item(code, dg):
        it = QAItem("d", 1, "c", "1.1", code, "q", None, "a", None, [], 1, 1, False, [])
        it.dup_group = dg
        return it

    items = [item("a1", "dg_a1"), item("a2", "dg_a1"), item("b1", "dg_b1"), item("c1", "dg_c1")]
    fixes = ManualFixes(topics=[("tg_rule", ["a1", "b1"])])
    assert add_topic_groups(items, fixes) == []
    assert [it.topic_id for it in items] == ["tg_rule", "tg_rule", "tg_rule", "tg_c1"]


def test_topic_conflict_is_reported():
    from croer.ingestion.qa_parser import QAItem, add_topic_groups

    it = QAItem("d", 1, "c", "1.1", "a1", "q", None, "a", None, [], 1, 1, False, [])
    it.dup_group = "dg_a1"
    fixes = ManualFixes(topics=[("tg_x", ["a1", "zz"]), ("tg_y", ["a1", "zz"])])
    problems = [i["problem"] for i in add_topic_groups([it], fixes)]
    assert "topic_conflict" in problems and "manual_fix_unknown_code" in problems


def test_split_check_catches_shared_topic_id():
    items = [
        {
            "qid": "a",
            "question": "A?",
            "split": "validation",
            "dup_group": "dg_a",
            "topic_id": "tg_t",
        },
        {"qid": "b", "question": "B?", "split": "test", "dup_group": "dg_b", "topic_id": "tg_t"},
    ]
    assert check_splits_disjoint(items) == ["topic_id in both validation and test: tg_t"]

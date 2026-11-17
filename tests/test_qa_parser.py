"""Tests for the Q&A PDF parser: synthetic events + checks on the real PDF."""

import pytest

from croer.ingestion.qa_parser import DEFAULT_PDF, Event, parse_events, parse_pdf


def L(text, page=1):
    return Event("label", text, page)


def V(text, page=1):
    return Event("value", text, page)


def question_block(no, code="abc12345", received="20.04.2022", answered="27.04.2022", page=1):
    return [
        L("Redni broj", page), V(f"{no}.", page),
        L("Oznaka", page), V(code, page),
        L("Pitanje", page), V("Je li trošak", page), V("prihvatljiv?", page),
        L("Datum zaprimanja pitanja", page), V(received, page),
        L("Odgovor", page), V("Bez uvida u konkretnu", page), V("prijavu, ... Da.", page),
        L("Datum odgovora", page), V(answered, page),
    ]  # fmt: skip


HEADER = [Event("category", "1. kategorija - Prihvatljivost prijavitelja (2)", 1)]


def test_clean_blocks_are_parsed():
    events = HEADER + question_block("1.1") + question_block("1.2", page=2)
    res = parse_events(events)
    assert res.issues == []
    assert [it.item_no for it in res.items] == ["1.1", "1.2"]
    item = res.items[0]
    assert item.question == "Je li trošak\nprihvatljiv?"
    assert (item.received_date, item.answer_date) == ("2022-04-20", "2022-04-27")
    assert item.no_prior_opinion  # phrase split across lines is still detected


def test_block_spanning_pages_records_page_range():
    block = question_block("1.1")
    block[-1] = V("27.04.2022", page=2)  # answer date on the next page
    res = parse_events(HEADER + block)
    assert (res.items[0].page_start, res.items[0].page_end) == (1, 2)


def test_amendment_is_attached_to_its_question():
    events = (
        HEADER
        + question_block("1.1")
        + [L("Nadopune")]
        + [L("Redni broj"), V("1.1.1."), L("Nadopuna"), V("Izmjena odgovora: Ne."),
           L("Datum nadopune"), V("09.05.2022")]
    )  # fmt: skip
    res = parse_events(events)
    assert res.issues == []
    assert res.items[0].amendments[0].item_no == "1.1.1"
    assert res.items[0].amendments[0].date == "2022-05-09"


def test_invalid_date_goes_to_issues_not_items():
    res = parse_events(HEADER + question_block("1.1", answered="Invalid DateTime"))
    assert res.items == []
    assert res.issues[0]["problem"] == "invalid_block"
    assert res.issues[0]["item_no"] == "1.1."
    assert res.issues[0]["pages"] == [1]


def test_missing_field_goes_to_issues():
    block = [e for e in question_block("1.1") if e.text != "Datum odgovora"]
    res = parse_events(HEADER + block)
    assert res.items == [] and res.issues[0]["problem"] == "invalid_block"


def test_field_split_over_several_lines_is_not_guessed():
    block = question_block("1.1")
    block.insert(4, V("xyz"))  # second line under "Oznaka"
    res = parse_events(HEADER + block)
    assert res.items == []


def test_nul_caron_is_repaired_and_flagged():
    block = question_block("1.1")
    block[5] = V("knjiz\x00nica, oznac\x00avanje")
    res = parse_events(HEADER + block)
    assert res.items[0].question.startswith("knjižnica, označavanje")
    assert res.items[0].text_repairs == ["nul_caron"]


def test_missing_item_number_in_sequence_is_reported():
    res = parse_events(HEADER + question_block("1.1") + question_block("1.3"))
    seq = [r for r in res.issues if r["problem"] == "item_sequence"]
    assert seq and seq[0]["missing"] == [2]


# --------------------------------------------------------------------------- real PDF

needs_pdf = pytest.mark.skipif(not DEFAULT_PDF.exists(), reason="Q&A PDF not in data/raw")


@pytest.fixture(scope="module")
def real():
    return parse_pdf()


@needs_pdf
def test_real_pdf_accounts_for_all_320_questions(real):
    declared = sum(c.declared_count for c in real.categories)
    problem_blocks = [r for r in real.issues if r["problem"] == "invalid_block"]
    assert declared == 320
    assert len(real.items) + len(problem_blocks) == 320
    assert real.n_blocks == 325  # 320 questions + 5 amendments


@needs_pdf
def test_real_pdf_known_facts(real):
    """Facts verified by hand (docs/data_sources.md, natural examples)."""
    items = {it.item_no: it for it in real.items}
    assert items["3.40"].code == "273pt6lNM"
    assert items["3.40"].answer_date == "2022-05-09"
    assert items["4.2"].code == "13mrKpl7"
    assert [(a.item_no, a.date) for a in items["4.2"].amendments] == [("4.2.1", "2022-05-02")]
    assert items["5.2"].code == "3t0AphE"
    assert "20.01.2022" in items["5.2"].answer  # wrong date in the official answer

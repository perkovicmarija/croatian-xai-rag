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


# --------------------------------------------------------------------------- withdrawn answers


def withdrawn_block(no="1.1", code="abc12345"):
    return [
        L("Redni broj"), V(f"{no}."), L("Oznaka"), V(code),
        L("Pitanje"), V("Je li 1,9987 % prihvatljivo?"),
        L("Datum zaprimanja pitanja"), V("28.08.2024"),
        L("Odgovor"), V("Nije prihvatljivo."),
        L("Datum povlačenja odgovora"), V("10.09.2024"),
        L("Nadopune"),
        L("Redni broj"), V(f"{no}.1."), L("Nadopuna"), V("U odgovoru se potkrala greška."),
        L("Datum nadopune"), V("Invalid DateTime"),
        L("Redni broj"), V(f"{no}.2."), L("Nadopuna"), V("Rezultat 2,00 zadovoljava uvjet."),
        L("Datum nadopune"), V("10.09.2024"),
    ]  # fmt: skip


def test_withdrawn_answer_is_kept_with_withdrawal_date():
    res = parse_events(HEADER + withdrawn_block())
    assert [i["problem"] for i in res.issues] == ["amendment_date_invalid"]
    item = res.items[0]
    assert item.withdrawn and item.withdrawn_date == "2024-09-10"
    assert item.answer_date is None and item.answer == "Nije prihvatljivo."
    first, second = item.amendments
    assert (first.date, first.date_raw) == (None, "Invalid DateTime")  # not guessed
    assert (second.date, second.date_raw) == ("2024-09-10", None)


def test_ordinary_answer_is_not_withdrawn():
    item = parse_events(HEADER + question_block("1.1")).items[0]
    assert not item.withdrawn and item.withdrawn_date is None


def test_withdrawal_before_received_is_invalid():
    block = withdrawn_block()
    block[block.index(V("10.09.2024"))] = V("01.08.2024")
    res = parse_events(HEADER + block)
    assert res.items == [] and "withdrawal date before received date" in res.issues[0]["details"]


def test_title_wrapping_before_first_category_is_ignored():
    events = [
        Event("title", "NPOO.C1.1.1.R4-I1.02 - Potpora poduzećima za tranziciju na energetski", 1),
        Event("stray", "gospodarstvo za 2024. godinu", 1),
    ]
    res = parse_events(events + HEADER + question_block("1.1"))
    assert res.issues == [] and len(res.items) == 1


def test_column_uses_first_visible_character():
    from croer.ingestion.qa_parser import visible_x0

    nbsp = {"c": "\xa0", "bbox": (144.0, 0, 148, 10)}
    ten = {"c": "1", "bbox": (162.0, 0, 166, 10)}
    assert visible_x0([nbsp, nbsp, ten], 144.0) == 162.0  # indented list item: value column
    assert visible_x0([nbsp], 144.0) == 144.0


# --------------------------------------------------------------------------- Tranzicija PDFs

T22_QA = next(
    iter(sorted((DEFAULT_PDF.parents[2] / "npoo_tranzicija_2022" / "qa").glob("*.pdf"))), None
)
T24_QA = next(
    iter(sorted((DEFAULT_PDF.parents[2] / "npoo_tranzicija_2024" / "qa").glob("*.pdf"))), None
)


@pytest.mark.skipif(T22_QA is None, reason="Tranzicija 2022 Q&A PDF not in data/raw")
def test_real_tranzicija_2022():
    res = parse_pdf(T22_QA, fixes_path=None)
    assert len(res.items) == 622 and res.issues == []
    q148 = next(it for it in res.items if it.item_no == "1.48")
    for line in ("10 Proizvodnja prehrambenih proizvoda", "24 Proizvodnja metala"):
        assert line in q148.question  # NACE list indented with NBSP used to fall out


@pytest.mark.skipif(T24_QA is None, reason="Tranzicija 2024 Q&A PDF not in data/raw")
def test_real_tranzicija_2024_withdrawn_answers():
    res = parse_pdf(T24_QA, fixes_path=None)
    assert len(res.items) == 406
    assert {i["problem"] for i in res.issues} == {"amendment_date_invalid"}
    withdrawn = {it.item_no: it.withdrawn_date for it in res.items if it.withdrawn}
    assert withdrawn == {"1.23": "2024-09-10", "3.62": "2024-08-26", "5.101": "2024-08-26"}
    assert all(it.answer_date for it in res.items if not it.withdrawn)

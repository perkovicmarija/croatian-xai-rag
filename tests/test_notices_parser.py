"""Tests for the notices.txt parser."""

import pytest

from croer.ingestion.notices_parser import (
    DEFAULT_TXT,
    parse_notices,
    parse_notices_text,
    title_date,
)

SAMPLE = """Poziv na dostavu projektnih prijedloga
Datum objave: 01.04.22, 12:00
Status:
Zatvoren
Obavijesti
OBAVIJEST ZA PRIJAVITELJE (26. rujna 2022.) – NAJAVA ZATVARANJA POZIVA
Sadržaj:
Poziv će se zatvoriti 27. rujna 2022. godine u 11:00 h.

Posljednje ažuriranje: 26.09.22, 14:43

Informacije o potpisanim ugovorima po pozivu
Sadržaj:
Popis korisnika.
Posljednje ažuriranje: 29.02.24, 14:07

Prilozi:
Informacije KIP_29.2.2024.pdf
OBAVIJEST (20. travnja 2022.) Objava prve izmjene
Sadržaj:
Prethodna verzija prestaje biti važeća.

Pos"""


def test_title_dates_in_several_formats():
    assert str(title_date("OBAVIJEST (26. rujna 2022.) – X")) == "2022-09-26"
    assert str(title_date("OBAVIJEST (30. lipnja, 2022.) - X")) == "2022-06-30"
    assert str(title_date("OBAVIJEST (27. lipnja 2022) - X")) == "2022-06-27"
    assert str(title_date("OBAVIJEST (3. listopada 2024. godine)")) == "2024-10-03"
    assert title_date("Informacije o potpisanim ugovorima") is None


def test_each_notice_is_a_document_with_its_date():
    res = parse_notices_text(SAMPLE)
    by_date = {n.published: n for n in res.notices}
    assert set(by_date) == {"2022-09-26", "2024-02-29", "2022-04-20"}

    closing = by_date["2022-09-26"]
    assert closing.doc_id == "npoo_ki_notice_20220926"
    assert closing.valid_from == "2022-09-26"
    assert closing.last_updated == "2022-09-26T14:43"
    assert closing.text == "Poziv će se zatvoriti 27. rujna 2022. godine u 11:00 h."

    contracts = by_date["2024-02-29"]
    assert contracts.published_source == "last_updated"
    assert contracts.attachments == ["Informacije KIP_29.2.2024.pdf"]


def test_truncated_last_notice_is_reported_and_fragment_dropped():
    res = parse_notices_text(SAMPLE)
    last = next(n for n in res.notices if n.published == "2022-04-20")
    assert last.last_updated is None
    assert last.text == "Prethodna verzija prestaje biti važeća."
    assert [i["problem"] for i in res.issues] == ["missing_last_updated"]


def test_call_page_is_kept_separately():
    res = parse_notices_text(SAMPLE)
    assert res.call_page["text"].startswith("Poziv na dostavu")
    assert res.call_page["doc_type"] == "call_page"
    assert res.call_page["published"] == res.call_page["valid_from"] == "2022-04-01"
    assert res.call_page["retrieved_at"] == "2026-11-12"


@pytest.mark.skipif(not DEFAULT_TXT.exists(), reason="notices.txt not in data/raw")
def test_real_notices():
    res = parse_notices()
    dates = sorted(n.published for n in res.notices)
    assert dates == [
        "2022-04-20", "2022-05-11", "2022-06-27", "2022-06-30",
        "2022-09-26", "2024-02-29", "2024-10-03",
    ]  # fmt: skip
    closing = next(n for n in res.notices if n.published == "2022-09-26")
    assert "27. rujna 2022" in closing.text  # docs/data_sources.md, natural example 1


def test_source_url_points_to_the_call_page():
    res = parse_notices_text(SAMPLE)
    for n in res.notices:
        assert n.source_url == "https://fondovieu.gov.hr/pozivi/2"
        assert n.source_url_note is None
    assert res.call_page["source_url"] == "https://fondovieu.gov.hr/pozivi/2"

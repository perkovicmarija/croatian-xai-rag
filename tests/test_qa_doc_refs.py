"""Tests for detecting document references in official answers."""

import re

from croer.ingestion.qa_doc_refs import detect


def keys(text, extra=()):
    return set(detect(text, extra))


def test_annexes_by_number_and_by_name():
    assert keys("Sukladno Prilogu 3. Postupak dodjele bespovratnih sredstava") == {"prilog_3"}
    assert keys("Obračun prema PMF metodi.") == {"prilog_6"}
    assert keys("Vidi Pravila o financijskim korekcijama.") == {"prilog_5"}


def test_nojn_name_is_annex_4_not_a_law():
    found = keys("prema Pravilima za neobveznike Zakona o javnoj nabavi (NOJN)")
    assert "prilog_4" in found and "zakon" not in found


def test_named_law_and_eu_regulation():
    assert keys("sukladno Zakonu o računovodstvu i Uredbi GBER") == {"zakon", "eu_uredba"}


def test_uzp_by_abbreviation_glossary_or_chapter_title():
    assert keys("Kako je navedeno u UzP-u") == {"uzp"}
    assert keys("Molimo proučiti definicije u Pojmovniku.") == {"uzp"}
    chapter = [re.compile(re.escape("Prihvatljive kategorije troškova"), re.IGNORECASE)]
    assert keys("navedeno u poglavlju „Prihvatljive kategorije troškova“", chapter) == {"uzp"}


def test_version_dependency_and_no_reference():
    assert keys("Navedeno je pojašnjeno u 2. izmjeni Poziva.") == {"izmjena"}
    assert keys("Relevantni su podaci za godinu n-1.") == {"none"}

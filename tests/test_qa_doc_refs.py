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


def test_annex_names_are_call_specific():
    # Prilog 7 is the guarantee in KI but the savings calculation in Tranzicija 2022;
    # in Tranzicija 2024 the savings calculation is Obrazac 7.
    text = "Vidi Proračun ušteda."
    assert "prilog_7" not in detect(text, call="npoo_ki")
    assert "prilog_7" in detect(text, call="npoo_tranzicija_2022")
    assert "obrazac_7" in detect(text, call="npoo_tranzicija_2024")
    assert "obrazac_6" in detect("prema Investicijskoj studiji", call="npoo_tranzicija_2024")
    assert keys("Obračun prema PMF metodi.") == {"prilog_6"}  # KI default


def test_availability_comes_from_the_manifest():
    from croer.data.manifest import ManifestEntry
    from croer.ingestion.qa_doc_refs import available, dependency_counts

    rows = [
        ManifestEntry("npoo_ki/guidelines/UzP.pdf", 1, "a"),
        ManifestEntry("npoo_ki/annexes/Prilog 3. Postupak dodjele.pdf", 1, "b"),
        ManifestEntry("npoo_ki/notices/poziv_stranica.pdf", 1, "c"),
        ManifestEntry("npoo_tranzicija_2024/annexes/Prilog 5_x.pdf", 1, "d"),
    ]
    have = available("npoo_ki", rows)
    assert have == {"uzp", "prilog_3", "obavijest"}
    refs = [
        {"docs": {"prilog_3": ""}},  # in corpus
        {"docs": {"prilog_5": ""}},  # missing call file
        {"docs": {"uzp": "", "eu_uredba": ""}},  # external act
        {"docs": {"none": ""}},
    ]
    d = dependency_counts(refs, "npoo_ki", have)
    assert (d["missing_call_files"], d["external_legal_acts"], d["any_unavailable"]) == (1, 1, 2)
    assert d["only_unavailable"] == 1

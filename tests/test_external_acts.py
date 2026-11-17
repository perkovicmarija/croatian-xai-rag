"""Tests for detecting external legal acts in official answers."""

from croer.ingestion.external_acts import eu_number_types, external_acts
from croer.ingestion.qa_doc_refs import detect, is_external_only


def test_eu_numbers_both_styles_and_gber():
    t = "sukladno čl. 2. Uredbe Komisije (EU) br. 651/2014 te Uredbe 2015/1017 i Uredbe GBER"
    assert external_acts(t) == ["EU 2015/1017", "EU 651/2014"]


def test_several_numbers_in_one_mention_and_types():
    t = "Uredbe Vijeća (EZ) br. 1184/2006 i (EZ) br. 1224/2009; Direktiva 2012/27/EU"
    assert external_acts(t) == ["EU 1184/2006", "EU 1224/2009", "EU 2012/27"]
    types = eu_number_types("Uredbe GBER u skladu s Preporukom Komisije 2003/361/EZ")
    assert types == {"EU 2003/361": "recommendation"}


def test_narodne_novine_citations_are_not_eu_numbers():
    t = "Uredbi o procjeni utjecaja zahvata na okoliš (NN 061/2014, NN 3/2017)"
    assert external_acts(t) == ["Uredba o procjeni utjecaja zahvata na okoliš"]


def test_croatian_acts_in_any_case_form_and_annex_name_is_not_a_law():
    t = (
        "prema Zakonu o gradnji (NN 153/13) i Pravilnikom o jednostavnim i drugim građevinama "
        "i radovima; vidi Pravila za neobveznike Zakona o javnoj nabavi"
    )
    assert external_acts(t) == [
        "Pravilnik o jednostavnim i drugim građevinama i radovima",
        "Zakon o gradnji",
    ]


def test_croatian_names_of_eu_regulations_and_aid_types():
    assert external_acts("Uredba o općem skupnom izuzeću (skraćeno GBER)") == ["EU 651/2014"]
    assert external_acts("de minimis potpore nisu prihvatljive") == []  # an aid type, not an act
    assert external_acts("Uredba o potporama male vrijednosti 2023/2831") == ["EU 2023/2831"]


def test_unlisted_title_is_kept_for_review():
    assert external_acts("sukladno Zakonu o novom propisu, stavak 2.") == [
        "Zakon o novom propisu [unlisted]"
    ]


def test_external_only_flag():
    only_law = detect("Primjenjuje se Zakon o računovodstvu.")
    assert set(only_law) == {"zakon"} and is_external_only(only_law)
    mixed = detect("Kako je navedeno u UzP-u i Uredbi GBER")
    assert set(mixed) == {"uzp", "eu_uredba"} and not is_external_only(mixed)
    assert not is_external_only(detect("Da."))  # no reference at all

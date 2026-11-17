"""Tests for answer post-processing."""

import pytest

from croer.generation.parsing import clean_answer, extract_citations

EUROLLM = "Odgovor: Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]"


@pytest.mark.parametrize(
    "raw",
    [
        EUROLLM,
        "**Odgovor:** Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]",
        "odgovor - Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]",
        "Answer: Odgovor: Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]",
        "  Odgovor – Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]",
    ],
)
def test_leading_labels_are_removed(raw):
    assert (
        clean_answer(raw) == "Rok za podnošenje zahtjeva nije naveden u danim dokumentima.  \n[D1]"
    )


def test_word_odgovor_inside_the_answer_is_kept():
    text = "Odgovor na ovo pitanje ovisi o datumu podnošenja [D2]."
    assert clean_answer(text) == text
    assert clean_answer("Zahtjev se podnosi u roku od 30 dana [D1].") == (
        "Zahtjev se podnosi u roku od 30 dana [D1]."
    )


def test_label_only_is_not_turned_into_empty_string():
    assert clean_answer("Odgovor:") == "Odgovor:"


def test_citations_in_order_without_duplicates():
    assert extract_citations("A [D2]. B [D1, D3]. C [D2]") == ["D2", "D1", "D3"]
    assert extract_citations(EUROLLM) == ["D1"]
    assert extract_citations("bez citata") == []

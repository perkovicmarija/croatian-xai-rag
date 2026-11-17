"""Tests for the UzP (guidelines) parser."""

import pytest

from croer.ingestion.guidelines_parser import (
    DEFAULT_PDF,
    Line,
    highlight_segments,
    locate_headings,
    parse_guidelines,
    parse_toc,
)


def line(text, start, x0=71.0, bold=False, size=12.0, hl=None, y0=100.0):
    return Line(text, start, x0, y0, bold, size, hl or [False] * len(text))


def test_highlight_runs_merge_across_whitespace_only():
    a = "stari tekst novi"
    b = "nastavak ostalo"
    text = a + "\n" + b
    lines = [
        line(a, 0, hl=[False] * 12 + [True] * 4),
        line(b, len(a) + 1, hl=[True] * 8 + [False] * 7),
    ]
    segs = highlight_segments(text, lines)
    assert [s["text"] for s in segs] == ["novi\nnastavak"]
    assert text[segs[0]["char_start"] : segs[0]["char_end"]] == "novi\nnastavak"


def test_toc_levels_and_two_line_entries():
    toc_page = [
        line("Sadržaj", 0, bold=True),
        line("Opće informacije ........ 4", 10, x0=71, bold=True),
        line("Zahtjevi koji se odnose na sposobnost", 40, x0=82, bold=True),
        line("projekta ........ 19", 80, x0=82, bold=True),
    ]
    entries, toc_pages = parse_toc([toc_page])
    assert toc_pages == [1]
    assert [(e.title, e.level, e.page) for e in entries] == [
        ("Opće informacije", 1, 4),
        ("Zahtjevi koji se odnose na sposobnost projekta", 2, 19),
    ]


def test_heading_must_match_exactly_not_list_item():
    from croer.ingestion.guidelines_parser import TocEntry

    page = [
        line("Faza 1. Procjena prijedloga;", 0, bold=True),  # bold list item
        line("Faza 1. Procjena prijedloga", 50, bold=True),  # real heading
    ]
    heads, issues = locate_headings([TocEntry("Faza 1. Procjena prijedloga", 2, 1)], [page], [])
    assert issues == [] and heads[0].char_start == 50


def test_missing_heading_is_reported_not_guessed():
    from croer.ingestion.guidelines_parser import TocEntry

    heads, issues = locate_headings([TocEntry("Nepostojeći naslov", 1, 1)], [[]], [])
    assert heads == [] and issues[0]["problem"] == "heading_not_found"


# --------------------------------------------------------------------------- real PDF

needs_pdf = pytest.mark.skipif(not DEFAULT_PDF.exists(), reason="UzP PDF not in data/raw")


@pytest.fixture(scope="module")
def uzp():
    return parse_guidelines()


@needs_pdf
def test_real_uzp_all_toc_headings_found(uzp):
    assert len(uzp.pages) == 58
    assert len(uzp.toc) == 52 and len(uzp.headings) == 52
    assert uzp.issues == []


@needs_pdf
def test_real_uzp_header_and_footer_removed(uzp):
    for p in uzp.pages:
        assert "2. Izmjena Poziva" not in p.text.splitlines()[:1]
        assert "Stranica " not in p.text


@needs_pdf
def test_real_uzp_known_highlight(uzp):
    """2. izmjena changed 'Troškovi plaća osoblja' (notice of 11. 5. 2022.)."""
    p26 = uzp.pages[25]
    assert p26.section_at_start == ["Pravila poziva", "Prihvatljive kategorije troškova"]
    assert any("prethode predaji projektnog prijedloga" in h["text"] for h in p26.highlights)

"""Layout parser: strike/highlight detection, valid text, headings, table check and fallback.

Synthetic PDFs built with PyMuPDF; no Docling, no network.
"""

import pytest

pymupdf = pytest.importorskip("pymupdf")

from croer.ingestion import pdf_layout as L

FS = 11


def make_page(tmp_path, draw):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    draw(page)
    path = tmp_path / "t.pdf"
    doc.save(path)
    return path, pymupdf.open(path)[0]


def word_box(page, word):
    return page.search_for(word)[0]


def strike(page, rect, thickness=0.6, x1=None):
    y = rect.y1 - 0.30 * FS - thickness / 2 - 0.2 * FS  # mid letter height above baseline
    page.draw_rect(pymupdf.Rect(rect.x0, y, x1 or rect.x1, y + thickness), color=None,
                   fill=(0, 0, 0))


def test_strike_highlight_and_footnote_line(tmp_path):
    def draw(page):
        page.draw_rect(pymupdf.Rect(150, 88, 330, 103), color=None, fill=(1, 1, 0))
        page.insert_text((72, 100), "prijavitelja u 2023. godini za koju prijavitelj ima",
                         fontsize=FS)
        page.insert_text((72, 780), "EBITDA = POSLOVNI PRIHODI", fontsize=FS)

    path, page = make_page(tmp_path, draw)
    doc = pymupdf.open(path)
    p = doc[0]
    strike(p, word_box(p, "2023."))
    fn = word_box(p, "PRIHODI")
    strike(p, fn, thickness=1.5, x1=526)  # separator line running far past the text
    doc.save(tmp_path / "t2.pdf")
    page = pymupdf.open(tmp_path / "t2.pdf")[0]

    chars = L.page_chars(page)
    thin, yellow = L.page_segments(page)
    accepted = L.mark_chars(chars, thin, yellow)
    struck = "".join(c.c for c in chars if c.struck)
    assert struck == "2023."
    assert len(accepted) == 1
    assert not any(c.struck for c in chars if c.cy > 700)  # footnote not struck
    hl = "".join(c.c for c in chars if c.highlighted)
    assert "za koju" in hl

    line = [c for c in chars if c.cy < 200]
    m = L.transfer_marks("prijavitelja u 2023. godini za koju prijavitelj ima", line)
    assert m.text == "prijavitelja u godini za koju prijavitelj ima"
    assert m.deleted_text == ["2023."]
    assert any("za koju" in a for a in m.added_text)
    assert "~~2023.~~" in m.review


def test_hyphen_artefact_next_to_strike_is_removed(tmp_path):
    def draw(page):
        page.insert_text((72, 100), "za 2023. godinu prije", fontsize=FS)

    path, page = make_page(tmp_path, draw)
    doc = pymupdf.open(path)
    strike(doc[0], word_box(doc[0], "2023."))
    doc.save(tmp_path / "t2.pdf")
    page = pymupdf.open(tmp_path / "t2.pdf")[0]
    chars = L.page_chars(page)
    L.mark_chars(chars, *L.page_segments(page))
    # Azure-like text: the strike line was read as a hyphen
    m = L.transfer_marks("za 2023- godinu prije", chars)
    assert m.text == "za godinu prije"


@pytest.mark.parametrize("text, last, expected", [
    ("1.8. Vrste, iznosi i intenziteti potpora", None, (2, "1.8", "numbering")),
    ("5.2.1. Prihvatljivi troškovi", 2, (3, "5.2.1", "numbering")),
    ("5. ODRŽIVOST PROJEKTA", None, (1, "5", "numbering")),
    ("A) Regionalne potpore za ulaganje", 2, (3, "A)", "letter_below_numbered")),
    ("Članak 7.", None, (2, "Članak 7", "article")),
    ("Napomena:", 1, (2, None, "unnumbered_below_numbered")),
])
def test_heading_level(text, last, expected):
    assert L.heading_level(text, last) == expected


def _ruled_table(page, x0, y0, widths, heights):
    xs = [x0]
    for w in widths:
        xs.append(xs[-1] + w)
    ys = [y0]
    for h in heights:
        ys.append(ys[-1] + h)
    for y in ys:
        page.draw_rect(pymupdf.Rect(xs[0], y, xs[-1], y + 0.5), color=None, fill=(0.2, 0.5, 0.6))
    for x in xs:
        page.draw_rect(pymupdf.Rect(x, ys[0], x + 0.5, ys[-1]), color=None, fill=(0.2, 0.5, 0.6))
    return xs, ys


def _docling_doc(cells, box, page_h=842):
    l, t, r, b = box
    return {
        "body": {"children": [{"$ref": "#/tables/0"}]},
        "texts": [], "groups": [],
        "tables": [{"self_ref": "#/tables/0", "label": "table", "children": [],
                    "content_layer": "body",
                    "prov": [{"page_no": 1, "bbox": {"l": l, "t": page_h - t, "r": r,
                                                     "b": page_h - b,
                                                     "coord_origin": "BOTTOMLEFT"}}],
                    "data": {"table_cells": cells}}],
    }


def _cell(r, c, text, box):
    return {"start_row_offset_idx": r, "end_row_offset_idx": r + 1, "start_col_offset_idx": c,
            "end_col_offset_idx": c + 1, "text": text,
            "bbox": {"l": box[0], "t": box[1], "r": box[2], "b": box[3],
                     "coord_origin": "TOPLEFT"}}


def test_table_fallback_to_azure_when_docling_fails(tmp_path, monkeypatch):
    def draw(page):
        _ruled_table(page, 72, 100, [100, 100], [20, 20])
        page.insert_text((80, 114), "Regija", fontsize=FS)
        page.insert_text((180, 114), "Intenzitet", fontsize=FS)
        page.insert_text((80, 134), "Zagreb", fontsize=FS)
        page.insert_text((180, 134), "45", fontsize=FS)

    path, _ = make_page(tmp_path, draw)
    box = (72, 100, 272.5, 140.5)
    # Docling: value shifted into a third column -> shape check fails
    bad = [_cell(0, 0, "Regija", (72, 100, 172, 120)), _cell(0, 1, "Intenzitet", (172, 100, 272, 120)),
           _cell(1, 0, "Zagreb", (72, 120, 172, 140)), _cell(1, 2, "45", (172, 120, 272, 140))]
    az_table = {"cells": [
        {"rowIndex": r, "columnIndex": c, "content": t,
         "boundingRegions": [{"polygon": [x0 / 72, y0 / 72, x1 / 72, y0 / 72, x1 / 72,
                                          y1 / 72, x0 / 72, y1 / 72]}]}
        for r, c, t, (x0, y0, x1, y1) in [
            (0, 0, "Regija", (72, 100, 172, 120)), (0, 1, "Intenzitet", (172, 100, 272, 120)),
            (1, 0, "Zagreb", (72, 120, 172, 140)), (1, 1, "45", (172, 120, 272, 140))]]}
    monkeypatch.setattr(L, "azure_page_tables", lambda pdf, n: [
        {"box": box, "table": az_table, "api_version": "2024-11-30",
         "model_id": "prebuilt-layout", "cache_key": "k"}])

    blocks, summary = L.assemble(path, _docling_doc(bad, box))
    t = blocks[0]["table"]
    assert t["docling_check"]["reasons"] == ["shape"]
    assert t["source"] == "azure_di" and t["check"]["passed"]
    assert summary["azure_fallbacks"][0]["used"] == "azure_di"
    assert "| Zagreb | 45 |" in blocks[0]["text"]

    good = [_cell(1, 1, "45", (172, 120, 272, 140)) if c["text"] == "45" else c for c in bad]
    blocks, summary = L.assemble(path, _docling_doc(good, box))
    assert blocks[0]["table"]["source"] == "docling" and not summary["azure_fallbacks"]


def test_underline_is_not_a_row_rule(tmp_path):
    def draw(page):
        _ruled_table(page, 72, 100, [300], [60])
        page.insert_text((80, 120), "Prijavitelj ne unosi vrijednosti ovog pokazatelja", fontsize=FS)
        r = page.search_for("ne unosi vrijednosti")[0]
        page.draw_rect(pymupdf.Rect(r.x0, r.y1 - 1.5, r.x1, r.y1 - 1.0), color=None, fill=(0, 0, 0))
        page.insert_text((80, 145), "Dokaz: Odobren ZNS", fontsize=FS)

    _, page = make_page(tmp_path, draw)
    chars = L.page_chars(page)
    thin, yellow = L.page_segments(page)
    L.mark_chars(chars, thin, yellow)
    grid = L.pdf_grid((72, 100, 372.5, 160.5), thin, chars)
    assert grid["grid_rows"] == 1 and grid["nonempty_rows"] == 1


def test_strike_over_justified_text_with_wide_spaces(tmp_path):
    def draw(page):
        x = 72
        for w in ["pogonu", "koji", "su", "manji", "od", "20%", "nisu"]:
            page.insert_text((x, 100), w, fontsize=FS)
            x += pymupdf.get_text_length(w, fontsize=FS) + 12  # wide justified spaces

    path, _ = make_page(tmp_path, draw)
    doc = pymupdf.open(path)
    p = doc[0]
    a, b = word_box(p, "koji"), word_box(p, "20%")
    strike(p, pymupdf.Rect(a.x0, a.y0, b.x1, b.y1))
    doc.save(tmp_path / "t2.pdf")
    page = pymupdf.open(tmp_path / "t2.pdf")[0]
    chars = L.page_chars(page)
    L.mark_chars(chars, *L.page_segments(page))
    assert "".join(c.c for c in chars if c.struck) == "kojisumanjiod20%"


def _text_item(i, label, text, y, marker=None):
    it = {"self_ref": f"#/texts/{i}", "label": label, "text": text, "children": [],
          "content_layer": "body",
          "prov": [{"page_no": 1, "bbox": {"l": 72, "t": 842 - y, "r": 500, "b": 842 - y - 12,
                                           "coord_origin": "BOTTOMLEFT"}}]}
    if marker:
        it["marker"] = marker
    return it


def test_running_header_list_item_dropped_and_article_paragraphs_demoted(tmp_path):
    path, _ = make_page(tmp_path, lambda page: page.insert_text((72, 100), "x", fontsize=FS))
    items = [_text_item(0, "list_item", "Izmjena Poziva", 40, marker="2."),
             _text_item(1, "section_header", "Članak 4.", 100),
             _text_item(2, "section_header", "4.1. Korisnik dostavlja podneske.", 130),
             _text_item(3, "section_header", "Članak 5.", 160)]
    doc = {"body": {"children": [{"$ref": f"#/texts/{i}"} for i in range(4)]},
           "texts": items, "groups": [], "tables": []}
    blocks, summary = L.assemble(path, doc)
    assert [b["type"] for b in blocks] == ["section_header", "text", "section_header"]
    assert blocks[1]["heading_demoted"] == "numbered_paragraph"
    assert summary["running_headers_dropped"][0]["text"] == "2. Izmjena Poziva"


T22_PRILOG3 = (L.RAW_DIR / "npoo_tranzicija_2022" / "annexes"
               / "Prilog 3. Kriteriji postupka dodjele_1 izmjena.pdf")


@pytest.mark.skipif(not T22_PRILOG3.exists(), reason="raw PDF not present")
def test_real_page_justified_strike_tranzicija_2022_prilog3_p14():
    """Criterion 1.6: 'koji su manji od 20%' is struck in a justified line (wide word gaps);
    the three struck 'neto' must stay detected (Marija's manual check, 18 Nov 2026)."""
    page = pymupdf.open(T22_PRILOG3)[13]
    chars = L.page_chars(page)
    L.mark_chars(chars, *L.page_segments(page))
    struck = L.chars_text([c for c in chars if c.struck])
    assert "kojisumanjiod20%" in struck.replace(" ", "")
    assert struck.replace(" ", "").count("neto") == 3


def test_line_break_hyphen():
    f = L.fix_line_break_hyphen
    assert f("za godinu n- 1)") == "za godinu n-1)"
    assert f("u godini m+ 2.") == "u godini m+2."
    assert f("u 2023- godini") == "u 2023- godini"
    assert f("5 - 9,99%") == "5 - 9,99%"


def _tcell(r, c, text):
    return {"row": r, "col": c, "row_span": 1, "col_span": 1, "raw_text": text, "text": text,
            "review": text, "deleted_text": [], "added_text": [], "box": None}


def test_continuation_row_merged_into_previous_page_table():
    prev = {"page": 9, "type": "table", "table": {"cells": [
        _tcell(0, 0, "Pokazatelj"), _tcell(0, 1, "Opis"),
        _tcell(1, 0, "Prihod"), _tcell(1, 1, "Prihod od prodaje")]}}
    cur = {"page": 10, "type": "table", "table": {"cells": [
        _tcell(0, 0, ""), _tcell(0, 1, "ostali dostupni izvori"),
        _tcell(1, 0, "Broj inovacija"), _tcell(1, 1, "Pokazatelj mjeri")]}}
    blocks = [prev, cur]
    merged = L.merge_continuation_rows(blocks)
    assert merged == [{"page": 10, "into_page": 9}]
    assert prev["table"]["cells"][3]["text"] == "Prihod od prodaje ostali dostupni izvori"
    assert [c["row"] for c in cur["table"]["cells"]] == [0, 0]
    assert "←" not in L.render_table(cur["table"]["cells"], "text", markers=False)


def test_strike_running_past_the_word_is_accepted(tmp_path):
    def draw(page):
        page.insert_text((72, 100), "Izvod ne smije biti stariji od 10 dana od prije dana",
                         fontsize=FS)

    path, _ = make_page(tmp_path, draw)
    doc = pymupdf.open(path)
    p = doc[0]
    r = p.search_for("od prije")[0]
    od = pymupdf.Rect(r.x0, r.y0, r.x0 + pymupdf.get_text_length("od", fontsize=FS), r.y1)
    strike(p, od, x1=od.x1 + 5)  # runs over the following space
    doc.save(tmp_path / "t2.pdf")
    page = pymupdf.open(tmp_path / "t2.pdf")[0]
    chars = L.page_chars(page)
    L.mark_chars(chars, *L.page_segments(page))
    assert "".join(c.c for c in chars if c.struck) == "od"


def test_continuation_row_without_column0_cell():
    prev = {"page": 9, "type": "table", "table": {"cells": [
        _tcell(0, 0, "A"), _tcell(0, 1, "B"), _tcell(0, 2, "C")]}}
    cur = {"page": 10, "type": "table", "table": {"cells": [
        _tcell(0, 2, "nastavak"), _tcell(1, 0, "D"), _tcell(1, 1, "E"), _tcell(1, 2, "F")]}}
    blocks = [prev, cur]
    assert L.merge_continuation_rows(blocks) == [{"page": 10, "into_page": 9}]
    assert prev["table"]["cells"][2]["text"] == "C nastavak"


def test_no_merge_when_column0_is_usually_empty():
    prev = {"page": 6, "type": "table", "table": {"cells": [
        _tcell(0, 0, ""), _tcell(0, 1, "20"), _tcell(0, 2, "Kemikalije")]}}
    cur = {"page": 7, "type": "table", "table": {"cells": [
        _tcell(0, 1, "21"), _tcell(0, 2, "Farmacija"), _tcell(1, 1, "22"),
        _tcell(1, 2, "Guma"), _tcell(2, 0, "D"), _tcell(2, 1, "35"), _tcell(3, 1, "36")]}}
    assert L.merge_continuation_rows([prev, cur]) == []


def test_no_merge_when_previous_table_ends_mid_page():
    prev = {"page": 72, "type": "table", "bbox": [57, 70, 537, 500], "table": {"cells": [
        _tcell(0, 0, "Načela"), _tcell(0, 1, "Načelo ekonomičnosti")]}}
    cur = {"page": 73, "type": "table", "bbox": [57, 70, 537, 700], "table": {"cells": [
        _tcell(0, 1, "Načelo DNSH znači"), _tcell(1, 0, "DNSH"), _tcell(1, 1, "- ublažavanju")]}}
    assert L.merge_continuation_rows([prev, cur], {72: 842.0}) == []


def test_severity_order():
    assert L.severity({"reasons": ["cell_order"]}) < L.severity({"reasons": ["shape"]})
    assert L.severity({"reasons": ["word_recall"]}) < L.severity({"reasons": ["shape"]})
    assert L.severity({"reasons": []}) < L.severity({"reasons": ["cell_order"]})


def test_azure_cells_take_text_from_pdf_layer(tmp_path, monkeypatch):
    def draw(page):
        _ruled_table(page, 72, 100, [100, 100], [20, 20])
        page.insert_text((80, 114), "Regija", fontsize=FS)
        page.insert_text((180, 114), "Intenzitet", fontsize=FS)
        page.insert_text((80, 134), "Zagreb", fontsize=FS)
        page.insert_text((180, 134), "45", fontsize=FS)

    path, _ = make_page(tmp_path, draw)
    box = (72, 100, 272.5, 140.5)
    bad = [_cell(0, 0, "Regija", (72, 100, 172, 120)), _cell(0, 1, "Intenzitet", (172, 100, 272, 120)),
           _cell(1, 0, "Zagreb", (72, 120, 172, 140)), _cell(1, 2, "45", (172, 120, 272, 140))]
    ocr = [(0, 0, "Regija", (72, 100, 172, 120)), (0, 1, "lntenzitet", (172, 100, 272, 120)),
           (1, 0, "Zagrcb", (72, 120, 172, 140)), (1, 1, "45", (172, 120, 272, 140))]
    az_table = {"cells": [
        {"rowIndex": r, "columnIndex": c, "content": t,
         "boundingRegions": [{"polygon": [x0 / 72, y0 / 72, x1 / 72, y0 / 72, x1 / 72,
                                          y1 / 72, x0 / 72, y1 / 72]}]}
        for r, c, t, (x0, y0, x1, y1) in ocr]}
    monkeypatch.setattr(L, "azure_page_tables", lambda pdf, n: [
        {"box": box, "table": az_table, "api_version": "2024-11-30",
         "model_id": "prebuilt-layout", "cache_key": "k"}])
    blocks, _ = L.assemble(path, _docling_doc(bad, box))
    t = blocks[0]["table"]
    assert t["source"] == "azure_di"
    assert "| Zagreb | 45 |" in blocks[0]["text"] and "Zagrcb" not in blocks[0]["text"]
    assert any(c.get("ocr_text") == "Zagrcb" for c in t["cells"])


def test_manual_table_fix_replaces_docling_and_keeps_markup(tmp_path):
    import hashlib

    def draw(page):
        _ruled_table(page, 72, 100, [100, 100], [20, 20])
        page.insert_text((80, 114), "Regija", fontsize=FS)
        page.insert_text((180, 114), "Intenzitet", fontsize=FS)
        page.insert_text((80, 134), "Zagreb", fontsize=FS)
        page.insert_text((180, 134), "45 50", fontsize=FS)

    path, _ = make_page(tmp_path, draw)
    doc = pymupdf.open(path)
    strike(doc[0], word_box(doc[0], "45"))
    doc.save(tmp_path / "t2.pdf")
    path = tmp_path / "t2.pdf"
    box = (72, 100, 272.5, 140.5)
    bad = [_cell(0, 0, "Regija Intenzitet", (72, 100, 272, 120)),
           _cell(1, 0, "Zagreb 45 50", (72, 120, 272, 140))]
    fix = {"fix_id": "t_p1_t0", "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
           "page": 1, "table_bbox": list(box), "method": "prepisano sa slike", "verified_by": "",
           "cells": [{"row": 0, "col": 0, "row_span": 1, "col_span": 1, "text": "Regija",
                      "box": [72, 100, 172, 120]},
                     {"row": 0, "col": 1, "row_span": 1, "col_span": 1, "text": "Intenzitet",
                      "box": [172, 100, 272, 120]},
                     {"row": 1, "col": 0, "row_span": 1, "col_span": 1, "text": "Zagreb",
                      "box": [72, 120, 172, 140]},
                     {"row": 1, "col": 1, "row_span": 1, "col_span": 1, "text": "45 50",
                      "box": [172, 120, 272, 140]}]}
    blocks, summary = L.assemble(path, _docling_doc(bad, box), use_azure=False,
                                 table_fixes=[fix])
    t = blocks[0]["table"]
    assert t["source"] == "manual_fix" and t["manual_fix"]["fix_id"] == "t_p1_t0"
    assert "| Zagreb | 50 |" in blocks[0]["text"] and blocks[0]["deleted_text"] == ["45"]
    assert summary["table_fixes_applied"] == ["t_p1_t0"] and not summary["table_fixes_unmatched"]


def _hcell(r, c, text, header=False, col_span=1):
    return {**_tcell(r, c, text), "header": header, "col_span": col_span}


def test_glossary_row_is_not_a_header():
    t = {"cells": [_hcell(0, 0, "TRL", True), _hcell(0, 1, " ".join(["riječ"] * 40), True),
                   _hcell(1, 0, "Troškovi", False), _hcell(1, 1, "Troškovi su ...", False)]}
    assert L.own_header_rows(t) == 0


def test_repeated_header_and_continuation_row_after_it():
    head = [_hcell(0, 0, "Br.", True), _hcell(0, 1, "Nepravilnost", True),
            _hcell(0, 2, "Opis", True)]
    prev = {"page": 28, "type": "table", "bbox": [60, 50, 535, 800], "table": {"cells": head + [
        _hcell(1, 0, "5."), _hcell(1, 1, "Promjena vlasništva"), _hcell(1, 2, "početak")]}}
    cur = {"page": 29, "type": "table", "bbox": [60, 50, 535, 800], "table": {
        "header_rows": 1, "cells": [
            _hcell(0, 0, "Br."), _hcell(0, 1, "Nepravilnost"), _hcell(0, 2, "Opis"),
            _hcell(1, 2, "nastavak"),
            _hcell(2, 0, "6."), _hcell(2, 1, "Informiranje"), _hcell(2, 2, "opis 6")]}}
    blocks = [prev, cur]
    merged = L.merge_continuation_rows(blocks, {28: 842.0})
    assert merged == [{"page": 29, "into_page": 28}]
    assert prev["table"]["cells"][-1]["text"] == "početak nastavak"
    assert cur["table"]["header_rows"] == 1 and cur["table"]["header_repeated"]
    assert cur["table"]["header"] == ["Br.", "Nepravilnost", "Opis"]
    assert {c["row"] for c in cur["table"]["cells"]} == {0, 1}


def test_continued_table_without_header_inherits_it():
    prev = {"page": 46, "type": "table", "bbox": [70, 60, 550, 790], "table": {"cells": [
        _hcell(0, 0, "RB", True), _hcell(0, 1, "Dokument", True),
        _hcell(1, 0, "10."), _hcell(1, 1, "GFI-POD ili")]}}
    cur = {"page": 47, "type": "table", "bbox": [70, 60, 550, 700], "table": {"cells": [
        _hcell(0, 0, "", True), _hcell(0, 1, "poreza na dohodak", True),
        _hcell(1, 0, "11."), _hcell(1, 1, "Dokazi"), _hcell(2, 0, "12."),
        _hcell(2, 1, "Glavni projekt")]}}
    L.merge_continuation_rows([prev, cur], {46: 842.0})
    assert cur["table"]["header_rows"] == 0 and cur["table"]["header"] == ["RB", "Dokument"]
    assert cur["table"]["header_from_page"] == 46
    assert prev["table"]["cells"][-1]["text"] == "GFI-POD ili poreza na dohodak"


def test_no_merge_when_column0_cells_are_omitted_and_mostly_empty():
    # KI Prilog 6: Docling omits the empty column-0 cells; only section letters fill it
    prev = {"page": 6, "type": "table", "bbox": [76, 70, 533, 800], "table": {"cells": [
        _hcell(0, 1, "20"), _hcell(0, 2, "Kemikalije"), _hcell(0, 3, "9.285")]}}
    cur = {"page": 7, "type": "table", "bbox": [76, 70, 533, 700], "table": {"cells": [
        _hcell(0, 1, "21"), _hcell(0, 2, "Farmacija"), _hcell(0, 3, "16.120"),
        _hcell(1, 1, "22"), _hcell(1, 2, "Guma"), _hcell(1, 3, "7.621"),
        _hcell(2, 0, "D"), _hcell(2, 1, "Opskrba"), _hcell(2, 3, "12.289"),
        _hcell(3, 1, "35"), _hcell(3, 2, "Opskrba"), _hcell(3, 3, "12.289")]}}
    assert L.merge_continuation_rows([prev, cur], {6: 842.0}) == []


def test_multirow_continuation_block_is_merged():
    head = [_hcell(0, 0, "Br.", True), _hcell(0, 1, "Nepravilnost", True)]
    prev = {"page": 28, "type": "table", "bbox": [60, 50, 535, 800], "table": {"cells": head + [
        _hcell(1, 0, "5."), _hcell(1, 1, "a)")]}}
    span = {**_hcell(1, 0, ""), "row_span": 2}
    cur = {"page": 29, "type": "table", "bbox": [60, 50, 535, 800], "table": {
        "header_rows": 1, "cells": [_hcell(0, 0, "Br."), _hcell(0, 1, "Nepravilnost"), span,
                                    _hcell(1, 1, "b)"), _hcell(2, 1, "c)"),
                                    _hcell(3, 0, "6."), _hcell(3, 1, "d)")]}}
    assert L.merge_continuation_rows([prev, cur], {28: 842.0}) == [{"page": 29, "into_page": 28}]
    assert prev["table"]["cells"][-1]["text"] == "a) b) c)"
    assert sorted({c["row"] for c in cur["table"]["cells"]}) == [0, 1]


def test_continuation_detected_by_empty_usual_column():
    # Tranzicija 2022 Prilog 3 p. 13: criterion text continues in column 0, points are empty
    prev = {"page": 12, "type": "table", "bbox": [70, 70, 568, 790], "table": {"cells": [
        _hcell(0, 0, "Kriteriji", True), _hcell(0, 1, "Bodovi", True),
        _hcell(1, 0, "1.3. Udio energije: • < 20 %"), _hcell(1, 1, "0-15")]}}
    cur = {"page": 13, "type": "table", "bbox": [70, 70, 568, 760], "table": {"cells": [
        _hcell(0, 0, "• ≥30% - 35% - 7 bodova"), _hcell(0, 1, ""),
        _hcell(1, 0, "1.4. Udio sekundarne sirovine"), _hcell(1, 1, "0-15"),
        _hcell(2, 0, "1.5. Novi kriterij"), _hcell(2, 1, "0-10")]}}
    assert L.merge_continuation_rows([prev, cur], {12: 842.0}) == [{"page": 13, "into_page": 12}]
    assert prev["table"]["cells"][-2]["text"].endswith("• ≥30% - 35% - 7 bodova")
    assert cur["table"]["header"] == ["Kriteriji", "Bodovi"]

"""Forms reader: amendment markup, merged cells and spreadsheet values (synthetic files)."""

import pytest

docx = pytest.importorskip("docx")
openpyxl = pytest.importorskip("openpyxl")

from docx.enum.text import WD_COLOR_INDEX

from croer.ingestion.forms_parser import form_slug, read_docx, read_xlsx, render


def test_docx_markup_and_tables(tmp_path):
    d = docx.Document()
    d.add_heading("Izjava prijavitelja", level=1)
    p = d.add_paragraph("U godini n-1, pri čemu je n tekuća ")
    p.add_run("fiskalna").font.strike = True
    p.add_run(" godina, ")
    p.add_run("nova odredba").font.highlight_color = WD_COLOR_INDEX.YELLOW
    t = d.add_table(rows=2, cols=3)
    t.cell(0, 0).merge(t.cell(0, 1)).text = "Spojeno zaglavlje"
    t.cell(0, 2).text = "Iznos"
    t.cell(1, 0).text, t.cell(1, 1).text, t.cell(1, 2).text = "a", "b", "100"
    f = tmp_path / "Obrazac 3_test.docx"
    d.save(f)

    blocks, markup = read_docx(f)
    assert blocks[0] == {"type": "heading", "level": 1, "text": "Izjava prijavitelja"}
    assert "tekuća ~~fiskalna~~ godina, <mark>nova odredba</mark>" in blocks[1]["text"]
    assert markup["struck"] == ["fiskalna"] and markup["highlighted"] == ["nova odredba"]
    assert blocks[2]["rows"] == [["Spojeno zaglavlje", "Iznos"], ["a", "b", "100"]]


def test_xlsx_values_formulas_and_dropdowns(tmp_path):
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Skupna izjava"
    ws["A1"], ws["B1"], ws["C1"] = "Prihod", 10, "=B1*2"
    ws.merge_cells("A3:C3")
    ws["A3"] = "Napomena"
    dv = DataValidation(type="list", formula1='"DA,NE"')
    ws.add_data_validation(dv)
    dv.add("D1")
    f = tmp_path / "Obrazac 4_test.xlsx"
    wb.save(f)

    blocks, _ = read_xlsx(f)
    sheet = blocks[0]
    c1 = next(c for c in sheet["cells"] if c["ref"] == "C1")
    assert c1["formula"] == "=B1*2"  # no cached value: openpyxl files are never computed
    assert sheet["merged"] == ["A3:C3"]
    assert sheet["dropdowns"][0]["options"] == '"DA,NE"'
    assert "| Prihod | 10 |" in render(blocks)


@pytest.mark.parametrize("name, slug", [
    ("Obrazac 6_prilog_a_tablica Financijska analiza_1_izmjena.xlsx", "form6a"),
    ("Obrazac 6_ Investicijska studija_TERUG2.docx", "form6"),
    ("Prilog 3_kriteriji postupka dodjele_TERUG2.docx", "annex3"),
    ("Obrazac 2. Izjava prijavitelja o uskladenosti s UzP.docx", "form2"),
])
def test_form_slug(name, slug):
    assert form_slug(name) == slug

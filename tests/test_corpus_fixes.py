"""P1 (call-page dynamic fields) and P3 (Glossary header) fixes, decision 8 Dec 2026."""

from croer.data.corpus import call_page_static, header_is_data, table_rows_text

DEF = "Postupak provjere sukladnosti projektnog prijedloga s administrativnim kriterijima Poziva."


def _cell(r, c, t):
    return {"row": r, "col": c, "row_span": 1, "col_span": 1, "text": t}


def test_glossary_header_is_a_data_row():
    assert header_is_data(["Administrativna provjera", DEF], 2)
    assert header_is_data(["Rok", "kontinuirano od 20. travnja 2022. do 14 dana prije isteka roka"], 2)
    assert not header_is_data(["Prihvatljive projektne aktivnosti",
                               ("Prihvatljive kategorije troškova (lista nije iscrpna i navodi "
                               "moguće prihvatljive aktivnosti)")], 2)
    assert not header_is_data(["Pojam", "Opis"], 2)
    assert not header_is_data(["a", DEF, "c"], 3)
    own = {"cells": [_cell(0, 0, "Administrativna provjera"), _cell(0, 1, DEF),
                     _cell(1, 0, "eNPOO"), _cell(1, 1, "Informatički sustav NPOO.")],
           "header": ["Administrativna provjera", DEF], "header_rows": 1}
    assert table_rows_text(own)[1] == [f"Administrativna provjera: {DEF}",
                                       "eNPOO: Informatički sustav NPOO."]
    inherited = {"cells": [_cell(0, 0, "Poduzeće"), _cell(0, 1, "Svaki subjekt.")],
                 "header": ["Administrativna provjera", DEF], "header_rows": 0}
    assert table_rows_text(inherited)[1] == ["Poduzeće: Svaki subjekt."]


def test_real_header_keeps_labels():
    t = {"cells": [_cell(0, 0, "Pojam"), _cell(0, 1, "Opis"), _cell(1, 0, "A"), _cell(1, 1, "B")],
         "header": ["Pojam", "Opis"], "header_rows": 1}
    assert table_rows_text(t)[1] == ["Pojam: A; Opis: B"]


def test_call_page_dynamic_fields_removed():
    text = ("POVRATAK NA LISTU POZIVA Poziv X Kod poziva: NPOO.1 Verzija poziva: 1 Tip natječaja: "
            "Otvoreni poziv Status: ZATVOREN Datum objave: 01.04.22 Nadležno tijelo: MINGO "
            "Pitanja i odgovori (320) Pretplati se Pogledaj sve Svrha ovog poziva Poticanje. "
            "Obrasci Obrazac 2. Izjava_2.izmjena Poziva Prilozi Prilog 1. Opci uvjeti")
    out, removed = call_page_static(text)
    assert removed == ["back_link", "version", "status", "qa_count", "file_list"]
    assert out == ("Poziv X Kod poziva: NPOO.1 Tip natječaja: Otvoreni poziv Datum objave: "
                   "01.04.22 Nadležno tijelo: MINGO Svrha ovog poziva Poticanje.")
    for bad in ("ZATVOREN", "(320)", "izmjena", "Verzija"):
        assert bad not in out

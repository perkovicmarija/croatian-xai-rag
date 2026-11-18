"""Corpus passages: section paths, merging of short blocks, tables whole or by row."""

from croer.data import corpus as C


def _b(t, text, page=1, level=None, deleted=(), added=()):
    b = {"type": t, "text": text, "page": page, "deleted_text": list(deleted),
         "added_text": list(added)}
    if level:
        b["level"] = level
    return b


def _table(rows, header=None, header_rows=0, caption=None):
    cells = []
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            cells.append({"row": r, "col": c, "row_span": 1, "col_span": 1, "text": v})
    return {"type": "table", "page": 1, "deleted_text": [], "added_text": [],
            "table": {"cells": cells, "header": header or [], "header_rows": header_rows,
                      "caption": caption}}


def test_short_blocks_merge_within_section_and_paths():
    long = " ".join(["riječ"] * 40)
    blocks = [_b("section_header", "2. Pravila", level=1),
              _b("section_header", "2.1. Prihvatljivost", level=2),
              _b("text", "Kratko."), _b("text", long),
              _b("section_header", "2.2. Troškovi", level=2), _b("text", long)]
    ps = C.layout_passages(blocks)
    assert ps[0]["section"] == ["2. Pravila", "2.1. Prihvatljivost"]
    assert ps[0]["text"].startswith("Kratko.\n")
    assert ps[1]["section"] == ["2. Pravila", "2.2. Troškovi"]


def test_short_lead_in_becomes_table_intro_and_small_table_is_one_passage():
    blocks = [_b("section_header", "Intenzitet", level=1),
              _b("text", "Intenzitet ne može prelaziti:"),
              {**_table([["Regija", "Mala"], ["Zagreb", "55"]], header=["Regija", "Mala"],
                        header_rows=1)}]
    ps = C.layout_passages(blocks)
    assert len(ps) == 1 and ps[0]["kind"] == "table"
    assert ps[0]["text"] == "Intenzitet ne može prelaziti:\nRegija: Zagreb; Mala: 55"


def test_glossary_rows_without_header():
    t = _table([["TRL", "razina spremnosti"], ["Troškovi", "izražene količine"]])
    _, rows = C.table_rows_text(t["table"])
    assert rows == ["TRL: razina spremnosti", "Troškovi: izražene količine"]


def test_large_table_split_by_row_with_labels():
    long = " ".join(["opis"] * 120)
    t = _table([["Br.", "Opis"], ["1.", long], ["2.", long], ["3.", long]],
               header=["Br.", "Opis"], header_rows=1, caption="Prilog 1.")
    ps = C.table_passages(t)
    assert [p["kind"] for p in ps] == ["table_row"] * 3
    assert ps[0]["text"].startswith("Prilog 1.\nBr.: 1.; Opis: opis")


def test_split_long_respects_max_words():
    text = ". ".join(["Ovo je rečenica s nekoliko riječi"] * 100) + "."
    assert all(C.n_words(x) <= C.MAX_WORDS for x in C.split_long(text))


def test_reconstruct_text_restores_struck_and_drops_highlighted():
    review = ("Izvor provjere: Obrazac GFI-POD (odnosno ~~DOH~~ <mark>Obrazac P-PPI</mark> "
              "(~~pozicija 4.3.1.~~ <mark>ukupni primici</mark>))")
    assert C.reconstruct_text(review) == \
        "Izvor provjere: Obrazac GFI-POD (odnosno DOH (pozicija 4.3.1.))"

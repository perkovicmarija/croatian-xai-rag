"""Near-duplicates of gold passages are removed from S1 fillers (decision 8 Dec 2026)."""

from croer.data.near_dup import NearDuplicates

RULE = ("Zadnja godina koju je potrebno prikazati je treća godina nakon završetka provedbe "
        "projekta prema uputama obrasca.")
HEADER = "Administrativna provjera postupak provjere sukladnosti projektnog prijedloga s kriterijima"


def _p(pid, text, call="c"):
    return {"passage_id": pid, "doc_id": pid.split("#")[0], "call": call, "text": text}


def test_shared_sentence_and_whole_passage_duplicates():
    ps = {p["passage_id"]: p for p in [
        _p("form#1", "List: RDG. " + RULE + " Ostali podaci se popunjavaju automatski iz tablica."),
        _p("form#2", "List: BILANCA. " + RULE + " Unose se samo žuta polja u tablici bilance."),
        _p("form#3", "List: TOK. Podaci o novčanim tokovima unose se po godinama projekta ovdje."),
        _p("uzp#1", "Načelo nekumulativnosti znači da isti trošak ne smije biti dvaput financiran "
                    "iz javnih izvora ni u jednom obliku."),
        _p("annex3#1", "Načelo nekumulativnosti znači da isti trošak ne smije biti dvaput "
                       "financiran iz javnih izvora ni u jednom obliku!"),
    ]}
    nd = NearDuplicates(ps)
    assert nd.of(["form#1"], list(ps)) == {"form#2": ["form#1"]}
    assert nd.of(["uzp#1"], list(ps)) == {"annex3#1": ["uzp#1"]}
    assert nd.of(["form#3"], list(ps)) == {}


def test_boilerplate_sentence_is_ignored():
    ps = {f"gl#{i}": _p(f"gl#{i}", f"{HEADER} naziv odredbe broj {i}. Pojam{i} znači nešto "
                                   f"posebno{i}.") for i in range(25)}
    nd = NearDuplicates(ps)
    assert nd.frequency(next(iter(nd.sents["gl#0"])), "c") == 25
    assert nd.of(["gl#0"], list(ps)) == {}

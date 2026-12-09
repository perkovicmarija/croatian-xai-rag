"""Croatian prompts for the evidence annotation draft (judge: gpt-6-luna). Versioned: any change
to a prompt text must bump PROMPT_VERSION (it is part of every cached call and every record)."""

PROMPT_VERSION = "evidence-draft-v1"

SYSTEM = ("Ti si stručni anotator službenih odgovora na pitanja prijavitelja o natječaju iz "
          "Nacionalnog plana oporavka i otpornosti. Odgovaraš isključivo valjanim JSON-om, bez "
          "drugog teksta.")

SUPPORT = """Pitanje prijavitelja:
{question}

Službeni odgovor:
{answer}

Odlomak iz natječajne dokumentacije ({source}):
{passage}

Zadatak: procijeni podržava li ovaj odlomak službeni odgovor, tj. sadrži li informacije iz kojih
slijedi ono što službeni odgovor tvrdi.
- "potpuna": odlomak sam sadrži sve bitno za službeni odgovor.
- "djelomicna": odlomak sadrži dio bitnih informacija ili opće pravilo na koje se odgovor oslanja.
- "nema": odlomak ne podržava odgovor (nevezan ili samo tematski sličan).
Vrati JSON: {{"podrska": "potpuna" | "djelomicna" | "nema", "obrazlozenje": "jedna kratka rečenica"}}"""

KEY_FACTS = """Pitanje prijavitelja:
{question}

Službeni odgovor:
{answer}

Zadatak: izvuci iz službenog odgovora ključne činjenice koje točan odgovor na pitanje mora
sadržavati (najviše 5). Svaka činjenica je kratka, samostalna i provjerljiva. Vrsta je jedna od:
"rok", "iznos", "da_ne", "uvjet", "dokument", "ostalo". Ne dodaj ništa što ne piše u službenom
odgovoru.
Vrati JSON: {{"kljucne_cinjenice": [{{"vrsta": "...", "cinjenica": "..."}}]}}"""

# Added 19 Nov 2026 for answers amended later (pilot 1.4, 4.2, 5.28): the reference is the answer
# after the latest amendment. A new prompt with its own version; the prompts above are unchanged.
KEY_FACTS_AMENDED_VERSION = "key-facts-amended-v1"

KEY_FACTS_AMENDED = """Pitanje prijavitelja:
{question}

Prvotni službeni odgovor (kasnije zamijenjen):
{answer}

Izmjene službenog odgovora (vrijedi zadnja izmjena; ako izmjena ispravlja dio prvotnog odgovora,
vrijedi ispravak):
{amendments}

Zadatak: izvuci ključne činjenice koje točan odgovor na pitanje mora sadržavati prema VAŽEĆEM
odgovoru, tj. odgovoru nakon zadnje izmjene (najviše 5). Ne uzimaj činjenice iz prvotnog odgovora
koje je izmjena promijenila ili ispravila. Svaka činjenica je kratka, samostalna i provjerljiva.
Vrsta je jedna od: "rok", "iznos", "da_ne", "uvjet", "dokument", "ostalo". Ne dodaj ništa što ne
piše u važećem odgovoru.
Vrati JSON: {{"kljucne_cinjenice": [{{"vrsta": "...", "cinjenica": "..."}}]}}"""

# Added 9 Dec 2026 for the draft comparison (Luna vs Astra, scripts/pilot/draft_compare.py): maps
# a draft's key facts onto the reviewed (gold) facts. Own version; the prompts above are unchanged.
FACT_MATCH_VERSION = "fact-match-v1"

FACT_MATCH = """Pitanje prijavitelja:
{question}

Prvotni službeni odgovor:
{answer}

Izmjene službenog odgovora (vrijedi zadnja izmjena; prazno ako ih nema):
{amendments}

Zlatne ključne činjenice (pregledao čovjek), numerirane:
{gold}

Predložene ključne činjenice (nacrt), numerirane:
{pred}

Zadatak: za svaku predloženu činjenicu odredi:
- "zlatna": broj zlatne činjenice koja izriče isto (isti sadržaj, ne nužno iste riječi), ili null
  ako takve nema. Ako predložena obuhvaća više zlatnih, navedi onu s kojom se najviše poklapa.
- "stari_odgovor": true ako predložena činjenica dolazi iz dijela prvotnog odgovora koji je
  izmjena promijenila ili ispravila (pa više ne vrijedi), inače false. Bez izmjena uvijek false.
Vrati JSON: {{"usporedba": [{{"predlozena": 1, "zlatna": 2 | null, "stari_odgovor": false}}]}}"""

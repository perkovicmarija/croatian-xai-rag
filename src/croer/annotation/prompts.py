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

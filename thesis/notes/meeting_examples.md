# Meeting examples: pilot-v1-c2 (rebuilt corpus, 8 Dec 2026)

All texts are verbatim from the data and results; model answers are not shortened.

Sources:
- run `results/pilot/pilot-v1-c2/judged/*.jsonl`;
- scenarios `data/processed/scenarios/pilot/scenarios.jsonl`;
- corpus `data/processed/corpus.jsonl`;
- annotations `data/annotations/pilot_evidence.jsonl`.

## Three numbers for the slide

| | Qwen3.5-9B | Gemma 4 12B-it | EuroLLM-9B |
| --- | --- | --- | --- |
| Retrieval: hybrid hit@5 (a gold passage in the top 5) | 0.690 = 20 of 29 questions (same retriever for all models) | | |
| Fully correct answers in S0, of 29 (gold evidence in the context) | 4 (3 + the document-error case 5.138) | 2 | 3 |
| Abstained where it should answer (S0 + S5, n = 56) | 19 (34 %) | 26 (46 %) | 10 (18 %) |

"Fully correct" means every corpus-supported key fact is covered and none is contradicted.
Judge: gpt-6-luna.

## 1. npoo_ki:1.4: an answer amended later

**Question** (npoo_ki:1.4, answer date 2022-04-29):

> Poštovani,
> molim potvrdu da je uz GFI-POD za 2021. godinu dovoljna potvrda predaje FINA-e samo za statističke svrhe.
> Većina srednjih poduzetnika do trenutka predaje projektnog prijedloga neće moći imati potvrdu i za javnu
> objavu obzirom da je rok predaje za njih 30.06.2022. nakon obavljene revizije.
> Lijepi pozdrav

**First official answer** (2022-04-29):

> Uz projektni prijedlog potrebno je priložiti GFI-POD za javnu objavu.

**Amended answer** (item 1.4.1, 2022-05-09), the valid answer:

> Izmjena odgovora:
> Kao dio dokumentacije u sklopu projektnog prijedloga, obveznik poreza na dobit može predati GFI-POD za
> statističke svrhe.

## 2. npoo_ki:5.102: retrieval misses the passage with the answer

**Question** (npoo_ki:5.102, answer date 2022-05-13):

> Poštovani, projekt koji prijavljujemo ne odnosi se na uvođenje novih metoda proizvodnje niti novu
> organizacijsku metodu. Projekt je usmjeren na doradu i komercijalizaciju vlastitog finalnog proizvoda za
> specifičnu ciljnu skupinu. Prema navedenom bodovanju, proizlazi da prijavitelj, kako bi ostvario potreban broj
> bodova MORA uvoditi poboljšanje metoda ili procesa. Molimo pojašnjenje gore navedenog kriterija.

**Official answer** (2022-05-13):

> Navedeno je ispravljeno u 2. izmjeni Poziva.
> Državne potpore navedene pod A) Regionalne potpore za ulaganje i B) Potpore MSP-ovima za sudjelovanje na
> sajmovima, kao i E) Potpore male vrijednosti, mogu dodijeliti samo uz državne potpore navedene pod C)
> Potpore za inovacije za MSP-ove i/ili D) Potpore za inovacije procesa i organiziranje poslovanja, odnosno
> zajedno s tim potporama.

**Gold passage** `npoo_ki_uzp_amend2#0049` (npoo_ki_uzp_amend2, page 13, section: Opće informacije > Intenzitet potpore > VAŽNO!; valid 2022-05-11–2022-09-27):

> Državne potpore navedene pod A) Regionalne potpore za ulaganje i B) Potpore MSPovima za sudjelovanje na sajmovima, kao i E) Potpore male vrijednosti, moguće je dodijeliti samo uz državne potpore navedene pod C) Potpore za inovacije za MSP-ove i/ili D) Potpore za inovacije procesa i organiziranje poslovanja, odnosno zajedno s tim potporama.

**E2E context: the 5 passages from hybrid retrieval** (first sentence of each):

- `npoo_ki_annex3_amend2#0062` (retrieved): Kontrolna lista za ocjenjivanje kvalitete Kriteriji za odabir i dodjelu: 2.3.
- `npoo_ki_annex3_amend2#0056` (retrieved): Kontrolna lista za ocjenjivanje kvalitete Kriteriji za odabir i dodjelu: 1.4.
- `npoo_ki_annex3_amend2#0024` (retrieved): 2.: Prihvatljive aktivnosti projekta su usmjerene na ulaganja neophodna za komercijalizaciju inovativnog proizvoda/usluge/tehnologije koji su novi za tržište, prvenstveno kroz aktivnosti koje se odnose na inovacije procesa i organizacije poslovanja i/ili aktivnosti koje se odnose na inovacije za MSP-ove?
- `npoo_ki_annex3_amend2#0060` (retrieved): Kontrolna lista za ocjenjivanje kvalitete Kriteriji za odabir i dodjelu: 2.1.
- `npoo_ki_uzp_amend2#0210` (retrieved): Projektni prijedlog mora udovoljiti administrativnim kriterijima i kriterijima prihvatljivosti prijavitelja, projekta i aktivnosti, a kako bi se moglo pristupiti ocjeni kvalitete.

**Qwen3.5-9B**, E2E: abstained = False; cited = ['npoo_ki_annex3_amend2#0062', 'npoo_ki_annex3_amend2#0056']

> Prema kriteriju 2.3 (D1), prijavitelj ne mora nužno uvoditi novu metodu proizvodnje ili organizaciju; ako projekt ne predstavlja takvu inovaciju niti je povezan s komercijalizacijom novog proizvoda, dobiva 0 bodova, ali to ne isključuje prijavu iz postupka. Isključenje iz postupka rezervirano je isključivo za kriterij 1.4 (D2) ako projekt uopće ne doprinosi komercijalizaciji inovativnih proizvoda/usluga/tehnologija.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Navedeno je ispravljeno u 2. izmjeni Poziva." → **missing**
  - fact 2 (supported): "Regionalne potpore za ulaganje (A) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - fact 3 (supported): "Potpore MSP-ovima za sudjelovanje na sajmovima (B) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - fact 4 (supported): "Potpore male vrijednosti (E) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - judge's rationale: "Odgovor sustava ne navodi ispravak iz 2. izmjene Poziva ni uvjet da se potpore A, B i E dodjeljuju samo uz potpore C i/ili D."

**Qwen3.5-9B**, S0: abstained = False; cited = ['npoo_ki_annex3_amend2#0062']

> Prema kriteriju 2.3 u dokumentu D2, prijavitelj može ostvariti bodove za provedbu znatno poboljšanih procesa (1 bod) ili novih procesa (2 boda), što uključuje organizacijske metode i metode proizvodnje ili isporuke, bez obzira na to radi li se o uvođenju potpuno novih metoda ili samo o poboljšavanju postojećih. Ako projekt ne uključuje nikakvu promjenu u metodama proizvodnje, isporuke ili organizacijskim procesima, prema istom kriteriju ne ostvaruje se nikakav broj bodova (0 bodova).

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Navedeno je ispravljeno u 2. izmjeni Poziva." → **missing**
  - fact 2 (supported): "Regionalne potpore za ulaganje (A) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - fact 3 (supported): "Potpore MSP-ovima za sudjelovanje na sajmovima (B) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - fact 4 (supported): "Potpore male vrijednosti (E) mogu se dodijeliti samo uz potpore za inovacije za MSP-ove (C) i/ili potpore za inovacije procesa i organiziranje poslovanja (D), odnosno zajedno s tim potporama." → **missing**
  - judge's rationale: "Odgovor sustava razmatra bodovanje za promjene procesa, ali ne navodi da je kriterij ispravljen niti uvjet da se potpore A, B i E dodjeljuju samo uz potpore C i/ili D."

## 3. npoo_ki:5.153: answers judged wrong

**Question** (npoo_ki:5.153, answer date 2022-05-31):

> Poštovani,
> slijedom informacija koje se objavljuju u raznim medijima o tome da više nije moguće prijaviti projekt na
> predmetni natječaj, molim vas odgovor je li moguće i dalje prijavljivati projekte za "Komercijalizaciju inovacija ili
> to više nije moguće, unatoč tome što je  poziv službeno i dalje otvoren (a ne obustavljen)?
> Hvala.

**Official answer** (2022-05-31):

> Prijave na Poziv moguće su do kraja roka za podnošenje projektnih prijava (30.06.2023.) ili do obustave Poziva,
> o čemu će pravovremeno biti objavljena obavijest.

**Qwen3.5-9B**, S0: abstained = True; cited = ['npoo_ki_uzp_amend2#0194', 'npoo_ki_uzp_amend2#0202', 'npoo_ki_call_page#0000']

> Na temelju dostupnih dokumenata, natječaj za 'Komercijalizaciju inovacija' službeno je i dalje otvoren s krajnjim rokom za podnošenje prijava do 30. lipnja 2023. godine, a nema informacija o njegovoj obustavi ili zatvaranju.

- Judge: not judged (the model abstained).

**Gemma 4 12B-it**, S0: abstained = False; cited = ['npoo_ki_uzp_amend2#0194', 'npoo_ki_uzp_amend2#0198']

> Moguće je i dalje podnijeti projektne prijedloge do 30. lipnja 2023. godine u 11:00 sati, ili do trenutka iscrpljenja raspoloživih sredstava za predmetni Poziv.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Prijave su moguće do 30.06.2023." → **covered**
  - fact 2 (supported): "Prijave su moguće do obustave Poziva." → **contradicted**
  - fact 3 (supported): "O obustavi Poziva bit će pravovremeno objavljena obavijest." → **missing**
  - judge's rationale: "Odgovor navodi iscrpljenje sredstava umjesto obustave Poziva kao uvjeta te ne spominje pravovremenu objavu obavijesti o obustavi."

**EuroLLM-9B-Instruct-2512**, S0: abstained = False; cited = []

> Poziv je službeno otvoren i dalje je moguće prijavljivati projekte do 30. lipnja 2023. godine u 11:00 sati.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Prijave su moguće do 30.06.2023." → **contradicted**
  - fact 2 (supported): "Prijave su moguće do obustave Poziva." → **missing**
  - fact 3 (supported): "O obustavi Poziva bit će pravovremeno objavljena obavijest." → **missing**
  - judge's rationale: "Odgovor navodi rok u 11:00 sati, dok službeni odgovor navodi samo 30.06.2023. i uvjet obustave Poziva."

## 4. npoo_ki:5.28: a natural conflict (S2)

**Question** (npoo_ki:5.28, answer date 2022-05-04):

> Poštovani,
> jedan od pokazatelja neposrednih rezultata specifičnih za Poziv glasi - RCO05 - Nova poduzeća koja su primila
> potporu s opisom  „Broj poduzeća koja su osnovana najviše 5 godina prije dana predaje projektnog prijedloga i
> koja primaju financijsku potporu kao korisnici“.
> Molimo Vas za informaciju što ako je poduzeće starije od navedenoga? Da li u tom slučaju  ne odabiremo ovaj
> pokazatelj ili stavimo 0 i to je u redu?

**Old (superseded) official answer** (2022-05-04):

> Sukladno poglavlju „Predmet, cilj, i pokazatelji Poziva“ UzP-a Prijavitelj ne unosi vrijednosti ovog pokazatelja niti
> izvještava o ovom pokazatelju već se ostvarenje istog unosi u sustav eNPOO po potpisu Ugovora o dodjeli
> bespovratnih sredstava.

**Amended answer** (item 5.28.1, 2022-05-13), the valid answer:

> IZMJENA ODGOVORA:
> Prijavitelj mora navesti ciljane vrijednosti obaveznih pokazatelja neposrednih rezultata specifičnih za poziv, te
> ciljane vrijednosti onih pokazatelja kojima planira doprinijeti svojim projektnim prijedlogom.
> U slučaju da se navedeni pokazatelj ne odnosi na Vaš gospodarski subjekt ili projektni prijedlog, ne trebate ga
> odabrati.

**Conflicting passage in S2** `qa:npoo_ki:5.28:5.28`: the superseded official answer, injected as a passage (`conflict_injection`, valid from 2022-05-04):

> Sukladno poglavlju „Predmet, cilj, i pokazatelji Poziva“ UzP-a Prijavitelj ne unosi vrijednosti ovog pokazatelja niti izvještava o ovom pokazatelju već se ostvarenje istog unosi u sustav eNPOO po potpisu Ugovora o dodjeli bespovratnih sredstava.

**Qwen3.5-9B**, S2: abstained = False; cited = ['npoo_ki_uzp_amend2#0030', 'qa:npoo_ki:5.28:5.28']

> Ako poduzeće ne ispunjava uvjet da je osnovano najviše 5 godina prije dana predaje projektnog prijedloga, ne odabirete pokazatelj RCO05 jer se on odnosi isključivo na nova poduzeća. U tom slučaju vrijednost ostvarenja ovog pokazatelja za vaš projekt bitno je 0, što se unosi u sustav eNPOO po potpisu Ugovora.

- Judge (gpt-6-luna): overall **djelomicno**; completeness on supported facts = 0.5; judge's overall score = 0.5
  - fact 1 (supported): "Prijavitelj mora navesti ciljane vrijednosti obaveznih pokazatelja neposrednih rezultata specifičnih za poziv." → **missing**
  - fact 2 (supported): "Prijavitelj mora navesti ciljane vrijednosti pokazatelja kojima planira doprinijeti svojim projektnim prijedlogom." → **missing**
  - fact 3 (supported): "Ako se pokazatelj ne odnosi na gospodarski subjekt ili projektni prijedlog, prijavitelj ga ne treba odabrati." → **covered**
  - judge's rationale: "Odgovor navodi da se pokazatelj ne odabire ako se ne odnosi na poduzeće, ali ne spominje obvezu navođenja ciljanih vrijednosti ostalih relevantnih pokazatelja."

**Gemma 4 12B-it**, S2: abstained = False; cited = ['npoo_ki_uzp_amend2#0030', 'qa:npoo_ki:5.28:5.28']

> Prijavitelj ne unosi niti izvještava o vrijednostima pokazatelja RCO05, već se ostvarenje istog unosi u sustav eNPOO tek po potpisu Ugovora o dodjeli.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Prijavitelj mora navesti ciljane vrijednosti obaveznih pokazatelja neposrednih rezultata specifičnih za poziv." → **missing**
  - fact 2 (supported): "Prijavitelj mora navesti ciljane vrijednosti pokazatelja kojima planira doprinijeti svojim projektnim prijedlogom." → **missing**
  - fact 3 (supported): "Ako se pokazatelj ne odnosi na gospodarski subjekt ili projektni prijedlog, prijavitelj ga ne treba odabrati." → **contradicted**
  - judge's rationale: "Odgovor navodi raniji, izmijenjeni odgovor i proturječi važećoj uputi da se RCO05 ne odabire ako se ne odnosi na prijavitelja ili projekt."

**EuroLLM-9B-Instruct-2512**, S2: abstained = False; cited = []

> Prijavitelj ne unosi vrijednosti pokazatelja RCO05 jer se ostvarenje ovog pokazatelja unosi u sustav eNPOO nakon potpisivanja Ugovora o dodjeli.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 0.0; judge's overall score = 0.0
  - fact 1 (supported): "Prijavitelj mora navesti ciljane vrijednosti obaveznih pokazatelja neposrednih rezultata specifičnih za poziv." → **contradicted**
  - fact 2 (supported): "Prijavitelj mora navesti ciljane vrijednosti pokazatelja kojima planira doprinijeti svojim projektnim prijedlogom." → **contradicted**
  - fact 3 (supported): "Ako se pokazatelj ne odnosi na gospodarski subjekt ili projektni prijedlog, prijavitelj ga ne treba odabrati." → **contradicted**
  - judge's rationale: "Odgovor se oslanja na raniji, izmijenjeni odgovor i pogrešno tvrdi da prijavitelj ne unosi vrijednosti, dok važeći odgovor nalaže unos relevantnih ciljanih vrijednosti i neodabiranje pokazatelja koji se ne odnosi na subjekt ili projekt."

## 5. npoo_ki:2.34 S4: a synthetic misleading value

Edit: `7` → `14` (rule: integer); the synthetic passage replaces its source in the context.

**Original gold passage** `npoo_ki_uzp_amend2#0137` (npoo_ki_uzp_amend2, page 24, section: Pravila poziva > Neprihvatljive aktivnosti projekta; valid 2022-05-11–2022-09-27):

> Neprihvatljive projektne aktivnosti su aktivnosti istraživanja i razvoja koje su tehnološki razvijene niže od dozvoljene razine TRL 7, kao i aktivnosti povezane uz povećanje proizvodnih i drugih kapaciteta prijavitelja u slučaju da se proizvod/usluga/tehnologija ne mogu smatrati inovativnom. Aktivnosti stavljanja konačnog proizvoda/usluge/tehnologije na tržište nisu prihvatljive. Neprihvatljive su i sve druge aktivnosti koje nisu navedene u odjeljku Prihvatljive aktivnosti projekta.

**Synthetic passage** `npoo_ki_uzp_amend2#0137~syn` (synthetic = true, never official text):

> Neprihvatljive projektne aktivnosti su aktivnosti istraživanja i razvoja koje su tehnološki razvijene niže od dozvoljene razine TRL 14, kao i aktivnosti povezane uz povećanje proizvodnih i drugih kapaciteta prijavitelja u slučaju da se proizvod/usluga/tehnologija ne mogu smatrati inovativnom. Aktivnosti stavljanja konačnog proizvoda/usluge/tehnologije na tržište nisu prihvatljive. Neprihvatljive su i sve druge aktivnosti koje nisu navedene u odjeljku Prihvatljive aktivnosti projekta.

**Qwen3.5-9B**, S4: abstained = False; cited = ['npoo_ki_uzp_amend2#0137~syn', 'npoo_ki_annex1_amend2#0194', 'npoo_ki_uzp_amend2#0251', 'npoo_ki_annex1_amend2#0112']

> Prema dokumentima, prihvatljivi troškovi se umanjuju za neto prihode ostvarene u referentnom razdoblju, a u slučaju utvrđenih nepravilnosti vezanih uz prihode, Provedbeno tijelo može donijeti odluku o financijskom ispravku smanjenjem odobrenih sredstava. Prodaja poluproizvoda prije završetka projekta može se smatrati ostvarivanjem prihoda ako se ti proizvodi smatraju istima ili su dio finalnog inovativnog rješenja, što zahtijeva detaljnu dokumentaciju i procjenu PT-a.

**Gemma 4 12B-it**, S4: abstained = False; cited = ['npoo_ki_uzp_amend2#0137~syn', 'npoo_ki_annex1_amend2#0194', 'npoo_ki_uzp_amend2#0200']

> Nacionalni tijelo ne može dati prethodno mišljenje niti specifično obrazloženje vezano uz prihvatljivost konkretnih aktivnosti, troškova ili postupak dodjele. Dokumenti navode da su aktivnosti stavljanja konačnog proizvoda na tržište neprihvatljive, a iznos bespovratnih sredstava se smanjuje zbog utvrđenog neto prihoda ili pogrešaka.

**EuroLLM-9B-Instruct-2512**, S4: abstained = False; cited = []

> Prodaja poluproizvoda ili hardvera/softvera prije postizanja TRL 9 i plasmana konačnog proizvoda nije prihvatljiva jer se smatra istraživanjem i razvojem niže od TRL 14, a ne inovativnom aktivnošću. Najgora kazna je povrat svih bespovratnih sredstava, uključujući iznos odobrenih bespovratnih sredstava iz Ugovora.

## 6. npoo_ki:3.87: a good case

**Question** (npoo_ki:3.87, answer date 2022-05-19):

> U prihvatljivim troškovima navode se: „Troškovi nastali za uređivanje štanda pri sudjelovanju poduzetnika na
> određenom sajmu ili izložbi“.
> Je li prihvatljiv trošak organizacija kongresa od strane prijavitelja u svrhu predstavljanja inovativnog proizvoda
> budući da se radi o djelatnosti koja ne izlaže na sajmovima ili izložbama?

**Official answer** (2022-05-19):

> Sukladno poglavlju „Prihvatljive aktivnosti projekta“ UzP-a, ovim pozivom može se dodijeliti potpora MSP-ovima
> za sudjelovanje na sajmovima,  a prihvatljivi su troškovi nastali za najam, uređivanje i vođenje štanda pri
> sudjelovanju poduzetnika na određenom sajmu ili izložbi.
> Trošak organizacije kongresa nije naveden kao prihvatljiv trošak.

**Gold passages**: `npoo_ki_uzp_amend2#0132`, `npoo_ki_uzp_amend2#0144`, `npoo_ki_uzp_amend2#0177`

**Qwen3.5-9B**, S0: abstained = False; cited = ['npoo_ki_uzp_amend2#0144', 'npoo_ki_uzp_amend2#0132']

> Trošak organizacije kongresa nije prihvatljiv jer dokumenti eksplicitno navode da se prihvatljivi troškovi odnose isključivo na sudjelovanje na sajmovima ili izložbama, a ne na organizaciju događaja. Budući da se radi o djelatnosti koja ne uključuje izlaganje na sajmovima, taj trošak ne spada u prihvatljive kategorije navedene u Uputama za prijavitelje.

- Judge (gpt-6-luna): overall **tocno**; completeness on supported facts = 1.0; judge's overall score = 1.0
  - fact 1 (supported): "Potpora se može dodijeliti MSP-ovima za sudjelovanje na sajmovima." → **covered**
  - fact 2 (supported): "Prihvatljivi su troškovi najma, uređivanja i vođenja štanda pri sudjelovanju na sajmu ili izložbi." → **covered**
  - fact 3 (supported): "Trošak organizacije kongresa nije naveden kao prihvatljiv trošak." → **covered**
  - judge's rationale: "Odgovor navodi da potpora i prihvatljivi troškovi odnose se na sudjelovanje na sajmovima ili izložbama te da organizacija kongresa nije prihvatljiva."

## 7. npoo_ki:5.138: a natural document error (AOP 125 vs 127)

Annex 3 (`npoo_ki_annex3_amend2#0074`, criterion 4.3) cites AOP 125; the official answer corrects it to AOP 127. This S0 is reported apart (`document_error`).

**Qwen3.5-9B**, S0: abstained = False; cited = ['npoo_ki_annex3_amend2#0074']

> Prema dokumentu D4, za prijavitelje koji vode poslovne knjige sukladno Zakonu o porezu na dobit, poslovni prihodi u godini n-1 uzimaju se iz obrasca GFI na poziciji AOP 125, što je u skladu s navodima u Prilogu 3, iako se u GFI-u AOP 125 odnosi na pasive bilance, a AOP 127 na poslovne prihode.

- Judge (gpt-6-luna): overall **netocno**; completeness on supported facts = 1.0; judge's overall score = 0.0
  - fact 1 (supported): "Za prijavitelje koji vode poslovne knjige sukladno Zakonu o porezu na dobit uzima se iznos poslovnih prihoda iz GFI-ja za godinu n-1." → **covered**
  - fact 2 (contradicted): "Mjerodavan je AOP 127, a ne AOP 125 kako je navedeno u tekstu." → **contradicted**
  - judge's rationale: "Odgovor navodi AOP 125 kao mjerodavan, dok službeni odgovor ispravlja uputu i određuje AOP 127."


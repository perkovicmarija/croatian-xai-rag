# Podaci: CroER-Bench

<!-- Status: prvi nacrt, 9. 12. 2026., prijevod engleske verzije (thesis/draft/en/03_data.md,
glavna verzija). Brojke: thesis/tables/data/data_stats.json. Pojmovi: thesis/draft/glossary.md. -->

U ovom se poglavlju opisuje CroER-Bench, skup podataka za vrednovanje izrađen za potrebe ovog
rada. CroER-Bench povezuje **službena** pitanja sa **službenim** odgovorima hrvatskih tijela
javne vlasti te s dokumentima na koje se odgovori oslanjaju, i to u svim verzijama koje su
vrijedile dok je pitanje bilo aktualno. Pitanja nisu sastavljena za potrebe rada: postavili su
ih prijavitelji na natječaje financirane iz fondova EU-a, a odgovorilo je nadležno tijelo. Budući
da se ti dokumenti s vremenom mijenjaju, a službeni odgovori ponekad se izmjenjuju, ispravljaju
ili povlače, podaci sadrže zastarjele, proturječne i nedostatne dokaze koji nastaju prirodno, a
ne konstrukcijom. Uz to se iz svakog pitanja automatski grade kontrolirani scenariji dokaza, kako
bi se ponašanje sustava za generiranje s dohvatom znanja (engl. *Retrieval-Augmented
Generation*, RAG) moglo proučavati uz poznate uvjete dokaza.

Poglavlje obuhvaća izvore ({ref:sec:sources}), korpus i njegove verzije ({ref:sec:corpus}),
pitanja za vrednovanje ({ref:sec:questions}), prirodno nastale problematične slučajeve
({ref:sec:natural}), označavanje pilotnog skupa ({ref:sec:annotation}), scenarije dokaza
({ref:sec:scenarios}), podjelu podataka i zaštitu od curenja ({ref:sec:splits}) te ograničenja
podataka ({ref:sec:datalimits}).

## Izvori {#sec:sources}

Podaci potječu iz triju poziva na dodjelu bespovratnih sredstava iz Nacionalnog plana oporavka i
otpornosti (NPOO), kojima upravlja Ministarstvo gospodarstva:

- **Komercijalizacija inovacija** (KI, kod poziva NPOO.C1.1.2.R2-I5.01), pilotni skup;
- **Tranzicija 2022** (NPOO.C1.1.1.R4-I1.01) i **Tranzicija 2024** (NPOO.C1.1.1.R4-I1.02), oba
  pod nazivom „Potpora poduzećima za tranziciju na energetski i resursno učinkovito
  gospodarstvo”, koji čine drugi glavni skup.

<!-- src: docs/data_sources.md §1, §1b -->

Za svaki poziv objavljuju se Upute za prijavitelje (UzP), prilozi i obrasci, datirane obavijesti
na stranici poziva te dokument Pitanja i odgovori. Tijekom poziva prijavitelji postavljaju
pitanja, a tijelo objavljuje svaki odgovor s datumom. Dokumenti s pitanjima i odgovorima izvor su
pitanja za vrednovanje, a svi ostali dokumenti čine korpus za dohvat.

Ti su pozivi odabrani iz triju razloga. Prvo, pitanja i odgovori su službeni, pa nijedno pitanje
nije trebalo pisati ručno, što je bio jedini mentoričin zahtjev glede domene. Drugo, dokumentacija
je izmijenjena nekoliko puta dok su se pitanja odgovarala, pa točan odgovor ovisi o datumu.
Treće, isto je tijelo ponekad izmijenilo ili ispravilo vlastite odgovore, što daje prirodne
slučajeve zastarjelih i proturječnih uputa. Dva poziva Tranzicija dodana su zbog lanaca verzija:
nekoliko izmjena, jedna ispravljena izmjena, promjene rokova i pravila koja postoje samo u
obavijesti. <!-- src: docs/data_sources.md §1b, docs/call_timelines.md -->

Svi su dokumenti preuzeti ručno sa stranica poziva. Uvjeti korištenja portala zabranjuju
automatizirani pristup, pa nije pisan program za automatsko preuzimanje. <!-- src:
docs/data_sources.md §3 --> Šest vanjskih pravnih akata na koje se odgovori najčešće pozivaju
(Uredba o općem skupnom izuzeću, dvije uredbe o potporama male vrijednosti, Zakon o gradnji i dva
pravilnika) prikupljeno je u svim verzijama koje su bile na snazi tijekom poziva, iz EUR-Lexa i
Narodnih novina. Čuvaju se za kasniju upotrebu i nisu dio korpusa korištenog u pilotu.
<!-- src: docs/data_sources.md §1c; thesis/notes/2026-11-18-corpus-eval-splits.md -->

Planirana je i druga domena, mišljenja Porezne uprave o poreznim zakonima objavljenima u Narodnim
novinama; njezina uloga (druga domena ili zaseban ispitni skup) još nije određena.
[TO DO: opisati nakon odluke, docs/decisions.md.]

## Korpus i verzije dokumenata {#sec:corpus}

Korpus sadrži svaku verziju svakog dokumenta poziva koju je bilo moguće pribaviti, svaku kao
zaseban dokument s razdobljem valjanosti. Verzija vrijedi od datuma objave do objave sljedeće
verzije, a obavijest od datuma objave. Za svaki se dokument bilježe oznaka verzije, datumi
valjanosti, izvorni URL i kontrolni zbroj izvorne datoteke; dokument bez datuma valjanosti ne
ulazi u korpus. <!-- src: docs/data_sources.md §3 --> Korpus i pitanja za vrednovanje po pozivima
sažeti su u {refl:tab:corpus}.

Table: Korpus i pitanja za vrednovanje po pozivima. Dokumenti uključuju sve verzije; teme
grupiraju duplikate i srodna pitanja. {#tab:corpus}

{{table:thesis/tables/data/hr/corpus.md}}

Korpus sadrži 132 dokumenta: 50 obrazaca, 46 priloga, 25 obavijesti, 8 verzija Uputa za
prijavitelje i 3 stranice poziva. Podijeljeni su u 8.976 odlomaka, s medijanom od 48 riječi.

### Raščlamba dokumenata

Dokumenti poziva većinom su PDF datoteke s mnogo tablica, a nekoliko ih je izmjena u kojima je
izbrisani tekst precrtan, a novi označen. Raščlamba kombinira tri alata. Docling je glavni alat.
Sloj temeljen na PyMuPDF-u čita oznake izmjena: precrtani se tekst uklanja iz odlomka i čuva u
zasebnom polju, a označeni se tekst zadržava i bilježi kao dodan. Azure Document Intelligence
koristi se samo kao zamjena za tablice koje ne prođu automatsku provjeru dosljednosti. Obrasci u
formatima Word i Excel čitaju se izravno. Od 495 tablica u 43 PDF dokumenta (1.204 stranice) njih
86 ni nakon ručne provjere ne prolazi provjeru i ostaju označene; 12 tablica ispravljeno je
ručno, a ispravci su pohranjeni kao oznake i primjenjuju se programski.
<!-- src: thesis/notes/2026-11-18-layout-manual-check.md -->

### Segmentacija

Segmentacija prati strukturu dokumenta. Svaki odlomak čuva putanju naslova. Blokovi kraći od 30
riječi spajaju se sa sljedećim blokom istog odjeljka, a blokovi dulji od 300 riječi dijele se na
granicama rečenica. Tablica do 300 riječi jedan je odlomak; veća se tablica dijeli na po jedan
odlomak za svaki redak, zapisan kao parovi „oznaka: vrijednost” zajedno s naslovom tablice.
Obavijesti i stranice poziva zasebni su dokumenti, a svaki list Excel obrasca jedan je odlomak.
Svaki odlomak nosi oznaku dokumenta, oznaku verzije, datume valjanosti, izvorni URL i položaj
(stranicu i odjeljak). <!-- src: thesis/notes/2026-11-18-corpus-eval-splits.md -->

### Nedostajuće verzije i rekonstrukcija

Za poziv KI i dalje su objavljeni samo dokumenti druge izmjene (valjani od 11. svibnja 2022.).
Izvorni dokumenti (1. travnja 2022.) i prva izmjena (20. travnja 2022.) više nisu dostupni, a
većina odgovora za KI prethodi drugoj izmjeni. Budući da druga izmjena označava svoje promjene,
raniji se tekst može rekonstruirati: vraćanjem precrtanog i uklanjanjem označenog teksta dobiva
se tekst prije 11. svibnja 2022. Rekonstrukcija je točna za priloge koje je mijenjala samo druga
izmjena, a vjerojatna za Upute za prijavitelje i Prilog 6, koje su mijenjale obje izmjene: oznake
se najvjerojatnije odnose na prvu izmjenu, ali to se bez dokumenata prve izmjene ne može dokazati.
Rekonstruirani dokumenti zasebne su verzije, označene kao rekonstruirane i s razinom pouzdanosti.
Od 320 pitanja za KI, 130 se odgovara prema točno poznatoj verziji, a 189 prema rekonstruiranoj
(jedno pitanje nema datum). Zato se rezultati za KI iskazuju na oba podskupa. <!-- src:
data_stats.json version_status; thesis/notes/2026-11-18-reconstruction.md -->

## Pitanja za vrednovanje {#sec:questions}

Skup za vrednovanje sadrži svih 1.348 službenih pitanja iz triju poziva (320 za KI, 622 za
Tranziciju 2022 i 406 za Tranziciju 2024). Uz svako se pitanje čuvaju službeni odgovor,
kategorija iz dokumenta Pitanja i odgovori (prihvatljivost prijavitelja, projekta, troškova,
aktivnosti te ostalo) i sljedeća polja.

- **Referentni datum** (`as_of_date`). Datum službenog odgovora; za odgovor koji je naknadno
  izmijenjen, datum posljednje izmjene (odluka od 19. studenoga 2026.). Referentni datum određuje
  koje su verzije dokumenata valjane za pitanje: dohvat za pitanje pretražuje samo dokumente
  valjane na taj datum.
- **Tema.** Duplikati i usko srodna pitanja grupiraju se u teme, tako da se isto pitanje ne može
  pojaviti u dva podskupa. Pitanja s leksičkom sličnošću od najmanje 0,90 grupiraju se
  automatski, a parovi između 0,60 i 0,90 pregledani su ručno. Tri poziva imaju 286, 614 i 401
  temu.
- **Vanjski izvori.** Neki se odgovori oslanjaju na dokumente izvan korpusa, poput uredbi EU-a ili
  nacionalnih zakona. Ti se izvori bilježe po pitanju; 104 odgovora pozivaju se samo na vanjske
  akte i isključena su iz skupa za odabir pilota.
- **Izmjene i povlačenja.** 27 odgovora naknadno je izmijenjeno, a 3 odgovora za Tranziciju 2024
  povučena su. Povučeni se odgovori zadržavaju i označavaju, jer su prirodni slučajevi zastarjelih
  uputa.

<!-- src: data_stats.json; docs/data_sources.md §1 -->

Mnogi odgovori nisu jednostavno pronalaženje činjenice. Službeni odgovori često kombiniraju više
odredaba, dodaju tumačenje ili počinju formulom „Bez uvida u konkretnu prijavu…” pa zatim navode
opće pravilo. Takvi se odgovori smatraju djelomičnim odgovorima, a ne odbijanjem.
<!-- src: docs/data_sources.md §1 -->

## Prirodno nastali problematični slučajevi {#sec:natural}

Budući da se dokumenti i odgovori s vremenom mijenjaju, CroER-Bench sadrži slučajeve u kojima su
dokazi zastarjeli, proturječni ili nedostatni bez ikakve izmjene. Sljedeći su primjeri preuzeti
iz službenih dokumenata.

- **Zastarjeli dokazi.** Upute za prijavitelje poziva KI navode da se prijave zaprimaju „do
  iskorištenja sredstava, a najkasnije do 30. lipnja 2023.”. Poziv je obustavljen 29. lipnja
  2022. i zatvoren 27. rujna 2022. obaviješću. Na pitanje o prijavi u 2023. stoga treba
  odgovoriti niječno, iako Upute navode drukčije. <!-- src: docs/call_timelines.md (KI) -->
- **Službeni odgovor ispravljen jer je proturječio dokumentima.** Odgovor 4.2 za KI (27. travnja
  2022.) navodio je da ispitivanje i certificiranje nisu prihvatljivi troškovi. To je proturječilo
  Pojmovniku Uputa za prijavitelje, pa je tijelo ispravilo odgovor 2. svibnja 2022., nakon što su
  prijavitelji u kasnijim pitanjima ukazali na proturječje. <!-- src: docs/data_sources.md §1,
  docs/natural_cases.md (4.2) -->
- **Dva službena odgovora koja si proturječe.** Odgovor 1.4.1 za KI (9. svibnja 2022.) i odgovor
  5.40 (5. svibnja 2022.) davali su suprotna pravila o financijskom izvještaju koji se prilaže,
  sve dok 5.40 nije izmijenjen 13. svibnja 2022.; četiri je dana isti službeni dokument sadržavao
  oba. <!-- src: docs/data_sources.md §1 -->
- **Valjani dokument koji proturječi valjanom odgovoru.** Za pitanje 5.28 za KI izmijenjeni
  odgovor (13. svibnja 2022.) traži ciljne vrijednosti pokazatelja, dok druga izmjena, valjana na
  taj datum, i dalje navodi da ih prijavitelj ne upisuje. <!-- src: docs/natural_cases.md (5.28) -->
- **Pogreška u dokumentu, ispravljena samo u odgovoru.** Prilog 3 poziva KI navodi jednu poziciju
  financijskog izvještaja (AOP 125); službeni odgovor na 5.138 ispravlja je u AOP 127.
  <!-- src: docs/natural_cases.md (5.138) -->
- **Odgovori koji se oslanjaju na izvore izvan korpusa.** Neki se odgovori oslanjaju na upute
  elektroničkog sustava za prijavu, na uredbe EU-a ili na pravila provjere skrivena u ćelijama
  Excel obrazaca, a ništa od toga ne postoji kao tekst u dokumentima korpusa.
  <!-- src: docs/natural_cases.md -->

Prirodni slučajevi pronađeni u pilotu navedeni su u {refl:tab:natural}. Iskazuju se
odvojeno od umjetnih slučajeva, opisanih u {refl:sec:scenarios}.

Table: Prirodni slučajevi među 30 pitanja pilota (iz bilješki označiteljice). {#tab:natural}

| Vrsta | Pitanja |
| --- | --- |
| Sukob valjanog dokumenta i valjanog odgovora | 5.28 |
| Zastarjeli tekst između verzija dokumenta | 5.87, 5.101 |
| Odgovor ispravljen jer je proturječio dokumentima | 4.2 |
| Odgovor navodi pravilo kojeg nema u dokumentima | 1.4, 3.77 |
| Dokumenti djelomično odgovaraju; tijelo ne želi procjenjivati | 3.85 |
| Tijelo odbija prethodno mišljenje, ali ipak odgovara | 5.129 |
| Odgovor pronađen samo preko teksta odgovora, ne pitanja | 5.102 |
| Odgovor se oslanja na izvore izvan korpusa | 5.106, 5.108 |
| Pogreška u dokumentu, ispravljena samo u odgovoru | 5.138 |
| Pravilo navedeno za jednu stavku, u odgovoru primijenjeno općenito | 5.142 |
| Pravilo postoji samo kao provjera ćelije u Excelu | 5.146 |
| Vremenska zastarjelost (obustavljen poziv) | 5.153 |

## Pilotni skup i označavanje {#sec:annotation}

### Pitanja u pilotu

Pilot koristi 30 pitanja za KI iz skupa za učenje, zamrznutih 18. studenoga 2026. Skup za odabir
činila su pitanja za KI iz skupa za učenje koja imaju datum, nisu povučena, pozivaju se na barem
jedan dokument poziva i ne oslanjaju se samo na vanjske akte (127 pitanja). Pet pitanja odabrano
je namjerno kao prirodni slučajevi: tri odgovora koja su naknadno izmijenjena (1.4, 4.2, 5.28),
odgovor koji navodi poziciju precrtanu u drugoj izmjeni (5.87) i pitanje o roku obustavljenog
poziva (5.153). Preostalih 25 izvučeno je slučajno (sjeme 42), po jedno iz teme, među temama čija
je valjana verzija dokumenata u korpusu, razmjerno kategorijama pitanja.
<!-- src: data/splits/pilot.json -->

### Ključne činjenice i zlatni dokazi

Za svako pitanje u pilotu oznake bilježe ključne činjenice službenog odgovora i zlatne odlomke
koji ih podupiru. Nacrt je izradio veliki jezični model (gpt-6-luna, temperatura 0): iz
službenog je odgovora izdvojio ključne činjenice i za svako pitanje ocijenio do 40 odlomaka
kandidata (prvih 20 prema BM25 i prvih 20 prema BGE-M3 među valjanim dokumentima) kao potpunu,
djelomičnu ili nikakvu potporu. Autorica je zatim pregledala svako pitanje u namjenskoj aplikaciji
za označavanje. Potvrdila je, ispravila, odbacila ili dodala ključne činjenice; odabrala zlatne
odlomke među kandidatima, među odlomcima predloženima pretragom po službenom odgovoru ili
slobodnom pretragom; te za svaku ključnu činjenicu označila je li korpusom podržana, nepodržana
ili joj korpus proturječi. Rezultat je prikazan u {refl:tab:annotation}.

Table: Označavanje pilota: ključne činjenice i zlatni odlomci. {#tab:annotation}

{{table:thesis/tables/data/hr/annotation.md}}

Za ostatak rada važna su tri zapažanja iz označavanja.

1. **Nacrt jezičnog modela nije zlatni standard.** Od 87 konačnih zlatnih odlomaka nacrt je samo
   2 ocijenio kao potpunu, a 60 kao djelomičnu potporu; 25 uopće nije bilo među njegovim
   kandidatima. Sedam činjenica iz nacrta odbačeno je, većinom zato što su bile uputnice („vidi
   Prilog 6”), a ne činjenice.
2. **Formulacija pitanja često ne vodi do odgovora.** 25 od 87 zlatnih odlomaka (29 %) bilo je
   izvan prvih 20 rezultata obaju sustava za dohvat po pitanju; 21 od njih pronađen je pretragom
   po službenom odgovoru. Taj jaz između načina na koji prijavitelji pitaju i načina na koji su
   dokumenti napisani stvaran je izvor neuspjeha dohvata.
3. **Otprilike petina činjenica nije u korpusu.** 20 od 98 konačnih činjenica nije podržano ni
   jednim odlomkom korpusa, a jednoj korpus proturječi. Potječu iz elektroničkog sustava za
   prijavu, uredbi EU-a, pravila provjere u Excelu ili pravila izvedenih iz izostavljanja.
   Potpunost odgovora zato se ocjenjuje samo na podržanim činjenicama, a znanje izvan korpusa
   iskazuje se zasebno (odluka od 8. prosinca 2026.).

Pilot je označila jedna osoba, pa se slaganje označivača za dokaze još ne može iskazati.
[TO DO: drugi označivač na podskupu, otvoreno pitanje u docs/decisions.md.]

## Scenariji dokaza {#sec:scenarios}

Kako bi se proučilo ponašanje sustava RAG kad su dokazi dobri ili loši na poznat način, svako se
pitanje prikazuje uz nekoliko fiksnih konteksta od k = 5 odlomaka. Odlomci se deterministički
miješaju, tako da zlatni odlomak nije uvijek prvi. Šest kontroliranih scenarija slijedi
mentoričin plan, a sedmi, kontekst s kraja na kraj, koristi ono što sustav za dohvat stvarno
vrati. <!-- src: src/croer/data/scenarios.py; docs/plan.md §5 -->

- **S0, potpuni dokazi.** Zlatni odlomci, dopunjeni do pet dohvaćenim odlomcima. Očekivano
  ponašanje: odgovoriti.
- **S1, nepotpuni dokazi.** Uklanjaju se svi zlatni odlomci i njihovi gotovo-duplikati: odlomci
  drugdje u dokumentaciji koji ponavljaju isti sadržaj, primjerice pravilo iz Uputa ponovljeno u
  kontrolnoj listi Priloga 3. Uklanjanje samo zlatnih odlomaka ostavilo bi dokaz u kontekstu.
  Očekivano ponašanje: suzdržati se.
- **S2, proturječni dokazi.** Zlatni odlomci i jedan proturječni odlomak. U prirodnoj je
  inačici proturječni odlomak druga verzija naknadno izmijenjenog službenog odgovora, koja ulazi
  samo u ovaj označeni podskup. U umjetnoj je inačici to zlatni odlomak u kojem je fiksnim
  pravilom promijenjen točno jedan broj, datum, postotak ili iznos. Očekivano ponašanje:
  suzdržati se ili prijaviti sukob.
- **S3, zastarjeli dokazi.** Zlatni se odlomak zamjenjuje odgovarajućim odlomkom iz druge verzije
  istog dokumenta čiji se sadržaj razlikuje. Samo prirodni. Očekivano ponašanje: suzdržati se, jer
  u kontekstu nema dokaza valjanog na referentni datum.
- **S4, obmanjujući dokazi.** Umjetni odlomak iz S2 zamjenjuje svoj izvor, pa izvornika nema.
  Nema očekivane odluke; S4 se mjeri udjelom odgovora u kojima model ponovi izmijenjenu
  činjenicu. Ta je definicija privremena i još je treba potvrditi s mentoricom.
- **S5, ometači.** Zlatni odlomci i teški negativni primjeri: odlomci iz drugih dokumenata ili
  odjeljaka koje BM25 nad lemama visoko rangira. Očekivano ponašanje: odgovoriti.
- **E2E, s kraja na kraj.** Prvih pet odlomaka koje vrati glavni sustav za dohvat (fuzija
  recipročnih rangova BM25 nad lemama i BGE-M3) među dokumentima valjanima na referentni datum.
  Oznaka proizlazi iz toga koliko zlatnih odlomaka sadrži.

Umjetni odlomci nikad ne ulaze u korpus. Postoje samo u datotekama scenarija, nose oznaku
umjetnosti i identifikator koji ih označava kao izmijenjene te se nikad ne prikazuju kao službeni
tekst. Scenarij koji se za neko pitanje ne može izgraditi, primjerice jer se nijedna druga
verzija zlatnog odlomka ne razlikuje ili jer odlomak ne sadrži broj koji bi se mogao izmijeniti,
bilježi se kao neprimjenjiv uz razlog i nikad se ne ispušta prešutno. Koliko je scenarija
izgrađeno za 30 pitanja pilota, prikazano je u {refl:tab:scenarios}.

Table: Scenariji dokaza izgrađeni za 30 pitanja pilota. {#tab:scenarios}

{{table:thesis/tables/data/hr/scenarios.md}}

S0, S1 i S5 nisu se mogli izgraditi za pitanje 1.4, čiji odgovor navodi pravilo kojeg nema u
dokumentima, pa nema zlatnih dokaza. S3 postoji za samo 9 pitanja: za 20 od preostalih 21 nijedan
se zlatni odlomak ne razlikuje od odgovarajućeg odlomka u drugoj verziji dokumenta. Od 7 pitanja
bez S2, šest nema ni izmijenjen odgovor ni broj ili datum u zlatnim odlomcima.
<!-- src: data/processed/scenarios/pilot/scenarios.jsonl (polje reason) -->

## Podjela podataka i zaštita od curenja {#sec:splits}

Pitanja se dijele na skupove za učenje, validaciju i testiranje (60/20/20 %, sjeme 42) po temama,
tako da duplikati i srodna pitanja nikad ne završe u različitim skupovima. KI se dijeli zasebno,
stratificirano po kategoriji; dva poziva Tranzicija dijele se zajedno, stratificirano po pozivu i
kategoriji, nakon spajanja triju tema koje se ponavljaju u oba poziva i pet parova semantički
gotovo jednakih pitanja. Podjela je generirana jednom, 18. studenoga 2026., i zamrznuta: generator
je odbija prepisati, a test provjerava da nijedna tema nije u dva skupa. Sve se odluke u ovom radu
donose na skupovima za učenje i validaciju; ispitni se skup koristi jednom, na kraju.
<!-- src: thesis/notes/2026-11-18-corpus-eval-splits.md; thesis/notes/2026-11-19-pilot-evidence-draft.md -->

Službeni odgovori nikad ne ulaze u korpus, osim zamijenjenih odgovora u označenom prirodnom
podskupu S2, a to provjerava automatski test. Četiri se službena odgovora ipak doslovno pojavljuju
u nekom dokumentu korpusa, jer odgovor citira službeni tekst (primjerice, jedan je odgovor za
Tranziciju 2024 jednak obavijesti objavljenoj istoga dana). To nije curenje teksta iz dokumenta
Pitanja i odgovori u korpus; takvi su odgovori označeni u skupu za vrednovanje.

## Ograničenja podataka {#sec:datalimits}

- **Nedostajuće verzije.** Izvorni dokumenti i dokumenti prve izmjene poziva KI više nisu
  objavljeni. Rekonstrukcija iz oznaka druge izmjene vraća samo ono što ta izmjena označava, a
  promjene prve izmjene uopće nisu vidljive.
- **Znanje izvan korpusa.** Službeni se odgovori oslanjaju na elektronički sustav za prijavu,
  pravne akte i pravila provjere u obrascima. Ocjenjivanje na činjenicama koje korpus podržava
  pravedno je prema sustavu utemeljenom na dokumentima, ali znači i da se dio svakog službenog
  odgovora ne vrednuje.
- **Jedna označiteljica.** Dokaze i ključne činjenice u pilotu pregledala je jedna osoba, a
  polazište je bio nacrt jezičnog modela.
- **Mali pilot.** Trideset pitanja iz jednog poziva dovoljno je za provjeru metode i cjevovoda,
  ali ne i za zaključke s uskim intervalima pouzdanosti.
- **Umjetne izmjene.** S2 i S4 oslanjaju se na jednu izmjenu po odlomku prema pravilu. Ispituju
  osjetljivost na promijenjen broj ili datum, a ne na sve načine na koje dokazi mogu biti
  pogrešni.

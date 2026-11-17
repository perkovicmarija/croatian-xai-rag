# Mentor plan (original, Croatian)

> Source document from the mentor, kept verbatim in Croatian. `docs/plan.md` builds on it.

**Detaljan plan diplomskog rada**

**300** temeljnih pitanja**, 1.800** testnih slučajeva**, 3** XAI metode

Predloženi početni opseg. Broj pitanja i eksperimenata treba prilagoditi nakon pilot-faze.

**1. Što je točno znanstveni doprinos?**

Rad treba imati tri jasno odvojena doprinosa.

**Doprinos C1 — novi evaluacijski skup.** Croatian Evidence Reliability Benchmark (CroER-Bench), s hrvatskim pitanjima, izvornim dokumentima, referentnim dokazima i kontroliranim scenarijima nedostatnih, proturječnih i zastarjelih informacija.

**Doprinos C2 — metoda.** Explainable Evidence Sufficiency RAG (XES-RAG), sustav koji kombinira provjeru dostatnosti dokaza, detekciju proturječnosti i analizu doprinosa dokumenata radi odlučivanja treba li odgovoriti.

**Doprinos C3 — eksperimentalni rezultati.** Sustavna analiza odnosa između relevantnosti dokumenata, njihova stvarnog utjecaja na model, kvalitete odgovora i pouzdanosti odluke o suzdržavanju.

Hipoteze:

| **Oznaka** | **Istraživačka hipoteza**                                                                                                         |
|------------|-----------------------------------------------------------------------------------------------------------------------------------|
| H1         | Relevantnost dohvaćenih dokumenata nije dovoljan pokazatelj njihove dostatnosti za točan odgovor.                                 |
| H2         | Analiza doprinosa dokumenata može otkriti slučajeve u kojima RAG koristi nepouzdane ili nerelevantne izvore.                      |
| H3         | Kombiniranje procjene dostatnosti dokaza i XAI značajki poboljšava selektivnu točnost u odnosu na standardne metode suzdržavanja. |
| H4         | XAI objašnjenja nisu jednako vjerna i stabilna u uvjetima nepotpunih, proturječnih i zastarjelih dokaza.                          |

H3 je najvažnija hipoteza za metodološki doprinos. Treba je testirati, a ne pretpostaviti da će XAI nužno poboljšati rezultate.

**2. Izbor podataka**

[<u>Zakon o izmjenama i dopunama Zakona o gradnji - Vijesti \| Vijesti i najave .: HKIG</u>](https://images.openai.com/static-rsc-4/ROHnBEfw85oLP6qu8zRZmgpc3jAPcy2newM1mCdkNi8_YJ6Ks_gid3Y2yEQlKf1E57XBdcc57PLhDNZyuk5qNfkuGuhlreWrvDqWjWVssk8uLRD4BgJpH2CkiQG_fZ2NJt_iYFHHEycjSq1nu_I5T4yGE2nkx_dSVa5jAB_3htY?purpose=inline)

**Primarna domena: hrvatski propisi i pravilnici**

[<u>Narodne novine</u>](https://narodne-novine.nn.hr/?utm_source=chatgpt.com)

Odabrati 20–30 propisa i njihovih izmjena iz područja obrazovanja, javne uprave i okoliša. Prednost imaju dokumenti s jasnim verzijama i poveznicama među člancima.

[<u>Osvrt na Izmjene i dopune Državnog proračuna RH za 2021. i projekcija za 2022. i 2023. \| Novi informator - sve pravne novosti na jednom mjestu...</u>](https://images.openai.com/static-rsc-4/XXFt_cuEnNgvtPyxLcVpVrjOv24sKvLk7cgPb0AkJIc627Zusyvmtdr__4SlIXj634bzPpxYhZNSzb-8wCEMaEzQa7duYa4vfAg8gKM_yH0Eg2ghkPJEn4rIYdhQhJVG6S3LYSP9UAFnFB9wjMypmSaJ-ip8Z60BCFz7vqpXjrE?purpose=inline)

**Sekundarna domena: proračunska dokumentacija**

[<u>Portal otvorenih podataka</u>](https://data.gov.hr/ckan/hr/dataset?utm_source=chatgpt.com)

Odabrati 20–30 dokumenata, uključujući izvorne proračune, rebalanse, obrazloženja i izvješća o izvršenju. Izbjegavati pitanja koja zahtijevaju složene izračune jer bi to otvorilo dodatni istraživački problem.

[<u>Izvjesceostanjuokolisa2011 2014 \| PDF</u>](https://images.openai.com/static-rsc-4/50O-PaeRmfVkRyw7zp7TH8R7yYQUaZN8Il6obg4UOX7Mlrj8tAuDdMhKmTpQB7Y9aW-Cl0IYwOWe5-tUBKHLF5pSk4OxK7sz95ykx98dHe35Z20uEMkiOJtZWA_sTJMqzUoh_-6Nh5EJMkwFHG6YiTBV3SgZV4_1o5dfPX1ULfc?purpose=inline)

**Treća domena: okoliš i službena izvješća**

[<u>Portal otvorenih podataka RH</u>](https://data.gov.hr/?utm_source=chatgpt.com)

Odabrati 15–20 izvješća ili smjernica. Ovu domenu koristiti prvenstveno za ispitivanje generalizacije metode, a ne za njezino podešavanje.

**Pravila za odabir dokumenata**

Dokument mora imati stabilan izvor, poznat datum objave, mogućnost zakonitog preuzimanja i dovoljno sadržaja za oblikovanje provjerljivih pitanja.

Za svaki dokument treba pohraniti:

{

"document_id": "HR_REG_001",

"title": "Naziv dokumenta",

"domain": "legislation",

"source_url": "https://...",

"publication_date": "2025-03-01",

"effective_from": "2025-04-01",

"effective_to": null,

"version_id": "v2",

"supersedes": "HR_REG_001_v1",

"file_type": "pdf",

"sha256": "...",

"text": "..."

}

Datume stupanja na snagu i prestanka važenja treba provjeriti prema službenim izvorima; datum objave nije uvijek datum početka važenja.

**Isporuka:** dokumentni korpus, metapodaci, skripte za preuzimanje i čišćenje te izvješće o kvaliteti ekstrakcije.

**3. Izgradnja CroER-Bench evaluacijskog skupa**

Predlažem 300 temeljnih pitanja.

| **Vrsta pitanja**              | **Broj** | **Primjer**                                            |
|--------------------------------|----------|--------------------------------------------------------|
| Jedan dokument, jedan dokaz    | 75       | Koji je propisani rok za postupak X?                   |
| Više odlomaka istog dokumenta  | 60       | Koji uvjeti zajedno moraju biti ispunjeni?             |
| Više dokumenata                | 75       | Kako se pravilo promijenilo nakon izmjene?             |
| Vremenski uvjetovana pitanja   | 60       | Koji je uvjet vrijedio 2023. godine?                   |
| Pitanja bez dostupnog odgovora | 30       | Koji je iznos za projekt koji nije naveden u izvorima? |
| **Ukupno**                     | **300**  |                                                        |

Za svako pitanje treba anotirati referentni odgovor, potrebne izvore i minimalne odlomke koji potkrepljuju odgovor. Kod pitanja koja zahtijevaju više izvora treba označiti cijelu potrebnu skupinu dokaza, ne samo jedan odlomak.

**Šest eksperimentalnih uvjeta**

Jedno pitanje → šest kontroliranih scenarija

S0 Potpuni dokazi - Svi potrebni izvori

S1 Nepotpuni dokazi - Uklonjen ključni dokaz

S2 Proturječni dokazi - Dodana neusklađena tvrdnja

S3 Zastarjeli dokazi - Zamijenjena verzija izvora

S4 Obmanjujući dokazi - Kontrolirano izmijenjen sadržaj

S5 Nerelevantni dokazi - Dodani tematski slični distraktori

Time nastaje 1.800 scenarija. Ne treba svaki scenarij automatski označiti kao *answerable* ili *unanswerable* prema nazivu kategorije. Primjerice, zastarjeli dokument može biti upravo ispravan dokaz za pitanje o prošlosti.

Svaki scenarij mora imati vlastitu referentnu oznaku: **dostatni dokazi, nedostatni dokazi ili nerazriješena proturječnost**, uz očekivano ponašanje sustava.

**Podjela podataka**

- Train: 180 pitanja

- Validation: 60 pitanja

- Test: 60 pitanja

Svih šest varijanti istog temeljnog pitanja mora ostati u istoj podjeli. Također treba spriječiti da gotovo identični članci ili verzije istog dokumenta završe u train i test dijelu ako se time otkriva referentni odgovor.

**4. Implementacija RAG sustava**

Implementirati najmanje četiri osnovna sustava i jednu predloženu metodu.

| **Sustav**                   | **Opis**                                                                     |
|------------------------------|------------------------------------------------------------------------------|
| B1 Dense RAG                 | Semantičko dohvaćanje i generiranje odgovora                                 |
| B2 Hybrid RAG                | BM25 + dense retrieval, uz RRF spajanje rezultata                            |
| B3 Reranked RAG              | Hybrid retrieval + reranker                                                  |
| B4 Evidence-verification RAG | Reranked RAG s provjerom dostatnosti i suzdržavanjem                         |
| **XES-RAG**                  | B4 uz XAI analizu doprinosa dokaza i odluku temeljenu na dodatnim značajkama |

Za sve sustave treba koristiti isti osnovni LLM, iste upite i isti dokumentni korpus. Tako se razlike mogu pripisati arhitekturi, a ne promjeni modela.

**Predloženi tehnološki stog**

| **Komponenta**   | **Preporuka**                                            |
|------------------|----------------------------------------------------------|
| Jezik            | Python 3.11+                                             |
| LLM              | Qwen3-14B-Instruct kao početni model                     |
| Posluživanje     | vLLM                                                     |
| Embeddings       | multilingual-e5-large ili BGE-M3                         |
| Sparse retrieval | BM25, npr. Pyserini ili rank-bm25                        |
| Vector database  | FAISS ili Qdrant                                         |
| Reranker         | multilingual cross-encoder, nakon pilot-provjere         |
| XAI              | SHAP, Captum po potrebi, vlastite perturbacijske skripte |
| Evaluacija       | scikit-learn, scipy, pandas, bootstrap                   |
| Reproducibilnost | Hydra konfiguracije, JSONL rezultati, fiksirani seedovi  |

Za početak bih koristila chunk_size oko 400–600 tokena, preklapanje 50–100 tokena i top_k=5. To su početne vrijednosti, ne unaprijed optimalne postavke.

Važno: pravne dokumente treba segmentirati po člancima i stavcima kada je moguće, umjesto isključivo po fiksnom broju tokena.

**Arhitektura sustava**

**Korisničko pitanje**

**Hybrid retrieval + reranking**

**Top-5 dokumenata**

Evidence verifier

Dostatnost, proturječnost, valjanost

XAI analyzer

SHAP, leave-one-out, kontrafaktuali

**Decision module**

Odgovori / suzdrži se

**Odgovor s dokazima ili obrazloženo suzdržavanje**

**5. Implementacija XAI metoda**

Ovo je najvažniji dio diplomskog.

**5.1. Leave-one-out analiza**

Za pitanje \\q\\ i skup dokumenata \\D=\\d_1,\ldots,d_k\\\\ definira se funkcija \\f(q,D)\\.

Funkcija ne bi trebala vraćati samo tekst odgovora, nego i mjerljiv rezultat, primjerice procjenu dostatnosti dokaza.

Doprinos dokumenta \\d_i\\:

\\ \Delta_i=f(q,D)-f(q,D\setminus\\d_i\\) \\

Implementirati postupak koji uklanja svaki dokument, ponovno pokreće procjenu i bilježi promjene.

def leave_one_out(question, documents, score_fn):

full_score = score_fn(question, documents)

contributions = \[\]

for i in range(len(documents)):

reduced = documents\[:i\] + documents\[i + 1:\]

reduced_score = score_fn(question, reduced)

contributions.append({

"document_id": documents\[i\]\["id"\],

"contribution": full_score - reduced_score

})

return contributions

Ovaj kod objašnjava zadanu numeričku funkciju score_fn, a ne automatski cijelo ponašanje generatora. Zato treba zasebno ispitati promjenu konačnog odgovora.

**5.2. SHAP na razini dokumenata**

Dokumenti se tretiraju kao značajke. Studentica definira funkciju koja prima masku dokumenata i vraća ocjenu dostatnosti dokaza.

Za pet dokumenata postoji samo 32 moguće kombinacije, pa se za determinističku funkciju može izračunati i egzaktna Shapleyjeva vrijednost.

\\ \phi_i=\sum\_{S\subseteq D\setminus\\i\\} \frac{\|S\|!(k-\|S\|-1)!}{k!} \left\[f(S\cup\\i\\)-f(S)\right\] \\

Praktično bih prvo implementirala vlastiti egzaktni izračun za k=5, a zatim rezultate provjerila bibliotekom SHAP.

Posebno treba definirati što znači odsutnost svih dokumenata i kako se vrednuje prazni skup. U protivnom će SHAP vrijednosti biti teško interpretirati.

**5.3. Kontrafaktualna objašnjenja**

Studentica treba oblikovati kontrolirane promjene koje imaju poznato očekivano značenje.

Primjeri:

- zamjena aktualnog dokumenta starijom verzijom;

- uklanjanje ključne rečenice;

- promjena jednog numeričkog podatka;

- dodavanje dokumenta koji proturječi izvornom;

- zamjena relevantnog dokumenta tematski sličnim, ali nerelevantnim.

Za svaku promjenu treba provjeriti je li sustav promijenio odgovor ili odluku o suzdržavanju u očekivanom smjeru.

**Važno:** obmanjujući dokumenti moraju biti jasno označeni kao sintetičke perturbacije i nikada predstavljeni kao autentični službeni dokumenti.

**6. Razvoj vlastite metode XES-RAG**

Predložena metoda ne bi smjela biti samo pravilo „ako je SHAP nizak, odbij odgovoriti”. To ne bi bilo dovoljno opravdano.

Studentica treba definirati skup značajki:

\\ z=\[r,s,c,t,a,u\] \\

gdje su:

- \\r\\: relevantnost dohvaćenih dokaza;

- \\s\\: procjena dostatnosti;

- \\c\\: razina nerazriješene proturječnosti;

- \\t\\: vremenska valjanost;

- \\a\\: značajke doprinosa dokumenata dobivene XAI metodama;

- \\u\\: nesigurnost procjene.

Zatim treba trenirati jednostavan klasifikator koji predviđa je li dostupna dokumentacija dovoljna za pouzdan odgovor.

Kao početni model preporučujem logističku regresiju ili gradient boosting. Time se može odvojiti doprinos XAI značajki od složenosti klasifikatora.

**Obvezni ablacijski eksperimenti**

| **Model** | **Značajke**                 |
|-----------|------------------------------|
| M1        | Relevantnost                 |
| M2        | Relevantnost + dostatnost    |
| M3        | M2 + proturječnost + vrijeme |
| M4        | M3 + Leave-one-out           |
| M5        | M3 + SHAP                    |
| **M6**    | Sve značajke                 |

Ako M6 ne nadmaši M3, to je važan rezultat: XAI možda daje korisna objašnjenja, ali ne poboljšava odluku.

Potrebno je i usporediti trošak izvođenja, jer SHAP može zahtijevati mnogo dodatnih poziva modelu. Ako metoda značajno povećava latenciju, to mora biti jasno prikazano.

**7. Evaluacija**

**7.1. Pouzdanost odgovora**

Mjeriti:

- Answer accuracy / correctness;

- Faithfulness to retrieved evidence;

- Unsupported claim rate;

- Citation precision i recall;

- Accuracy on answerable questions;

- Abstention precision, recall i F1;

- Risk–coverage curve i AURC.

Posebno je važno mjeriti **selektivnu točnost**: koliko su točni odgovori među pitanjima na koja sustav odluči odgovoriti.

Sustav koji odbija odgovoriti na gotovo sve ne smije se proglasiti pouzdanim samo zato što rijetko halucinira.

**7.2. Objašnjivost**

Ispitati:

**Faithfulness:** mijenja li se odluka kada se uklone dokazi koje XAI smatra najvažnijima?

**Stability:** jesu li objašnjenja slična pri ponavljanju eksperimenta i manjim semantički neutralnim promjenama?

**Evidence agreement:** poklapaju li se visoko rangirani dokumenti s ručno označenim potrebnim dokazima?

**Counterfactual validity:** dovodi li kontrolirana promjena dokaza do očekivane promjene odluke?

Ne bih koristila samo korelaciju SHAP vrijednosti s relevantnošću. Relevantnost i stvarni utjecaj nisu ista stvar.

**7.3. Statistička analiza**

Za glavne rezultate:

- bootstrap intervali pouzdanosti, grupirani prema temeljnim pitanjima;

- upareni testovi između sustava;

- McNemarov test za odgovarajuće binarne usporedbe;

- korekcija za višestruka testiranja;

- veličine učinka, ne samo p-vrijednosti.

Za stabilnost XAI objašnjenja koristiti Spearmanovu korelaciju rangova i preklapanje najvažnijih dokumenata.

Sve pragove odluke treba odabrati na validacijskom skupu, a završni testni skup koristiti samo za konačnu evaluaciju.

**8. Plan po tjednima**

Operativni raspored

Prikaži sve

1–2Literatura i istraživački protokolResearch protocol + literature matrix

Analizirati radove o evidence sufficiency, abstention, XAI for RAG i temporal RAG-u

Definirati hipoteze, metrike, baselineove i pravila anotacije

Izraditi protokol za sprečavanje curenja podataka

3–4Prikupljanje i obrada dokumenataVerzionirani dokumentni korpus

5–6Izgradnja evaluacijskog skupaCroER-Bench v1

7–8RAG baselineoviBaseline rezultati

9–10Provjera dokaza i XAIXAI eksperimentalni modul

11–12XES-RAG i ablacijska analizaPredložena metoda i ablacijski rezultati

13–14Završna evaluacijaZaključani rezultati i grafovi

15–16Pisanje diplomskog

**9. Struktura repozitorija**

Raditi tako da se eksperimenti mogu ponoviti.

croatian-xai-rag/

├── configs/

│ ├── models.yaml

│ ├── retrieval.yaml

│ └── experiments.yaml

├── data/

│ ├── raw/

│ ├── processed/

│ ├── annotations/

│ └── splits/

├── src/

│ ├── ingestion/

│ ├── retrieval/

│ ├── generation/

│ ├── verification/

│ ├── xai/

│ │ ├── shap_analysis.py

│ │ ├── leave_one_out.py

│ │ └── counterfactuals.py

│ ├── decision/

│ └── evaluation/

├── experiments/

│ ├── baselines/

│ ├── ablations/

│ └── robustness/

├── results/

├── notebooks/

├── tests/

└── README.md

Svaki eksperiment treba pohraniti konfiguraciju, verziju modela, identifikatore pitanja i dokumenata, dohvaćene odlomke, generirani odgovor, odluku o suzdržavanju, XAI vrijednosti, metrike i vrijeme izvođenja.

**10. Koje rezultate treba imati?**

Minimalno bih očekivala sljedeće tablice i slike.

| **Oznaka** | **Rezultat**                                 |
|------------|----------------------------------------------|
| Table 1    | Statistika korpusa i evaluacijskog skupa     |
| Table 2    | Usporedba RAG arhitektura po domenama        |
| Table 3    | Rezultati po šest scenarija kvalitete dokaza |
| Table 4    | Ablacijska analiza XES-RAG metode            |
| Table 5    | XAI faithfulness i stability                 |
| Figure 1   | Arhitektura sustava                          |
| Figure 2   | Risk–coverage krivulje                       |
| Figure 3   | Doprinosi dokumenata prema SHAP-u            |
| Figure 4   | Učinak kontrafaktualnih perturbacija         |
| Figure 5   | Analiza pogrešaka i proturječja              |

Jedan od najzanimljivijih rezultata bio bi pokazati da **retrieval score i XAI contribution score nisu snažno povezani**. To bi značilo da visoko relevantan dokument ne mora biti dokument koji stvarno određuje odgovor modela.

Još važniji rezultat bio bi dokazati da dodavanje XAI značajki poboljšava prepoznavanje slučajeva u kojima sustav ne bi trebao odgovoriti.

**11. Što je obvezno, a što dodatno?**

**Obvezno za kvalitetan diplomski**

Dokumentni korpus i evaluacijski skup

Najmanje tri RAG baselinea

Procjena dostatnosti i proturječnosti dokaza

Leave-one-out, SHAP i kontrafaktualna analiza

XES-RAG i ablacijska evaluacija

Statistička analiza i reprodukcijski kod

**Dodatno**

Neovisna anotacija dijela skupa i mjerenje slaganja anotatora

Evaluacija na međunarodnom benchmarku

Generalizacija na potpuno novu hrvatsku domenu

Više LLM-ova i embedding modela

Analiza latencije i računalnog troška

Javno dostupan benchmark, kod i dokumentacija

**12. Najveći rizici**

Postoje četiri stvari na koje bih posebno pazila.

Prvo, **300 pitanja možda neće biti dovoljno** za uvjerljivu generalizaciju. Zato treba imati odvojeni testni skup, dovoljno različitih dokumenata i po mogućnosti dodatnu vanjsku evaluaciju.

Drugo, **XAI doprinos nije dokaz istinitosti**. SHAP može pokazati da je neki dokument presudan za odluku, ali ne može potvrditi da je njegov sadržaj točan.

Treće, **generiranje sintetičkih proturječja može stvoriti artefakte** koje klasifikator lako prepoznaje. Potrebno je provjeriti da metoda ne uči samo razlikovati sintetički tekst od autentičnog.

Četvrto, **nova metoda mora biti bolja od snažnih baselineova**, a ne samo od običnog RAG-a. Ako jednostavan evidence verifier daje iste rezultate kao XES-RAG, metodološki doprinos ostaje slab.

**Završna preporuka**

Ovaj plan ima potencijal za dobar znanstveni rad, ali bih prije početka studentici zadala **pilot-eksperiment na 30 pitanja i 150–180 scenarija**. U pilotu treba utvrditi jesu li anotacije jednoznačne, razlikuju li se baselineovi i daje li XAI uopće koristan signal za procjenu dostatnosti dokaza.

Ako se pokaže da XAI doprinosi poboljšavaju odluku o suzdržavanju, nastaviti s XES-RAG kao glavnom metodom. Ako ne, znanstveni doprinos treba usmjeriti na sustavnu analizu vjernosti objašnjenja i ograničenja XAI metoda u RAG-u.

<img src="media/image1.png" style="width:6.26806in;height:4.18819in" />

**2. Što programirati?**

Pet modula.

| **Modul**           | **Kako radi**                                    | **Je li samo prompting?**         |
|---------------------|--------------------------------------------------|-----------------------------------|
| Relevantnost        | Embedding sličnost i reranker                    | Ne                                |
| Dostatnost          | Model procjenjuje podržavaju li dokazi odgovor   | Djelomično, ako koristi LLM       |
| Proturječnost       | NLI model uspoređuje tvrdnje iz dokumenata       | Ne, ako koristi zaseban NLI model |
| Vremenska valjanost | Algoritam uspoređuje datume i verzije dokumenata | Ne                                |
| XAI + odluka        | Perturbacije dokaza, SHAP i naučeni klasifikator | Ne                                |

Najvažniji je posljednji modul.

**3. Kako izgleda vlastiti algoritam?**

Pretpostavimo da je RAG pronašao pet dokumenata - izračunato nekoliko brojeva:

| **Značajka**        | **Primjer vrijednosti** | **Značenje**                                       |
|---------------------|-------------------------|----------------------------------------------------|
| Relevantnost        | 0,94                    | Dokumenti su povezani s pitanjem                   |
| Dostatnost          | 0,82                    | Procjena da sadrže odgovor                         |
| Proturječnost       | 0,65                    | Postoji znatno neslaganje                          |
| Vremenska valjanost | 0,90                    | Većina ključnih dokaza vremenski odgovara pitanju  |
| XAI nestabilnost    | 0,72                    | Odluka se znatno mijenja pri uklanjanju dokumenata |

To su ilustrativne, normalizirane vrijednosti. Ne bi ih trebalo tretirati kao međusobno usporedive vjerojatnosti bez kalibracije.

Sada algoritam mora naučiti što kombinacija tih vrijednosti znači.

Primjerice, visoka relevantnost i visoka dostatnost ne znače nužno da je odgovor pouzdan ako postoji velika proturječnost.

**Varijanta A — ručno definirana pravila**

Mogla bi napisati:

if sufficiency \> 0.8 and contradiction \< 0.2: answer()else: abstain()

To je izvedivo, ali **nije dovoljno snažan znanstveni doprinos** ako se na tome zaustavi.

**Varijanta B — naučeni klasifikator**

Za svako pitanje iz evaluacijskog skupa ima značajke i oznaku:

- 1 — postoje dostatni i usklađeni dokazi za odgovor;

- 0 — nema dovoljno pouzdanih dokaza.

trenirati klasifikator, primjerice logističku regresiju ili XGBoost, koji uči kada treba odgovoriti.

features = \[ relevance, sufficiency, contradiction, temporal_validity, shap_concentration, leave_one_out_instability\]probability = classifier.predict_proba( \[features\])\[0, 1\]if probability \>= threshold: generate_answer()else: abstain()

Ovdje je važno da probability bude kalibrirana procjena, a threshold odabran na validacijskom skupu.

**To je već stvarna implementirana metoda**, a ne samo prompt.

Ali ni sam XGBoost nad šest značajki nije automatski znanstvena novost. Novost treba pokazati kroz način definiranja i provjere doprinosa dokaza te kroz rezultate u odnosu na postojeće metode.

**4. Gdje se konkretno uključuje XAI?**

SHAP se može koristiti za objašnjavanje klasifikatora, ali to samo po sebi ne znači da objašnjava generirani odgovor RAG-a.

Zato bih dala dva odvojena zadatka.

**Prvi: XAI nad dokazima.** Ispituje kako se procjena dostatnosti i odgovor mijenjaju kada uklanja ili zamjenjuje dokumente.

**Drugi: XAI nad klasifikatorom.** Ispituje zašto je algoritam odlučio odgovoriti ili se suzdržati, primjerice zbog proturječnosti ili nedostatnih dokaza.

To daje dvije razine objašnjenja:

Razina 1 — Objašnjenje odgovora

„Dokument D3 presudan je za odgovor... Uklanjanjem tog dokumenta sustav više nema dovoljno dokaza.”

Razina 2 — Objašnjenje odluke

„Sustav se suzdržao jer je dostatnost dokaza niska, a nerazriješena proturječnost visoka.”

Obje tvrdnje moraju se provjeriti eksperimentima, a ne samo generirati kao uvjerljiva tekstualna objašnjenja.

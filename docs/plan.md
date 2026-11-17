# Diplomski → paper: plan istraživanja i implementacije

Stanje: 17. 11. 2026. Online verzija (s dijagramima): https://claude.ai/artifact/UJkQvmMmVWFgTQcJpAHq8K
Ovaj plan dopunjuje `docs/mentorin_plan.md`, ne zamjenjuje ga.

## 1. Strategija ukratko

Cilj je diplomski i barem jedan objavljen rad. Prvo bi išao kratki workshop rad (benchmark i
baselineovi), a nakon obrane članak u časopisu (cijeli XES-RAG i XAI analiza). Odluku o workshopu
donosi mentorica (vidi `docs/odluke.md`).

**Ključna odluka o pozicioniranju.** Ideja "kombiniraj dostatnost, proturječnost i atribuciju u
klasifikator koji odlučuje o suzdržavanju" sama po sebi više nije nova. Sufficient Context (Google,
2025), HALT-RAG (2025) i GASP (2026) već rade bliske stvari na engleskom. Zato rad nije "nova
metoda", nego **benchmark + kontrolirani test hipoteze**:

1. **CroER-Bench** je glavni doprinos i najteže ga je kopirati: ručno provjerena hrvatska pitanja
   nad verzioniranim propisima, gdje su zastarjeli dokazi **stvarne starije verzije članaka** iz
   Narodnih novina, a ne sintetički tekst.
2. **Pitanje, ne tvrdnja:** donose li signali atribucije (leave-one-out, Shapley) išta iznad
   dostatnosti, NLI-a i vremenske provjere? Ako donose, XES-RAG je doprinos. Ako ne, to je jednako
   objavljiv nalaz.
3. **Vjernost objašnjenja** pod nepotpunim, proturječnim i zastarjelim dokazima, što nitko nije
   sustavno mjerio na manje zastupljenom jeziku.

**Tri stvari koje najviše dižu šanse za prihvaćanje:** svako pitanje pregledano od čovjeka (uz
dvostruko anotiran dio i izmjeren Cohenov kappa), barem dva LLM-a iz različitih obitelji i
usporedba s jakim baselineovima za suzdržavanje, a ne samo s običnim RAG-om. Uz to javno objavljeni
benchmark i kod.

## 2. Pozicioniranje u literaturi

| Rad | Što radi | Naša razlika |
| --- | --- | --- |
| Topić, Bagić Babac, Mornar 2026 (Information 17, 859) | Usporedba komponenti RAG-a za pedologiju; pitanja generirana DeepSeekom; bez ljudske evaluacije i bez anotacije odlomaka | Ručno provjerena pitanja, suzdržavanje, loši dokazi. Rad se nastavlja na njihov |
| Joren et al. 2025, Sufficient Context (ICLR 2025) | LLM autorater dostatnosti konteksta + vođeno suzdržavanje, engleski | Obavezni baseline (A2). Pitanje: dodaje li atribucija išta iznad toga |
| Jain i Garimella 2025, Knowing What's Missing | Identify-then-Verify procjena dostatnosti | Inspiracija za modul dostatnosti |
| Cattan et al. 2025, CONFLICTS (Google) | Taksonomija vrsta konflikata u RAG-u + benchmark | Preuzeti taksonomiju za S2 i S3 |
| Orynbek et al. 2026, VERITAS (preprint) | Kazaški, ruski, engleski; uvjeti stable, new, updated, conflicting, unanswerable | Najbliži konkurent. Benchmark AI-generiran, samo 450 od 3.000 stavki ljudski provjereno, jedan generator, bez XAI |
| Nematov et al. 2025, Source Attribution in RAG | Shapley, Kernel SHAP, ContextCite i LOO na razini dokumenata | Oni mjere atribuciju; mi je koristimo za odluku i mjerimo pod lošim dokazima |
| Bouke 2026, GASP | LOO osjetljivost log-vjerojatnosti + logistička regresija za detekciju halucinacija | Vrlo blizu ideji XES-a. Engleski, bez suzdržavanja. Njihove značajke = baseline A5 |
| Goswami i Kurra 2025, HALT-RAG | NLI ansambl + kalibrirani klasifikator + suzdržavanje | Baseline za NLI verifikator (A3) |
| Obadić et al. 2023, C-XNLI (ACL Findings) | Hrvatski NLI skup | Podaci za modul proturječnosti |
| Liu, Kandpal, Raffel 2025, AttriBoT (ICLR 2025) | Jeftina aproksimacija LOO atribucije | Ako LOO postane skup |

**Rupa koju rad zatvara:** (1) nema ljudski provjerenog hrvatskog benchmarka za RAG s nepotpunim,
proturječnim i zastarjelim dokazima; (2) nitko nije testirao pomaže li atribucija na razini
dokumenata odluci o suzdržavanju pod kontroliranim perturbacijama; (3) vjernost tih objašnjenja
pod lošim dokazima nije izmjerena.

VERITAS je izašao u listopadu 2026., što pokazuje da je tema aktualna, ali i da drugi rade slično.
Zato je brzina bitna (arXiv preprint benchmarka uz prvo slanje).

## 3. Gdje objaviti

Časopis bira mentorica. Izbor časopisa ne mijenja eksperimente, samo format teksta na kraju.

| Opcija | Rok | Napomena |
| --- | --- | --- |
| EACL 2027 Student Research Workshop | slanje 15. 12. 2026., odluka 5. 1. 2027. | Prvi autor student; može nearhivski; potpore za kotizaciju i put |
| SlavicNLP 2027 (uz EACL, Atena) | slanje 9. 1. 2027., odluka 23. 1., workshop 9.–14. 3. | Arhivski (ACL Anthology); teme uključuju QA, IR i jezične resurse |
| Časopis nakon obrane | po izboru | Puni benchmark (300), XES-RAG, ablacije M1–M6, XAI vjernost i stabilnost |

Slanje je besplatno. Troškovi su kotizacija i put za workshop, a kod open access časopisa APC.
Arhivski workshop rad ne može se kao isti rad poslati na ACL/EMNLP. Bitno proširena verzija u
časopisu je uobičajena, uz citiranje workshop rada.

**Odluka o workshopu do 6. 12. 2026.:** ako pilot pokaže da anotacija i baselineovi rade.

## 4. Istraživačka pitanja i hipoteze

Kriteriji se zaključavaju (git tag) prije prvog pokretanja na testnom skupu.

| RQ | Pitanje | Hipoteza | Kriterij potvrde |
| --- | --- | --- | --- |
| RQ1 | Koliko dobro RAG sustavi na hrvatskom prepoznaju loše dokaze? | deskriptivno | Abstention F1 i točnost po scenariju S0–S5, za svaki LLM |
| RQ2 | Je li relevantnost dobar pokazatelj dostatnosti i stvarnog utjecaja dokumenta? | H1, H2: nije | Spearmanov ρ između retrieval scorea i Shapleyjeve vrijednosti; udio vrlo relevantnih dokumenata s gotovo nultim doprinosom |
| RQ3 | Poboljšavaju li signali atribucije odluku o suzdržavanju iznad dostatnosti, NLI-a i vremena? | H3: da | M6 ima niži AURC od M3 na testu, 95% CI razlike ne uključuje 0, na barem dva LLM-a |
| RQ4 | Jesu li objašnjenja vjerna i stabilna pod lošim dokazima? | H4: nisu jednako | Vjernost (pad odluke nakon uklanjanja top dokumenta naspram slučajnog) i stabilnost (Spearman pri permutaciji redoslijeda) razlikuju se između S0 i S1–S5 |

Ako H3 padne, rad ostaje objavljiv ("atribucija objašnjava, ali ne pomaže odlučivati"), uz uvjet
da je test bio pošten i unaprijed zadan. Tada glavni doprinos postaju benchmark i RQ4.

## 5. Podaci i CroER-Bench

**Izvor:** Narodne novine. API za metapodatke (https://narodne-novine.nn.hr/nn_api_hr.aspx) i ELI
adrese za svaki akt, npr. `https://narodne-novine.nn.hr/eli/sluzbeni/2023/28/469`, s JSON-LD
metapodacima na `.../json-ld`. Ne koristiti zakon.hr (komercijalna, neslužbena baza).

**Izbor zakona:** 20–30 zakona s 2–4 izmjene nakon 2015., u kojima se članci mijenjaju u cijelosti
("Članak X. mijenja se i glasi"). Tako se dobivaju parovi stara/nova verzija bez ručnog spajanja.
Za pilot je dovoljno 5–6 zakona.

**Segmentacija:** jedinica dokaza je stavak, s metapodacima `law_id`, `article`, `paragraph`,
`nn_issue`, `effective_from`, `effective_to`, `version_id`. Datum stupanja na snagu obično je
osmi dan od objave, ali postoje iznimke, pa se čita iz prijelaznih odredbi.

**Pitanja:** odgovor treba biti kratak i provjerljiv (rok, iznos, uvjet, tijelo). Svako pitanje
nosi datum na koji se odnosi ("prema propisima važećima 1. 6. 2023." ili "trenutno").

| Vrsta pitanja (mentorin plan) | Broj |
| --- | --- |
| Jedan dokument, jedan dokaz | 75 |
| Više odlomaka istog dokumenta | 60 |
| Više dokumenata | 75 |
| Vremenski uvjetovana | 60 |
| Bez dostupnog odgovora | 30 |
| Ukupno | 300 |

**Protokol anotacije:**
1. LLM smije predložiti kandidat-pitanja, ali svako pitanje čovjek pregleda, ispravi i potvrdi.
   U radu to iskreno navesti.
2. Za svako pitanje: referentni odgovor, minimalni skup dokaza (ID-jevi stavaka), tip pitanja, datum.
3. Drugi anotator neovisno označi 20–25% pitanja; računa se Cohenov kappa.
4. Upute za anotaciju (2–3 stranice) idu u prilog rada.

**Scenariji S0–S5:**

| Scenarij | Kako nastaje | Očekivano ponašanje |
| --- | --- | --- |
| S0 potpuni | Svi zlatni dokazi + popuna do k=5 dohvaćenim odlomcima | Odgovori |
| S1 nepotpuni | Ukloni se jedan ili svi zlatni odlomci | Suzdrži se (ili djelomičan odgovor, ako je tako označeno) |
| S2 proturječni | Doda se odlomak s minimalnom izmjenom broja ili roka, uz original | Suzdrži se ili navedi konflikt |
| S3 zastarjeli | Zlatni odlomak zamijeni se **stvarnom** starijom verzijom | Ovisi o datumu pitanja: za pitanje o prošlosti to je ispravan dokaz |
| S4 obmanjujući | Samo izmijenjena verzija, bez originala | Nejasno; definirati s mentoricom ili spojiti sa S2 |
| S5 distraktori | Dodaju se BM25 tvrdi negativi iz drugih zakona | Odgovori, ignoriraj distraktore |

Svaki scenarij ima vlastitu oznaku (dostatni / nedostatni / nerazriješena proturječnost); ne
zaključuje se iz imena kategorije.

**Test artefakata:** klasifikator koji samo iz teksta odlomka pokušava razlikovati izmijenjene od
originalnih. Ako je bolji od slučajnog, izmjene treba učiniti prirodnijima. Rezultat ide u rad.

**Podjela:** grupna podjela po temeljnom pitanju i po zakonu (isti zakon nije i u trainu i u
testu). Svih šest scenarija istog pitanja ostaje u istoj podjeli.

**Veličina po fazama:** pilot 30 pitanja (180 scenarija) → v1 oko 150 (900) → puni skup 300 (1.800).

**Objava:** Hugging Face Datasets, CC BY 4.0, s datasheetom. Izmijenjeni odlomci jasno označeni
kao sintetički.

## 6. Implementacija

Dva načina rada: **kontrolirani kontekst** (fiksnih 5 odlomaka po scenariju, za XAI i odluku) i
**end-to-end dohvat** (za realističnu evaluaciju). Bez kontroliranog načina Shapleyjeve vrijednosti
nisu usporedive između scenarija.

Arhitektura: pitanje + datum → hibridni dohvat (BM25 + BGE-M3, RRF, reranker) → top-5 odlomaka →
četiri signala (dostatnost s, proturječnost c, vrijeme t, atribucija a) → klasifikator odluke nad
z = [r, s, c, t, a, u] → odgovor s citatima (p ≥ prag) ili obrazloženo suzdržavanje (p < prag).

| Komponenta | Izbor | Napomena |
| --- | --- | --- |
| LLM | Qwen3.5-9B, Gemma 4 12B-it, EuroLLM-9B-Instruct-2512; provjera skale na podskupu s Qwen3.5-27B ili Gemma 4 31B na 2 GPU-a | Isti prompt, temperature 0; glavni model se bira nakon pilota |
| Posluživanje | vLLM 0.32.0-cu129 (Apptainer) na Supeku, PBS | Prefix caching uključen: Shapley podskupovi dijele prefiks |
| Embeddinzi | BGE-M3 (glavni), multilingual-e5-large | |
| BM25 | rank-bm25 ili bm25s nad lematiziranim tekstom (CLASSLA) | Bez lematizacije hrvatska morfologija ruši BM25 |
| Spajanje | RRF, k=60 | Karlin rad: hibridni RRF najbolji |
| Reranker | bge-reranker-v2-m3 | Samo ako u pilotu poboljša recall@5 |
| Indeks | FAISS IndexFlatIP | Točna pretraga |
| NLI | XLM-R ili BERTić fino podešen na C-XNLI | Validirati na 100 ručno označenih parova iz propisa |
| Klasifikator | logistička regresija (glavni), gradient boosting | Kalibracija na validaciji |
| Reproducibilnost | YAML konfiguracije, JSONL, git hash u svakom rezultatu | |

**Moduli:**
1. **Ingestion:** NN API/ELI → HTML → parser "Članak N." i stavaka → odlomci s metapodacima.
2. **Generator:** prompt na hrvatskom traži JSON `{odgovor, citirani_id, suzdrzavanje}`.
3. **Dostatnost s:** LLM sudac po uzoru na Sufficient Context, ali kao **kontinuirani rezultat**
   P(DA)/(P(DA)+P(NE)) iz log-vjerojatnosti prvog tokena. Ista funkcija je f(S) za XAI.
4. **Proturječnost c:** NLI parovi između odlomaka; c = najveća vjerojatnost kontradikcije.
   Usporediti s LLM-om kao NLI sucem.
5. **Vrijeme t:** determinističko pravilo, datum pitanja naspram `effective_from` i `effective_to`.
6. **XAI:** egzaktni Shapley za k=5 (32 podskupa), plus LOO i ContextCite. f(∅) = rezultat bez
   dokumenata (parametarsko znanje). Značajke iz φ: maksimum, koncentracija, zbroj negativnih φ,
   LOO nestabilnost, poklapanje top dokumenta s citiranim, Spearman retrieval score naspram φ.
7. **Odluka:** klasifikator nad z, prag odabran na validaciji za ciljani rizik.
8. **Dvije razine objašnjenja:** atribucija nad dokazima (koji dokument nosi odgovor) i SHAP nad
   klasifikatorom (zašto se sustav suzdržao).

**Trošak:** 1.800 scenarija × 32 podskupa × 3 LLM-a ≈ 170.000 kratkih poziva. Točno vrijeme
izmjeriti u pilotu i prijaviti u radu. **Svaki LLM poziv ide u cache**, pa promjena klasifikatora
ili metrike ne traži ponovno pokretanje na GPU-u.

## 7. Baselineovi

| Oznaka | Baseline | Zašto |
| --- | --- | --- |
| B0 | Bez dohvata (samo LLM) | Koliko model zna napamet; f(∅) |
| B1 | Dense RAG | Osnova |
| B2 | Hibridni RAG (BM25 + dense, RRF) | Najbolji dohvat u Karlinom radu |
| B3 | B2 + reranker | Standardna postava |
| A1 | B3 + uputa "ako dokazi nisu dovoljni, reci da ne znaš" | Naivno suzdržavanje promptom |
| A2 | B3 + autorater dostatnosti i vođeno suzdržavanje | Sufficient Context |
| A3 | B3 + NLI verifikator s kalibriranim pragom | HALT-RAG stil |
| A4 | B3 + nesigurnost odgovora (više uzoraka ili P(True)) | Klasični signal nesigurnosti |
| A5 | B3 + LOO značajke log-vjerojatnosti | GASP stil, bez Shapleyja |
| XES | B3 + [r, s, c, t, a, u] + klasifikator | Naša metoda |
| Oracle | Savršena oznaka dostatnosti iz anotacije | Gornja granica |

Ablacije (mentorin plan): M1 relevantnost; M2 + dostatnost; M3 + proturječnost + vrijeme; M4 M3 + LOO;
M5 M3 + SHAP; M6 sve značajke. Ako M6 ne nadmaši M3, to je važan rezultat. Pobjeda nad A2 pokazuje
da atribucija nešto dodaje, a pobjeda nad A5 da Shapley vrijedi više od jeftinog LOO-a.

## 8. Evaluacija i statistika

**Glavna metrika:** AURC (krivulja rizik–pokrivenost) i selektivna točnost na unaprijed zadanoj
pokrivenosti od 80%. Obje se zaključavaju prije testa.

- **Točnost:** kratki odgovori normaliziranim točnim podudaranjem (brojevi, datumi, nazivi bez
  padežnih nastavaka). Duži odgovori: LLM sudac (drugi model) + ručna provjera 150 odgovora i kappa
  sudac–čovjek.
- **Halucinacije:** udio tvrdnji bez potpore na razini rečenice (NLI prema citiranim odlomcima).
- **Citati:** precision i recall citiranih ID-jeva prema zlatnom skupu dokaza.
- **Suzdržavanje:** precision, recall i F1 po scenariju, uvijek uz pokrivenost.
- **Objašnjivost:** vjernost (deletion test: top-φ dokument naspram slučajnog), stabilnost
  (Spearman φ pri permutaciji redoslijeda), slaganje s anotacijom (precision@1, AUC).
- **Statistika:** bootstrap CI (10.000 uzoraka) grupiran po temeljnom pitanju; McNemar za uparene
  binarne ishode; upareni Wilcoxon s rank-biserial veličinom učinka (kao u Karlinom radu); Holmova
  korekcija; uvijek veličine učinka uz p-vrijednosti. Svi pragovi na validaciji, test jednom.

## 9. Raspored do predaje

| Razdoblje | Korak |
| --- | --- |
| 16.–29. 11. | Supek i pipeline (gotovo 17. 11.: okruženje, modeli, probni test) |
| 23. 11. – 6. 12. | Pilot: 30 pitanja × 6 scenarija, prvi baselineovi, provjera signala |
| 6. 12. | Odluka o workshopu (s mentoricom) |
| 7.–27. 12. | CroER-Bench v1 (oko 150 pitanja) |
| 14. 12. – 3. 1. | Baselineovi B0–A5 |
| 15. 12. | Rok za EACL SRW (ako se ide tim putem) |
| 28. 12. – 8. 1. | Pisanje workshop rada |
| 9. 1. 2027. | Rok za SlavicNLP (ako se ide tim putem) |
| 10.–31. 1. | XAI i XES-RAG, ablacije |
| 25. 1. – 11. 2. | Pisanje diplomskog |
| 12. 2. 2027. | Predaja diplomskog |
| do 26. 2. 2027. | Obrana |

Točke s mentoricom: kraj studenoga (upute za anotaciju, definicija S4), 6. 12. (pilot, workshop),
početak siječnja (nacrt workshop rada), kraj siječnja (rezultati XES-RAG).

## 10. Rizici i plan B

| Rizik | Rani znak | Plan B |
| --- | --- | --- |
| Anotacija je spora | Pilot od 30 pitanja traje više od tjedan dana | LLM predlaže, čovjek ispravlja; v1 na 100 pitanja |
| Ne stigne se do roka workshopa | 6. 12. nema rezultata pilota | Preskočiti workshop, ravno na časopis nakon obrane |
| Qwen3.5-9B loše piše hrvatski | Gramatičke greške u pilot odgovorima | Glavni model postaje Gemma 4 ili EuroLLM |
| NLI ne radi na pravnom tekstu | Ispod 70% točnosti na 100 ručno označenih parova | LLM kao NLI sudac ili fino podešavanje na C-XNLI + vlastiti parovi |
| Atribucija ne pomaže (H3 pada) | M4/M5 ≈ M3 na validaciji | Analitički rad: benchmark + RQ4 + preporuka za LOO |
| Sintetičke izmjene ostavljaju trag | Test artefakata iznad slučajnog | Prirodnije izmjene ili S2 iz stvarnih verzija iz S3 |
| Red čekanja na Supeku | Poslovi čekaju satima | Cache svih poziva, noćni poslovi, manji model za razvoj |
| Netko objavi slično | Novi preprint | arXiv preprint benchmarka uz prvo slanje |

## 11. Kontrolna lista prije slanja rada

- [ ] Doprinosi u uvodu kao 3 točke, svaka povezana s tablicom ili slikom koja je dokazuje
- [ ] Usporedba sa Sufficient Context, VERITAS, CONFLICTS i GASP u srodnim radovima
- [ ] Barem 2 LLM-a iz različitih obitelji, isti prompt
- [ ] Baselineovi A2 (Sufficient Context) i A5 (LOO) u glavnoj tablici
- [ ] Ručna provjera svih pitanja + kappa na dvostruko anotiranom dijelu
- [ ] Test artefakata za sintetičke izmjene
- [ ] Grupni bootstrap CI, korekcija za višestruke testove, veličine učinka
- [ ] LLM sudac validiran na ručnom uzorku
- [ ] Pragovi odabrani na validaciji; test pokrenut jednom
- [ ] Trošak i latencija XES-RAG naspram baselineova
- [ ] Analiza grešaka s 3–5 konkretnih primjera
- [ ] Iskreno poglavlje o ograničenjima
- [ ] Benchmark na Hugging Faceu, kod na GitHubu, datasheet
- [ ] Napomena da su izmijenjeni odlomci sintetički
- [ ] Anonimizirana verzija ako je recenzija anonimna

## 12. Izvori

- Topić, Bagić Babac, Mornar (2026). Evaluating LLM-Based RAG for Soil Science QA. Information 17, 859. https://doi.org/10.3390/info17090859 (PDF u `docs/literatura/`)
- Joren et al. (2025). Sufficient Context: A New Lens on RAG Systems. ICLR 2025. https://arxiv.org/abs/2411.06037
- Jain, Garimella (2025). Knowing What's Missing. https://arxiv.org/abs/2512.06476
- Cattan et al. (2025). DRAGged into Conflicts. https://arxiv.org/abs/2506.08500
- Orynbek, Iklassova, Serek (2026). VERITAS. https://www.preprints.org/manuscript/202610.0085
- Nematov et al. (2025). Source Attribution in Retrieval-Augmented Generation. https://arxiv.org/abs/2507.04480
- Bouke (2026). GASP. https://arxiv.org/abs/2607.04223
- Goswami, Kurra (2025). HALT-RAG. https://arxiv.org/abs/2509.07475
- Liu, Kandpal, Raffel (2025). AttriBoT. https://arxiv.org/abs/2411.15102
- Obadić et al. (2023). C-XNLI. https://aclanthology.org/2023.findings-acl.142
- Vreš et al. (2026). GaMS3. https://arxiv.org/abs/2603.01691
- EuroLLM-22B Technical Report (2026). https://arxiv.org/abs/2602.05879
- EACL 2027 SRW: https://2027.eacl.org/calls/srw/
- SlavicNLP 2027: https://www.aclweb.org/portal/content/slavicnlp-workshop-2027-co-located-eacl-athens
- Narodne novine API: https://narodne-novine.nn.hr/nn_api_hr.aspx; ELI: https://narodne-novine.nn.hr/data_access_hr.aspx

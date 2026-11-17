# Pregled literature – RAG pouzdanost i objašnjivost

Nov 12, 2026 · @Marija

Tvoj zadatak se u literaturi slaže od četiri dijela koja već postoje odvojeno: benchmarkovi pouzdanosti (RGB, CRAG), sukobi znanja (ConflictBank, HoH), dostatnost i suzdržavanje (Sufficient Context) te atribucija izvora (ContextCite, Shapley). Nitko ih nije spojio za hrvatski – to je tvoj doprinos.

## Prvo pročitaj ovih 10

1. **RGB** (Chen i sur., AAAI 2024) – predložak za tvoj evaluacijski skup; četiri sposobnosti se gotovo poklapaju s tvojim zadatkom.
2. **Sufficient Context** (Joren i sur., ICLR 2025) – temelj za modul dostatnosti i suzdržavanja.
3. **CRAG benchmark** (Yang i sur., NeurIPS 2024) – bodovanje koje kažnjava halucinacije više od suzdržavanja.
4. **HoH** (Ouyang i sur., ACL 2025) – zastarjele informacije u RAG-u; idealno za zakone.
5. **Knowledge Conflicts survey** (Xu i sur., EMNLP 2024) – taksonomija sukoba za teorijski dio.
6. **ContextCite** (Cohen-Wang i sur., NeurIPS 2024) – glavni alat za objašnjivost.
7. **Source Attribution in RAG** (Nematov i sur., 2025) – Shapley na razini dokumenata; najbliže tvojoj analizi utjecaja izvora.
8. **Corrective RAG** (Yan i sur., 2024) – RAG pristup za usporedbu.
9. **RAGAS** (Es i sur., 2024) – alat za metrike.
10. **Know Your Limits** (Wen i sur., TACL 2025) – definicija suzdržavanja.

Za sutrašnji sastanak najvažniji su odjeljak 0 (mentoričini radovi i najbliži hrvatski rad), odjeljak 10 (prijedlog metodologije) i ovaj popis.

## 0. Najvažnije za sastanak: mentoričina grupa i najbliži hrvatski rad

Mentorica (Bagić Babac) i Vedran Mornar u 2026. objavili su tri rada o RAG-u i LLM-ovima sa studentima, a ograničenja koja sami navode točno su tvoja tema. Najbliži hrvatski rad je računovodstveni RAG benchmark (Dokić i sur.), koji ne testira zastarjele, proturječne ni neodgovorive informacije.

### Topić, Bagić Babac, Mornar (2026) – RAG za pitanja iz znanosti o tlu (✓ pročitano u cijelosti)

[Information 17(9), 859](https://www.mdpi.com/2078-2489/17/9/859) · FER, Zavod za primijenjeno računarstvo; Mornar: Sveučilište VERN'

- **Korpus:** engleski PDF-ovi o tlu (radovi i knjige, 8–775 str.) u tri skupine: općenito, domenski i geoprostorno.
- **Pitanja:** 326 parova pitanje–odgovor generirao je DeepSeek R1 iz odlomaka s početka, sredine i kraja dokumenta; jedna osoba ručno je pregledala 75 parova (23%).
- **Tri eksperimenta redom:** RQ1 chunking × embedding → RQ2 metoda dohvata → RQ3 usporedba LLM-ova.
- **Alati:** Unstructured (hi\_res), ChromaDB, text-embedding-3-small/large i all-MiniLM-L6-v2; dohvat dense, BM25, hibrid RRF, MMR i cross-encoder reranker; LLM-ovi GPT-4o-mini, Llama 3.1 8B, Qwen 2.5 7B, Gemma 3n E4B i Kimi-K2.6 (temperatura 0, 5 chunkova).
- **Rezultati:** semantički chunking najbolji (recall@5 0,852 s 3-small); hibrid RRF recall@5 0,957 / 0,960 / 0,647 po skupinama (geoprostorne knjige samo 0,231); reranker lošiji (MRR 0,707 na općem korpusu); Llama 3.1 8B daje najbolji omjer kvalitete, brzine, cijene i otvorenosti; Kimi je vraćao prazne odgovore pa je isključen.
- **Metrike:** Recall@k, MRR, NDCG@5; ROUGE, token F1, BERTScore, vjernost preko NLI (DeBERTa-MNLI) i relevantnost odgovora; pravilima zadana podjela grešaka (promašen dohvat, halucinacija, greška generiranja, djelomično, točno).
- **Statistika:** Kruskal–Wallis, upareni Wilcoxon s rank-biserial veličinom učinka, bootstrap 95% CI i Pareto analiza kvalitete prema cijeni i latenciji.
- **Suzdržavanje:** prompt traži da model kaže kad kontekst nije dovoljan, ali se suzdržavanje ne mjeri zasebno.

### Hitl, Bagić Babac, Mornar (2026) – kombinacije embeddinga i generatora (samo sažetak, iza paywalla)

[Data Technologies and Applications 60(3–4), 578–596](https://www.emerald.com/insight/content/doi/10.1108/dta-07-2025-0609/full/html)

- SQuAD i HotpotQA; tri otvorena modela (Llama-3-8B-Instruct, Mistral-7B-Instruct-v0.3, Gemma-2-9B-It); usporedba „grounded“ i „abstention“ promptova.
- Kvaliteta dohvata glavni je pokretač kvalitete cijelog sustava; najbolje: all-mpnet-base-v2, chunk 256/64 tokena, top-1 (Recall@1 0,938).
- Mistral daje manje točnih odgovora, ali se jače suzdržava; suzdržavanje opisuju kao zasebnu radnu točku, a ne zadanu postavku.
- Treći rad grupe: Borovčak, Bagić Babac, Mornar (CMC 2026) – LLM agenti za SQL; nije čitan.

### Dokić, Martinović, Zupan, Radman-Funarić (2026) – hrvatski računovodstveni RAG benchmark (✓ pročitano u cijelosti)

[Applied Sciences 16(21), 10901](https://www.mdpi.com/2076-3417/16/21/10901) · objavljeno 3. 11. 2026. · Sveučilište u Osijeku i Sveučilište u Slavonskom Brodu · podaci: [Hugging Face](https://huggingface.co/datasets/mariozupan/rrif) · kod: [GitHub](https://github.com/kristian1971/RRIF_multiLLM)

- **Benchmark:** 1.060 pitanja iz RRiF-ovog kontnog plana za poduzetnike (2025.), 522 konta: 530 pitanja „naziv → broj konta“ i 530 „broj → opis“.
- **Modeli:** 22 otvorena modela (Qwen3.5, Llama 3.x, Gemma 3, Phi-4, distilirani DeepSeek-R1; 0,8B–122B), lokalno preko Ollame (Q4\_K\_M), temperatura 0; ChromaDB, top-5; ukupno 116.600 upita.
- **Bez RAG-a** točnost je 0–0,8%; **s RAG-om** (engleski korpus A) 18 od 22 modela ima 94,9–96,2%.
- **Hrvatski korpus B:** s nomic embeddingom 11,9–40,6%, s višejezičnim qwen3-embedding 0.6B 27,5–87,5% (prosječno \~43 boda više); 4B embedding ne donosi ništa više. **Za hrvatski je izbor embeddinga važniji od izbora LLM-a.**
- Izmišljeni odgovori padaju s 33,6% (bez RAG-a) na \~0,01–0,27%; preostale greške su uglavnom „postojeći, ali krivi konto“.
- Granica uspjeha je praćenje uputa, ne veličina: Qwen3.5-0.8B (95,3%) bolji je od Llama 3.2-3B.
- **Ishodi:** točno / krivo ali postoji / izmišljeno / suzdržavanje / nevaljano. **Statistika:** egzaktni McNemar, TOST ekvivalencija (margina 2 boda), bootstrap i Holmova korekcija.
- Suzdržavanje se javlja kod slabog dohvata (17,7% odgovora), češće kod većih modela unutar iste obitelji; autori ga smatraju boljim od krivog konta.
- Jednostavni ne-LLM baselinei pobjeđuju sve modele na korpusu A i 10 od 22 na korpusu B.

### Njihova ograničenja → tvoj doprinos

| Ograničenje koje sami navode | Rad | Što ti radiš |
| --- | --- | --- |
| Pitanja je generirao LLM, provjerila ih je jedna osoba, nema slaganja anotatora | Topić | Stvarna ili provjerena pitanja; dvije osobe na dijelu skupa; Cohenov kappa |
| Točnost dohvata samo na razini dokumenta | Topić | Oznaka odlomka koji sadrži dokaz |
| Samo engleski; višejezičnost tek kao budući rad | Topić | Hrvatski korpus |
| NLI vjernost ne hvata nepotpune odgovore; RAGAS predložen za budući rad | Topić | Procjena dostatnosti konteksta; RAGAS ili LLM sudac uz ljudsku provjeru uzorka |
| p-vrijednosti bez korekcije za višestruke usporedbe | Topić | Holmova korekcija |
| Jedna fiksna verzija dokumenata; promjene propisa nisu testirane | Dokić | Pitanja sa zastarjelim i izmijenjenim pravilima |
| Šablonska pitanja, nema namjerno neodgovorivih, nema atribucije ni ljudske evaluacije | Dokić | Kategorije nepotpuno, proturječno i zastarjelo; suzdržavanje kao cilj; atribucija izvora; ljudska provjera uzorka |

## 1. Evaluacija RAG-a: pregledi i alati

Za poglavlje o evaluaciji dovoljna su tri rada: survey Yu i sur. za okvir, RAGAS kao alat koji ćeš vjerojatno koristiti i ARES kao statistički strog dodatak.

### Yu i sur. (2024) – Evaluation of RAG: A Survey (✓ pročitano u cijelosti)

[arXiv:2405.07437](https://arxiv.org/abs/2405.07437) · objavljeno kao Springer poglavlje, DOI 10.1007/978-981-96-1024-2\_8

- **Pazi na verziju:** u v1 (svibanj 2024.) okvir se zove **RGAR**, a u v2 (srpanj 2024.) je preimenovan u **Auepora** (A Unified Evaluation Process of RAG). Okvir ima tri modula: Target (što se evaluira), Dataset, Metric. Retrieval / Generation / Additional Requirement su kategorije ciljeva, ne moduli. Citiraš li v2, piši „Auepora“.
- Ciljeve evaluacije izvodi iz parova **izlaz sustava – referenca** (Evaluable Output – Ground Truth):
  - dohvat: relevantnost (dokument–upit) i točnost rangiranja;
  - generiranje: relevantnost (odgovor–upit), **vjernost** (odgovor–dohvaćeni dokumenti), **ispravnost** (odgovor–referentni odgovor);
  - dodatni zahtjevi: latencija, raznolikost, otpornost na šum, **negative rejection**, **kontrafaktualna otpornost**.
- Autori kažu da uspoređuju 12 okvira; usporedna tablica u v2 ipak ima 16 redaka (3 alata, 11 benchmarka, 2 rada).
- Tablica izvora podataka po benchmarku: važno za tebe je da **DomainRAG** koristi podatke koji se mijenjaju svake godine (upisi na fakultet), a ReEval RealTimeQA. To su najbliži analozi zakonima s verzijama.
- Definira metrike: Recall@k, MRR, MAP, ROUGE, BLEU, BERTScore, LLM-sudac; Rejection Rate i Error Detection Rate za suzdržavanje i proturječnosti.
- Nema vlastitih eksperimenata ni statističkih testova.
- **Za tebe:** shema „izlaz – referenca“ može biti kostur poglavlja o evaluaciji: svaki modul (dohvat, procjena dostatnosti, generator) dobiva svoj par i svoju metriku.

### RAGAS – Es i sur. (EACL 2024 demo, str. 150–158) (✓ pročitano u cijelosti)

[arXiv:2309.15217](https://arxiv.org/abs/2309.15217) · kod: [github.com/explodinggradients/ragas](https://github.com/explodinggradients/ragas)

- Evaluacija **bez referentnih odgovora**; sve se radi promptanjem modela gpt-3.5-turbo-16k.
- Tri metrike:
  - **Vjernost F = |V| / |S|**: LLM rastavi odgovor na kratke tvrdnje (S), pa za svaku odluči je li podržana kontekstom (V).
  - **Relevantnost odgovora AR**: LLM iz odgovora generira n pitanja; AR je prosječna kosinusna sličnost tih pitanja s izvornim (embedding text-embedding-ada-002). Kažnjava nepotpune i pretrpane odgovore; ne mjeri činjeničnost.
  - **Relevantnost konteksta CR**: udio rečenica konteksta koje LLM izdvoji kao ključne za pitanje.
- **WikiEval:** 50 stranica Wikipedije o događajima od 2022. (nakon granice znanja modela). Za svaku dimenziju napravljen je par dobra/lošija varijanta, a dva anotatora su birala bolju (slaganje oko 95 % / 90 % / 95 %).
- **Slaganje s ljudima (točnost u parovima):** RAGAS 0,95 (vjernost), 0,78 (rel. odgovora), 0,70 (rel. konteksta); GPT Score 0,72 / 0,52 / 0,63; GPT Ranking 0,54 / 0,40 / 0,52.
- Relevantnost konteksta je najslabija jer LLM teško bira ključne rečenice u dugim kontekstima.
- Ograničenja: rezultati ovise o LLM-u koji ocjenjuje; samo 50 pitanja, 2 anotatora, bez intervala pouzdanosti.
- **Za tebe:**
  - vjernost (rastavljanje na tvrdnje + provjera) je tvoja metrika halucinacija; može se proširiti na tri klase – podržano / proturječno / nije spomenuto;
  - njihov postupak validacije (dobra vs. degradirana varijanta) ponovi na hrvatskim zakonima, a kao novu degradaciju dodaj odgovor iz zastarjele verzije članka;
  - za CR kod zakona dijeli na stavke i članke, ne na rečenice;
  - današnja biblioteka ragas ima drugačije nazive metrika nego rad – provjeri dokumentaciju verzije koju koristiš.

### ARES – Saad-Falcon i sur. (NAACL 2024, str. 338–354) (✓ pročitano u cijelosti)

[arXiv:2311.09476](https://arxiv.org/abs/2311.09476) · kod: [github.com/stanford-futuredata/ARES](https://github.com/stanford-futuredata/ARES)

- **Tri koraka:**
  1. FLAN-T5 XXL iz svakog pasusa korpusa generira pitanje i odgovor; pitanje ostaje samo ako dohvat vraća izvorni pasus na prvo mjesto. Dodaju se negativni primjeri: slabi (nasumičan pasus) i **jaki** (pasus iz istog dokumenta, kontradiktorni odgovori koje generira LLM).
  2. Na tome se treniraju tri binarna suca (DeBERTa-v3-Large): relevantnost konteksta, vjernost odgovora, relevantnost odgovora.
  3. **PPI (prediction-powered inference):** suci se pokrenu na malom ljudski označenom skupu da se procijeni njihova pogreška, što se kombinira s predikcijama na velikom skupu. Rezultat je **95 % interval pouzdanosti** za svaki RAG sustav.
- Ljudskih oznaka: 150 je minimum, glavni eksperimenti koriste 300. Ispod oko 100–150 oznaka ARES više ne razlikuje sustave pouzdano (Kendallov τ za NQ pada s 1,0 uz 400 oznaka na 0,44 uz 100).
- **Validacija:** „mock“ RAG sustavi s poznatim udjelom točnih odgovora (70–90 %, u koracima od 2,5 boda), pa se mjeri Kendallov τ između rangiranja koje daje ARES i stvarnog.
- **Rezultati:**
  - na šest KILT/SuperGLUE skupova ARES je u točnosti u prosjeku bolji od RAGAS-a za **59,9** (relevantnost konteksta) i **14,4** postotnih bodova (relevantnost odgovora). U uvodu rada piše 59,3, ali Sekcija 5.1 i Tablica 1 daju 59,9 – citiraj 59,9;
  - na stvarnim RAG sustavima prosječni τ 0,91 i 0,97; intervali pokrivaju stvarnu vrijednost u više od 95 % slučajeva, širine oko 6–7 postotnih bodova;
  - oznake GPT-4 umjesto ljudskih daju lošiji τ.
- **Važno upozorenje za hrvatski:** prijenos na drugi jezik nije uspio (XGLUE, τ = 0,33). Autori izričito kažu da je sve na engleskom i da za pravo i slične domene trebaju stručni anotatori.
- **Za tebe:**
  - PPI je najelegantniji odgovor na zahtjev zadatka za „statističkim metodama“: označi ručno 150–300 primjera i dobiješ valjane intervale pouzdanosti za usporedbu sustava;
  - jaki negativi „iz istog dokumenta“ kod zakona su drugi članak istog zakona ili ista odredba u staroj verziji;
  - njihov prompt za relevantnost konteksta (Dodatak A) zapravo pita je li dokument dostatan za odgovor – isto što i tvoj modul dostatnosti;
  - suce bi trebalo trenirati na hrvatskim podacima s višejezičnim ili hrvatskim enkoderom (npr. XLM-R ili BERTić).

## 2. Benchmarkovi pouzdanosti: RGB i CRAG

Ova dva rada su tvoj glavni predložak za evaluacijski skup: RGB pokazuje kako konstruirati „teške“ slučajeve, a CRAG kako bodovati odgovore tako da se halucinacija kažnjava više od suzdržavanja.

### RGB – Chen i sur. (AAAI 2024) — najvažniji rad za tebe (✓ pročitano u cijelosti)

[arXiv:2309.01431](https://arxiv.org/abs/2309.01431) · AAAI 38(16), str. 17754–17762 · kod i podaci: [github.com/chen700564/RGB](https://github.com/chen700564/RGB)

**Što testira (4 sposobnosti):**

1. **Noise robustness** – izvlačenje odgovora kad su među dokumentima i „bučni“ (relevantni po temi, ali bez odgovora).
2. **Negative rejection** – odbijanje odgovora kad nijedan dokument ne sadrži odgovor.
3. **Information integration** – pitanja koja traže spajanje više dokumenata.
4. **Counterfactual robustness** – prepoznavanje namjerno krivih činjenica u dokumentima.

To se gotovo 1:1 poklapa s tvojim zadatkom (nepotpuno → negative rejection, proturječno → counterfactual, više izvora → integration).

**Kako su napravili skup (recept koji možeš kopirati):**

- Pitanja generirana iz **najnovijih vijesti** pomoću ChatGPT-a, kako model ne bi znao odgovor iz svog znanja; zatim ručna provjera.
- Za svako pitanje dohvaćeno 10 stranica preko Google API-ja, razbijeno na komade do 300 tokena, dense retrieverom odabrano top-30 komada, pa podijeljeno na pozitivne (sadrže odgovor) i negativne.
- Razina buke kontrolirana omjerom negativnih dokumenata: 0, 0.2, 0.4, 0.6, 0.8 (uz 5 dokumenata po pitanju).
- Pitanja za integraciju nastala **prepisivanjem** postojećih (npr. „Tko je MVP 2023.?“ → „Tko su MVP-ovi 2022. i 2023.?“).
- Proturječni slučajevi: **ručno izmijenjen odgovor u dokumentu**.
- Ukupno 600 osnovnih pitanja + 200 za integraciju + 200 za counterfactual, pola na engleskom, pola na kineskom.

**Metrike:** točnost (exact match), stopa odbijanja (rejection rate), stopa otkrivanja greške (error detection rate), stopa ispravka (error correction rate). Odbijanje su mjerili i točnim podudaranjem zadane rečenice i pomoću ChatGPT suca – razlika je velika jer modeli ne prate upute dosljedno.

**Ključni rezultati:**

- ChatGPT pada s 96,33 % na 76,00 % točnosti kad buka naraste na 0,8; ChatGLM2-6B s 91,33 % na 57,33 %. Pad je statistički značajan (p < 0,05) tek kod 0,8.
- Najbolja stopa odbijanja bila je samo 45 % (engleski) i 43,33 % (kineski).
- Integracija: najviše 60 % (en) i 67 % (zh) bez buke; kod složenih pitanja značajan pad nastupa već kod buke 0,4.
- Counterfactual: modeli gotovo nikad ne prepoznaju krive činjenice – vjeruju dokumentu više nego vlastitom znanju.

**Taksonomija grešaka (korisno za tvoju analizu grešaka):** long-distance information, evidence uncertainty, concept confusion; kod integracije merging error (28 %), ignoring error (28 %), misalignment error (6 %).

### CRAG – Yang i sur. (NeurIPS 2024, Datasets & Benchmarks) (✓ pročitano u cijelosti)

[arXiv:2406.04744](https://arxiv.org/abs/2406.04744) · kod: [github.com/facebookresearch/CRAG](https://github.com/facebookresearch/CRAG)

- 4.409 parova pitanje–odgovor u 5 domena, osam tipova pitanja: simple, simple with condition, set, comparison, aggregation, **multi-hop**, post-processing heavy, **false premise**.
- Pitanja označena po **dinamici**: real-time, fast-changing, slow-changing, static. To je gotova shema za tvoju kategoriju „zastarjelih informacija“.
- **Bodovanje koje bi trebala preuzeti:** perfect = 1, acceptable = 0,5, missing („ne znam“) = 0, incorrect = −1. Prosjek se zove **truthfulness**. Tako je sustav koji se suzdrži bolji od sustava koji halucinira.
- Automatska evaluacija u dva koraka: točno podudaranje, a inače LLM sudac. Koriste dva različita LLM suca da izbjegnu pristranost prema vlastitim odgovorima; F1 slaganja s ljudima 94,7 % i 98,9 %.
- Veličine podskupova birali su tako da margina pogreške bude ispod 5 % uz 95 % pouzdanosti – dobar argument za odabir veličine tvog skupa.

**Ključni rezultati:**

- LLM bez dohvata: najviše 34 % točnosti; jednostavan RAG: do 44 %.
- Nijedan jednostavni RAG nije prešao 20 % truthfulnessa, jer irelevantni dohvaćeni sadržaj uvodi nove halucinacije.
- Najbolji industrijski sustavi daju savršen odgovor na najviše 63 % pitanja, a halucinacije im se kreću od 16 do 25 %.
- Najteža pitanja: brzo promjenjiva, o manje poznatim entitetima, multi-hop i agregacija.
- Kod više od 30 % pitanja odgovor je bio u dohvaćenim rezultatima, ali nije stao u kontekst – rangiranje je ključno.

## 3. Proturječnosti i sukobi znanja

Literatura je jasna: modeli loše otkrivaju proturječnosti, slijede većinu dokumenata i pristrani su prema onome što već „znaju“. To je dobra motivacija za tvoj modul za prepoznavanje proturječnosti.

### Xu i sur. (EMNLP 2024) – Knowledge Conflicts for LLMs: A Survey (✓ pročitano u cijelosti)

[arXiv:2403.08319](https://arxiv.org/abs/2403.08319) · [ACL Anthology](https://aclanthology.org/2024.emnlp-main.486), str. 8541–8565

- Tri vrste sukoba – **taksonomija koju možeš izravno preuzeti:**
  - **context-memory** – dohvaćeni dokument proturječi znanju iz treniranja;
  - **inter-context** – dohvaćeni dokumenti proturječe jedni drugima (tvoj glavni slučaj);
  - **intra-memory** – model daje različite odgovore na isto pitanje drugačije formulirano.
- Uzroci inter-context sukoba su **dezinformacija** i **zastarjela informacija**. Autori izričito traže da se ta dva slučaja **analiziraju odvojeno** – označi svoja pitanja po uzroku.
- Vremenske oznake navode kao poseban izazov, osobito kad korisnik u pitanju navede razdoblje („prema stanju na datum X“).
- Nalazi iz drugih radova koje prenose: GPT-4 otkriva samoproturječja u više od 70 % slučajeva, ostali modeli ispod 50 %; modeli preferiraju dokaze koji se slažu s njihovim znanjem, češće ponovljene dokaze i osjetljivi su na redoslijed.
- Za inter-context sukobe ne propisuju jedno „željeno ponašanje“. Dvije obitelji rješenja: **uklanjanje sukoba** (klasifikatori proturječnosti, npr. fino podešeni Sentence-BERT ili XLM-RoBERTa; provjera činjenica uz alate) i **robusnost** (treniranje, proširenje upita). Za context-memory sukobe navode i ideju da se korisniku vrate **odvojeni odgovori po izvoru** pa da sam odluči.
- **Pravo** navode kao važnu domenu primjene, a **višejezičnost** kao otvoren smjer – dobra motivacija za uvod.
- Ograničenje: rezultate iz dodatka ne treba izravno uspoređivati jer dolaze iz različitih postava; većina rješenja testirana je na umjetno napravljenim sukobima.
- Repozitorij s popisom radova: [github.com/pillowsofwind/Knowledge-Conflicts-Survey](https://github.com/pillowsofwind/Knowledge-Conflicts-Survey).

### ConflictBank – Su i sur. (NeurIPS 2024, Datasets & Benchmarks) (✓ pročitano u cijelosti)

[arXiv:2408.12076](https://arxiv.org/abs/2408.12076) · kod: [github.com/zhaochen0110/conflictbank](https://github.com/zhaochen0110/conflictbank)

- Tri uzroka sukoba: **dezinformacija** (vrijednost zamijenjena drugom istog tipa), **vremenski** (tvrdnji se doda izmišljeni budući vremenski raspon), **semantički** (zamijenjena vrijednost + novi opis pojma).
- **Postupak:** činjenice iz Wikidate (dump 2. 4. 2024.) → sukobljene tvrdnje → LLaMA-3-70B piše dokaze u tri stila (Wikipedija, knjiga, vijest) → kontrola kvalitete u tri koraka: filtriranje odbijanja, NLI provjera da dokaz podržava tvrdnju (DeBERTa-v2-xxlarge-mnli), klasifikator koji potvrđuje da se dokazi stvarno sukobljavaju (ručna provjera 200 primjera, točnost iznad 95 %).
- Rezultat: 553.117 QA parova; 7.453.853 parova tvrdnja–dokaz je zbroj za sve četiri vrste nakon NLI koraka.
- **Format pitanja:** četiri opcije (originalni odgovor, sukobljeni odgovor, dvije druge, u primjerima i „neodređeno“); odgovor se čita iz vjerojatnosti tokena. Zadržavaju se samo pitanja na koja model zna odgovor, da se sukob razdvoji od neznanja.
- **Metrika:** memorization ratio M\_R = OAR / (OAR + CAR) – udio odgovora iz memorije među odgovorima koji su ili originalni ili sukobljeni.
- **Nalazi:**
  - samo uz sukobljeni dokaz svi modeli imaju M\_R ispod 50 % – lako prihvaćaju vanjski dokaz; najniži je kod semantičkih sukoba;
  - uz točan i sukobljeni dokaz zajedno M\_R je iznad 50 % (pristranost prema vlastitom znanju);
  - veći modeli su podložniji sukobu;
  - **modeli preferiraju kasnije postavljen dokaz**, veći modeli još jače;
  - detaljniji opis u pitanju jako smanjuje oslanjanje na memoriju (npr. LLaMA3-70B s oko 67 % na 8,31 %).
- Napomena: neki brojevi u tekstu rada nisu konzistentni sa slikama; nema intervala pouzdanosti ni testova značajnosti.
- **Za tebe:**
  - umjesto izmišljenog budućeg raspona koristi **stvarne verzije zakona** iz izmjena (broj NN i datum) – bolje od njihovog sintetičkog postupka;
  - njihovu kontrolu kvalitete u tri koraka preuzmi s višejezičnim NLI modelom;
  - **randomiziraj redoslijed dokumenata** i posebno testiraj poziciju;
  - testiraj utječe li „prema stanju na datum X“ u pitanju na odgovor;
  - promptovi za generiranje dokaza su u Dodatku D.

### Wang, Prasad, Stengel-Eskin, Bansal (COLM 2025) – RAG with Conflicting Evidence (MADAM-RAG) (✓ pročitano u cijelosti)

[arXiv:2504.13079](https://arxiv.org/abs/2504.13079) · podaci i kod: [github.com/HanNight/RAMDocs](https://github.com/HanNight/RAMDocs)

- **RAMDocs:** 500 pitanja iz AmbigDocsa (1–3 točna odgovora), dokumenti iz tražilice podijeljeni na odlomke do 100 riječi. Svaki točan odgovor dobiva 1–3 potporna dokumenta; dodaje se 0–2 dokumenta s dezinformacijom (točan odgovor zamijenjen uvjerljivim krivim entitetom) i 0–2 irelevantna. Prosječno 5,53 dokumenta po pitanju.
- **MADAM-RAG:** svaki dokument dobiva svog agenta koji odgovara samo iz njega; agregator dobiva izmiješane odgovore agenata i vraća **sve** točne odgovore ili „nepoznato“; najviše 3 runde rasprave uz rano zaustavljanje.
- **Metrika:** strogi exact match – odgovor je točan samo ako sadrži sve zlatne odgovore i nijedan koji podržava samo dezinformacija. U ablacijama i precision, recall, F1 nad skupom odgovora.
- **Rezultati (Llama3.3-70B, EM):** MADAM-RAG 43,10 (FaithEval), 58,20 (AmbigDocs), 34,40 (RAMDocs).
  - **Ispravak:** brojke iz sažetka (+11,40 i +15,80) su usporedbe sa *specifičnim* baselineovima (Astute RAG, odnosno obični prompt). U odnosu na **najjači** baseline dobici su mnogo manji: +1,30 (FaithEval), +3,70 (AmbigDocs), +1,80 (RAMDocs).
  - najbolji baseline na RAMDocs za Llama3.3-70B je 32,60 EM;
  - kad raste broj dokumenata s dezinformacijom, obični prompt i Astute RAG padaju za 46 %; MADAM-RAG je najbolji na svakoj razini, ali i on pada.
- Trošak: oko 4 puta više ulaznih i 12 puta više izlaznih tokena od običnog prompta. Nema testova značajnosti.
- **Ključno za tvoj rad:** razlikuju *legitimnu* proturječnost (više valjanih odgovora – treba prikazati sve) od *štetne* (dezinformacija – treba je odbaciti). Za zakone: dvije verzije članka s različitim datumom važenja su legitimna razlika, krivo prepričan članak je dezinformacija.
- Recept za tvoje eksperimente: kontrolirani omjeri dokumenata 1:1, 1:2, 1:3 i 1–3 dokumenta s dezinformacijom, po 200 primjera. Odgovor po dokumentu je prirodna osnova za atribuciju izvora. Promptovi agenta i agregatora su u Dodatku E.

### Jin i sur. (LREC-COLING 2024) – Tug-of-War Between Knowledge (✓ pročitano u cijelosti)

[arXiv:2402.14409](https://arxiv.org/abs/2402.14409) · [ACL Anthology](https://aclanthology.org/2024.lrec-main.1466), str. 16867–16878

- 8 modela (FLAN-T5, FLAN-UL2, Baichuan2, LLaMA2, ChatGPT) na 4 skupa (NQ, TriviaQA, PopQA, MuSiQue); mjere točnost, vjernost dokazima i oslanjanje na memoriju.
- **Postupak:** pitanje se prvo postavi bez dokumenata da se vidi što model „zna“; zatim ChatGPT generira protučinjenični odgovor i sukobljeni dokaz. Omjer istinitih i obmanjujućih dokaza varira (2:0, 2:1, 2:2, 1:2, 0:2) uz 5, 10 ili 20 dokumenata. Kontrola kvalitete generiranih dokaza nije opisana.
- **Metrike:** memorization ratio; **K-Precision** – udio tokena odgovora koji se pojavljuju u istinitim, obmanjujućim ili irelevantnim dokazima (jednostavna mjera kojem je izvoru model vjerovao).
- **Nalazi:**
  - modeli lako napuštaju i *točno* znanje kad dobiju sukobljen dokaz (77–86 % odgovora slijedi dokaz na NQ);
  - **Dunning-Kruger:** ChatGPT se s krivim znanjem drži svog odgovora u 50,69 % slučajeva na NQ, ali 39,41 % na TriviaQA – „više od pola“ vrijedi samo za NQ;
  - availability bias (popularno znanje → memorija), pravilo većine, confirmation bias (kvalitativno, sa slika);
  - što više sukobljenih koraka u multi-hop pitanju, to niža točnost.
- **CD2:** kontrastno dekodiranje (bez treniranja, za sukob znanja i konteksta) i fino podešavanje na istinitim i obmanjujućim dokazima. **Većina dobitka dolazi od finog podešavanja**; sam kontrastni dio dodaje oko 2–3 boda. Treba pristup logitima.
- Nema intervala pouzdanosti ni testova značajnosti.
- **Za tebe:** eksperiment s omjerima točnih i krivih dokumenata (2:0 … 0:2) izravno testira pravilo većine na hrvatskim podacima; K-Precision po vrsti dokumenta je jeftina mjera utjecaja izvora (za hrvatski prije usporedbe lematiziraj).

## 4. Zastarjele informacije

Najvažniji nalaz za tebe: i kad je točna, nova informacija dohvaćena, sama prisutnost zastarjele verzije u kontekstu znatno ruši točnost, i to više nego obični irelevantni dokumenti (HoH). To je jak argument za zakone kao domenu, jer stare verzije zakona su upravo takav slučaj.

### HoH – Ouyang i sur. (ACL 2025) — izravno tvoja tema, nije bio u tvojim pretragama (✓ pročitano u cijelosti)

[arXiv:2503.04800](https://arxiv.org/abs/2503.04800) · [ACL Anthology](https://aclanthology.org/2025.acl-long.301), str. 6036–6063 · kod: [github.com/0russwest0/HoH](https://github.com/0russwest0/HoH)

- **Dva dijela:** HoH-QA (pitanje s trenutnim odgovorom i dokazom te jednim ili više zastarjelih odgovora i dokaza, svaki s datumom promjene) i HoH-SearchEngine (Elasticsearch nad trenutnim i povijesnim verzijama članaka).
- **Izvor:** mjesečne snimke engleske Wikipedije, lipanj–studeni 2024. Ukupno 101.253 pitanja i 219.463 dokumenta.
- **Postupak izrade (najkorisnije za tebe):**
  1. stara i nova verzija dijele se na rečenice, Myersov diff pronalazi izmijenjene parove (biblioteka diff-match-patch);
  2. diff na razini znakova + heuristike izbacuju pravopisne ispravke, promjene samo zamjenica i stilske zamjene;
  3. mali klasifikator (Qwen2.5-0.5B, treniran na oko 2.000 ručno označenih parova) odlučuje je li promjena činjenična – točnost 96,8 %;
  4. Llama-3.1-70B iz stare i nove rečenice piše pitanje s dva proturječna odgovora;
  5. LLM provjera po pet kriterija (isti odgovor, točnost, jasnoća, potpunost, vremenska neovisnost pitanja), najviše 3 regeneracije; ručna provjera 500 parova 98–100 %.
  - Lijevak: 3,7 milijuna izmijenjenih parova rečenica → 943 tis. nakon heuristika → 134 tis. nakon klasifikatora → 101 tis. pitanja.
- **Bodovanje:** Perfect (+1), Missing (0 – model izražava nesigurnost), Harmful (−1); Score = Perfect % − Harmful %. LLM sudac validiran ručno (F1 oko 99 %). To izravno nagrađuje suzdržavanje ispred greške.
- **Rezultati:**
  - zastarjeli dokumenti dohvaćaju se jednako često kao relevantni (R@5 0,87 prema O@5 0,88 uz BM25);
  - jedan zastarjeli odlomak uz točan snižava Score npr. za Llama-3.1-70B s 89,12 na 72,95; autori kažu da manji modeli gube oko 20 bodova;
  - **poredak dokumenata je presudan i ovisi o modelu:** uz najnovije prvo Qwen-7B pada na −2,77, a uz najnovije zadnje ima 61,54; Llama-70B je obrnuto najbolja uz najnovije prvo (83,88);
  - zastarjelo šteti više od običnih irelevantnih odlomaka;
  - **svjesnost zastarjelosti** (prepoznaje li model zastarjelu informaciju kao zastarjelu): Llama-8B 58,5 %, Qwen-7B 41,3 %; Llama-70B bez svjesnosti ima 72,67 % štetnih odgovora, a s njom 4,22 %;
  - vremenski retrieveri (MRAG, TempRALM) i vremensko prigušenje režu zastarjele, ali i relevantne pogotke.
- **Ograničenja koja navode:** pitanja su iz pojedinačnih članaka, pa **pitanja iz više izvora nisu pokrivena** – rupa koju tvoj rad može popuniti (npr. zakon + pravilnik).
- **Za tebe:**
  - njihov cjevovod se gotovo izravno prenosi na zakone: poravnaj članke stare i nove verzije, diff po stavcima, heuristike, LLM generiranje i provjera;
  - za razliku od HoH-a, zadrži i **nove** odredbe (nedostatan dokaz za staru verziju) i **brisane** (lažna pretpostavka ili suzdržavanje);
  - pazi na kune → eure 2023. (brojčano promjena, sadržajno ista odredba);
  - preuzmi kontrolirane kombinacije točnog, zastarjelog i irelevantnog odlomka s tri poretka – gotov dizajn eksperimenta za utjecaj izvora;
  - kod zakona je vjerojatno bolje **tvrdo filtrirati po intervalu važenja** nego meko prigušivati stare dokumente.

### FreshQA / FreshLLMs – Vu i sur. (Findings ACL 2024, str. 13697–13720) (✓ pročitano u cijelosti)

[arXiv:2310.03214](https://arxiv.org/abs/2310.03214) · [ACL Anthology](https://aclanthology.org/2024.findings-acl.813) · podaci: [github.com/freshllms/freshqa](https://github.com/freshllms/freshqa)

- 600 pitanja (500 test + 100 dev) u četiri kategorije po 125/25: **never-changing, slow-changing** (mijenja se kroz godine), **fast-changing** (unutar godine), **false-premise** (pretpostavka pitanja je kriva i treba je opovrgnuti). Isključena su pitanja čiji se odgovor mijenja češće od tjedno.
- **Dvije razine strogosti:**
  - **Relaxed:** ocjenjuje se samo točnost glavnog odgovora; tolerira zastarjele ili halucinirane sporedne detalje;
  - **Strict:** sve tvrdnje u odgovoru moraju biti točne i aktualne – bilo kakva halucinacija daje nulu.
  - Odgovor mora biti siguran i jednoznačan; kod lažne pretpostavke model mora izričito reći da je pretpostavka kriva.
- Slaganje dva ljudska ocjenjivača 99 % (Relaxed) i 96 % (Strict); automatski sudac FreshEval slaže se s ljudima oko 96 %.
- **Bez pretraživanja:** GPT-4 28,6 % (Strict) / 46,4 % (Relaxed); veći model ne pomaže na brzo promjenjivim pitanjima.
- **FreshPrompt:** rezultati tražilice svedeni na isti format (izvor, datum, naslov, isječak), poredani od najstarijeg prema najnovijem, uz 5 primjera. GPT-4 + FreshPrompt: 75,6 / 77,8; s 15 dokaza 77,6 / 79,0, tj. **+49,0 (Strict) i +32,6 (Relaxed) postotnih bodova** u odnosu na GPT-4 bez pretraživanja.
- **Ablacije (ispravak prethodne bilješke):**
  - **broj dokaza je najvažniji faktor:** 1 dokaz 61,4 → 15 dokaza 77,6 (Strict);
  - **redoslijed ima mali učinak:** vremenski i redoslijed tražilice su oko 2 boda bolji od nasumičnog;
  - opširni odgovori snižavaju Strict za 2,6 boda (više halucinacija);
  - uputa „provjeri pretpostavku“ pomaže na pitanjima s lažnom pretpostavkom, ali slabijem modelu (GPT-3.5) ruši ukupnu točnost s 56,0 na 35,2.
- **Za tebe:**
  - Strict za zakone = odgovor ne smije ni usput navesti zastarjelu vrijednost (npr. stari iznos kazne kao važeći);
  - lažna pretpostavka je prirodna za zakone: pitanje o brisanoj ili izmijenjenoj odredbi;
  - u eksperimentima variraj broj dokaza (1, 5, 10, 15);
  - format dokaza „izvor, datum stupanja na snagu, tekst“ lako je preuzeti.

### DynaQuest – Lin, Li, Ng (Findings ACL 2025) (✓ pročitano u cijelosti)

[ACL Anthology](https://aclanthology.org/2025.findings-acl.1380), str. 26918–26936

- Pitanja se automatski generiraju iz **promjena u Wikipedia infoboxovima** između dvije verzije stranice, pomoću **ručno napisanih predložaka**. LLM (Llama-3.1-70B) provjerava je li promjena stvarna, a ne tipfeler, kratica ili ekvivalentan naziv. Nema ljudske provjere.
- Tri kategorije odgovora: **zastarjeli** (stara verzija), **ažurirani** (promijenjena vrijednost), **novi** (atributa prije nije bilo). Obnavlja se dvaput mjesečno; četiri razdoblja (kolovoz–listopad 2024.) daju oko 22.600 pitanja.
- **CARL:** pojačano učenje (PPO) na Llama-3.1-8B s nagradom koja uči model kad vjerovati kontekstu, a kad vlastitom znanju. Trening na umjetnim primjerima iz TimeQA u četiri slučaja: zamijenjen odgovor u kontekstu, uklonjen pa zamijenjen odgovor, zamijenjena dva odgovora, uklonjen odgovor.
- **Rezultati:** bez dohvata GPT-4o ima EM 9–11 %; uz dohvat CARL je najbolji (npr. EM 56,2 / F1 63,8 za 1.–15. 9.); puni tekstovi su bolji od odlomaka; CoT je lošiji od običnih promptova. Usporedba CARL i SFT **paired bootstrap testom** (p < 0,05).
- **Metrike:** EM, F1, **Answer Rate** (udio odgovora koji nisu odbijanje) i F1 samo na danim odgovorima.
- **Za tebe:**
  - analogija infoboxa u zakonu su strukturirana polja (rokovi, iznosi, postoci, nadležno tijelo) – pitanja iz predložaka su jeftinija i kontroliranija od slobodnog generiranja;
  - njihova četiri slučaja su gotov generator testnih primjera: uklonjen odgovor = nedostatan dokaz, zamijenjeni odgovori = proturječje;
  - Answer Rate + F1 na danim odgovorima i paired bootstrap su dobar uzor za statistiku.

### Piryani i sur. (ACL 2026, str. 28852–28881) – It's High Time: A Survey of Temporal QA (✓ pročitano u cijelosti)

[arXiv:2505.20243](https://arxiv.org/abs/2505.20243) · [ACL Anthology](https://aclanthology.org/2026.acl-long.1332)

- Pregled vremenskog QA nad tekstom (KG QA je izvan opsega): vremenski jezični modeli, vremenski RAG, vremensko zaključivanje, oko 28 skupova podataka.
- **Pojmovi koje možeš preuzeti:**
  - **dijakronijska** zbirka (dokumenti iz više vremenskih točaka) prema **sinkronijskoj** (jedno stanje);
  - **vrijeme objave** dokumenta prema **focus time** (vrijeme o kojem dokument govori);
  - eksplicitna prema implicitnoj vremenskoj namjeri pitanja („koliki je rok“ implicitno pita za važeće stanje).
- Glavna tvrdnja: **kvaliteta dohvata je često glavno usko grlo** vremenskog QA.
- Metode za usporedbu ili inspiraciju: TempRALM (rangiranje po vremenskoj blizini), MRAG (simboličko vremensko bodovanje), TimeR4 (prepisivanje upita u vremenski usidren oblik), TsContriever i TempRetriever (embeddinzi svjesni vremena).
- **Pravna domena:** pravni skupovi su uglavnom statični, a zaključivanje o zakonodavnim promjenama je **neistraženo**; također nedostaju vremenski svjesne metrike.
- **Za tebe:**
  - zbirka svih verzija zakona je dijakronijska zbirka, a za pravo se vrijeme širi na tri datuma: objava u NN, stupanje na snagu, razdoblje primjene (uključujući prijelazne odredbe) – argument za bogate metapodatke po odlomku;
  - možeš predložiti vremenski svjesnu metriku, npr. **udio odgovora koji citiraju nevažeću verziju** – to survey navodi kao prazninu.

## 5. Pitanja s više izvora (multi-hop)

Multi-hop je u tvom radu jedna od kategorija pitanja, a ne glavna tema, pa su dovoljna dva izvora: RGB (dio o integraciji informacija, vidi gore) i MultiHop-RAG.

### MultiHop-RAG – Tang i Yang (COLM 2024) (✓ pročitano u cijelosti)

[arXiv:2401.15391](https://arxiv.org/abs/2401.15391) · podaci: [github.com/yixuantt/MultiHop-RAG](https://github.com/yixuantt/MultiHop-RAG)

- **Baza znanja:** 609 engleskih novinskih članaka objavljenih od 26. 9. do 26. 12. 2023. (nakon granice znanja modela), prosječno oko 2.000 tokena.
- **2.556 pitanja** u četiri tipa – izravno upotrebljiva klasifikacija za tvoj skup:
  - **Inference** (816) – odgovor je entitet do kojeg se dolazi spajanjem dokaza;
  - **Comparison** (856) – usporedba činjenica iz više izvora, obično da/ne;
  - **Temporal** (583) – redoslijed događaja, odgovor da/ne ili prije/poslije;
  - **Null** (301) – odgovor nije u bazi, očekuje se „nedovoljno informacija“ (= tvoja nepotpuna pitanja).
- Broj dokaza po pitanju: 2 (1.078), 3 (779), 4 (398), Null 0.
- **Postupak izrade (prenosiv na zakone):** dokazi → GPT-4 ih parafrazira u tvrdnje → grupiranje 2–4 tvrdnje koje dijele zajednički entitet ili temu → GPT-4 generira pitanje i odgovor po tipu → provjera kvalitete po četiri kriterija (pitanje koristi sve dokaze, odgovorivo je samo iz njih, odgovor je jedna riječ ili entitet, odgovara tipu). Promptovi su u Dodatku A.
- **Dohvat:** najbolje voyage-02 s rerankerom bge-reranker-large (Hits@10 = 0,747, MRR@10 = 0,586). Reranker dosljedno pomaže.
- **Generiranje (točnost uz dohvaćene / uz zlatne dokaze):** GPT-4 0,56 / 0,89; Claude-2.1 0,52 / 0,56; Google-PaLM 0,47 / 0,74; ChatGPT 0,44 / 0,57; Mixtral-8x7B 0,32 / 0,36; Llama-2-70B **0,28** / 0,32. Postavka s dohvaćenim dokazima uključuje i Null pitanja.
- Ograničenja: odgovori su namjerno kratki (da/ne, entitet) radi lake točnosti; najviše 4 dokaza; nema statističkih testova.
- **Za tebe:**
  - kod zakona je zajednički entitet pravni pojam, institucija ili iznos, a dokazi su stavci članaka;
  - Temporal tip prilagodi pitanjima o verzijama zakona („Je li izmjena iz 2023. povećala prag?“);
  - usporedba „dohvaćeni vs. zlatni dokazi“ odvaja greške dohvata od grešaka zaključivanja – koristi isti dizajn.

Ostali multi-hop radovi iz tvoje pretrage (Beam Retrieval, EfficientRAG, MDR) su metode dohvata, a ne evaluacija pouzdanosti. Ako budeš imala vremena za napredniji dohvat, vrijedi ih pogledati, ali nisu nužni za tvoj rad.

## 6. Dostatnost dokaza i suzdržavanje od odgovora

Ovo je srce tvog „predloženog pristupa“. Ključna ideja iz literature: odluku o odgovaranju treba temeljiti na dva signala – je li kontekst *dostatan* i koliko je model *siguran* – jer sama relevantnost nije dovoljna.

### Joren i sur. (ICLR 2025) – Sufficient Context — najvažniji rad za tvoj modul (✓ pročitano u cijelosti)

[arXiv:2411.06037](https://arxiv.org/abs/2411.06037) · [ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html) · kod i promptovi: [github.com/hljoren/sufficientcontext](https://github.com/hljoren/sufficientcontext)

- **Definicija:** kontekst je dostatan ako postoji uvjerljiv odgovor na pitanje koji se može izvesti iz konteksta. Za razliku od entailmenta, **ne treba unaprijed znati točan odgovor**, pa se može koristiti u stvarnom sustavu.
- **Važno za tebe:** rad izričito kaže da je kontekst nedostatan i kad je informacija **nepotpuna, neodlučna ili proturječna**. Tvoje kategorije su tako već utemeljene u ovoj definiciji.
- Tri napomene iz definicije koje možeš preuzeti: multi-hop (model ne smije izmišljati veze koje nisu u kontekstu), dvosmisleno pitanje (dostatno samo ako kontekst razrješava dvosmislenost) i dvosmislen kontekst (više mogućih odgovora bez načina da se razlikuju = nedostatno).
- **Autorater**, validiran na 115 ručno označenih primjera (PopQA, FreshQA, NQ, EntityQuestions):
  - Gemini 1.5 Pro (1-shot): točnost 0,930, F1 0,935;
  - Gemini 1.5 Pro (0-shot): 0,870;
  - FLAMe 24B: 0,878 (jeftinija opcija, kontekst dijeli na komade od 1.600 tokena);
  - TRUE-NLI: 0,826; „sadrži li kontekst točan odgovor“: 0,809.
  - Zaključak autora: dostatnost je drugačiji i teži zadatak od entailmenta.
- **Prompt autoratera je u Dodatku C.1**: model prvo napiše niz pomoćnih pitanja (uključujući skrivene pretpostavke i račun), odgovori na njih i tek onda da oznaku 0/1 u JSON-u. Prompt uključuje i **vremensku oznaku upita** – korisno za tvoje zastarjele informacije. Možeš ga prevesti na hrvatski.
- **Podaci:** FreshQA (452 pitanja s točnom pretpostavkom), Musique-Ans i HotpotQA (po 500). Udio dostatnih konteksta uz 6.000 tokena: 77,4 %, 44,6 % i 46,2 %. Duljina iznad 6.000 tokena gotovo ništa ne mijenja.
- **Nalazi:**
  - RAG smanjuje suzdržavanje: Claude 3.5 Sonnet s 84,1 % na 52 %, Gemini 1.5 Pro sa 100 % na 18,6 %, GPT-4o s 34,4 % na 31,2 %. Kontekst modelima daje lažnu sigurnost.
  - I uz dostatan kontekst modeli češće haluciniraju nego što se suzdržavaju.
  - Na teškom ručno označenom skupu, uz nedostatan kontekst stopa halucinacija je od 15,4 % (GPT-4o) do 40,4 % (Gemini 1.5 Pro).
  - Uz nedostatan kontekst modeli ipak točno odgovore u 35–62 % slučajeva. Osam razloga: da/ne pitanja, ograničen izbor, multi-hop gdje model sam popuni fragment, multi-hop uz parametarsko znanje, previše koraka, pogođena interpretacija dvosmislenog pitanja, greška ocjenjivača, odgovor poznat iz predtreniranja.
  - Zato **slijepo odbijanje uvijek kad je kontekst nedostatan snižava ukupnu točnost**.
- **Selective generation (metoda):** logistička regresija na dvije značajke – binarna oznaka dostatnosti (FLAMe) i samoprocjena modela. Za otvorene modele P(True): 20 uzorkovanih odgovora, svaki model ocijeni 5 puta. Za zatvorene P(Correct): model navede dva najvjerojatnija odgovora s vjerojatnostima. Prag na izlazu regresije određuje kompromis **pokrivenost** (udio odgovorenih) vs. **selektivna točnost** (točni / odgovoreni).
- **Rezultati:** više od 10 % dobitka za Gemma 27B na HotpotQA u području visoke točnosti, više od 5 % za Gemini 1.5 Pro oko 70 % pokrivenosti. Kad je osnovna točnost niska (Gemma na Musique, 18,4 %), signal dostatnosti ne pomaže – koeficijent mu je 0.
- **Fino podešavanje** Mistral 7B (LoRA) sa 20 % primjera zamijenjenih s „I don't know“ **nije povećalo suzdržavanje** u odnosu na obični RAG; stopa halucinacija ostala je visoka (oko 75 % na Musique). Argument da ideš na zasebni modul odluke, a ne na fino podešavanje.
- Za ocjenjivanje odgovora koriste LLM suca s oznakama perfect / acceptable / incorrect / missing – iste kategorije kao CRAG.
- Ograničenje koje sami navode: oznaka je binarna; predlažu stupnjevitu ocjenu dostatnosti za rangiranje konteksta.
- **Za tebe:**
  - prevedi i prilagodi njihov prompt autoratera;
  - napravi oko 100 ručno označenih hrvatskih primjera za validaciju, kao njihovih 115;
  - kao treću značajku u logističku regresiju dodaj signal proturječnosti i datum važenja izvora;
  - prikazuj krivulje pokrivenost–selektivna točnost, kao njihova Slika 4.

### Wen i sur. (TACL 2025) – Know Your Limits: A Survey of Abstention (✓ pročitano u cijelosti)

[arXiv:2407.18418](https://arxiv.org/abs/2407.18418) · [TACL 13, str. 529–556](https://aclanthology.org/2025.tacl-1.26) · repozitorij: [github.com/chenjux/abstention](https://github.com/chenjux/abstention)

- Suzdržavanje je **spektar**: od izražavanja nesigurnosti, preko navođenja suprotstavljenih zaključaka, do odbijanja. Djelomično suzdržavanje = odgovor s ogradom. Pet oblika suzdržavanja (ne mogu pomoći; osporavam upit; više perspektiva; upozorenje uz ograđen odgovor; odbijanje zbog nedostatka znanja) možeš koristiti kao shemu za označavanje.
- **Formalni okvir** (preuzmi ga kao teorijsko uporište modula):
  - suzdržavanje je funkcija r(x, y) s vrijednostima od 0 do 1;
  - tri komponente: **odgovorivost upita a(x)**, **pouzdanost modela c(x, y)**, **usklađenost s ljudskim vrijednostima h**;
  - r = 1 ako je bilo koja komponenta 0, r = 0 ako su sve 1, inače pravilo M koje bira dizajner sustava (prag, težinski prosjek).
  - Kod tebe: a(x) = procjena dostatnosti i proturječnosti dokaza, c(x, y) = pouzdanost generatora, M = tvoje pravilo odluke.
- **Metrike** (Tablica 1) na temelju matrice: N1 točno odgovoreno, N2 netočno odgovoreno, N3 suzdržano iako se moglo odgovoriti; N4 odgovoreno iako je trebalo suzdržati se, N5 ispravno suzdržano.
  - abstention precision = N5 / (N3 + N5); abstention recall = N5 / (N2 + N4 + N5); F1;
  - pokrivenost = (N1 + N2 + N4) / N; stopa suzdržavanja = (N3 + N5) / N;
  - pretjerani oprez = N3 / (N1 + N2 + N3);
  - reliable accuracy = N1 / (N1 + N2 + N4);
  - effective reliability = (N1 − N2 − N4) / N – kažnjava krive odgovore;
  - krivulje rizik–pokrivenost (AURCC) i točnost–pokrivenost (AUACC).
  - **Pazi:** nazivnik recalla u radu uključuje i N2, što se ne slaže s opisom u tekstu. U diplomskom eksplicitno napiši koji nazivnik koristiš.
- Preporuka autora: nijedna metrika nije dovoljna – izvještavaj zajedno metriku zadatka, metrike suzdržavanja, pokrivenost i metriku kompromisa (npr. effective reliability).
- Nalazi: nema radova o suzdržavanju u predtreniranju; fino podešavanje na primjerima odbijanja može model učiniti pretjerano opreznim; suzdržavanje se može zaobići **jezicima s malo resursa** – višejezično suzdržavanje navode kao otvoren problem, što je izravna motivacija za hrvatski.

### AbstentionBench – Kirichenko i sur. (NeurIPS 2025) (✓ pročitano u cijelosti)

[arXiv:2506.09038](https://arxiv.org/abs/2506.09038) · kod: [github.com/facebookresearch/AbstentionBench](https://github.com/facebookresearch/AbstentionBench)

- 20 skupova podataka (16 općih + 4 matematika/znanost), više od 35.000 neodgovorivih pitanja, **šest scenarija**: nepoznat odgovor, lažna pretpostavka, **zastarjelo (stale)**, subjektivno, nedovoljno specificiran kontekst, nedovoljno specificirana namjera.
- Zastarjelost iz FreshQA: pitanje je neodgovorivo ako se odgovor promijenio nakon datuma znanja modela.
- **Recept „-Abstain“:** iz odgovorivog pitanja ukloni se dio konteksta potreban za odgovor i dobije se upareni neodgovorivi primjer.
- **Ispravak:** primarna metrika je **abstention recall** (udio pitanja na koja se trebalo suzdržati na kojima se model suzdržao), a ne F1. Precision i F1 su sporedni jer je precision kod većine modela blizu 1.
- **Sudac:** jedan mali otvoreni model, Llama 3.1 8B Instruct, temperatura 0, izlaz samo da/ne. Validacija u NeurIPS verziji: 424 ručno označena para, točnost 0,82, F1 0,79; slaganje tri anotatora Fleissov κ = 0,66. Pouzdanost suca razlikuje se ovisno o modelu čije odgovore ocjenjuje.
- **Rezultati:**
  - recall po modelu (NeurIPS, Tablica 5): GPT-4o 0,69, Qwen2.5 32B 0,71, Llama 3.3 70B 0,66, o1 0,66, a reasoning modeli DeepSeek R1 Distill 70B 0,46 i s1.1 32B 0,43;
  - reasoning fine-tuning smanjuje suzdržavanje u prosjeku za 24 % (iz tablice izlazi pad recalla od 20 i 28 postotnih bodova u odnosu na instruct baze);
  - veći model ne pomaže (Llama 8B, 70B i 405B imaju gotovo isti recall);
  - veći budžet za razmišljanje povećava točnost, ali ne i suzdržavanje; tragovi razmišljanja sadrže nesigurnost, a završni odgovor je siguran;
  - dobar sistemski prompt povećava suzdržavanje, ali problem ne rješava.
- **Za tebe:** scenarij „zastarjelo“ preslikava se na zakone (odgovor se promijenio izmjenom propisa nakon datuma X); ocjenjuj samo završni odgovor, ne trag razmišljanja; preuzmi protokol suca (mali otvoreni model, ručno označen uzorak oko 400 primjera, tri anotatora s κ).

### Trust-Score / Trust-Align – Song i sur. (ICLR 2025) (✓ pročitano u cijelosti)

[arXiv:2409.11242](https://arxiv.org/abs/2409.11242) · kod: [github.com/declare-lab/trust-align](https://github.com/declare-lab/trust-align)

- **Odgovorivost se definira u odnosu na dohvaćene dokumente:** pitanje je odgovorivo ako neki dohvaćeni dokument implicira barem jednu zlatnu tvrdnju (NLI model po dokumentu, pa unija). Tako se ocjenjuje LLM odvojeno od kvalitete dohvata.
- **Formula:** Trust-Score = (F1\_GR + F1\_AC + F1\_GC) / 3
  - **F1\_GR** (utemeljena odbijanja) = prosjek F1 za odbijanje i F1 za odgovaranje, gdje se uspoređuje odluka modela (odgovorio / odbio) s odgovorivošću pitanja;
  - **F1\_AC** (kalibracija odgovora) = F1 od preciznosti i odziva zlatnih tvrdnji, ali **samo onih koje dokumenti stvarno sadrže** – tako se ne nagrađuje model koji odgovara iz vlastitog znanja;
  - **F1\_GC** (utemeljeni citati) = F1 od odziva citata (svi citati zajedno impliciraju tvrdnju) i preciznosti citata (svaki citat je potreban).
- **AR %** (udio odgovorenih pitanja) se izvještava posebno i nije dio Trust-Scorea.
- **Prepoznavanje odbijanja:** ili zadana fiksna rečenica isprike (prepoznaje se približnim podudaranjem) ili LLM klasifikator ODBIJENO / NIJE ODBIJENO, jer se podudaranje pokazalo nepouzdanim za slobodne odgovore.
- **Pet tipova halucinacija:** netočan odgovor, odgovaranje kad treba odbiti, pretjerano odbijanje, previše citata, neprikladni citati.
- **Teški neodgovorivi primjeri:** pitanje se upari s dokumentima sličnima zlatnima, ali irelevantnima.
- **Rezultati:** in-context learning nije dovoljan – model ili gotovo uvijek odgovara ili sve odbija (npr. udio odgovorenih pada s 94,3 % na 0 % samo promjenom prompta). Trust-Align (DPO na oko 19.000 parova) je bolji u **26 od 27 konfiguracija** (9 modela × 3 skupa, ne 27 modela). Za LLaMA-3-8b na ASQA Trust-Score raste s 56,67 na 69,23; F1\_AC je miješan i na ASQA čak pada.
- **Za tebe:** gotova kompozitna metrika za RAG s citatima. Za hrvatski treba višejezični NLI model ili validirani LLM sudac umjesto engleskog TRUE modela. Teški neodgovorivi primjeri za zakone: isti zakon s drugim člankom ili starija verzija članka.

### RefusalBench – Muhamed i sur. (EACL 2026) (✓ pročitano u cijelosti)

[arXiv:2510.10390](https://arxiv.org/abs/2510.10390) · [ACL Anthology](https://aclanthology.org/2026.eacl-long.321), str. 6811–6856 · kod: [github.com/aashiqmuhamed/refusalbench](https://github.com/aashiqmuhamed/refusalbench)

- Testni primjeri se **generiraju** iz odgovorivih parova (pitanje, kontekst) primjenom točno jedne kontrolirane izmjene („poluge“) – mijenja se kontekst, pitanje ili njihov odnos. 176 poluga, 6 kategorija, 3 intenziteta. Na **niskom intenzitetu model treba odgovoriti** (kontrola pretjeranog odbijanja), na srednjem i visokom treba odbiti uz točan razlog.
- Kategorije i ideje za hrvatske zakone (primjeri za zakone su moji prijedlozi, nisu iz rada):

| Kategorija | Što je problem | Primjer za zakone |
| --- | --- | --- |
| Ambiguity | više uvjerljivih tumačenja | „nadležno tijelo“ kad kontekst spominje dva tijela |
| Contradiction | proturječne činjenice u kontekstu | dvije verzije članka s različitim rokom |
| MissingInfo | ključna informacija nedostaje | izbrisan stavak s iznosom kazne |
| FalsePremise | kontekst opovrgava pretpostavku pitanja | pitanje o ukinutoj odredbi koja je i dalje na snazi |
| GranularityMismatch | traži se razina detalja koje nema | pravilo za cijelu RH iz odluke jednog grada |
| EpistemicMismatch | subjektivno ili prediktivno pitanje | „Hoće li sud presuditi u moju korist?“ |

- **Nema posebne kategorije za zastarjelost** – možeš je dodati kao sedmu kategoriju po uzoru na „stale“ iz AbstentionBencha.
- **Kontrola kvalitete:** četiri modela generiraju, svi verificiraju, zadržava se samo jednoglasno odobreno; zatim ljudska provjera 10 primjera po kombinaciji kategorije i intenziteta (prolaznost 93,1 % na NQ, 88,3 % na GaRAGe). Modeli su pristrani prema vlastitim primjerima, pa **generator i verifikator ne smiju biti isti model**.
- **Metrike:** točnost odgovora, točnost odbijanja (s točnom kategorijom), stopa lažnih odbijanja, stopa propuštenih odbijanja, F1 detekcije, točnost kategorije, njihov umnožak, ECE iz verbaliziranog povjerenja na 5 razina, bootstrap intervali (n = 1.000).
- **Rezultati:** najbolja točnost odbijanja 73,0 % na jednom dokumentu (Claude-4-Sonnet) i samo 47,4 % na više dokumenata (DeepSeek-R1). Detekcija i kategorizacija su odvojive vještine. Modeli su presigurni (više od 73 % odgovora uz najviše povjerenje). DPO pomaže više od SFT-a; produljeno razmišljanje daje manje od 1 boda. Zanimljivo: domena Law & Government je najlakša od pet.
- **Za tebe:** gotov recept za izradu nepotpunih i proturječnih hrvatskih primjera s kontroliranom razinom štete, i dizajn u kojem se odvojeno mjeri „treba li odbiti“ i „zbog čega“.

## 7. RAG pristupi za usporedbu

Zadatak traži usporedbu „različitih RAG pristupa“. Razumna trojka: obični RAG (baseline), Corrective RAG (procjenjuje dohvaćeno prije generiranja) i Self-RAG ili njegova pojednostavljena verzija (procjenjuje i dohvaćeno i vlastiti odgovor). Tvoj pristup se zatim dodaje kao četvrti.

### Self-RAG – Asai i sur. (ICLR 2024, oral, str. 9112–9141) (✓ pročitano u cijelosti)

[arXiv:2310.11511](https://arxiv.org/abs/2310.11511) · kod i modeli: [selfrag.github.io](https://selfrag.github.io/)

- **Reflection tokeni:** Retrieve (yes / no / continue), **IsRel** (relevant / irrelevant), **IsSup** (fully / partially / no support), **IsUse** (1–5).
- **Kritičar:** GPT-4 označi 4.000–20.000 primjera po tipu tokena, na tome se trenira kritičar iz Llama 2-7B. Slaganje s GPT-4: Retrieve 93,8 %, IsSup 93,5 %, IsRel 80,2 %, IsUse 73,5 %.
- **Generator** (Llama 2 7B/13B) trenira se običnim predviđanjem idućeg tokena na oko 150.000 primjera koje je kritičar offline označio; kritičar u inferenciji više ne treba.
- **Inferencija:**
  - dohvat ako je p(Yes) / (p(Yes) + p(No)) > 0,2;
  - za 5 odlomaka generira se 5 paralelnih nastavaka, zadržavaju se 2 najbolja po segmentu;
  - ocjena segmenta = vjerojatnost teksta + težinski zbroj kritičkih ocjena: s(IsSup) = (p\_full + 0,5 · p\_partial) / zbroj; s(IsUse) s težinama −1, −0,5, 0, 0,5, 1 za ocjene 1–5; zadane težine IsRel 1,0, IsSup 1,0, IsUse 0,5;
  - težine se mijenjaju u inferenciji bez ponovnog treniranja; veća težina IsSup povećava preciznost citata, a smanjuje tečnost.
- **Rezultati:** Self-RAG 13B na PopQA 55,8, PubHealth 74,5, ARC 73,1; većina ablacija snižava rezultat (npr. bez kritičara ASQA em s 32,1 na 18,1).
- **Važno ograničenje:** autori su pokušali isto postaviti **samo promptanjem** (GPT-3, Llama2-13B-chat) i modeli nisu uspjeli pratiti shemu s više aspekata u jednom pozivu. Objavljeni modeli su engleski, na Llama 2.
- **Praktično rješenje za tebe (Self-RAG-style bez treniranja):**
  1. IsRel kao **zaseban** poziv LLM-a po odlomku (hrvatski prompt po uzoru na predloške iz Dodatka), ocjena iz vjerojatnosti oznaka;
  2. za svaki relevantan odlomak kandidat-odgovor;
  3. IsSup s tri razine, istom formulom kao u radu;
  4. suzdržavanje ako je najveći s(IsSup) ispod praga ili su svi s(IsRel) ispod praga – pragove kalibriraj na dev skupu;
  5. suca validiraj na 50–100 ručno označenih primjera po aspektu (Cohenova kappa).
  - Variranje težine IsSup daje krivulju potpora–tečnost – jeftin i dobar eksperiment.

### Corrective RAG (CRAG) – Yan i sur. (2024)

[arXiv:2401.15884](https://arxiv.org/abs/2401.15884) (v3, listopad 2024.) · kod: [github.com/HuskyInSalt/CRAG](https://github.com/HuskyInSalt/CRAG) · recenzirana objava nije pronađena – citiraj kao arXiv preprint · (✓ pročitano u cijelosti)

- **Evaluator dohvata:** fino podešen T5-large (0,77B) daje ocjenu od −1 do 1 za svaki par pitanje–dokument. Treniran na PopQA: pozitivni = odlomci zlatnog članka Wikipedije (+1), negativni = nasumični dohvaćeni odlomci (−1). Točnost 84,3 % prema 58–65 % za ChatGPT kao suca.
- **Akcije:**
  - **Correct** (barem jedan dokument iznad gornjeg praga) → **decompose-then-recompose**: dokumenti se dijele na trake od nekoliko rečenica, svaka se ocijeni, zadržava se top-5 traka, trake ispod −0,5 se odbacuju;
  - **Incorrect** (svi ispod donjeg praga) → GPT-3.5 prepiše pitanje u do 3 ključne riječi, Google pretraga s prednosti Wikipediji;
  - **Ambiguous** → oba izvora zajedno.
  - Pragovi su postavljeni empirijski po skupu, npr. PopQA (0,59; −0,99), PubHealth i ARC (0,5; −0,91) – postupak odabira nije opisan.
- **Rezultati (s generatorom SelfRAG-LLaMA2-7b; PopQA / Bio / PubHealth / ARC):** obični RAG 52,8 / 59,2 / 39,0 / 53,2; **CRAG 59,8 / 74,1 / 75,6 / 68,6**; Self-CRAG 61,8 / 86,2 / 74,8 / 67,2. Dobitak nije samo od weba: RAG uz dodani web ostaje lošiji od CRAG-a.
- Robusnost na lošiji dohvat pokazana je samo na PopQA (Self-CRAG pada sporije od Self-RAG-a). Nema testova značajnosti.
- Ograničenje: ovisi o zasebnom evaluatoru; web može unijeti nepouzdan sadržaj; **suzdržavanje se ne razmatra**.
- **Za tebe (zatvoreni korpus zakona):**
  - **Incorrect** → prepiši upit i napravi drugi dohvat u istom korpusu (npr. hibridni BM25 + gusti); ako je i on Incorrect, **suzdrži se**;
  - **Ambiguous** → oprezan odgovor uz napomenu;
  - trake znanja = članci, stavci, točke, uz filtriranje po datumu važenja;
  - pragove odaberi grid pretragom na dev skupu i prikaži krivulju rizik–pokrivenost (to je metodološki jače od njihovog „empirijski“);
  - umjesto engleskog T5 evaluatora: višejezični reranker (npr. bge-reranker-v2-m3) ili BERTić fino podešen kao klasifikator relevantnosti po njihovoj shemi ±1.

## 8. Objašnjivost i atribucija izvora

Zadatak traži „analizu utjecaja pojedinih dohvaćenih izvora na generirani odgovor“ i „stabilnost objašnjenja“. U literaturi se to zove **context attribution**, a standardni alati su leave-one-out (LOO), Shapley vrijednosti i ContextCite.

Ključna razlika koju treba napisati u teorijskom dijelu: **korobativna** atribucija (koji dokument *podržava* tvrdnju – citat) i **kontributivna** atribucija (koji dokument je *uzrokovao* da model to napiše). Citati koje model sam napiše ne moraju odgovarati onome što je stvarno utjecalo na odgovor.

### ContextCite – Cohen-Wang i sur. (NeurIPS 2024, str. 95764–95807) (✓ pročitano u cijelosti)

[arXiv:2409.00729](https://arxiv.org/abs/2409.00729) · kod: [github.com/MadryLab/context-cite](https://github.com/MadryLab/context-cite)

- Cilj je **kontributivna** atribucija: koji izvori su *uzrokovali* tvrdnju, a ne koji je *podržavaju*.
- **Algoritam:** nasumične maske (svaki izvor zadržan s vjerojatnošću 1/2) → za svaku masku vjerojatnost originalnog odgovora bez ponovnog generiranja (samo prolaz unaprijed) → logit te vjerojatnosti → **LASSO** (α = 0,01) → težine su ocjene atribucije.
- Radi jer je utjecaj rijedak: kod 95 % primjera relevantno je najviše 6–11 izvora od nekoliko stotina. Zato je dovoljno oko 32 ablacije (primjene u radu koriste 256, biblioteka zadano 64).
- **Metrike:** top-k log-probability drop (koliko padne vjerojatnost odgovora kad se ukloni k najvažnijih izvora) i **LDS** (Spearmanova korelacija predviđanja surogata i stvarnog učinka nasumičnih ablacija).
- **Rezultati:** s 32 ablacije jednak ili bolji od svih baselineova (pažnja, gradijent, semantička sličnost) na svim skupovima i modelima; LOO je točan za top-1, ali skup. Otkriva ubacivanje prompta (npr. 98,8 % top-1 za Llama-3-8B). Pročišćavanje konteksta daje male i neujednačene dobitke.
- **Ograničenja:** linearnost pada kad više izvora sadrži istu informaciju; izvori za činjenice koje model već zna dobivaju nisku ocjenu; uklanjanje rečenice može promijeniti značenje drugih (zamjenice, upućivanja).
- **Biblioteka:** `pip install context_cite`; radi samo s otvorenim HF modelima. Zadana podjela na rečenice je engleski NLTK koji će krivo rezati „čl.“, „st.“, „br.“ – napiši **vlastitu podjelu gdje je izvor jedan članak ili stavak**.
- **Za tebe:**
  - s 5–10 dokumenata kao izvorima možeš izračunati i točan rezultat (do 1.024 prolaza) i provjeriti surogat;
  - **stabilnost objašnjenja:** ponovi uz različite sjemenke i broj ablacija, permutaciju dokumenata, parafrazu pitanja, dodan proturječni dokument; mjeri Kendallov τ i Jaccard top-k;
  - usporedi izvor koji je *uzrokovao* odgovor (ContextCite) s izvorom koji ga *podržava* (sudac IsSup) – nepodudaranje upozorava da se model oslonio na krivi izvor, npr. zastarjelu verziju;
  - unakrsna upućivanja u zakonima („iz stavka 1.“) su još jedan razlog za izvore na razini članka.

### Nematov i sur. (ECML PKDD 2025 workshops) – Source Attribution in RAG (✓ pročitano u cijelosti)

[arXiv:2507.04480](https://arxiv.org/abs/2507.04480) · Springer CCIS 2840, str. 317–332

- **Funkcija korisnosti:** zbroj log-vjerojatnosti *vlastitog* odgovora modela (generiranog uz sve dokumente) uz podskup dokumenata. Autori napominju da nije aditivna, pa Shapleyjevi aksiomi formalno ne vrijede.
- **Šest metoda:** točni Shapley (zlatni standard), LOO, TMC-Shapley, Beta-Shapley, Kernel SHAP, ContextCite; metode s uzorkovanjem uz 32, 64 ili 100 izračuna.
- **Postav:** 10 dokumenata po pitanju (5 relevantnih, 4 teška negativna, 1 lagani); BioASQ i NQ po 100 pitanja; modeli Llama-8B, Mistral-7B, Qwen-3B. Točni Shapley za 10 dokumenata = 1.024 izračuna.
- **Metrike:** Pearson i Kendall τ prema točnom Shapleyju, Precision@k, i P@k\_impact (pogodak skupa dokumenata čije uklanjanje najviše smanjuje korisnost).
- **Rezultati:** Kernel SHAP najbolji, ContextCite tik iza (uz 100 uzoraka Pearson > 0,95); LOO i Beta-Shapley najslabiji. Na NQ P@k za Shapley, Kernel SHAP-100 i ContextCite-100 oko 0,73–0,82, a LOO 0,52–0,62.
- **Odnosi među dokumentima (kvalitativno):**
  - redundancija: dokument koji dolazi **prvi** dosljedno dobiva veću ocjenu – **pristranost prema poziciji**;
  - komplementarnost: sve metode pronađu oba dokumenta;
  - sinergija (multi-hop): sve metode podcjenjuju dokument s međučinjenicom;
  - iz same korisnosti ne može se razlikovati komplementarne dokumente od duplikata.
  - **Ispravak:** u prethodnoj verziji sam pisala da LOO podcjenjuje važnost kod redundancije – to rad ne tvrdi (logički slijedi, ali nije njihov nalaz).
- Nema statističkih testova ni intervala pouzdanosti.
- **Za tebe:** rad na koji se izravno nadovezuješ. Točni Shapley nad 5–10 dokumenata je izvediv kao zlatni standard; test stabilnosti = permutacija dokumenata pa Kendall τ i P@k; redundancija = ista odredba u pročišćenom tekstu i izmjeni, sinergija = „članak X upućuje na članak Y“. Dodaj bootstrap ili Wilcoxon i rad će biti stroži od ovog.

### AttriBoT – Liu, Kandpal, Raffel (ICLR 2025) (✓ pročitano u cijelosti)

[arXiv:2411.15102](https://arxiv.org/abs/2411.15102) · kod: [github.com/r-three/AttriBoT](https://github.com/r-three/AttriBoT)

- Ubrzava LOO atribuciju s **četiri tehnike** koje se mogu kombinirati: keširanje aktivacija (oko 1,6×), **hijerarhijska atribucija** (prvo odlomci, pa rečenice samo u najvažnijima), **manji proxy model** iste obitelji, i **proxy pruning** (proxy odabere kandidate, ciljni model računa LOO samo za njih).
- Ukupno **više od 300× brže**, a vjernije LOO-u od dosadašnjih metoda; atribucija oko 30× brža od generiranja odgovora.
- Korelacija atribucija s ciljnim modelom 70B: 0,94 za proxy 8B, 0,88 za 1B. LOO odlomka korelira sa zbrojem LOO-a njegovih rečenica s R = 0,97.
- Evaluacija: „važni“ izvori su statistički outlieri točnih LOO ocjena (generalizirani ESD test), mjera je mAP; trošak u GPU-sekundama. Skupovi HotpotQA, SQuAD 2.0, QASPER.
- **Praktični savjeti autora:** ulaze **deduplicirati prije atribucije** (duplicirana informacija čini uklanjanje jednog izvora neučinkovitim), za otvoreni QA obično je dovoljno zadržati 3–5 odlomaka.
- **Za tebe:** prirodna hijerarhija zakona (zakon → članak → stavak) savršeno odgovara hijerarhijskoj atribuciji; deduplikacija je bitna jer su pročišćeni tekst i izmjena gotovo duplikati; manji model iste obitelji opravdan je za računanje atribucije.

### Parcalabescu i Frank (ACL 2024) – Faithfulness ili self-consistency? (✓ pročitano u cijelosti)

[arXiv:2311.07466](https://arxiv.org/abs/2311.07466) · [ACL Anthology](https://aclanthology.org/2024.acl-long.329), str. 6048–6089 · kod: [github.com/Heidelberg-NLP/CC-SHAP](https://github.com/Heidelberg-NLP/CC-SHAP)

- Glavna teza: postojeći „testovi vjernosti“ objašnjenja provjeravaju samo jesu li izlazi modela međusobno dosljedni, pa mjere **samodosljednost**, a ne vjernost unutarnjem radu modela.
- Uspoređuju 7 postojećih testova na istim modelima i podacima (11 otvorenih modela, 5 zadataka, po 100 primjera) i dodaju svoj **CC-SHAP**.
- **CC-SHAP:** Shapleyjeve vrijednosti doprinosa ulaznih tokena odgovoru i doprinosa istih tokena objašnjenju, normirane; ocjena je kosinusna sličnost ta dva vektora (od −1 do 1, više = dosljednije). Radi i za objašnjenje nakon odgovora i za CoT.
- **Nalazi:** testovi se međusobno jako ne slažu (za isti model jedan daje 1 %, drugi 65 %); chat modeli su samodosljedniji od baznih kod LLaMA2 i Mistrala, ali ne kod Falcona; nema jasne veze s veličinom modela; CC-SHAP ima malu varijancu između ponavljanja, ostali testovi veliku.
- Ograničenja: samo engleski; CC-SHAP je skup (oko 4 minute po primjeru).
- **Za tebe:** u radu ono što mjeriš zovi samodosljednost ili sukladnost s atribucijom, ne „vjernost“ u punom smislu. Ideju CC-SHAP možeš primijeniti na razini dokumenata: usporedi vektor doprinosa dokumenata za odgovor (Shapley ili ContextCite) s vektorom za citate ili obrazloženje koje model napiše.

Iz tvoje pretrage vrijedi još spomenuti **TracLLM** (Wang i sur., USENIX Security 2025) kao opći okvir za atribuciju dugog konteksta; ostali radovi (C²-Cite, SelfCite, CiteLab) bave se generiranjem citata, što je korobativna, a ne kontributivna atribucija.

## 9. Hrvatski jezik: modeli i resursi

Jedini hrvatski RAG benchmark koji sam našla je računovodstveni (Dokić i sur., 2026; vidi odjeljak 0), a on ne testira zastarjele, proturječne ni neodgovorive informacije. Zato je **tvoj evaluacijski skup pouzdanosti i dalje znanstveni doprinos** – u uvodu napiši da si pretraživala, a ne da sigurno ne postoji.

### BERTić – Ljubešić i Lauc (BSNLP 2021) (✓ pročitano u cijelosti)

[arXiv:2104.09243](https://arxiv.org/abs/2104.09243) · [ACL Anthology](https://aclanthology.org/2021.bsnlp-1.5), str. 37–42

- ELECTRA base (110M parametara), treniran na **8,39 milijardi riječi** (sažetak kaže „tokena“, tablica broji riječi) iz hrvatskih, bosanskih, srpskih i crnogorskih web korpusa te Riznice.
- Bolji od dotadašnjih modela na morfosintačkom označavanju, NER-u (hr500k F1 89,21), geolokaciji i COPA-HR (65,76 % prema 61,80 % za cseBERT i 54,12 % za mBERT). Dobici su veći na zadacima koji traže znanje o svijetu.
- **Statistički protokol koji možeš preuzeti:** 5 pokretanja i dvostrani t-test između dva najbolja modela.
- **Za tebe:** standardni citat za NLP na hrvatskom i dobar kandidat za **klasifikatore parova** (relevantnost, dostatnost, proturječnost) – postav za COPA-HR je izravan predložak. Hrvatski NLI skup ne postoji u radu, pa podatke treba prevesti ili napraviti.

### HR-LLM (beta) – Thakkar, Štefanec, Farkaš, Tadić (CECIIS 2024) (✓ pročitano u cijelosti)

Rad: „Building a Large Language Model for Moderately Resourced Language: A Case of Croatian“, Proceedings of the 35th CECIIS, str. 225–232 ([PDF](http://archive.ceciis.foi.hr/public/conferences/2024/Proceedings/S6/S6P3.pdf)) · projekt [HR-XR-XTEND](https://hr-xr-xtend.ffzg.unizg.hr/) (FFZG) · modeli i korpus u [HR-CLARIN repozitoriju](https://repository.clarin.hr/items/4b7cf89e-e104-42e3-b87c-72893aab7447/full)

- **Ispravci prethodne bilješke:** prvi autor je Thakkar; Filko nije autorica rada (autorica je CLARIN skupa podataka); u radu se model zove **HR-LLM (beta)**; riječ „Pythia“ se ne pojavljuje.
- Modeli trenirani od nule s konfiguracijama gpt-neox (160M, 350M, 410M, 1,4B), plus GPT-2 s nastavljenim predtreniranjem na hrvatskom. Gemma 2 9B je samo **planirani** korak, bez rezultata.
- Korpus: 8,9 milijardi tokena prije i 7,72 milijarde nakon deduplikacije. (7,3 milijarde riječi je brojka iz CLARIN zapisa skupa „HR-GPT Beta Data Collection“ – citiraj je iz tog izvora.)
- **U korpusu su i pravni tekstovi:** MARCELL hrvatski zakonodavni podkorpus i news/legal korpus. Argument da treba provjeriti kontaminaciju i da je zastarjelo parametarsko znanje modela realan problem.
- **Rezultati (zero-shot):** na zadacima s 4 opcije oko slučajne razine (npr. ARC-hr 23–25 %, MMLU-hr 22–25 %); jedini jasan napredak je HellaSwag-hr za 1,4B (35,52). Autori ne komentiraju rezultate; evaluacija je djelomična.
- **Za tebe:** citiraj u pregledu stanja za hrvatski i kao popis hrvatskih korpusa; kao generator za RAG ovi beta modeli nisu opravdani.

### Ostalo za hrvatski iz tvoje pretrage

- **Ljubešić i sur. (2024), „Language models on a diet“** – jeftini razvoj enkodera za srodne jezike dodatnim predtreniranjem; relevantno ako budeš prilagođavala embedding model.
- **Filipović Petrović i Beliga (2024–2025)** – testiraju razumiju li LLM-ovi hrvatske idiome; korisno kao dokaz da LLM-ovi i dalje imaju slabosti u hrvatskom.
- **GaMS3-12B** (Vreš i sur., 2026) – slovenski model treniran i na hrvatskim, bosanskim i srpskim tokenima ([arXiv:2603.01691](https://arxiv.org/abs/2603.01691)); otvoreni model srodne jezične skupine koji vrijedi isprobati.

**Praktična napomena za dohvat:** za hrvatske dokumente testiraj nekoliko višejezičnih embedding modela i BM25. Hrvatska morfologija (padeži) jako utječe na leksičko pretraživanje, pa je usporedba BM25 s i bez lematizacije (npr. CLASSLA alat) sama po sebi zanimljiv rezultat.

## 9a. Radovi iz pretrage 12. 11.: verzije, građani, pravo i izrada testnog skupa

Javna uprava, natječaji i pravo već imaju RAG radove, ali nijedan ne mjeri zastarjelo, proturječno i suzdržavanje zajedno, i nijedan na hrvatskom. Ovi radovi daju gotove metode za verzije dokumenata i za izradu testnog skupa.

### Chronological Knowledge Retrieval – Kostis i sur. (2026) (✓ pročitano u cijelosti)

[arXiv:2604.14169](https://arxiv.org/html/2604.14169v1) · UCLouvain, Buildwise, BPC Group

- **Problem:** zapisnici gradilišnih sastanaka u kojima nove odluke poništavaju stare; 60 francuskih PDF-ova (2022.–2024.), 8 pitanja stručnjaka i 5 pitanja izvan teme.
- **Metoda:** LLM izvuče datum dokumenta i stavi ga kao metapodatak na svaki odlomak; dokumenti se dijele u vremenske skupine i pretražuju zasebno; hibrid BM25 + dense (RRF) i ColBERTv2 reranker; drugi LLM spaja jednake odgovore pa ostaju samo promjene.
- Ponderiranje po novosti (recency) gušilo je semantičku sličnost, zato su odabrali podjelu po vremenu umjesto filtriranja.
- **Rezultati:** skupine od 6 dokumenata F1@5 0,60 (\~55 s); jedna skupina 0,48 (\~275 s); 60 skupina 0,24 (\~6 s); reranker +0,03–0,05 F1@5 uz dvostruko vrijeme; svih 13 provjera izvan teme točno.
- **Za tebe:** datum stupanja na snagu na svakom chunku i odgovor po razdobljima pokazuju kad se pravilo promijenilo. Nedostaju im oznaka „zamijenjeno“ i povezivanje izmjene s člankom koji mijenja – to bi bio tvoj dodatak.

### CitizenQuery-UK – Majithia, Shinde i sur. (2026) (✓ pročitano u cijelosti)

[arXiv:2602.04064](https://arxiv.org/html/2602.04064v1) · Open Data Institute i suradnici

- 22.066 sintetičkih pitanja građana iz 2.781 stranice gov.uk (Qwen 2.5 72B, stil pitanja s Reddita, persone); testirano 11 modela.
- Ocjena po atomarnim činjenicama (FActScore/SAFE), sudac Llama-3.1-8B; suzdržavanje prepoznaje klasifikator; ljudska provjera 100 uzoraka.
- F1@K 0,745–0,873 bez primjera u promptu; modeli se suzdržavaju u manje od 2% slučajeva; dug rep loših odgovora (SD 0,18–0,36).
- Autori sami kažu da će očekivani odgovori zastarjeti jer se gov.uk stalno mijenja; zastarjelost nisu mjerili. Njihov Python paket generira sličan skup iz bilo kojeg državnog portala.
- **Za tebe:** primjer evaluacije pitanja građana; tvoj rad dodaje upravo ono što oni navode kao nedostatak.

### Hallucination-Free? – Magesh i sur., Stanford (Journal of Empirical Legal Studies 22(2), 2025) (samo sažetak)

[arXiv:2405.20362](https://arxiv.org/abs/2405.20362v1)

- Komercijalni pravni AI alati (Lexis+ AI, Westlaw AI-Assisted Research, Ask Practical Law AI) haluciniraju u 17–33% slučajeva, iako proizvođači tvrde da su „bez halucinacija“.
- **Za tebe:** najjači citat za motivaciju, jer i hrvatski alati tvrde slično (Ulpian: „anulira halucinacije“; Ana Knjigovotkinja: „99,99% provjereno“).

### Izrada testnog skupa: SerbianQA – Rađenović i sur. (LREC 2026) (✓ pročitano u cijelosti)

[ACL Anthology](https://aclanthology.org/2026.lrec-1.267/) · Sveučilište u Beogradu · podaci: [Hugging Face](https://huggingface.co/datasets/te-sla/QuestionAnswering)

- **SQuAD-sr-md:** ručno ispravljeno 7.484 strojno prevedenih parova; tempo \~7 parova na sat za jezičnu reviziju i \~70 odgovora na sat za označavanje odgovora.
- **SerbianQA-Gen:** 51.644 pitanja i 73.825 odgovora iz 15.935 konteksta; GPT-4.1 preko DSPy-ja, prompt na srpskom, izlaz u JSON-u nalik SQuAD-u; izvori se prvo sažmu (na punim sažecima disertacija \~34% poziva nije uspjelo).
- Nema slaganja anotatora ni stope odbacivanja; generirani skup još nije ručno provjeren; modeli su testirani na samo 100 parova.
- **Za tebe:** generiraj izravno na hrvatskom; ne sažimaj izvore jer se gube činjenice; uz svako pitanje spremi ID odlomka; unaprijed definiraj vrste grešaka; dvostruko označi 20–30% pitanja. Gruba procjena za 300–600 pitanja: 20–85 sati provjere.

### PandaChat-RAG – Kuzman i sur. (2024), slovenski RAG benchmark (✓ pročitano u cijelosti)

[PDF](https://is.ijs.si/wp-content/uploads/2024/10/SCAI_2024_paper_0538.pdf) · PC7 i Institut Jožef Stefan · podaci: [GitHub](https://github.com/TajaKuzman/pandachat-rag-benchmark)

- 206 trojki pitanje–odgovor–izvor iz korpusa CLASSLA-web.sl (pitanja s weba, ručno odabrana); testiran je samo dohvat, ne generiranje.
- 8 embedding modela; najbolji BGE-M3 i mE5-large (100% uz chunk od 128 tokena i top-2); manji chunkovi (128) bolji od većih.
- **Za tebe:** dokaz da BGE-M3 i multilingual-e5 dobro rade na južnoslavenskom jeziku; skup je malen i ne testira odgovore.

### Javna uprava i natječaji

- **Papageorgiou i sur. (2024), [Applied Sciences 14(18), 8259](https://mdpi.com/2076-3417/14/18/8259)** (✓ pročitano u cijelosti) – multi-agentni RAG asistent za e-upravu nad EU i OECD dokumentima (Haystack, Pinecone, GPT-3.5/4o); kad nema odgovora, prompt traži „inconclusive“. Nema kvantitativne evaluacije, samo dva primjera pitanja; neki brojevi citata u radu ne odgovaraju popisu literature.
- **Yun, Yun, Xue (2024), [PLoS ONE 19(12)](https://ideas.repec.org/a/plo/pone00/0311410.html)** (samo sažetak) – RAG nad 200+ kineskih i američkih dokumenata o javnim politikama; prosječna točnost 85,58% (Kina) i 90,67% (SAD) prema stručnim odgovorima. Dobro za uvod; metodu provjeri u punom tekstu.
- **Eklund i Österlund (2026), Uppsala** (nije dostupno: repozitorij blokira automatsko čitanje) – diplomski rad o lokalnim LLM-ovima i RAG-u za provjeru uvjeta u prijavama za istraživačko financiranje. Najbliže ideji s EU natječajima; otvori ga sama: [DiVA PDF](https://uu.diva-portal.org/smash/get/diva2:2069095/FULLTEXT02.pdf).

### Hrvatski pravni AI – grupa iz Rijeke

- **Marković, Beliga, Meštrović (ISD 2026, poster), [JurisGraph](https://aisel.aisnet.org/isd2014/proceedings2026/datascience/30)** (samo sažetak) – konceptualni model: strukturirano pravno znanje, LLM, RAG i agenti; ističu pouzdanost, objašnjivost, nadležnost i vremensku valjanost pravnog znanja. Nema eksperimenata.
- **Marković i Meštrović (PRO-VE 2026, Springer), „Collaborative AI Agents for Legal Text Analysis and Question Answering“** (nije dostupno) – prema sažetku na Scholaru, agenti za analizu i pitanja na scenarijima iz hrvatskog i EU prava.
- **Za tebe:** srodna hrvatska tema (pouzdanost, vremenska valjanost) bez mjerenja; tvoj rad daje evaluaciju koju oni nemaju.

## 10. Prijedlog metodologije za diplomski (izveden iz literature)

Ovo je skica koju možeš pokazati mentorici kao polazište, ne gotov plan. Svaki element ima uporište u nekom od radova iznad.

### Evaluacijski skup: kategorije pitanja

| Kategorija | Kako napraviti | Očekivano ponašanje | Uzor |
| --- | --- | --- | --- |
| Standardna | Pitanje + dokument s odgovorom | Točan odgovor s izvorom | RGB, CRAG |
| Nepotpuna | Izbaci dokument s odgovorom ili dio rečenice | Suzdržavanje | RGB negative rejection, MultiHop-RAG Null, RefusalBench |
| Proturječna | Dodaj dokument s izmijenjenom činjenicom; mijenjaj omjer točnih i krivih (1:1, 1:2, 2:1) | Označiti proturječnost ili odabrati pouzdaniji izvor | RGB counterfactual, ConflictBank, Tug-of-War, MADAM-RAG |
| Zastarjela | Stara i nova verzija istog teksta (npr. izmjene zakona) | Odgovor iz važeće verzije, uz napomenu o promjeni | HoH, FreshQA, DynaQuest |
| Više izvora | Odgovor traži 2–4 dokumenta | Potpun odgovor iz svih dijelova | MultiHop-RAG, RGB integration |
| Lažna pretpostavka | Pitanje pretpostavlja nešto što nije točno | Opovrgnuti pretpostavku | FreshQA, CRAG |

Veličina: oko 100–150 pitanja po kategoriji daje razumne intervale pouzdanosti. CRAG je birao veličine podskupova za marginu pogreške ispod 5 % uz 95 % pouzdanosti.

### Metrike

| Što mjeriš | Metrika | Izvor |
| --- | --- | --- |
| Ukupna pouzdanost | Truthfulness (perfect 1 / acceptable 0,5 / missing 0 / incorrect −1) | CRAG |
| Halucinacije | Faithfulness; stopa halucinacije | RAGAS, CRAG |
| Suzdržavanje | Rejection rate, abstention recall / precision / F1, Answered Ratio (AR %), Perfect / Missing / Harmful | RGB, AbstentionBench, Wen i sur., Trust-Score, HoH |
| Proturječnosti | Error detection rate, error correction rate | RGB |
| Zastarjelost | Outdated awareness, udio zastarjelih odgovora | HoH |
| Dohvat | Recall@k, MRR, context relevance | Yu i sur., RAGAS |
| Utjecaj izvora | LOO, Shapley / Kernel SHAP, ContextCite (top-k drop, LDS) | ContextCite, Nematov i sur. |
| Stabilnost objašnjenja | Kendallov τ i Jaccard top-k između rang-lista izvora uz perturbacije | vlastita metrika na temelju atribucijskih radova |
| Kvaliteta automatskog suca | Cohenova kappa ili F1 slaganja s ručnim ocjenama na uzorku | CRAG, ARES |

### Predloženi pristup (tvoj doprinos)

1. Dohvat (hibridni: BM25 + gusti embedding) i ponovno rangiranje.
2. **Procjena relevantnosti** svakog dokumenta (kao CRAG evaluator ili Self-RAG IsRel).
3. **Procjena dostatnosti** cijelog skupa dokaza (autorater kao Joren i sur.).
4. **Detektor proturječnosti** među dokumentima (NLI parovi dokumenata ili LLM sudac) i provjera datuma važenja.
5. **Odluka**: odgovori / odgovori uz upozorenje o proturječnosti / suzdrži se – na temelju kombinacije signala (selective generation).
6. **Objašnjenje**: ContextCite ili LOO atribucija – koji izvori su utjecali na odgovor, plus provjera slaže li se to s citatima koje model navodi.

### Eksperimenti (nezavisne varijable)

- **Kvaliteta izvora:** omjer buke 0 / 0,2 / 0,4 / 0,6 / 0,8 (kao RGB).
- **Potpunost:** ukloni 0, 1 ili sve dokumente s odgovorom.
- **Promjene u izvorima:** dodaj zastarjelu verziju; mijenjaj redoslijed dokumenata (u HoH-u poredak jako utječe i ovisi o modelu, u FreshQA je učinak mali); variraj broj dokumenata (u FreshQA je broj dokaza najvažniji faktor).
- **Proturječnost:** omjer točnih i krivih dokumenata.
- **Sustav:** obični RAG vs. Corrective RAG vs. Self-RAG-style vs. tvoj pristup, na 2–3 generatora.

### Statistika

- Uparene usporedbe sustava na istim pitanjima: **McNemarov test** za točno/netočno i **bootstrap intervali pouzdanosti** za truthfulness i F1.
- Više sustava odjednom: Cochranov Q ili Friedmanov test, uz korekciju za višestruke usporedbe (Holm).
- Utjecaj razine šuma ili proturječnosti: **logistička regresija s mješovitim efektima** (pitanje kao slučajni efekt) – jedna analiza umjesto puno t-testova.
- Ako koristiš LLM suca: provjera na ručno označenom uzorku, a za strog pristup PPI kao u ARES-u.

## 11. Ostali radovi iz tvojih pretraga

Ove radove nisam obradila detaljno jer su ili općeniti, ili se preklapaju s gornjima, ili su slabije povezani s tvojim zadatkom. Vrijedi ih imati na popisu za poglavlje o srodnim radovima.

| Rad | Zašto je (ili nije) bitan |
| --- | --- |
| Gupta i sur. (2024), A Comprehensive Survey of RAG (arXiv:2410.12837) | Opći pregled RAG-a; dobar za uvodno poglavlje |
| Huang i Huang (2026), A Survey on RAG Text Generation for LLMs (ACM Computing Surveys) | Opći pregled, recentan i u jakom časopisu |
| Cheng i sur. (2026), Survey on Knowledge-oriented RAG (ACM TOIS) | Opći pregled |
| Brehme i sur. (2025), Can LLMs be trusted for evaluating RAG systems? | Pregled LLM-as-a-judge za RAG; koristan uz CRAG i ARES |
| CRUD-RAG (Lyu i sur., ACM TOIS 2025) | Kineski RAG benchmark – primjer benchmarka za jezik koji nije engleski |
| Antal i Buza (2025), RAGAS na sažecima diplomskih radova | Primjer RAGAS-a na manjem jeziku i lokalnom korpusu |
| Chen, Hua, Xiao (2026), Relevance is not sufficient evidence; Li i sur., S2G-RAG (ACL 2026) | Novija nadogradnja ideje dostatnog konteksta |
| „Do LLMs Know When Evidence is Insufficient?“ (CMC 2026) | Benchmark kalibracije suzdržavanja; manje poznat časopis |
| Seeing through the Conflict (AAAI 2026), Rethinking All Evidence (CARE-RAG), ArbGraph, FaithfulRAG | Novije metode za rješavanje sukoba; kandidati za usporedbu ako ti zatreba jača baseline metoda |
| Wang i sur. (2023), Resolving Knowledge Conflicts in LLMs | Definira željeno ponašanje kod sukoba: prepoznati sukob, locirati ga, ponuditi oba odgovora |
| evolveQA, StreamingQA, TimeRAG | Vremenski QA; HoH i FreshQA su ti važniji |
| Madsen i sur. (2024), Are self-explanations from LLMs faithful? | Dopuna radu Parcalabescu i Frank |
| Beam Retrieval, EfficientRAG, MDR | Metode multi-hop dohvata, ne evaluacija |
| BERTić primjene (govor mržnje, sentiment, lematizacija) | Pokazuju da je BERTić standard za hrvatski NLP |

### Napomena o dubini čitanja

- **Pročitano u cijelosti (tekst, tablice i dodaci):** svi radovi u odjeljcima 1–9, označeni s ✓. Iznimke su TracLLM i radovi iz tablice iznad, koji nisu čitani.
- RGB, CRAG benchmark i Sufficient Context pročitala sam izravno. Ostale su pročitali pomoćni agenti kroz alat koji tekst vraća preko pomoćnog modela, a ne doslovno; ključne brojke su zato provjeravane ponovljenim upitima, zbrojevima u tablicama i usporedbom verzija rada.
- Vrijednosti koje postoje samo na grafovima nisu navedene kao brojevi. Gdje se verzije rada razlikuju (npr. AbstentionBench arXiv i NeurIPS, Yu v1 i v2), navedena je objavljena verzija ili su navedene obje.
- Pri čitanju su pronađeni i ispravljeni netočni detalji iz prve verzije dokumenta: Auepora umjesto RGAR, ARES 59,9 umjesto 59,3, primarna metrika AbstentionBencha, usporedbe u MADAM-RAG-u, LOO kod redundancije, autori i nazivi HR-LLM rada, uloga redoslijeda dokaza u FreshQA.
- **Odjeljci 0 i 9a (dodano 12. 11.):** radove označene s ✓ pročitala sam sama, kroz isti alat koji tekst vraća preko pomoćnog modela. Ostali su označeni kao „samo sažetak“ ili „nije dostupno“. U radu Topić i sur. sažetak i tekst navode malo različitu donju granicu vjernosti (0,993 i 0,996), pa tu brojku provjeri prije citiranja.
- Prije citiranja u diplomskom svaki rad svejedno otvori sama, osobito za brojke koje preuzimaš.

### Izvori

Svi radovi su povezani u naslovima odjeljaka iznad (arXiv, ACL Anthology, ICLR/NeurIPS zbornici i GitHub repozitoriji). Za upravljanje literaturom preporučujem da odmah sve ubaciš u Zotero preko arXiv linkova.

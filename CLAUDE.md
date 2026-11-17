# croatian-xai-rag: upute za Claude Code

## O projektu

Diplomski rad Marije Perković (FER, profil Znanost o podacima), mentorica izv. prof. dr. sc.
Marina Bagić Babac. Zadatak br. 1696: "Procjena pouzdanosti i objašnjivosti sustava za generiranje
odgovora s dohvatom znanja nad hrvatskim tekstualnim podacima". Predaja 12. 2. 2027., obrana do
26. 2. 2027. Cilj nije samo diplomski nego i objavljen znanstveni rad.

Tri doprinosa:
- **C1 CroER-Bench**: ručno provjerena hrvatska pitanja nad verzioniranim propisima iz Narodnih
  novina, sa scenarijima S0–S5 (potpuni, nepotpuni, proturječni, zastarjeli, obmanjujući, distraktori).
- **C2 XES-RAG**: odluka odgovori/suzdrži se iz značajki z = [r, s, c, t, a, u]
  (relevantnost, dostatnost, proturječnost, vrijeme, atribucija, nesigurnost).
- **C3 analiza**: donosi li atribucija (LOO, Shapley) išta iznad dostatnosti, NLI-a i vremena,
  i koliko su objašnjenja vjerna i stabilna pod lošim dokazima.

## Ključni dokumenti (pročitaj prije većih promjena)

| Datoteka | Sadržaj |
| --- | --- |
| `docs/plan.md` | zajednički plan: strategija, literatura, objava, RQ, podaci, implementacija, baselineovi, evaluacija, raspored, rizici |
| `docs/mentorin_plan.md` | originalni detaljni plan mentorice; `plan.md` ga dopunjuje, ne zamjenjuje |
| `docs/zadatak.md` | službeni tekst zadatka |
| `docs/odluke.md` | dnevnik odluka i otvorena pitanja za mentoricu |
| `docs/supek.md` | okruženje na Supeku i česte naredbe |
| `docs/literatura/` | Topić, Bagić Babac, Mornar (2026), Information 17, 859: mentoričin prethodni RAG rad, uzor za strukturu rada i statistiku |

## Okruženje

- Radimo na Supeku (Srce). Korisnik `mperkovi2`, projektna grupa `NR-2026-10-022`.
- Repozitorij: `~/croatian-xai-rag`, GitHub `perkovicmarija/croatian-xai-rag` (privatni).
- `$WORK=/lustre/scratch/mperkovi2`. Kontejner: `$WORK/containers/vllm-0.32.0-cu129.sif`.
  Modeli: `$HF_HOME=$WORK/hf_cache`.
- GPU: A100-SXM4 40 GB, driver 565 (CUDA 12.7). **vLLM ostaje na v0.32.0-cu129**: v0.33+ traži
  CUDA 13 i driver 580+.
- Skinuti modeli: `Qwen/Qwen3.5-9B`, `google/gemma-4-12B-it`, `utter-project/EuroLLM-9B-Instruct-2512`.
  Qwen3.5 ima thinking način uključen po zadanom: uvijek `chat_template_kwargs={"enable_thinking": False}`.

## Pravila (obavezno)

1. **Ništa teško na login čvoru.** Nikakvo učitavanje modela, GPU ni dugi izračuni. Sve to ide kao
   PBS posao (`qsub`) po uzoru na `scripts/supek/smoke_test.pbs`: red `gpu`,
   `-l select=1:ncpus=8:ngpus=1:mem=64GB`, `apptainer exec --nv -B /lustre $SIF ...`,
   `HF_HUB_OFFLINE=1`.
2. Na login čvoru smije: uređivanje koda, git, kratke CPU skripte (nekoliko minuta), `qsub`,
   `qstat`, čitanje logova.
3. **Commit poruke bez ikakvog spominjanja Claudea**: bez Co-Authored-By, bez linkova na sesije,
   bez "Generated with". Kratke poruke na hrvatskom.
4. Kontejner se ne mijenja (bez `hf update`, bez instalacije u kontejner). Dodatni paketi za GPU
   dio idu u venv na scratchu nad kontejnerom (vidi `docs/supek.md`); pitaj prije.
5. **Testni skup se ne dira** dok metode i pragovi nisu zaključani. Sve odluke donose se na
   validacijskom skupu, a test se pokreće jednom, na kraju.
6. Svaki LLM poziv ide u cache (ključ = hash modela, prompta, konteksta i parametara). `results/`
   i `cache/` nisu u gitu.
7. **Anotacije (`data/annotations/`) su najvrjedniji dio projekta.** Nikad ih ne prepisuj bez
   pitanja; uvijek idu u git.
8. Sintetičke izmjene (S2, S4) uvijek su jasno označene kao sintetičke i nikad se ne predstavljaju
   kao službeni tekst propisa.
9. Izvor podataka su Narodne novine (ELI adrese, API), ne zakon.hr.
10. Determinizam: seed 42, temperature 0. Verzija modela i git hash idu u svaki rezultat.
11. S Marijom se komunicira na hrvatskom. Lokalno je na Windowsu (PowerShell), a terminal u VS Code
    Remote-SSH je na Supeku. Naredbe daj jednu po jednu, jer je lijepljenje više redova odjednom
    ranije pucalo.

## Konvencije koda

- Python 3.11/3.12, paket `croer` u `src/`, testovi u `tests/` (pytest), ruff s duljinom reda 100.
- Konfiguracije u `configs/*.yaml` (modeli, dohvat, eksperimenti).
- Rezultati u JSONL. Svaki zapis sadrži: konfiguraciju, model, `question_id`, scenarij, ID-jeve
  dokumenata, dohvaćene odlomke, odgovor, odluku o suzdržavanju, XAI vrijednosti, metrike,
  vrijeme izvođenja i git hash.
- Jedinica dokaza je stavak članka s metapodacima `law_id`, `article`, `paragraph`, `nn_issue`,
  `effective_from`, `effective_to`, `version_id`.

## Stanje (17. 11. 2026.)

- Okruženje je postavljeno (Supek, kontejner, modeli, repozitorij, VS Code Remote-SSH).
- Pokrenut je probni test `scripts/supek/smoke_test.pbs` (posao 1879966); rezultat je u
  `smoke_test.o*` i `results/smoke/`.
- Sljedeće je pilot: 5–6 zakona, 30 pitanja × 6 scenarija, do 6. 12. 2026. Rezultat pilota
  odlučuje ide li se na workshop (vidi `docs/odluke.md`).

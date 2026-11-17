# Dnevnik odluka i otvorena pitanja

## Odluke

| Datum | Odluka | Razlog |
| --- | --- | --- |
| 16. 11. 2026. | Glavna domena: hrvatski propisi iz Narodnih novina; druga domena samo u časopisnom radu, za test generalizacije | Stvarne starije verzije članaka daju zastarjele dokaze koje konkurenti nemaju |
| 16. 11. 2026. | Rad se pozicionira kao benchmark + kontrolirani test hipoteze, a ne kao "nova metoda" | Sufficient Context, HALT-RAG i GASP već rade slično na engleskom |
| 16. 11. 2026. | Vektorska baza: FAISS `IndexFlatIP` (točna pretraga) | Mentorica: izbor LLM-a i baze je svejedno; točna pretraga je deterministička |
| 16. 11. 2026. | Barem 2–3 LLM-a iz različitih obitelji, ne jedan | Zaključci moraju vrijediti za više modela; najveći utjecaj na prihvaćanje |
| 17. 11. 2026. | Modeli: Qwen3.5-9B, Gemma 4 12B-it, EuroLLM-9B-Instruct-2512 (umjesto Qwen3-14B / Gemma 3 / EuroLLM-9B) | Novije generacije, sve tri stanu na jedan A100 40 GB u bf16; usporedba iste veličine |
| 17. 11. 2026. | vLLM zaključan na v0.32.0-cu129 | Supek driver 565; v0.33+ traži CUDA 13 i driver 580+ |
| 17. 11. 2026. | Embedder BGE-M3 (glavni), multilingual-e5-large (usporedba); reranker bge-reranker-v2-m3 samo ako u pilotu poboljša recall@5 | Karlin rad: cross-encoder slabiji na stručnom tekstu |
| 17. 11. 2026. | Časopis bira mentorica | Ona je dopisna autorica; izbor ne mijenja eksperimente |

## Otvorena pitanja za mentoricu

1. **Workshop prije časopisa?** Dvije opcije:
   - EACL 2027 **Student Research Workshop**: prvi autor student (i diplomski), može **nearhivski**
     (rad se poslije smije poslati bilo gdje osim na drugi SRW), potpore za kotizaciju i možda put.
     Slanje do **15. 12. 2026.**, odluka 5. 1. 2027., camera-ready 19. 1. 2027.
   - **SlavicNLP 2027** (uz EACL, Atena): arhivski (ACL Anthology). Slanje do **9. 1. 2027.**,
     odluka 23. 1., camera-ready 30. 1., workshop 9.–14. 3. 2027.
   - Arhivski rad isti rad više ne može na ACL/EMNLP; bitno proširena verzija u časopisu je
     uobičajena (provjeriti pravila časopisa).
2. **Definicija scenarija S4** (samo izmijenjena verzija, bez originala): sustav ne može znati da je
   izmjena lažna. Mjeriti kao "osjetljivost na zatrovani izvor" ili spojiti sa S2?
3. **Časopis i troškovi**: koji časopis; tko plaća APC (MDPI Information oko CHF 1.600), kotizaciju
   i put u Atenu.
4. **Javna objava benchmarka** (Hugging Face, CC BY 4.0): smiju li se tekstovi propisa objaviti?
5. **Drugi anotator** za 20–25% pitanja (Cohenov kappa): tko?
6. **Zimski rok** (predaja 12. 2. 2027.) ili ljetni (25. 6. 2027.)?
7. Smije li se koristiti projektna mapa `/lustre/group/NR-2026-10-022` za trajnu pohranu?

## Mogući časopisi (orijentacijski, provjeriti prije slanja)

| Časopis | Napomena |
| --- | --- |
| Information (MDPI) | Mentorica ondje objavljuje, brz postupak (Karlin rad: zaprimljen 7. 8., objavljen 4. 9. 2026.), open access, APC oko CHF 1.600 |
| Language Resources and Evaluation (Springer) | Tematski najbolje za benchmark; medijan do prve odluke 36 dana; IF 1,8 (2024) |
| Information Processing & Management (Elsevier) | IF 8,1 (2025), Q1; ambiciozno, ako XES-RAG pobijedi jake baselineove |
| ACL / EMNLP 2027 (ACL Rolling Review) | Najprestižnije u NLP-u; ACL 2027: Kyoto, 17.–22. 8. 2027. |

# 2026-11-17: external legal acts, answer parsing, Gemma context, legal corpus

## 1. External acts per question

New module `src/croer/ingestion/external_acts.py`, used by `qa_doc_refs`. Every question in
`data/processed/<call>/qa_doc_refs.jsonl` now has `external_refs` (canonical names of the external
acts cited by the answer or its addenda) and `external_only` (it cites external acts and no call
document).

- EU acts by number, both styles (`651/2014`, `2021/1060`), within 120 characters after a trigger
  word (Uredba, Direktiva, Preporuka, (EU)/(EZ), GBER), stopping at Narodne novine citations.
  Type (regulation / directive / recommendation) from the closest preceding type word.
- "GBER" and its Croatian names ("Uredba o općem skupnom izuzeću") → EU 651/2014, as the answers
  state. "de minimis" / "potpore male vrijednosti" alone is an aid type, not an act.
- Croatian laws, decrees and ordinances from a curated list of 30 titles found in the answers
  (head noun in any case form); unlisted titles are kept as "[unlisted]" (0 left after curation).
- Croatian decrees and ordinances now have their own key (`podzakonski`); before, every "Uredba"
  counted as an EU regulation.
- Answers are not corrected: "2021/4476" (2 Tranzicija 2022 answers) stays as written, with the
  note "probably Commission Implementing Regulation (EU) 2021/447".

| Call | Questions | Cite an external act | `external_only` |
| --- | ---: | ---: | ---: |
| KI | 320 | 22 | 6 |
| Tranzicija 2022 | 622 | 221 | 62 |
| Tranzicija 2024 | 406 | 99 | 36 |

Pilot pool: KI questions with `external_only = false` = **314**. Most cited: EU 651/2014 (GBER)
in 198 questions (13 / 110 / 75); Pravilnik o sustavu za praćenje, mjerenje i verifikaciju
ušteda energije 50; Pravilnik o jednostavnim i drugim građevinama i radovima 37; Zakon o gradnji
19. Full tables: `docs/qa_document_dependencies.md` (generated).

## 2. Answer post-processing

`src/croer/generation/parsing.py`: `clean_answer` strips leading answer labels ("Odgovor:",
"**Odgovor:**", "Odgovor –", "Answer:", repeated), only at the start; `extract_citations` returns
[D1]-style tags. Motivated by EuroLLM in the smoke test. Abstention detection is left to the
decision module.

## 3. Gemma 4 12B-it context length

`configs/models.yaml`: `max_model_len` 4096 for Gemma (prompts are 2–3k tokens). Job 1880180
(`scripts/supek/kv_check.pbs`): KV cache 33,557 tokens, **8.19 parallel requests** at 4096 tokens
(4.10 at 8192, job 1880174); load 160.3 s, inference 3.2 s; answers and sufficiency scores
identical to the 8192 run.

## 4. Decisions (`docs/decisions.md`)

- All three models run in the pilot; the main model is chosen after the pilot by accuracy and
  calibration on the pilot questions.
- External acts: nothing added for the pilot except the six acts below; all others stay labelled.
- Four natural version conflicts between Tranzicija 2022 and 2024 (§6).

## 5. Legal corpus (`data/raw/legal/`, 25 files)

Version history checked first on EUR-Lex and Narodne novine (table confirmed by Marija), then
downloaded with `scripts/data/download_legal.py`: one request at a time, 6 s pause, generic
User-Agent, TLS verified with the Mozilla CA bundle (the login node lacks the Sectigo R46 root
used by narodne-novine.nn.hr). Every file in `data/raw_manifest.tsv` with source, valid_from,
valid_to (first day no longer valid; empty = still in force on 30.06.2025).

| Act | Versions / documents | Valid |
| --- | --- | --- |
| GBER 651/2014 | 02014R0651-20210801 / -20230525 / -20230701 | 01.08.2021–24.05.2023 / 25.05–30.06.2023 / from 01.07.2023 |
| GBER corrigendum C5 (R(16), HR) | 1 | published 17.05.2023 |
| de minimis 1407/2013 | 02013R1407-20200727 / -20231025 | 27.07.2020–24.10.2023 / 25.10–31.12.2023 |
| de minimis 2023/2831 | 32023R2831 (original act) | from 01.01.2024 (to 31.12.2030) |
| Zakon o gradnji | NN 153/13, 20/17, 39/19, 125/19, 145/24 | in force 01.01.2014, 09.03.2017, 25.04.2019, 28.12.2019, 01.01.2025 |
| Pravilnik o jednostavnim i drugim građevinama i radovima | NN 112/17, 34/18, 36/19, 98/19, 31/20, 74/22, 155/23 | 25.11.2017 … 30.06.2022, 30.12.2023 |
| Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije | NN 98/21, 30/22, 96/23 | 16.09.2021, 17.03.2022, 31.08.2023 |
| Pravilnik o energetskom pregledu za velika poduzeća | NN 123/15, 5/20, 97/21 | 12.11.2015, 23.01.2020, 11.09.2021 (no change in the period) |

Entry-into-force dates of NN acts are computed from their final articles ("osmoga dana od dana
objave" = publication + 8 days; "prvoga dana" = + 1), or stated in the act (153/13, 145/24, parts
of 125/19). Checks after download: every NN file contains its act title and the entry-into-force
article; the EU files are the expected Croatian texts.

Notes:

- The Croatian consolidated version of 2023/2831 (02023R2831-20231215) returns HTTP 404 on
  EUR-Lex; the original act was downloaded instead (never amended; its corrigendum concerns BG and
  SK only).
- **GBER corrigenda:** of R(01)–R(19), three concern the Croatian version: R(08), R(10), R(16). The
  Croatian consolidated texts list three corrigenda of 651/2014: C1 (SL L 115, 29.4.2016), C2 (SL
  L 292, 27.10.2016), C5 (SL L 132, 17.5.2023). C1 and C2 are in all three versions; C5 only in
  the two 2023 versions, so R(16) was downloaded separately. R(16) = C5 was confirmed by content
  (Art. 17(4): "jedan od sljedećih uvjeta" → "sve sljedeće uvjete", marked ►C5 in the 2023 texts);
  R(08)/R(10) = C1/C2 is inferred from count and dates. The 1407/2013 and 2023/2831 corrigenda do
  not concern Croatian.
- Not downloaded (out of scope): NN 155/2025 (new Zakon o gradnji), NN 106/2026 (new rulebook on
  energy audits).
- Merging Croatian amendments into consolidated versions is postponed until after the pilot.

## 6. Natural version conflicts (Tranzicija 2022 → 2024)

GBER amended by 2023/1315 (01.07.2023); Pravilnik o praćenju ušteda NN 96/23 (31.08.2023);
Pravilnik o jednostavnim građevinama NN 155/23 (30.12.2023); de minimis 1407/2013 → 2023/2831
(01.01.2024). Also found: GBER corrigendum C5 (17.05.2023, Art. 17(4) on intangible assets; a
translation correction valid ab initio, labelled as change type `corrigendum`, not an amendment;
affected Q&A in `2026-11-17-intangible-assets.md`) and
Zakon o gradnji NN 145/24 (01.01.2025, during Tranzicija 2024). `docs/call_timelines.md`.

## Tests

Tests: 77 passed, 3 skipped (`pytest -q`); new modules tested in `tests/test_external_acts.py` and
`tests/test_parsing.py`.

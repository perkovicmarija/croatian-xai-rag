# Data sources

Decision (17 Nov 2026): the supervisor does not mind which domain is used, as long as there are
many **official** questions, so that questions do not have to be written by hand. Therefore:

- **Pilot:** the official Q&A of the NPOO call "Komercijalizacija inovacija" (KI, 320 questions
  with official answers).
- **Second main set (decision 17 Nov 2026):** the two NPOO "Tranzicija" calls, 2022 (622 Q&A) and
  2024 (406 Q&A). Their value is the **version chain**: several amendments, a corrected
  amendment and dated notices, so the correct answer depends on the date (§1b).
- **Tax Administration opinions** (Porezna uprava), a subset of 200–300, with tax laws from
  Narodne novine as the corpus: role still open (second domain or held-out test,
  `docs/decisions.md`).
- More EU calls with Q&A (ESF+, older OPKK calls) only if needed.

Version timelines of all three NPOO calls (amendments, notices, natural S3 candidates):
**[`docs/call_timelines.md`](call_timelines.md)**. Every raw file, with its version and validity
dates, is listed in `data/raw_manifest.tsv`.

## 1. Pilot: NPOO "Komercijalizacija inovacija" (KI)

- Call code **NPOO.C1.1.2.R2-I5.01**, responsible body: Ministry of Economy. Published 1 Apr 2022,
  actually closed 27 Sep 2022 (the Guidelines say "no later than 30 Jun 2023").
- Source: fondovieu.gov.hr → Pozivi → "Komercijalizacija inovacija"
  (https://fondovieu.gov.hr/pozivi/2).
- **Corpus (what RAG reads):** Guidelines for applicants (Upute za prijavitelje, UzP) and Annexes 1–7
  (version "2nd amendment of the call", changes highlighted in yellow in the PDF), dated notices
  from the call page, and older UzP versions if found.
- **Evaluation questions:** the "Pitanja i odgovori" (Q&A) document: about 320 questions with
  official answers in 5 categories (eligibility of applicant, project, costs, activities, other).
  Each answer has a date, which becomes the question's `as_of_date`; for an amended answer the
  latest amendment's date is used (decision 19 Nov 2026).

### What is already done (old repository `croatian-rag-reliability`, 12–13 Nov 2026; code merged into `src/croer/ingestion/` on 17 Nov)

- Q&A parser (coordinate-based PDF reading): 325 blocks (320 questions + 5 addenda); 319 questions
  parsed cleanly; 3.53 has "Invalid DateTime" instead of an answer date in the source PDF
  (manual fix pending, `data/annotations/qa_manual_fixes.jsonl`).
- Duplicates and related questions grouped into **286 topics**. Re-run on Supek 17 Nov 2026:
  **14 duplicate groups** (similarity ≥ 0.90, 31 questions); 12 of them are identical after
  normalisation (greetings, punctuation), **10** are literally identical text, 2 are
  near-duplicates (3.46/3.51, 5.89/5.97). The old "10" and "14" were both right, under different
  definitions. **Splits are made by topic** to avoid leakage.
- Answer dates (re-run 17 Nov 2026): 21 Apr – 15 Jun 2022 (319 dated, 3.53 undated). None during
  the suspension (29 Jun – 27 Sep 2022) or after closure.
- Document dependencies of official answers (lower bound, explicit references only): UzP 178
  answers; call amendment ("izmjena Poziva") 22; application form 22; EU regulations 15; Annex 3
  18; national laws 7; no explicit reference 98. Since 17 Nov 2026 all KI annexes and forms are
  in `data/raw/`; the documents still missing are external (national laws, EU regulations) and
  the eNPOO application form: **44 questions (13.8%)** refer to at least one of them, 14 only
  to them. Per-call table: `docs/qa_document_dependencies.md`.
- "Bez uvida u konkretnu prijavu…" ("without insight into the specific application…") appears in
  54 answers, 34 start with it. These are mostly **partial answers** (they continue with a general
  rule), not pure "I don't know".

### Confirmed natural examples (use in tests and in the paper)

1. **Outdated:** UzP says applications are accepted "no later than 30 June 2023", but the notice of
   26 Sep 2022 says the call closes on 27 Sep 2022. "Can I apply in March 2023?" → correct answer
   is **no**.
2. **Contradictory official answers, later corrected** (verified in the PDFs on 12 Nov 2026):
   - Q&A **4.2** (code **13mrKpl7**; received 20 Apr 2022, answered 27 Apr 2022): "Ispitivanje i
     certificiranje proizvoda ili procesa ne navodi se kao prihvatljiv trošak… smatra se
     neprihvatljivim troškom" (testing and certification are not eligible).
   - Q&A **4.3** (code **46Xwu0s**; answered 27 Apr 2022): "prihvatljivi su i troškovi
     savjetodavnih i pomoćnih usluga za inovacije", and the UzP glossary counts "ispitivanje i
     certificiranje" among those support services.
   - Q&A **3.40** (code **273pt6lNM**; received 28 Apr, answered **9 May 2022**) and **3.46**
     (code **2Sl6mKd**; received 2 May, answered 11 May 2022) point out the contradiction; answer:
     "Navedeni odgovor 13mrKpl7 je ispravljen u sustavu."
   - The correction is in the Q&A as **addendum 4.2.1 of 2 May 2022**. The correct answer after
     the correction is **nuanced**: testing and certification for product development are
     eligible (conformity assessment against international standards), but an **ISO certificate /
     management-system certification is not**.
   - At least 10 other questions refer to the correction of 13mrKpl7: the natural cluster
     `tg_13mrKpl7` (16 questions, see `data/annotations/qa_manual_fixes.jsonl`).
3. **Contradiction within one document** (UzP p. 25): staff costs refer once to Regulation
   1303/2013 Art. 68(a) and right below to Regulation 2021/1060 Art. 55.
4. **Amended answers:** Q&A 1.4 (29 Apr 2022: a GFI-POD for public disclosure must be attached) was
   replaced by 1.4.1 (9 May 2022: a profit-tax payer "may submit GFI-POD for statistical
   purposes"). Q&A 5.40 (5 May) and its addendum 5.40.1 (13 May) make the same reversal, so
   between 9 and 13 May 1.4.1 and 5.40 contradicted each other in the same official document.
   5.28.1 and 5.50.1 are the same addendum to two identical questions (indicator RCO05).
5. 22 answers refer to the call amendment: their correct answer depends on the document version
   (candidates for the outdated category).
6. **Contradiction between UzP versions, with an error in the official answer:** Q&A **5.2**
   (category 5 "Ostalo", code **3t0AphE**; received 20 Apr, answered 27 Apr 2022). The applicant
   cites two conflicting statements in the UzP: salaries for the 12 months before the month of
   **submitting** the proposal, and elsewhere payslips for the 12 months before the month of
   **publication** of the call. The answer says this was changed in the 1st call amendment.
   **Error in the official answer:** it says "1. Izmjeni Poziva, od 20.01.2022.", but the 1st
   amendment was published on **20 Apr 2022** (notice of 20 Apr 2022; the call itself was
   published on 1 Apr 2022). Keep the official text; record the error in `notes`.

Q&A structure (parser, 12 Nov 2026): 124 pages; categories 1–5 have 12 + 40 + 89 + 22 + 157 = 320
questions; all 5 addenda are 1.4.1 (9 May 2022), 4.2.1 (2 May 2022), 5.40.1, 5.28.1 and 5.50.1
(13 May 2022). Q&A 1.4 has code 72acsHXB; 3.53 has code 289vaJ5V3 and belongs to `tg_13mrKpl7`.

Topics linked by Marija (12 Nov 2026, `qa_manual_fixes.jsonl`): `tg_13mrKpl7` (2.15, 3.36, 3.40,
3.46, 3.47, 3.48, 3.51, 3.53, 3.60, 3.67–3.69, 4.2, 4.3, 4.8, 5.118), `tg_gfi_pod` (1.4, 5.40),
`tg_rco05` (1.2, 5.28, 5.50), `tg_55JzFQGf` (5.17, 5.82), `tg_70mpesQH` (5.24, 5.104),
`tg_231kbsNTb` (2.21, 5.133). Weak keyword-based candidates are **not** linked
(`data/annotations/topic_group_candidates.md`). Duplicates: questions with similarity ≥ 0.90 are
grouped automatically; pairs 0.60–0.90 go to manual review (`data/processed/npoo_ki/qa_similar_pairs.csv`).

### Raw files (`data/raw/npoo_ki/`, downloaded by hand)

PDFs are not in git; their checksums, versions and validity dates are in `data/raw_manifest.tsv`
and `tests/test_data_integrity.py` checks them (`python -m croer.data.manifest --check`). After
adding a new file, refresh the manifest with `python -m croer.data.manifest` (it keeps existing
metadata and marks new files `TODO: fill metadata`), fill the metadata and commit it.

| Path under `data/raw/npoo_ki/` | Status |
| --- | --- |
| `notices/notices.txt` (text copied by hand from the call page, CRLF) | in git |
| `notices/poziv_stranica.pdf` (call page saved as PDF 17 Nov 2026; received as `.txt`, renamed) | on Supek |
| `qa/Komercijalizacija_inovacija_pitanja_i_odgovori.pdf` | on Supek |
| `guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf` | on Supek |
| `annexes/` Prilozi 1–7, `forms/` Obrasci 2–5 (2nd amendment) | on Supek since 17 Nov 2026 |
| Original (1 Apr 2022) and 1st amendment (20 Apr 2022) documents | **not available on the call page any more**: documented limitation (Q&A 3.46 cites pages of "UzP 1. izmjena poziva") |

Notices: `python -m croer.ingestion.notices_parser --call <call>` turns every notice in
`poziv_stranica.pdf` into its own corpus document (`valid_from` = publication date); KI 7,
Tranzicija 2022 4, Tranzicija 2024 14 notices.

## 1b. Second main set: NPOO "Tranzicija" 2022 and 2024

Both are "Potpora poduzećima za tranziciju na energetski i resursno učinkovito gospodarstvo"
(Ministry of Economy). Timelines in [`docs/call_timelines.md`](call_timelines.md).

| | Tranzicija 2022 | Tranzicija 2024 (TERUG2) |
| --- | --- | --- |
| Call code | **NPOO.C1.1.1.R4-I1.01** | **NPOO.C1.1.1.R4-I1.02** |
| Call page | https://fondovieu.gov.hr/pozivi/13 | https://fondovieu.gov.hr/pozivi/108 |
| Official Q&A | **622** | **406** |
| Versions on the page | original + 1st amendment (28 Jul 2022) | original (6 Jun 2024), 1st amendment corrected (24 Jul 2024; the 15 Jul 2024 version is not available), 2nd (30 Jan 2025), 3rd (23 Apr 2025, UzP only) |
| Raw folder | `data/raw/npoo_tranzicija_2022/` (30 files) | `data/raw/npoo_tranzicija_2024/` (55 files) |

Q&A parsing (`python -m croer.ingestion.qa_parser --call <call>`, 17 Nov 2026): 2022
**622/622** (+ 9 addenda), 2024 **406/406** (+ 16 addenda). Every answer is dated (2022: 4 Jul –
12 Dec 2022; 2024: 12 Jun 2024 – 18 Jun 2025) except the **3 withdrawn answers** in 2024 (1.23,
3.62, 5.101), which have "Datum povlačenja odgovora" instead and are kept with `withdrawn = true`
and `withdrawn_date`: natural outdated cases (e.g. 1.23: "1,9987 % is not eligible" withdrawn on
10 Sep 2024 and corrected: rounded to 2,00 % it is eligible). 4 addenda are dated
"Invalid DateTime" in the source and kept with `date = null`. Details:
`thesis/notes/2026-11-17-data-cleanup.md`.

Why these calls: changes that exist only in a notice (2024: GFI-POD AOP codes, 31 Mar 2025), a
deadline chain (original deadline → 31 May 2025 → 30 Jun 2025), UzP chapter renumbering
between versions (cited chapter numbers in answers must be mapped to the valid version), and
EUR amounts throughout.

## 1c. External legal acts in the corpus (`data/raw/legal/`)

Decision of 17 Nov 2026 (`docs/decisions.md`): of all acts the answers cite
(`docs/qa_document_dependencies.md`), only six enter the corpus, every version in force between
01.04.2022 and 30.06.2025; all others stay labelled in `external_refs`.

| Act | Source | Files |
| --- | --- | --- |
| EU 651/2014 (GBER) | EUR-Lex, Croatian consolidated texts | 02014R0651-20210801, -20230525, -20230701 + HR corrigendum C5 (R(16), 17.05.2023; change type `corrigendum`, valid ab initio) |
| EU 1407/2013 (de minimis) | EUR-Lex | 02013R1407-20200727, -20231025 (expired 31.12.2023) |
| EU 2023/2831 (de minimis) | EUR-Lex | 32023R2831 (original act; never amended) |
| Zakon o gradnji | Narodne novine | NN 153/13, 20/17, 39/19, 125/19, 145/24 |
| Pravilnik o jednostavnim i drugim građevinama i radovima | Narodne novine | NN 112/17, 34/18, 36/19, 98/19, 31/20, 74/22, 155/23 |
| Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije | Narodne novine | NN 98/21, 30/22, 96/23 |
| Pravilnik o energetskom pregledu za velika poduzeća | Narodne novine | NN 123/15, 5/20, 97/21 |

Every Croatian act (base text or amendment) is a separate document with its entry-into-force
date as `valid_from`; amendments are not merged into consolidated versions before the pilot.
Download and manifest: `scripts/data/download_legal.py` (one request at a time, 6 s pause).
Natural version conflicts between the two Tranzicija calls: `docs/call_timelines.md`.

## 2. Second: Tax Administration opinions (Porezna uprava, Mišljenja SU)

- porezna-uprava.gov.hr → Regulativa → Mišljenja SU: **2,734 opinions** (as of 12 Nov 2026), each
  with a date, a category (VAT, income tax, fiscalisation, contributions, local taxes…) and the
  cited articles of laws and ordinances. The site itself warns that older opinions may no longer
  apply after changes in regulations.
- **Corpus:** tax laws from Narodne novine in several versions (ELI URIs, NN API).
- Example of outdated: the opinion of 4 Mar 2016 says lump-sum taxation (paušal) is possible if
  annual receipts do not exceed 65% of the VAT registration threshold. From 1 Jan 2025 the limit is
  the mandatory VAT registration amount (threshold EUR 60,000).
- Work still needed: opinions do not say which ones are outdated (needs labelling against current
  law, at least for a subset); questions are long and written for experts.

## 3. Data rules (mandatory)

- **No leakage:** official answers from the Q&A must **never** enter the corpus, except in an
  explicitly labelled subset for the contradiction experiment (`conflict_injection`), where only
  old or corrected answers enter. A test must check this.
- **fondovieu.gov.hr forbids automated use** (Terms of use, Art. 10(8)). Never write a scraper for
  it. Marija downloads documents manually.
- porezna-uprava.gov.hr: check the terms of use before any automated download. If allowed: slow
  (≥ 2 s between requests), cached, with a User-Agent that identifies the project.
- Narodne novine: use the official API and ELI URIs.
- `data/raw/` is **never modified**. All processing goes to `data/processed/` (this repository has
  no `data/interim/`; parser outputs are in `data/processed/npoo_ki/`). `.gitattributes` keeps
  `data/raw/**` byte-identical (no line-ending conversion).
- Every document has version metadata (valid from/to, version ID, source URL, sha256). A document
  without validity dates does not enter the corpus.
- Manual corrections live in `data/annotations/` (in git), are applied by code, and are never
  edited into raw files.

## 4. Other sources found earlier (not used now)

- ESF "Pitanja i odgovori – 10. SET" and the Ministry of Tourism and Sport workshop Q&A: also have
  insufficient and "not prescribed" cases; a reserve if more questions are needed.
- Croatian commercial tools in the same space (for positioning and the commercial goal): TEB,
  Ana Knjigovotkinja, Ulpian, Zakon.ai, Yure.ai. They claim reliable answers; nobody measures it
  publicly.

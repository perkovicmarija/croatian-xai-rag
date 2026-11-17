# Data sources

Decision (17 Nov 2026): the supervisor does not mind which domain is used, as long as there are
many **official** questions, so that questions do not have to be written by hand. Therefore:

- **Primary dataset:** the official Q&A of the NPOO call "Komercijalizacija inovacija"
  (about 320 questions with official answers).
- **Second dataset (generalisation, later phase):** official opinions of the Tax Administration
  (Porezna uprava), a subset of 200–300, with tax laws from Narodne novine as the corpus.
- More EU calls with Q&A (ESF+, older OPKK calls) only if 320 questions turn out not to be enough.

## 1. Primary: NPOO "Komercijalizacija inovacija"

- Call code **NPOO.C1.1.2.R2-I5.01**, responsible body: Ministry of Economy. Published 1 Apr 2022,
  actually closed 27 Sep 2022 (the Guidelines say "no later than 30 Jun 2023").
- Source: fondovieu.gov.hr → Pozivi → "Komercijalizacija inovacija".
- **Corpus (what RAG reads):** Guidelines for applicants (Upute za prijavitelje, UzP) and Annexes 1–7
  (version "2nd amendment of the call", changes highlighted in yellow in the PDF), dated notices
  from the call page, and older UzP versions if found.
- **Evaluation questions:** the "Pitanja i odgovori" (Q&A) document: about 320 questions with
  official answers in 5 categories (eligibility of applicant, project, costs, activities, other).
  Each answer has a date, which becomes the question's `as_of_date`.

### What is already done (old repository `croatian-rag-reliability`, 12–13 Nov 2026; code merged into `src/croer/ingestion/` on 17 Nov)

- Q&A parser (coordinate-based PDF reading): 325 blocks (320 questions + 5 addenda); 319 questions
  parsed cleanly; 3.53 has "Invalid DateTime" instead of an answer date in the source PDF
  (manual fix pending, `data/annotations/qa_manual_fixes.jsonl`).
- Duplicates and related questions grouped into **286 topics**; there are 10 groups of literally
  identical questions under different IDs. **Splits are made by topic** to avoid leakage.
- Document dependencies of official answers (lower bound, explicit references only): UzP 178
  answers; call amendment ("izmjena Poziva") 22; application form 22; EU regulations 15; Annex 3
  18; national laws 7; no explicit reference 98. **44 questions (13.8%) reference at least one
  document not yet in the corpus**, 14 only such documents. Download Annex 3 and Form 5 first,
  then Annexes 4, 5 and 6 (Form 5 is Excel).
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

PDFs are not in git; their checksums are in `data/raw_manifest.tsv` and
`tests/test_data_integrity.py` checks them (`python -m croer.data.manifest --check`). After adding
a new file, refresh the manifest with `python -m croer.data.manifest` and commit it.

| Path under `data/raw/` | Status |
| --- | --- |
| `npoo_ki/notices/notices.txt` (text copied by hand from the call page, CRLF) | in git |
| `npoo_ki/qa/Komercijalizacija_inovacija_pitanja_i_odgovori.pdf` | **missing on Supek**: copy from the laptop (sha256 in the manifest) |
| `npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf` | **missing on Supek**: copy from the laptop |
| `npoo_ki/annexes/` Prilog 3 and Obrazac 5 (Excel) | not downloaded yet; first priority |
| `npoo_ki/annexes/` Prilozi 4, 5, 6 | not downloaded yet; second priority |
| `npoo_ki/annexes/` Prilozi 1, 2, 7, Obrasci 2–4 | not downloaded yet; few or no references |
| Older UzP versions (original of 1 Apr 2022, 1st amendment of 20 Apr 2022) | not found yet; Q&A 3.46 cites pages of "UzP 1. izmjena poziva", so it existed |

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

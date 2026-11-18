# Call version timelines (from the call pages, copied manually)

Source: the text of each call page on fondovieu.gov.hr, copied by hand and saved as
`poziv_stranica.txt` in the call's raw folder. The page was not scraped.

Do not trust the page field "Verzija poziva". The 2024 call still shows "1" after three
amendments. Take versions from the notices instead.

## Komercijalizacija inovacija (KI): NPOO.C1.1.2.R2-I5.01 (320 Q&A)

Responsible body at the time: Ministarstvo gospodarstva i održivog razvoja (now Ministarstvo gospodarstva).
Allocation HRK 380,000,000 (shown on the page as EUR 50,434,667.20). Grants range from HRK 760,000 to
HRK 5,320,000 (EUR 100,869.34 to EUR 706,085.35). Eligible applicants: micro, small and medium enterprises.

| Date | Event | Documents affected | Natural S3 (outdated) candidate |
|---|---|---|---|
| 01.04.2022 12:00 | Call published | all, original (**not available on the page any more**) | — |
| 20.04.2022 | 1st amendment ("technical"): UzP, Prilog 6 (PMF methodology); previous docs invalid. Entry in eNPOO and questions open | UzP, Prilog 6 (**not available on the page any more**) | — |
| 11.05.2022 | 2nd amendment ("technical"): UzP staff salary costs; Obrazac 5 cells unlocked; Prilog 3 quality checklist; links in Prilozi 4 and 5; Prilog 6; application form instructions (Projekt tab fields, start date in Aktivnosti now mandatory); previous docs invalid | UzP, Obrazac 5, Prilozi 3–6, application form | weak: staff salary costs |
| 20.05.2022 11:00 | Submission opens, "until funds are used up, at the latest 30.06.2023". Questions are allowed until 14 days before the final deadline | — | — |
| 27.06.2022 | Notice: suspension announced from 29.06.2022 for 90 days (more than 200% of the allocation requested; UzP "Kako se prijaviti" → "Projektni prijedlog") | notice only | yes: whether one can still apply |
| 29.06.2022 23:59 | Call suspended (notice of 30.06.2022). **No questions are received or answered during the suspension** | notice only | — |
| 26.09.2022 | Notice: the call closes on 27.09.2022 11:00 because the allocation is used up | notice only | **yes, strong**: UzP deadline 30.06.2023 vs actual closure 27.09.2022 |
| 27.09.2022 11:00 | Call closed | — | — |
| 29.02.2024 | Information on signed contracts (PDF, not needed for the dataset) | — | — |
| 03.10.2024 | Notice: award and complaints procedures finished | notice only | — |

### Implications (KI)

- The page offers only the 2nd amendment documents. The original (01.04.2022) and the 1st amendment
  (20.04.2022) are a documented limitation. Both amendments were officially described as technical.
- Currency: the documents give amounts in HRK; the page gives EUR. The euro was introduced on 01.01.2023 at the fixed rate of 7.53450.
  This is a natural outdated-unit case.
- Date sanity check for the Q&A: there should be no answers dated during the suspension
  (29.06.2022 to 27.09.2022) or after the closure.
- Raw files: Q&A PDF and UzP 2nd amendment are in `data/raw/npoo_ki/`. Obrasci 2–5 and Prilozi 1–7 (2nd amendment)
  and the page text come from the laptop `npoo/komercijalizacija` folder.

## Tranzicija 2022: NPOO.C1.1.1.R4-I1.01 (pozivi/13, 622 Q&A)

| Date | Event |
|---|---|
| 28.07.2022 | 1st amendment: more eligible sectors. Submission window 01.09.2022 11:00 to 19.12.2022 11:00. The previous documentation stops being valid on that day. |

There is no 2nd amendment. Check the original publication date and the original deadline in the original UzP.

## Tranzicija 2024: NPOO.C1.1.1.R4-I1.02 (pozivi/108, 406 Q&A)

Published 06.06.2024 17:00. Submission opened 13.09.2024 11:00. Final deadline 30.06.2025 11:00.
Allocation EUR 145,000,000. Grants range from EUR 70,000 to EUR 4,645,200.

| Date | Event | Documents affected | Natural S3 (outdated) candidate |
|---|---|---|---|
| 06.06.2024 | Call published | all, original | — |
| 12.06.2024 | Obrazac 4 corrected: date cell formatting (V1) | Obrazac 4 | weak |
| 12.07.2024 | Notice: submission start moved from 15.07.2024 to 13.09.2024 11:00; 1st amendment announced | notice only | **yes**: start date |
| 15.07.2024 | 1st amendment; previous docs invalid | UzP; Obrasci 2, 3, 4, 5, 6, 6a, 6b, 7, 9; Prilog 3 (the page also has `_1_izmjena` files for Obrazac 8 and Prilozi 1–6; diff them) | yes |
| 24.07.2024 | Corrected UzP_1.izmjena (**chapter renumbering**) and Obrazac 3_1 izmjena (row for year n-3 added) | UzP, Obrazac 3 | **yes**: Obrazac 3 n-3; **risk**: chapter numbers cited in Q&A may follow the old numbering |
| 07.10.2024 | Notice: EUR 76,775,341.70 requested so far | notice only | time-varying fact |
| 03.12.2024 | Notice: amendment announced to extend the deadline to 31.05.2025 | notice only | — |
| 30.01.2025 | 2nd amendment (posted 31.01.2025): deadline extended to 31.05.2025; new eligible costs under GBER Art. 41 (renewable hydrogen, high-efficiency cogeneration); GFI-POD / DOH rule changed to the last year with official data (GFI-POD 2024 allowed for 2025 submissions); previous docs invalid | UzP, all Obrasci and Prilozi (`_2_izmjena`) | **yes**: deadline, Art. 41 costs, GFI year |
| 25.02.2025 | Notice: 71% of the allocation requested; 189 proposals, 18 from mid-caps | notice only | time-varying fact |
| 14.03.2025 | Notice: 72%; 197 proposals, 23 from mid-caps | notice only | time-varying fact |
| 31.03.2025 | Notice: GFI-POD 2024 AOP codes changed. Energy costs AOP 264 (was 262), AOP 129 (was 128), AOP 130 (was 129). Formula ei = AOP264 / (AOP129 + AOP130) × 100 | **notice only, the call documents are unchanged** | **yes, strong**: the change exists only in a notice |
| 31.03.2025 | Notice: updated EU emblem guidelines | notice only | weak |
| 17.04.2025 | Notice: 3rd amendment announced, deadline to 30.06.2025 | notice only | — |
| 23.04.2025 | 3rd amendment: deadline extended to 30.06.2025; only the UzP changes | UzP (`_3.izmjena`) | **yes**: deadline chain (original → 31.05.2025 → 30.06.2025) |
| 10.07.2026 | Information on signed contracts (PDF) | — | — |

### Implications

- Notices have to go into the corpus as dated documents with `valid_from`, because some changes
  (the AOP codes) appear only there.
- Assign each Q&A answer to the version that was valid on its answer date, if the Q&A PDF has dates.
- Map cited chapter numbers to the UzP version that was valid when the answer was given
  (renumbering on 24.07.2024).
- The page offers only the corrected 1st amendment (24.07.2024). The uncorrected version of 15.07.2024 is not available.
- Expected documents on the page: Obrasci 30 (10 × 2nd amendment, 9 × 1st amendment + corrected Obrazac 3,
  10 × original), Prilozi 18, UzP 4, contracts info 1, and the Q&A PDF.

## External legal acts: changes between Tranzicija 2022 and Tranzicija 2024

Added 17 Nov 2026 (`docs/decisions.md`). The Tranzicija 2022 Q&A was answered between 04.07.2022
and 12.12.2022, the Tranzicija 2024 Q&A between 12.06.2024 and 18.06.2025. Four external acts
that both calls' answers cite changed in between, so the same question can have a different
correct answer in the two calls: **natural version conflicts**. Texts and dates:
`data/raw/legal/`, `data/raw_manifest.tsv`.

| In force | Change | Act | Version before (Tranzicija 2022) | Version after (Tranzicija 2024) |
|---|---|---|---|---|
| 01.07.2023 | Commission Regulation (EU) 2023/1315 amends GBER (also extends it to 31.12.2026) | EU 651/2014 (GBER) | consolidated 02014R0651-20210801 | consolidated 02014R0651-20230701 |
| 31.08.2023 | NN 96/2023 amends the rulebook | Pravilnik o sustavu za praćenje, mjerenje i verifikaciju ušteda energije | NN 98/21 + 30/22 | NN 98/21 + 30/22 + 96/23 |
| 30.12.2023 | NN 155/2023 amends the rulebook | Pravilnik o jednostavnim i drugim građevinama i radovima | NN 112/17 … 31/20 + 74/22 | … + 155/23 |
| 01.01.2024 | de minimis regulation replaced | EU 1407/2013 → EU 2023/2831 | 1407/2013 (consolidated 02013R1407-20200727) | 2023/2831 |

Also found while downloading (not in the list above; candidates to check):

- **17.05.2023, GBER corrigendum C5** (32014R0651R(16), HR version) — **change type `corrigendum`,
  not an amendment**: a correction of the Croatian translation, legally valid from the start
  (ab initio). Art. 17(4) read "Nematerijalna imovina mora ispunjavati **jedan od** sljedećih
  uvjeta", corrected to "**sve** sljedeće uvjete". The consolidated text published for
  01.08.2021–24.05.2023 has the old wording. Labelled separately from amendments: before
  17.05.2023 the published Croatian text and the legally valid rule differed. Affected Q&A:
  KI 4.1 and 2.35 (see `thesis/notes/2026-11-17-intangible-assets.md`).
- **01.01.2025, Zakon o gradnji NN 145/2024**: a change *during* Tranzicija 2024 (answers from
  12.06.2024 to 18.06.2025), plus provisions of NN 125/2019 that only took effect on 01.01.2025.

### Natural case: the savings rulebook cited without NN 96/23 in Tranzicija 2024 UzP

Checked 18 Nov 2026 (PDF text layer of all four UzP versions). The Pravilnik o sustavu za
praćenje, mjerenje i verifikaciju ušteda energije was amended by NN 96/2023 (in force
31.08.2023), before the call opened.

| UzP version (valid) | Places citing the rulebook | Citation |
|---|---|---|
| original (06.06.2024–15.07.2024) | p. 9, 15, 34, 47, 70 (×2) | **all six without 96/23**: "NN 98/21, 30/22" |
| amend1_corr (24.07.2024–30.01.2025) | p. 9, 15, 47 | "NN 98/21, 30/22, 96/23" (96/23 added, highlighted on p. 47) |
| | p. 34, 71 (×2) | still "NN 98/21, 30/22" |
| amend2 (30.01.2025–23.04.2025) and amend3 (23.04.2025–30.06.2025) | p. 9, 16, 49 / p. 35, 73 (×2) | same as amend1: three places with 96/23, three without |

Two natural cases for the benchmark:

1. **Outdated reference at publication**: the original UzP cites a rulebook version already
   superseded when the call opened (outdated evidence inside an official, valid document).
2. **Inconsistency within one version**: from the first amendment on, the same UzP cites the
   rulebook both with and without NN 96/23 (a natural internal contradiction about which
   version applies; the text in force is the one with 96/23).

Any question about the savings calculation or the Proračun ušteda answered after 31.08.2023 should
rely on the version with 96/23.

**Use in the benchmark (decision 18 Nov 2026):** case 2 is a natural example for the
contradictory-information scenario: in the 1st amendment of the Tranzicija 2024 UzP (and in
amendments 2 and 3), NN 96/23 is added in 3 of 6 places, so one valid version contradicts itself
about the rulebook version.

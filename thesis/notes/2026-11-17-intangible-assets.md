# 2026-11-17: Q&A on the conditions for intangible assets (GBER Art. 17(4), corrigendum C5)

## Why

GBER corrigendum C5 (32014R0651R(16), SL L 132, 17.05.2023) corrects the Croatian translation of
Art. 17(4): "Nematerijalna imovina mora ispunjavati **jedan od** sljedećih uvjeta" →
"**sve** sljedeće uvjete". It is a corrigendum (change type `corrigendum`, legally valid ab
initio), not an amendment: before 17.05.2023 the published Croatian text and the valid rule
differed. KI and Tranzicija 2022 were answered before the corrigendum.

## Method

Search in `data/processed/{npoo_ki,npoo_tranzicija_2022}/qa_items.jsonl` (question, answer,
addenda) for "nematerijaln*" (KI 23 questions, Tranzicija 2022 46), then manual reading of every
hit whose context mentions the conditions (exclusive use, amortisation, market conditions / third
parties, 3/5 years). Mentions of intangible assets only as a cost category or in the definition of
initial investment (GBER Art. 2(49)/(51)) are not counted. Also checked: the condition text in the
UzP of each call.

## Result

**UzP.** Only the KI UzP (2nd amendment, p. 23) states the conditions: "Nematerijalna imovina
prihvatljiva je ako ispunjava sljedeće uvjete: (a) … isključivo u poslovnoj jedinici …; (b) …
amortizira; (c) … po tržišnim uvjetima od treće osobe nepovezane s kupcem; i (d) … najmanje pet
godina ili tri godine u slučaju MSP-ova" — neither "jedan od" nor "sve", but conjunctive ("i (d)").
The Tranzicija 2022 and 2024 UzPs do not state these conditions.

| Call | Q&A | Code | Received | Answered | What it says about the conditions | Relevance |
| --- | --- | --- | --- | --- | --- | --- |
| KI | **4.1** | 31tPkiIP | 20.04.2022 | **27.04.2022** | Asks whether all conditions (a)–(d) quoted from the UzP must be met; answer: "Da, sva četiri uvjeta moraju biti zadovoljena" | **Direct**: the official answer gives the corrected reading ("sve") a year before C5, while the published Croatian GBER said "jedan od" |
| KI | **2.35** | 2FRUpN9 | 08.05.2022 | **16.05.2022** | Question 4 quotes conditions (a)–(d) from the UzP ("ako zadovoljava sve uvjete"); answer: the conditions concern regional aid (Art. 14), purchase of the innovation itself is not eligible | Direct (question), indirect (answer does not say one vs all) |
| KI | 2.24 / 2.25 (duplicates) | 2427quK2t / 241iU1UIL | 27.04.2022 | 06.05.2022 | Intangible assets under regional aid must be "isključivo povezana s provedbom pojedine projektne aktivnosti" | Partial: condition (a) only |
| KI | 3.15 | 866v2kTI | 22.04.2022 | 03.05.2022 | Same wording as 2.24 | Partial: condition (a) only |
| Tranzicija 2022 | 5.152 | 13lyyMvY | 18.10.2022 | 14.11.2022 | Question: is a rented (not amortised) intangible asset eligible? Answer refers to UzP 2.7 / 2.10 and gives no opinion ("bez uvida…") | Indirect: touches condition (b); answer does not address it |

No Tranzicija 2022 answer states the Art. 17(4) conditions or the one-vs-all question.

## Use

- **KI 4.1** is a strong example for the paper: an official answer that is correct under the
  corrected rule, given while the official Croatian translation of GBER said the opposite.
  Candidate for a natural `corrigendum` case in S3 (evidence: the 2021-08-01 consolidated text vs
  corrigendum C5), labelled separately from amendments.
- KI 4.1 and 2.35 are in the pilot pool (`external_only = false`; 4.1 cites Prilog 4, 2.35 the UzP).

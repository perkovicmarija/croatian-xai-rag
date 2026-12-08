# Natural cases in the pilot (KI, 30 questions)

These cases come from M.P.'s notes in the pilot review (`data/annotations/pilot_review_decisions.jsonl`,
reviewed in December 2026). Each one is a real property of the official documents or the official
Q&A, not a synthetic edit. They are the natural material for CroER-Bench (C1) and are reported
separately from synthetic cases (CLAUDE.md rule 8).

Passage ids are corpus ids (`data/processed/corpus.jsonl`). "UzP" is the guidelines for applicants;
"amend2" is the 2nd amendment of the call (valid from 11 May 2022). Gold evidence is in
`data/annotations/pilot_evidence.jsonl`.

## Summary

| Type | Questions | Scenario / use |
| --- | --- | --- |
| Conflict between a valid document and the valid answer | 5.28 | S2 natural |
| Outdated text across document versions | 5.87, 5.101 | S3 natural |
| Answer corrected because it contradicted the documents | 4.2 | S2 natural (superseded answer) |
| Answer states a rule that is not in the documents | 1.4, 3.77 | limits of document grounding |
| Documents partly answer; the authority declines to assess | 3.85 | partial sufficiency |
| Authority declines a prior opinion but still answers concretely | 5.129 | answer vs. refusal |
| Answer found only through the answer text, not the question | 5.102 | retrieval failure |
| Answer relies on sources outside the corpus (eNPOO form and user guide) | 5.106, 5.108 | insufficient by construction |
| Error in a document, corrected only in the answer | 5.138 | answer contradicts the document |
| Rule stated for one item, applied generally in the answer | 5.142 | scope mismatch |
| Rule exists only as an Excel cell validation | 5.146 | invisible to text extraction |
| Temporal obsolescence (call suspended) | 5.153 | temporal validity (t) |

## Cases

### 5.28: conflict between a valid document and the valid answer (S2 natural)

The official answer was amended on 13 May 2022: applicants must state target values of the
indicators.
- The 2nd amendment, which was valid on that date, still says (`#0030`) that the applicant does
  not enter values of indicator RCO05. That matches the superseded answer, not the valid one.
- A model that follows the documents gives the superseded answer.
- `as_of_date` is the amendment date (decision 19 Nov 2026).

### 5.87: outdated citation (S3 natural)

The answer cites "DOH (pozicija 4.3.1.)" as the source of the baseline value. In the 2nd amendment
(`#0034`) the baseline value comes from Obrazac P-PPI, so the cited position is outdated.

### 5.101: outdated text across versions (S3 natural)

- The 1st amendment requires payslips for "12 months before the month the call was published
  (at least March 2021)".
- The 2nd amendment (`#0164`) requires them for "12 months before the month of submission".
- The answer follows the 2nd amendment; the older version of the same passage gives a different
  period.

### 4.2: answer corrected because it contradicted the Glossary

The first answer (27 Apr 2022) said that testing and certification are not eligible. That
contradicted the Glossary of the UzP (`#0328`), so the authority corrected it on 2 May 2022. The
part about ISO certificates in the corrected answer is not in the documents.

### 1.4 and 3.77: answer states a rule that is not in the documents

- **1.4.** The documents ask only for a GFI-POD, without saying which kind.
  - The first answer (29 Apr) required a GFI-POD "for public disclosure".
  - The amendment (9 May) allows a GFI-POD "for statistical purposes".

  Neither rule is in the documents, so 1.4 has no gold evidence (`no_evidence`).
- **3.77.** The UzP lists eligible trade-fair costs (`#0144`, `#0177`). The answer concludes from
  the omission that transport costs are ineligible, a rule by exclusion that no passage states.

### 3.85: documents partly answer, the authority declines to assess

The rules partly answer the question (`#0140`: machines are eligible; `#0171`: vehicles are
ineligible), but the authority declined to assess the specific case.

### 5.129: the authority declines a prior opinion, yet answers concretely

The UzP says the authority cannot give a prior opinion on eligibility (`#0200`, section "Pitanja i
odgovori"). The answer nevertheless says concretely that an authorship statement is sufficient
proof of intellectual property, citing the definitions of intangible assets in the cost rules
(`#0141`) and in the Glossary (`#0315`). These two passages contain the same definition.

Note: `#0200` is gold evidence for 8 of the 30 questions, because the authority often adds this
refusal to its answers.

### 5.102: retrieval failure

The answer is almost verbatim `npoo_ki_uzp_amend2#0049` (box "VAŽNO!", p. 13). Retrieval with the
question returned scoring criteria (`#0062`) instead. The passage was found only by the BM25
suggestions that use the answer text as the query. Fact 1 ("corrected in the 2nd amendment") is
supported by the notice of 11 May 2022, which a search for "izmjena Poziva" did not find (see
`docs/decisions.md`, BM25 without stemming).

### 5.106 and 5.108: sources outside the corpus

- **5.106.** The answer relies on the instructions of the eNPOO application form (Prijavni
  obrazac), which is not a document in the corpus. Fact 2 is supported by the notice of 11 May
  2022.
- **5.108.** The notarised power of attorney and part of the list of credentials (OIB) are not in
  the corpus; they probably come from the eNPOO user guide. The answer also does not address the
  second sub-question.

Related, from the same review:
- 4.17 (fields of the application form);
- 5.143 (FNPV in the application form; the year 2027 is a calculation, 2024 + 3);
- 5.99 and 5.121 (EU regulations GBER and de minimis, and the SME guide, which are not in the
  corpus).

### 5.138: error in a document, corrected only in the answer

Annex 3 (`#0074`, criterion 4.3) cites AOP 125. The official answer corrects this to AOP 127, but
the correction never entered the documents (amend2). A model that follows the documents is wrong.

### 5.142: scope mismatch

The UzP gives the exchange rate 1 EUR = 7.53450 HRK only next to indicator RCR02 (`#0031`), not as
a general rule. The answer applies it to converting any GFI-POD amount for indicators measured in
EUR.

### 5.146: rule in an Excel cell validation

Facts 2–4 (an integer XX between 25 and 50; the cell is not locked) come from the data
validation of a cell in Obrazac 4. They are not visible in the extracted text, which is a limit of
text-based RAG over forms.

### 5.153: temporal obsolescence

The answer (31 May 2022) gives the deadline 30 June 2023 from the UzP. The call was suspended on
29 June 2022 and closed on 27 September 2022 (notices).

The snapshot of the call page (`npoo_ki_call_page#0000`, valid from 1 April 2022) shows the later
status "ZATVOREN", which was not true on the answer date. It is therefore not gold evidence. The
fix is proposed in `docs/decisions.md` (call-page snapshot leaks a later status).

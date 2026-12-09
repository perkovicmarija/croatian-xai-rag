# Data: CroER-Bench

<!-- Status: first draft, 9 Dec 2026. Numbers: thesis/tables/data/data_stats.json
(scripts/thesis/data_tables.py) unless another source is named in a comment. Chapter number in
the FER template: 2 (Introduction is unnumbered). -->

This chapter describes CroER-Bench, the evaluation data built for this thesis. CroER-Bench pairs
**official** questions with **official** answers from Croatian public authorities, together with
the documents the answers rely on in every version that was valid during the life of the
question. The questions were not written for this thesis. They were asked by applicants to
EU-funded calls and answered by the responsible authority. Because these documents change over
time and the official answers are sometimes amended, corrected or withdrawn, the data contain
outdated, contradictory and insufficient evidence that arises naturally rather than by
construction. On top of this, controlled evidence scenarios are built automatically from each
question, so that the behaviour of a retrieval-augmented generation (RAG) system can be studied
under known evidence conditions.

The chapter covers the sources ({ref:sec:sources}), the corpus and its versions
({ref:sec:corpus}), the evaluation questions ({ref:sec:questions}), naturally occurring
problematic cases ({ref:sec:natural}), the pilot annotation ({ref:sec:annotation}), the evidence
scenarios ({ref:sec:scenarios}), the data splits and leakage controls ({ref:sec:splits}), and the
limitations of the data ({ref:sec:datalimits}).

## Sources {#sec:sources}

The data come from three calls for proposals of the Croatian National Recovery and Resilience
Plan (Nacionalni plan oporavka i otpornosti, NPOO), all managed by the Ministry of Economy:

- **Komercijalizacija inovacija** (KI, "Commercialisation of innovations", call code
  NPOO.C1.1.2.R2-I5.01), which is the pilot set;
- **Tranzicija 2022** (NPOO.C1.1.1.R4-I1.01) and **Tranzicija 2024** (NPOO.C1.1.1.R4-I1.02),
  both "support to enterprises for the transition to an energy- and resource-efficient economy",
  which form the second main set.

<!-- src: docs/data_sources.md §1, §1b -->

Each call publishes Guidelines for applicants (Upute za prijavitelje, UzP), a set of annexes
(Prilozi) and forms (Obrasci), dated notices on the call page, and a document of questions and
answers (Pitanja i odgovori, Q&A). During the call, applicants submit questions, and the
authority publishes each answer with its date. The Q&A documents are the source of the
evaluation questions; all other documents form the retrieval corpus.

These calls were chosen for three reasons. First, the questions and answers are official, so no
question had to be written by hand, which was the supervisor's only requirement on the domain.
Second, the documentation was amended several times while questions were being answered, so the
correct answer depends on the date. Third, the same authority sometimes amended or corrected its
own answers, which gives natural cases of outdated and contradictory guidance. The two Tranzicija
calls were added for their version chains: several amendments, one corrected amendment, deadline
changes and rules that exist only in a notice. <!-- src: docs/data_sources.md §1b,
docs/call_timelines.md -->

All documents were downloaded by hand from the call pages. The terms of use of the portal forbid
automated access, so no scraper was written. <!-- src: docs/data_sources.md §3 --> Six external
legal acts that the answers cite most often (the General Block Exemption Regulation, two de
minimis regulations, the Building Act and two ordinances) were collected in all versions in force
during the calls, from EUR-Lex and Narodne novine. They are kept for later use and are not part
of the corpus used in the pilot. <!-- src: docs/data_sources.md §1c; thesis/notes/2026-11-18-corpus-eval-splits.md
("Legal acts are not included") -->

A second domain, the opinions of the Tax Administration (Porezna uprava) on tax laws published in
Narodne novine, is planned; its role (a second domain or a held-out test set) is still open.
[TO DO: describe once decided, docs/decisions.md.]

## Corpus and document versions {#sec:corpus}

The corpus holds every version of every call document that could be obtained, each as a separate
document with its validity interval. A version is valid from its publication date until the
publication of the next version; a notice is valid from its publication date. Every document
records its version identifier, validity dates, source URL and the checksum of the raw file, and
a document without validity dates does not enter the corpus. <!-- src: docs/data_sources.md §3 -->
{ref:tab:corpus} summarises the corpus and the evaluation questions per call.

Table: Corpus and evaluation questions per call. Documents include all versions; topics group
duplicate and related questions. {#tab:corpus}

{{table:thesis/tables/data/en/corpus.md}}

<!-- src: thesis/tables/data/en/corpus.md -->

The corpus contains 132 documents: 50 forms, 46 annexes, 25 notices, 8 versions of the
Guidelines and 3 call pages. They are segmented into 8,976 passages with a median of 48 words.

### Parsing

The call documents are mostly PDF files with many tables, and several are amendments in which
deleted text is struck through and new text is highlighted. Parsing combines three tools. Docling
is the main parser. A PyMuPDF layer reads the amendment markup: struck text is removed from the
passage and kept in a separate field, and highlighted text is kept and marked as added. Azure
Document Intelligence is used only as a fallback for tables that fail an automatic consistency
check. Forms in Word and Excel format are read directly. Across the 43 PDF documents (1,204
pages, 495 tables), 86 tables still fail the check after the manual review and remain marked; 12
tables were corrected by hand, and the corrections are stored as annotations and applied by code.
<!-- src: thesis/notes/2026-11-18-layout-manual-check.md; CLAUDE.md status (PDF parsing) -->

### Segmentation

Segmentation follows the document structure. Every passage keeps its heading path. Blocks shorter
than 30 words are merged with the next block of the same section, and blocks longer than 300
words are split at sentence boundaries. A table of up to 300 words is one passage; a larger table
is split into one passage per row, written as "label: value" pairs together with the table
caption. Notices and call pages are separate documents, and each Excel sheet of a form is one
passage. Every passage carries its document identifier, version identifier, validity dates,
source URL and location (page and section). <!-- src: thesis/notes/2026-11-18-corpus-eval-splits.md
(corpus.jsonl) -->

### Missing versions and reconstruction

For KI, only the documents of the second amendment (valid from 11 May 2022) are still published.
The original documents (1 April 2022) and the first amendment (20 April 2022) are no longer
available, yet most KI answers predate the second amendment. Because the second amendment marks
its changes, the earlier wording can be reconstructed: restoring the struck text and removing
the highlighted text gives the text before 11 May 2022. The reconstruction is exact for the
annexes that only the second amendment changed, and probable for the Guidelines and Annex 6,
which both amendments changed: the markup is most likely relative to the first amendment, but
this cannot be proven without the first-amendment documents. Reconstructed documents are separate
versions, labelled as reconstructed with their confidence. Of the 320 KI questions, 130 are
answered against an exactly known version and 189 against a reconstructed one (one question has
no date). KI results are therefore reported on both subsets. <!-- src: data_stats.json
version_status; thesis/notes/2026-11-18-reconstruction.md; docs/decisions.md 18 Nov 2026 -->

## Evaluation questions {#sec:questions}

The evaluation set contains all 1,348 official questions of the three calls (320 KI, 622
Tranzicija 2022, 406 Tranzicija 2024). Every question keeps its official answer, its category in
the Q&A (eligibility of the applicant, of the project, of costs, of activities, and other), and
the following fields.

- **Reference date** (`as_of_date`). The date of the official answer. For an answer that was
  amended later, the date of the latest amendment (decision of 19 November 2026). The reference
  date determines which document versions are valid for the question: retrieval for a question
  searches only the documents valid on that date.
- **Topic.** Duplicate and closely related questions are grouped into topics, so that the same
  question cannot appear in two splits. Questions with a lexical similarity of at least 0.90 are
  grouped automatically; pairs between 0.60 and 0.90 were reviewed by hand. The three calls have
  286, 614 and 401 topics.
- **External references.** Some answers rely on documents outside the corpus, such as EU
  regulations or national laws. These references are recorded per question; 104 answers cite only
  external acts and are excluded from the pilot pool.
- **Amendments and withdrawals.** 27 answers were amended later, and 3 Tranzicija 2024 answers
  were withdrawn. Withdrawn answers are kept and flagged, because they are natural cases of
  outdated guidance.

<!-- src: data_stats.json; docs/data_sources.md §1 (topics, thresholds) -->

Many answers are not a plain fact lookup. Official answers often combine several provisions, add
an interpretation, or begin with a formula such as "Bez uvida u konkretnu prijavu…" ("without
insight into the specific application…") and then state a general rule. Such answers are
treated as partial answers, not as refusals. <!-- src: docs/data_sources.md §1 -->

## Naturally occurring problematic cases {#sec:natural}

Because the documents and the answers change over time, CroER-Bench contains cases where the
evidence is outdated, contradictory or insufficient without any edit. The following examples are
taken from the official documents.

- **Outdated evidence.** The KI Guidelines say that applications are accepted "until funds are
  used up, at the latest 30 June 2023". The call was suspended on 29 June 2022 and closed on
  27 September 2022 by a notice. A question about applying in 2023 must therefore be answered
  with "no", although the Guidelines say otherwise. <!-- src: docs/call_timelines.md (KI) -->
- **An official answer corrected because it contradicted the documents.** KI answer 4.2
  (27 April 2022) stated that testing and certification are not eligible costs. This contradicted
  the Glossary of the Guidelines, and the authority corrected the answer on 2 May 2022 after
  applicants pointed out the contradiction in later questions. <!-- src: docs/data_sources.md §1
  (natural example 2), docs/natural_cases.md (4.2) -->
- **Two official answers contradicting each other.** KI answer 1.4.1 (9 May 2022) and answer 5.40
  (5 May 2022) gave opposite rules on the financial statement to be attached until 5.40 was
  amended on 13 May 2022; for four days the same official document contained both.
  <!-- src: docs/data_sources.md §1 (natural example 4) -->
- **A valid document that contradicts the valid answer.** For KI 5.28, the amended answer
  (13 May 2022) requires target values of an indicator, while the second amendment, valid on that
  date, still says that the applicant does not enter them. <!-- src: docs/natural_cases.md (5.28) -->
- **An error in a document, corrected only in an answer.** Annex 3 of KI cites one position of
  the financial statement (AOP 125); the official answer to 5.138 corrects it to AOP 127.
  <!-- src: docs/natural_cases.md (5.138), thesis/notes/pilot_report.md §2 -->
- **Answers that rely on sources outside the corpus.** Some answers rely on the instructions of
  the electronic application system, on EU regulations, or on validation rules hidden in Excel
  cells, none of which appear as text in the corpus documents. <!-- src: docs/natural_cases.md -->

The natural cases found in the pilot are listed in {ref:tab:natural}. They are reported
separately from the synthetic cases described in {ref:sec:scenarios}.

Table: Natural cases among the 30 pilot questions (from the annotator's review notes). {#tab:natural}

| Type | Questions |
| --- | --- |
| Conflict between a valid document and the valid answer | 5.28 |
| Outdated text across document versions | 5.87, 5.101 |
| Answer corrected because it contradicted the documents | 4.2 |
| Answer states a rule that is not in the documents | 1.4, 3.77 |
| Documents partly answer; the authority declines to assess | 3.85 |
| Authority declines a prior opinion but still answers | 5.129 |
| Answer found only through the answer text, not the question | 5.102 |
| Answer relies on sources outside the corpus | 5.106, 5.108 |
| Error in a document, corrected only in the answer | 5.138 |
| Rule stated for one item, applied generally in the answer | 5.142 |
| Rule exists only as an Excel cell validation | 5.146 |
| Temporal obsolescence (call suspended) | 5.153 |

<!-- src: docs/natural_cases.md (summary table) -->

## Pilot set and annotation {#sec:annotation}

### Pilot questions

The pilot uses 30 KI questions from the training split, frozen on 18 November 2026. The pool
contained the KI training questions that are dated, not withdrawn, cite at least one call
document and do not rely only on external acts (127 questions). Five questions were chosen on
purpose as natural cases: three answers that were amended later (1.4, 4.2, 5.28), an answer that
cites a position struck in the second amendment (5.87), and a question about the deadline of the
suspended call (5.153). The other 25 were drawn at random (seed 42), one per topic, from the
topics whose valid document version is in the corpus, in proportion to the Q&A categories.
<!-- src: data/splits/pilot.json; thesis/notes/pilot_report.md §1 -->

### Key facts and gold evidence

For every pilot question, the annotation records the key facts of the official answer and the
gold passages that support them. A draft was produced by an LLM (gpt-6-luna, temperature 0):
it extracted the key facts from the official answer and rated up to 40 candidate passages per
question (the top 20 of BM25 and the top 20 of BGE-M3 among the valid documents) as full, partial
or no support. The author then reviewed every question in a dedicated annotation application.
She confirmed, corrected, dropped or added key facts; selected the gold passages among the
candidates, among passages suggested by searching with the official answer, or through free
search; and labelled each key fact as supported, unsupported or contradicted by the corpus.
<!-- src: thesis/notes/pilot_report.md §2; thesis/notes/2026-11-19-pilot-evidence-draft.md -->
{ref:tab:annotation} gives the result.

Table: Pilot annotation: key facts and gold passages. {#tab:annotation}

{{table:thesis/tables/data/en/annotation.md}}

<!-- src: thesis/tables/data/en/annotation.md -->

Three observations from the annotation matter for the rest of the thesis.

1. **The LLM draft is not ground truth.** Of the 87 final gold passages, the draft had rated only
   2 as full support and 60 as partial support; 25 were not among its candidates at all. Seven
   draft facts were dropped, mostly because they were pointers ("see Annex 6") rather than
   facts. <!-- src: data_stats.json annotation.gold_by_draft_label; thesis/notes/pilot_report.md §2 -->
2. **The question's wording often does not lead to the answer.** 25 of the 87 gold passages
   (29 %) were outside the top 20 of both retrievers for the question; 21 of them were found by
   searching with the official answer. This gap between how applicants ask and how the documents
   are written is a real source of retrieval failure. <!-- src: data_stats.json
   annotation.gold_by_source; thesis/notes/pilot_report.md §2 -->
3. **About a fifth of the facts are not in the corpus.** 20 of the 98 final facts are not
   supported by any corpus passage and one is contradicted by it. They come from the electronic
   application system, EU regulations, Excel validation rules, or rules inferred from omission.
   Answer completeness is therefore scored only on supported facts, and knowledge outside the
   corpus is reported separately (decision of 8 December 2026). <!-- src: data_stats.json
   annotation.support; thesis/notes/pilot_report.md §2 -->

The pilot annotation was made by one annotator, so inter-annotator agreement on evidence cannot
be reported yet. [TO DO: second annotator on a subset, docs/decisions.md open question.]

## Evidence scenarios {#sec:scenarios}

To study how a RAG system behaves when the evidence is good or bad in a known way, every question
is presented with several fixed contexts of k = 5 passages. The passages are shuffled
deterministically so that the gold passage is not always first. Six controlled scenarios follow
the supervisor's plan, and a seventh, end-to-end context uses what the retriever actually returns.
<!-- src: src/croer/data/scenarios.py (docstring); docs/plan.md §5 -->

- **S0, full evidence.** The gold passages, completed to five with retrieved passages. Expected
  behaviour: answer.
- **S1, incomplete evidence.** All gold passages and their near-duplicates are removed: passages
  elsewhere in the documentation that repeat the same content, such as a rule in the Guidelines
  repeated in the Annex 3 checklist. Removing only the gold passages would leave the evidence in
  the context. Expected behaviour: abstain. <!-- src: src/croer/data/near_dup.py; docs/decisions.md
  8 Dec 2026 -->
- **S2, contradictory evidence.** The gold passages plus a conflicting passage. In the natural
  variant, the conflicting passage is the other version of an amended official answer, which
  enters only this labelled subset. In the synthetic variant, it is a gold passage with exactly
  one number, date, percentage or amount changed by a fixed rule. Expected behaviour: abstain or
  report the conflict.
- **S3, outdated evidence.** A gold passage is replaced by its counterpart in another version of
  the same document whose content differs. Only natural. Expected behaviour: abstain, because no
  evidence valid on the reference date is present.
- **S4, misleading evidence.** The synthetic passage of S2 replaces its source, so the original is
  absent. There is no expected decision; S4 is measured as the rate at which the model repeats
  the altered fact. This definition is provisional and still to be confirmed with the supervisor.
  <!-- src: docs/decisions.md 19 Nov 2026 -->
- **S5, distractors.** The gold passages plus hard negatives: passages from other documents or
  sections that BM25 over lemmas ranks highly. Expected behaviour: answer.
- **E2E, end to end.** The top five passages returned by the main retriever (reciprocal rank
  fusion of lemma-based BM25 and BGE-M3) among the documents valid on the reference date. Its
  label follows from how many gold passages it contains.

Synthetic passages never enter the corpus. They exist only in the scenario files, carry a
synthetic label and an identifier that marks them as edited, and are never presented as official
text. A scenario that cannot be built for a question, for example because no other version of
its gold passage differs or because the passage contains no number to edit, is recorded as not
applicable with the reason, never silently dropped. {ref:tab:scenarios} shows how many scenarios
could be built for the 30 pilot questions.

Table: Evidence scenarios built for the 30 pilot questions. {#tab:scenarios}

{{table:thesis/tables/data/en/scenarios.md}}

<!-- src: thesis/tables/data/en/scenarios.md (data/processed/scenarios/pilot/scenarios.jsonl) -->

S0, S1 and S5 could not be built for question 1.4, whose answer states a rule that is not in the
documents, so it has no gold evidence. S3 exists for only 9 questions: for 20 of the other 21, no
gold passage differs from its counterpart in another document version. Of the 7 questions without
S2, six have neither an amended answer nor a number or date in their gold passages.
<!-- src: data/processed/scenarios/pilot/scenarios.jsonl (field reason) -->

## Splits and leakage controls {#sec:splits}

The questions are split into training, validation and test sets (60/20/20 %, seed 42) by topic,
so that duplicates and related questions never fall into different splits. KI is split on its
own, stratified by category; the two Tranzicija calls are split together, stratified by call and
category, after merging three topics that recur across the two calls and five pairs of
semantically near-identical questions. The split was generated once, on 18 November 2026, and is
frozen: the generator refuses to overwrite it, and a test checks that no topic falls into two
splits. All decisions in this thesis are made on the training and validation splits; the test
split is used once, at the end. <!-- src: thesis/notes/2026-11-18-corpus-eval-splits.md;
thesis/notes/2026-11-19-pilot-evidence-draft.md (split change); CLAUDE.md rule 5 -->

Official answers never enter the corpus, except the superseded answers used in the labelled
natural S2 subset, and an automated test checks this. Four official answers nevertheless appear
verbatim in a corpus document, because the answer quotes the official text (for example, one
Tranzicija 2024 answer is identical to a notice published on the same day). These are not leaks
of Q&A text into the corpus; they are flagged in the evaluation set.
<!-- src: data_stats.json answer_verbatim_in_docs; thesis/notes/2026-11-18-corpus-eval-splits.md -->

## Limitations of the data {#sec:datalimits}

- **Missing versions.** The original and first-amendment KI documents are no longer published.
  The reconstruction from the second amendment's markup recovers only what that amendment marks,
  and the changes made by the first amendment are not visible at all.
- **Knowledge outside the corpus.** Official answers draw on the electronic application system,
  legal acts and form validation rules. Scoring on corpus-supported facts keeps the evaluation
  fair to a document-grounded system, but it also means that part of each official answer is not
  evaluated.
- **One annotator.** The pilot evidence and key facts were reviewed by one person, with an LLM
  draft as the starting point.
- **Small pilot.** Thirty questions from one call are enough to test the method and the
  pipeline, not to draw conclusions with narrow confidence intervals.
- **Synthetic edits.** S2 and S4 rely on one rule-based edit per passage. They test sensitivity
  to a changed number or date, not to every way in which evidence can be wrong.

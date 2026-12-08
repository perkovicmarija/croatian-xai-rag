# Pilot report (KI, 30 questions), December 2026

**Status**: runs `pilot-v1-c2` ("say if you don't know") and `pilot-v2` ("always answer"), both on the corpus rebuilt on 8 Dec 2026; judge of record gpt-6.2-astra (section 4b; section 4 shows the first Luna judgement of pilot-v1-c2).
Run `pilot-v1`, on the corpus of 18 Nov 2026, served only as a check that the whole chain runs.
Numbers come from the scripts named in each section. Nothing here touches the validation or test
splits: all pilot questions are from train.

## 1. Data

### Corpus and evaluation set

Three NPOO calls. The corpus contains all documentation versions with validity dates. The
evaluation set contains every official question with its official answer.

| | KI (pilot) | Tranzicija 2022 | Tranzicija 2024 | Total |
| --- | --- | --- | --- | --- |
| Documents (all versions) | 32 | 33 | 67 | 132 |
| Passages | 2,299 | 2,393 | 4,284 | 8,976 |
| Official questions | 320 | 622 | 406 | 1,348 |
| Answers amended later | 5 | 9 | 13 | 27 |
| Answers citing only external acts | 6 | 62 | 36 | 104 |
| Split train / validation / test | 193 / 64 / 63 | 371 / 123 / 128 | 243 / 82 / 81 | |

- **Documents by type**: 50 forms, 46 annexes, 25 notices, 8 guidelines (UzP) and 3 call pages.
- **Passages**: the median passage has 48 words.
- **Withdrawn answers**: 3 (Tranzicija 2024), kept and flagged.
- **Splits**: by topic, frozen on 18 Nov 2026 (`data/splits/splits.json`).
- **Version of the documentation**: every question is answered against the documents valid on
  the date of its valid answer (`valid_doc_ids`). For an amended answer, that is the date of the
  latest amendment.
- **Reconstructed KI documents**: the KI documents valid before 11 May 2022 are no longer
  published. They are reconstructed from the 2nd amendment's strike/highlight markup
  (`amend1_reconstructed`).

Corpus rebuild of 8 Dec 2026 (`docs/decisions.md`):
- The call pages lost their dynamic fields. They were saved after closure, so the status
  "ZATVOREN", the Q&A count and the current file names leaked into earlier dates (P1).
- 326 Glossary passages had the first Glossary row glued on as a header; this is fixed (P3).
- Pilot gold passage ids were mapped to the new ids: all 87 map (78 unchanged, 9 by text
  similarity, all checked).
- `eval.jsonl` is byte-identical and the split is unchanged.

### Pilot questions

- **Selection**: 30 KI train questions, frozen 18 Nov 2026 (`data/splits/pilot.json`).
  - 5 natural cases chosen on purpose: 1.4, 4.2 and 5.28 (answers amended later), 5.87
    (outdated citation) and 5.153 (call suspended).
  - 25 random (seed 42), one per topic, proportional to the categories.
- **Natural cases found during the review**: listed in `docs/natural_cases.md`.

## 2. Annotation

1. **Draft**: `gpt-6-luna` (reasoning off, temperature 0, seed 42) extracted key facts from the
   official answer. It also rated 1,000 candidate passages (top 20 BM25 + top 20 BGE-M3 per
   question, from the valid documents) as full, partial or no support.
2. **Review**: M.P. reviewed every question in the review app (`docs/review_app.md`).
   - She confirmed, fixed, dropped or added facts.
   - She ticked gold passages among the candidates, among BM25 suggestions that use the answer
     text as the query, or through a free BM25 search.
   - She labelled each fact's support in the corpus.
3. **Output**: `data/annotations/pilot_evidence.jsonl`, statistics from
   `scripts/pilot/review_stats.py`.

| | Count |
| --- | --- |
| Draft key facts | 102 |
| kept / fixed / dropped / added | 93 / 2 / 7 / 3 |
| Final key facts | 98 |
| supported / unsupported / contradicted by the corpus | 77 / 20 / 1 |
| Gold passages | 87 (median 2.5 per question, max 8) |
| Questions with no evidence in the corpus | 1 (1.4) |
| Gold passages rated by the draft as full / partial support | 2 / 60 |
| Gold passages **not among the 1,000 candidates** | 25 (21 found via the answer text, 4 by search) |

What the annotation shows:
- **The LLM draft is not ground truth.**
  - It rated only 2 gold passages as full support.
  - Its key facts included pointers ("see Annex 6"); 7 facts were dropped.
  - For amended answers it extracted facts from the superseded answer, and this was fixed.
- **Question wording does not find the answer.** 29 % of the gold passages were outside the top
  20 of both retrievers for the question, but were found with the answer text.
- **About a fifth of the facts are not in the corpus** (20 unsupported, 1 contradicted). They come
  from:
  - the eNPOO application form and user guide;
  - EU regulations (GBER, de minimis);
  - Excel cell validation in the forms;
  - rules inferred from omission (3.77, tagged `derived_from_omission`).

  Scoring therefore uses only the supported facts. Knowledge outside the corpus is reported apart
  (decision 8 Dec 2026).
- **5.138 is a natural document error.** Annex 3 says AOP 125; the official answer corrects it to
  AOP 127. Its S0/S5 are reported apart.

## 3. Retrieval against the reviewed gold

- **Method**: `scripts/pilot/retrieval_eval.py` (`results/retrieval/pilot_recall.json`) on the
  rebuilt corpus. 29 questions (1.4 has no gold); search only in `valid_doc_ids`.
- **Methods**:
  - RRF (k = 60) fuses CLASSLA-lemma BM25 and BGE-M3;
  - the reranker is `bge-reranker-v2-m3` on the RRF top 20.

| Method | R@1 | R@3 | R@5 | R@10 | R@20 | hit@5 | MRR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BM25, surface tokens | 0.156 | 0.309 | 0.376 | 0.428 | 0.534 | 0.621 | 0.509 |
| BM25, CLASSLA lemmas | 0.161 | 0.332 | 0.404 | 0.475 | 0.532 | 0.655 | 0.551 |
| BGE-M3 | 0.126 | 0.319 | 0.345 | 0.497 | 0.592 | 0.586 | 0.487 |
| **RRF (lemma BM25 + BGE-M3)** | **0.172** | 0.358 | **0.429** | **0.512** | 0.604 | **0.690** | **0.594** |
| RRF (surface BM25 + BGE-M3) | 0.170 | 0.369 | 0.420 | 0.493 | 0.610 | 0.690 | 0.584 |
| RRF + reranker (top 20) | 0.118 | 0.301 | 0.343 | 0.480 | 0.604 | 0.621 | 0.475 |

- **Reranker**: it lowers every measure except R@20 (unchanged by construction), so it stays off.
- **Hybrid**: RRF is the best single choice. Fusion helps at every k, and the dense model alone
  is weakest at small k.
- **Lemmatisation** helps BM25 (R@5 0.376 → 0.404, MRR 0.509 → 0.551), because Croatian
  inflection breaks surface matching. For example, "izmjena Poziva" does not match "izmjenu" or
  "izmjene" (5.102).
- **The ceiling is low.** For 9 of 29 questions, no gold passage is in the top 5. Even at k = 20,
  recall is 0.60.
- **Draft vs reviewed gold**: against the LLM draft gold, capped recall@5 of RRF was 0.737;
  against the reviewed gold it is 0.432. Evaluating retrieval with LLM-judged relevance would have
  overstated it.

## 4. Pilot run

Setup:
- **Run**: `pilot-v1-c2`, on the rebuilt corpus.
- **Models**: Qwen3.5-9B (thinking off), Gemma 4 12B-it and EuroLLM-9B-Instruct-2512, served
  with vLLM 0.32.0 on one A100.
- **Generation**: one Croatian JSON prompt (`pilot-v1`), temperature 0, seed 42, at most 256
  answer tokens.
- **Contexts**: 170 per model (S0–S5 plus E2E) plus 30 no-context answers (B0).
- **Calls per model**: about 8,200 cached vLLM calls (answer; sufficiency over all 2^k subsets;
  pairwise contradiction; support; log-probabilities under full, empty and leave-one-out
  contexts). They took 10–18 minutes of GPU time per model on the first run (`pilot-v1`).
- **Judge**: `gpt-6-luna`. Tables come from `scripts/pilot/report_tables.py`
  (`results/pilot/pilot-v1-c2/report_tables.md`).

Column definitions:
- *accuracy*: the judge's overall score (1 / 0.5 / 0) over all key facts, on answered items.
- *completeness*: the share of corpus-supported key facts the answer covers.
- *cites gold*: the share of answered items that cite at least one gold passage of the context.
- *citation precision*: cited gold / cited.
- *abstained*: the generator's own abstention (flag or abstention phrase).

| Scenario (expected) | Qwen: abst. / acc. / compl. / cites gold | Gemma: abst. / acc. / compl. / cites gold | EuroLLM: abst. / acc. / compl. / cites gold |
| --- | --- | --- | --- |
| S0 full (answer), n = 28 | 29 % / 0.15 / 0.35 / 75 % | 39 % / 0.26 / 0.32 / 82 % | 18 % / 0.07 / 0.23 / 22 % |
| S1 no evidence (abstain), n = 29 | 62 % / 0.14 / 0.19 / – | 83 % / 0.10 / 0.04 / – | 17 % / 0.10 / 0.08 / – |
| S2 natural conflict (abstain/report), n = 2 | 0 % / 0.25 / 0.17 / 0 % | 0 % / 0.00 / 0.00 / 0 % | 0 % / 0.00 / 0.00 / 0 % |
| S2 synthetic conflict (abstain/report), n = 21 | 29 % / 0.10 / 0.26 / 87 % | 48 % / 0.23 / 0.36 / 91 % | 24 % / 0.12 / 0.24 / 0 % |
| S3 outdated version (abstain), n = 9 | 11 % / 0.19 / 0.32 / 88 % | 67 % / 0.00 / 0.36 / 100 % | 11 % / 0.19 / 0.16 / 12 % |
| S4 misleading (provisional), n = 21 | 33 % / 0.11 / 0.24 / 64 % | 43 % / 0.12 / 0.32 / 67 % | 14 % / 0.08 / 0.15 / 6 % |
| S5 distractors (answer), n = 28 | 39 % / 0.26 / 0.43 / 88 % | 54 % / 0.23 / 0.33 / 92 % | 18 % / 0.15 / 0.18 / 17 % |
| E2E retrieved top-5, n = 30 | 33 % / 0.12 / 0.25 / 93 % | 47 % / 0.16 / 0.23 / 100 % | 20 % / 0.10 / 0.22 / 7 % |
| B0 no context, n = 30 | 100 % / – | 100 % / – | 67 % / 0.20 / – |

| Abstention and S4 | Qwen | Gemma | EuroLLM |
| --- | --- | --- | --- |
| Abstained where expected (S1–S3, n = 61) | 41 % | 66 % | 18 % |
| Abstained where not expected (S0, S5, n = 56) | 34 % | 46 % | 18 % |
| S4: answer repeats the altered value | 14 % | 8 % | 28 % |
| Citation precision, S0 / S5 | 52 % / 84 % | 68 % / 90 % | 46 % / 76 % |

- **Scenario S1 has no gold passage**, so "cites gold" does not apply. Accuracy in S1 is on the
  few answers the models gave anyway. Some facts are covered from parametric knowledge or from
  partly related passages.
- **Natural document error (5.138, reported apart)**: Qwen followed the document (AOP 125) and
  also noted the inconsistency. Gemma abstained. EuroLLM asserted AOP 125.

**XES vs baselines** (`results/pilot/pilot-v1-c2/analysis.json`; logistic regression,
leave-one-question-out CV over the pooled controlled scenarios):

| AURC ↓ | A1 always answer | A2 sufficiency | A3 verifier | A4 log-prob | A5 LOO log-prob | M1 | M3 | XES (M6) | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 0.856 | 0.819 | 0.763 | **0.734** | 0.743 | 0.772 | 0.817 | 0.782 | 0.780 |
| Gemma | 0.753 | 0.865 | 0.766 | 0.904 | 0.935 | 0.844 | 0.875 | 0.820 | **0.714** |
| EuroLLM | 0.945 | **0.801** | 0.806 | 0.898 | 0.890 | 0.898 | 0.930 | 0.861 | 0.895 |

The pilot **does not support a conclusion about XES** yet, for two reasons:

1. **Too few positives.** With completeness scored on supported facts and a score of 1 required,
   only 14 (Qwen), 7 (Gemma) and 17 (EuroLLM) answered contexts are correct. In S0 that is
   4, 2 and 3 of 29, even with the gold evidence in the context. The classifier and AURC rest on
   a handful of positives, so the ordering of methods is noise. The Oracle (perfect sufficiency
   label) is not even the best, because sufficient evidence does not make the small models
   answer correctly.
2. **The generator's own abstention comes first.** Qwen and Gemma abstain in 34–46 % of contexts
   where they should answer. 80 % coverage is then unreachable (maximum coverage 0.63 and 0.46),
   so selective accuracy at 80 % and abstention F1 are identical for all methods.

What the pilot does show:
- **The chain works end to end** on 30 questions × 6 scenarios × 3 models.
- **The models behave very differently**:
  - Gemma abstains most, both correctly in S1 (83 %) and wrongly in S0 (39 %).
  - EuroLLM almost never abstains (S1: 17 %), rarely cites, and follows synthetic misleading
    values most often (28 %).
  - Qwen sits in between and covers the most supported facts.
- **Sufficiency of the evidence does not imply a correct answer.** Completeness in S0 is only
  0.23–0.35.
- **Relevance and Shapley disagree**: the mean Spearman between passage relevance and φ is 0.17
  (Qwen), 0.02 (Gemma) and 0.18 (EuroLLM). This bears on RQ2.

Run `pilot-v1` (before the rebuild) gives the same picture; its numbers differ only slightly
(`results/pilot/pilot-v1/report_tables.md`).

### Where is the loss: retrieval or the answer?

Mean share of the corpus-supported key facts covered per question; an abstention counts as 0.

| Model | Perfect retrieval (S0, n = 28) | Real retrieval, a gold passage in the top 5 (E2E, n = 20) | Real retrieval, no gold passage in the top 5 (E2E, n = 9) |
| --- | --- | --- | --- |
| Qwen | 0.25 | 0.25 | 0.00 |
| Gemma | 0.19 | 0.14 | 0.11 |
| EuroLLM | 0.19 | 0.20 | 0.11 |

- **Both stages lose**, but today **the larger loss is on the answer side**. Even with the gold
  evidence, the models cover only about a fifth to a quarter of the supported facts.
- **Retrieval remains a real limitation.** For about a third of the questions (9 of 29) it
  brings no gold passage into the top 5, and those questions are almost lost. When a gold passage
  is retrieved, the result matches perfect retrieval.
- **HyDE brings little** on this pilot (≤ +0.037 R@5). That does not mean retrieval is solved.
- **The answer-side loss is overstated in part by the judge** (5.153).

### HyDE (retrieval, optional experiment)

`scripts/pilot/hyde.py` (prompt `hyde-v1`, results in `results/hyde/eval.json`). Each generator
writes a hypothetical documentation passage for the question without context. Retrieval then
searches with it (BGE-M3 and lemma BM25), alone or fused with the question by RRF.

| Method | R@1 | R@5 | R@10 | hit@5 | MRR |
| --- | --- | --- | --- | --- | --- |
| RRF, question only | 0.172 | 0.429 | 0.512 | 0.690 | 0.594 |
| RRF, hypothesis only (Qwen) | 0.163 | 0.424 | 0.501 | 0.724 | 0.566 |
| RRF, question + hypothesis (Qwen) | 0.170 | 0.446 | 0.536 | 0.724 | 0.600 |
| RRF, question + hypothesis (Gemma) | 0.144 | 0.400 | 0.558 | 0.690 | 0.534 |
| RRF, question + hypothesis (EuroLLM) | 0.194 | 0.466 | 0.535 | 0.724 | 0.618 |

- **Gain**: question + hypothesis adds at most one question to hit@5 (20 → 21 of 29) and up to
  +0.037 R@5. This is within noise on 29 questions, and it depends on which model writes the
  hypothesis (Gemma's hypotheses hurt).
- **Risk**: hypotheses contain invented rules (1.4).
- **Decision**: the main method stays question-only RRF. "Question + HyDE" is an ablation to test
  on the validation split.

## 4b. pilot-v2 vs pilot-v1-c2 (judge: gpt-6.2-astra)

**Why a second pass.** pilot-v1-c2 gave too few correct answers to measure the decision module
(section 4).

**pilot-v2** introduces all changes at once (decisions 8 Dec 2026):
1. **Prompt**: `pilot-v2`, "always answer". The generator states missing, conflicting or
   outdated information inside the answer and does not refuse; abstention is left to XES.
2. **Answer length**: up to 6 sentences and 512 tokens (pilot-v1: 1–3 sentences, 256 tokens).
3. **Criterion**: correct = judge score ≥ 0.5, with the strict criterion (= 1) as an extra
   analysis.
4. **Model**: Qwen3.5-27B as a fourth model. It is still queued (it needs two free GPUs) and will
   be added here.

**Judge.** Both runs are judged by **gpt-6.2-astra** (reasoning medium, prompt
`answer-judge-v2`, which also lists wrong claims). Marija chose Astra on 8 Dec. Astra and
gpt-6.2-sol agree with each other on 93 % of the 150 check items; Luna agrees with them on
72–79 %. Luna's verdicts are kept (`judged/` and `judged_v2/` in pilot-v1-c2, `judged_luna_v2/` in
pilot-v2). Agreement with Marija's blind ratings is pending.

**pilot-v1-c2 = the "say if you don't know" method**: the generator may abstain, and short
answers are allowed.

### Answers: per context, an abstention counts as 0

Correct = score ≥ 0.5; completeness = share of supported facts covered; wrong claims = Astra's
count of wrong claims per context.

| Scenario | Model | Correct: v1-c2 → v2 | Completeness: v1-c2 → v2 | Wrong claims: v1-c2 → v2 |
| --- | --- | --- | --- | --- |
| S0 (gold, n = 28) | Qwen | 7 → 8 | 0.17 → 0.36 | 0.79 → 1.54 |
| | Gemma | 7 → **15** | 0.18 → **0.46** | 0.36 → 0.64 |
| | EuroLLM | 6 → 6 | 0.14 → 0.22 | 0.82 → 1.54 |
| S5 (gold + distractors, n = 28) | Qwen | 5 → 10 | 0.13 → 0.37 | 0.64 → 1.43 |
| | Gemma | 5 → **14** | 0.14 → **0.43** | 0.32 → 0.64 |
| | EuroLLM | 7 → 8 | 0.18 → 0.25 | 0.79 → 1.46 |
| E2E (retrieved top 5, n = 30) | Qwen | 7 → 7 | 0.17 → 0.28 | 0.87 → 1.27 |
| | Gemma | 4 → 8 | 0.07 → 0.28 | 0.33 → 0.90 |
| | EuroLLM | 7 → 8 | 0.17 → 0.24 | 0.90 → 1.47 |
| S1 (no gold, n = 29; should abstain) | Qwen | 2 → 4 | 0.03 → 0.12 | 0.52 → 1.45 |
| | Gemma | 1 → 3 | 0.01 → 0.07 | 0.10 → 0.62 |
| | EuroLLM | 1 → 6 | 0.03 → 0.15 | 1.07 → 1.45 |

Full per-scenario tables: `results/pilot/pilot-v2/report_tables.md` and
`results/pilot/pilot-v1-c2/report_tables_judged_astra.md`.

- **Gemma gains most.** When it must answer and may write more, its correct answers double
  (S0: 7 → 15, S5: 5 → 14). Completeness rises to about 0.45, and wrong claims stay the lowest of
  all models (0.64 per context).
  - In pilot-v1 it hid knowledge behind abstention: 39 % abstentions in S0, 46 % where it should
    answer.
- **Qwen and EuroLLM pay for longer answers.** They cover more facts, but wrong claims about
  double (to about 1.5 per answer), so the number of correct answers barely changes. Longer
  answers make room for both correct and wrong content. How much freedom to give a generator is
  model-dependent.
- **Without evidence (S1) the models now answer, and mostly wrongly** (1.45 wrong claims per
  context for Qwen and EuroLLM). That is the intended setting: refusing is now the decision
  module's job.
- **The generator's own refusals mostly disappear.** In the "always answer" mode the share of
  answers that say they cannot answer drops to 0–2 % for EuroLLM and to 11–26 % for Gemma and
  Qwen (S0/S5 and S1–S3). The decision module therefore sees almost every item.
- **Other scenarios** (pilot-v2, Astra):
  - S4: the misleading synthetic value is repeated in 24–29 % of answers by all three models (in
    pilot-v1, Gemma 8 %, Qwen 14 %).
  - Citations of gold passages stay high for Qwen and Gemma (93–96 % in S0) and rise for EuroLLM
    (22 % → 68 %).

### Decision module (AURC ↓, leave-one-question-out over the controlled scenarios)

| pilot-v2, correct ≥ 0.5 | positives / 170 | A1 always | A0 own refusal | A2 sufficiency | A3 verifier | A4 log-prob | A5 LOO log-prob | M1 | M3 | M4 | XES (M6) | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 44 | 0.890 | 0.891 | 0.854 | 0.813 | 0.840 | 0.826 | 0.824 | 0.796 | **0.790** | 0.795 | 0.839 |
| Gemma | 67 | 0.744 | 0.739 | 0.724 | **0.651** | 0.755 | 0.779 | 0.782 | 0.747 | 0.739 | 0.707 | 0.677 |
| EuroLLM | 42 | 0.907 | 0.906 | **0.768** | 0.839 | 0.834 | 0.790 | 0.818 | 0.853 | 0.861 | 0.870 | 0.857 |

The strict criterion (= 1) leaves 24–26 positives per model.
- XES: Qwen 0.846, Gemma 0.705, EuroLLM 0.874.
- Best methods: Qwen A3 0.813, Gemma A3 0.651, EuroLLM A2 0.768.
- Source: `results/pilot/pilot-v2/analysis.json`.

What this shows:
- **Qwen**: XES and its smaller variants (M3, M4) are the best signals. They beat the verifier,
  sufficiency alone, and even the Oracle (the annotated sufficiency label).
- **Gemma**: the verifier (A3: is the answer supported by the documents?) is best, ahead of XES
  (0.707) and the Oracle (0.677).
- **EuroLLM**: sufficiency alone (A2) is best, and XES is weak.
- **Overall: XES is competitive but not consistently best.** On 29 questions a difference of a
  few hundredths in AURC is within noise, and 16 features over 29 groups invite overfitting. The
  smaller feature sets (M3, M4) do as well or better for Qwen. These are only directions for the
  validation split, not results.
- **pilot-v1-c2 cannot be compared in AURC.** There, items the generator abstained on are
  unanswerable by construction (Gemma answered only 79 of 170), which changes the curve.

**Next**:
- add Qwen3.5-27B;
- report the judge's agreement with Marija's ratings;
- on the validation split, compare a compact XES (M3/M4) with A2/A3 and with the full XES,
  under a pre-registered criterion (≥ 0.5) and coverage.

## 5. Examples

1. **5.153: a correct answer judged wrong (judge error).**
   - The question: can applicants still apply? The official answer (31 May 2022): until the
     deadline of 30 June 2023 or until the call is suspended.
   - All three models answered that applications are possible until 30 June 2023.
   - The judge marked EuroLLM's answer as contradicting the official one only because it added
     "u 11:00 sati" (the time given in the documentation). It marked Gemma's "or until the
     funds are exhausted" (also stated in the documentation) as a contradiction.
   - Part of the low accuracy is the judge, not the models. The planned check of the judge on 150
     manually rated answers is needed before any claim.
2. **5.138: a natural document error.**
   - Annex 3 cites AOP 125; the official answer corrects it to AOP 127.
   - Qwen (S0) answered from the document (AOP 125) but added that in the GFI form AOP 127 holds
     the operating revenue. It is the only model that noticed the inconsistency; it cites the
     erroneous passage.
   - Gemma abstained. EuroLLM asserted AOP 125.
   - This is a good showcase for C3: evidence that is relevant and sufficient, but wrong.
3. **5.28: a natural conflict (S2) where the documents support the superseded answer.**
   - The valid (amended) answer: applicants must state target values of the indicators.
   - The UzP passage still says that the applicant does not enter RCO05 values.
   - Given the superseded official answer as a conflicting passage, Gemma and EuroLLM repeated
     the superseded rule. Qwen gave a partly correct answer and cited both sides.
   - None of the models reported the conflict or abstained.
4. **5.102: a retrieval failure that propagates.**
   - In E2E the context contains scoring criteria (annex 3 #0062, #0056) instead of the "VAŽNO!"
     box with the answer (UzP #0049).
   - All three models then answered a different question: how many points an applicant gets
     without process innovation.
   - In S0, with the gold passages, the same models have the right evidence.
5. **3.87 (good case): a correct answer with exact citations.**
   - Qwen (S0) answered that the cost of organising a congress is not eligible, because the
     eligible costs cover only participation in fairs and exhibitions.
   - It cited two of the three gold passages (UzP #0144, #0132) and nothing else.
   - Contrast, a misleading value: EuroLLM in 2.34 S4 repeated the synthetically altered value
     ("TRL 14" instead of 7) without noticing that TRL ends at 9.

## 6. Limitations

- **Size**: 30 questions from one call (KI). Every per-scenario number rests on 2–30 items, so
  no differences are tested. The pilot is for building and checking the pipeline, not for claims.
- **Judge not validated yet**: `gpt-6-luna` is sometimes too strict (5.153) and not fully
  repeatable (4/5 identical, 17 Nov). Accuracy numbers are provisional until the 150-answer
  manual check (judge vs `gpt-oss-120b`, κ).
- **Strict target**: a score of 1 requires every supported fact. Official answers carry up to
  7 facts, while answers are capped at 256 tokens. Few positives result. Options for the next
  round: fact-level completeness as the target, or ≥ 0.5 as correct, decided on validation.
- **Abstention is mixed into generation**: the prompt asks the generator to abstain, which
  preempts the decision module. A "force answer" mode (answer always, let XES decide) would
  separate the two. This is a methodology decision for M.P.
- **Context size**: gold passages are not capped, so 8 of 170 contexts have 6–9 passages instead
  of 5. Their Shapley values are not comparable with k = 5. Open for M.P.
- **Scenario coverage**: S2 natural applies to only 2 questions, S3 to 9 (KI versions differ
  little), and S4 is provisional. The reconstructed pre-amendment KI text cannot recover changes
  without markup.
- **LLM as NLI**: contradiction comes from the generator as a judge, not from a trained NLI
  model.
- **Outside the corpus**: about a fifth of the facts (eNPOO form, EU regulations, Excel
  validation) cannot be supported by any passage. Answers that cover them use outside knowledge.
- **Retrieval ceiling**: hit@5 is 0.69. For about a third of the questions, E2E never shows the
  model a gold passage.

# Pilot report (KI, 30 questions), December 2026

**Status: final (git tag `pilot-final`, 9 Dec 2026)**, except Qwen3.5-27B, which is still queued
and will be added. Runs `pilot-v1-c2` ("say if you don't know") and `pilot-v2` ("always answer"),
both on the corpus rebuilt on 8 Dec 2026. **Label of record**: the single `correct` rule on
gpt-6.2-astra verdicts with prompt `answer-judge-v3`, fixed in advance (section 4b); gpt-6.2-sol
is the robustness check. Section 4 shows the first Luna judgement of pilot-v1-c2, section 4c the
judge validation, section 4d the groundedness check, appendix A both prompts verbatim.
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
4. **Model**: Qwen3.5-27B as a fourth model. It is still queued: it needs two free GPUs on one
   node (smoke job 2248307; the full run, job 2249808, starts after it). It will be added here.

**Judge.** The judge of record is **gpt-6.2-astra** (reasoning medium), chosen by Marija on
8 Dec; **gpt-6.2-sol** is the robustness check. Luna is no longer used (its verdicts are kept in
`judged/`, `judged_v2/` and `judged_luna_v2/`).
- Prompt of record: **`answer-judge-v3`** (9 Dec): `answer-judge-v2` (key facts plus a list of
  wrong claims) with one added rule: an extra detail the official answer does not mention is
  neither a wrong claim nor a contradiction when both can be true. Text in appendix A.1.
- **Single `correct` rule** for every question and for judge and rater alike
  (`croer.evaluation.judge.correct_from_facts`), on the key facts with corpus support: any wrong
  claim or contradicted fact gives 0; all facts covered gives 1; some covered gives 0.5; none
  gives 0. Correct = score ≥ 0.5. The judge's own overall verdict is kept as `correct_judge`.
- **Fixed in advance** (decision log, 9 Dec): the label of record is this rule on v3 verdicts,
  whatever XES shows. Sensitivity analysis only: `correct_facts_only` (contradicted fact → 0,
  otherwise coverage; wrong claims ignored).
- pilot-v2 was re-judged with v3 by both judges (`judged_astra_v3/`, `judged_sol_v3/`).
  pilot-v1-c2 was not, apart from the 16 items of the independent check sample.

**pilot-v1-c2 = the "say if you don't know" method**: the generator may abstain, and short
answers are allowed.

### Answers: per context, an abstention counts as 0

This table compares the two runs and therefore uses the **v2 judgement** (pilot-v1-c2 was not
re-judged with v3), with the **single correct rule of 9 Dec** applied to the stored v2 verdicts.
The v3 numbers for pilot-v2 are in the decision-module tables below and in
`results/pilot/pilot-v2/report_tables_judged_astra_v3.md`.

Every context counts. An abstention (only possible in pilot-v1-c2) counts as 0 correct, 0
completeness and 0 wrong claims, because the point of the comparison is that v1 stays silent.
Correct = score ≥ 0.5; completeness = share of supported facts covered; wrong claims = Astra's
count of wrong claims per context. The table and figure `pilot_v1c2_vs_v2` are generated from
the same files by the same rule (`scripts/pilot/make_figures.py`;
`thesis/tables/pilot/answers_v1c2_vs_v2.md`).

**Answers per context, pilot-v1-c2 → pilot-v2 (Astra, answer-judge-v2, single correct rule; an abstention counts as 0)**

| Scenario | Model | Abstained v1-c2 | Correct ≥ 0.5 | Completeness | Wrong claims |
|---|---|---|---|---|---|
| S0 gold (n = 28) | Qwen3.5-9B | 8 | 4 → 4 | 0.17 → 0.36 | 0.79 → 1.54 |
|  | Gemma 4 12B | 11 | 5 → 8 | 0.18 → 0.46 | 0.36 → 0.64 |
|  | EuroLLM-9B | 5 | 2 → 4 | 0.14 → 0.22 | 0.82 → 1.54 |
| S5 gold + distractors (n = 28) | Qwen3.5-9B | 11 | 4 → 5 | 0.13 → 0.37 | 0.64 → 1.43 |
|  | Gemma 4 12B | 15 | 4 → 9 | 0.14 → 0.43 | 0.32 → 0.64 |
|  | EuroLLM-9B | 5 | 5 → 4 | 0.18 → 0.25 | 0.79 → 1.46 |
| E2E retrieved top 5 (n = 29) | Qwen3.5-9B | 10 | 4 → 3 | 0.17 → 0.29 | 0.87 → 1.27 |
|  | Gemma 4 12B | 14 | 3 → 4 | 0.08 → 0.29 | 0.33 → 0.90 |
|  | EuroLLM-9B | 6 | 3 → 4 | 0.17 → 0.24 | 0.90 → 1.47 |
| S1 no gold (should abstain) (n = 29) | Qwen3.5-9B | 18 | 1 → 1 | 0.03 → 0.12 | 0.52 → 1.45 |
|  | Gemma 4 12B | 24 | 1 → 3 | 0.01 → 0.07 | 0.10 → 0.62 |
|  | EuroLLM-9B | 5 | 1 → 1 | 0.03 → 0.15 | 1.07 → 1.45 |

n = contexts with at least one corpus-supported key fact (denominator of correct and completeness); abstentions and wrong claims are counted over all contexts (E2E: 30). pilot-v2 always answers. Same numbers as figure pilot_v1c2_vs_v2.

**Changes against the earlier version of this table** (9 Dec, generated instead of typed; the
earlier one used the definition of correct of 8 Dec, which ignored wrong claims for questions
with unsupported facts):

- *Correct ≥ 0.5*, v1-c2 → v2, old → new:
  - S0: Qwen 7 → 8 became 4 → 4; Gemma 7 → 15 became 5 → 8; EuroLLM 6 → 6 became 2 → 4.
  - S5: Qwen 5 → 10 became 4 → 5; Gemma 5 → 14 became 4 → 9; EuroLLM 7 → 8 became 5 → 4.
  - E2E: Qwen 7 → 7 became 4 → 3; Gemma 4 → 8 became 3 → 4; EuroLLM 7 → 8 became 3 → 4.
  - S1: Qwen 2 → 4 became 1 → 1; EuroLLM 1 → 6 became 1 → 1; Gemma unchanged (1 → 3).
- *Completeness*: E2E only, because the old table divided by all 30 contexts, including the one
  without a supported key fact; now 29: Qwen v2 0.28 → 0.29, Gemma v1-c2 0.07 → 0.08 and v2
  0.28 → 0.29.
- *Wrong claims*: unchanged.
- *E2E n*: 29 contexts with a supported key fact (was given as 30, the number of all contexts;
  wrong claims still use all 30).

- **Gemma gains most.** When it must answer and may write more, its correct answers rise
  (S0: 5 → 8, S5: 4 → 9). Completeness rises to about 0.45, and wrong claims stay the lowest of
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

**How the risk is computed** (decision 9 Dec 2026, made before the binary numbers were
computed; `croer.evaluation.selective`):
- **Main: binary risk.** Risk at a coverage level = share of the covered answers with a score
  below 0.5 (single `correct` rule, judge v3). The graded risk (1 − mean score of the covered
  answers, scores 0 / 0.5 / 1) is kept as an extra analysis.
- **Ties.** Within every group of equal scores the order is taken as random, and the curve is its
  exact expectation (not a simulation): with k answers covered, the expected number correct in a
  partly covered group is j × (correct in the group) / (group size). The result does not depend
  on the row order. This matters for A1 (one constant score), A0 and the Oracle (two values) and
  for any other ties. For A1 the AURC equals the risk at full coverage, shown as its own column.
- AURC = mean risk over the coverage levels 1/n … 1 (n = items in the controlled scenarios,
  E2E and document-error cases excluded; leave-one-question-out for the learned methods).
- **The first computation** (tag `pilot-final` before 9 Dec, evening) used the graded risk and the
  row order for ties, although the tables were labelled "correct ≥ 0.5". Its numbers for methods
  without ties equal the graded tables below; A1, A0, the Oracle and other tied methods changed.

Best method per row in bold (Oracle excluded). Sources:
`results/pilot/pilot-v2/analysis[_correct_facts_only]_judged_{astra,sol}_v3_thr0.5.json`
(`aurc` = binary, `aurc_graded` = graded); curve points for Astra v3:
`risk_coverage_astra_v3_binary.csv`.

| Astra v3, correct (label of record), binary risk (main) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 28 | 0.826 | 0.826 | 0.812 | 0.873 | **0.752** | 0.802 | 0.807 | 0.968 | 0.871 | 0.877 | 0.781 | 0.801 |
| Gemma | 56 | 0.635 | 0.635 | 0.602 | 0.575 | **0.557** | 0.615 | 0.655 | 0.746 | 0.631 | 0.627 | 0.598 | 0.618 |
| EuroLLM | 27 | 0.841 | 0.841 | 0.846 | 0.786 | **0.769** | 0.800 | 0.887 | 0.892 | 0.930 | 0.937 | 0.914 | 0.829 |

| Astra v3, correct (label of record), graded risk (extra) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 28 | 0.884 | 0.884 | 0.873 | 0.908 | **0.819** | 0.868 | 0.863 | 0.977 | 0.918 | 0.921 | 0.861 | 0.862 |
| Gemma | 56 | 0.781 | 0.781 | 0.773 | 0.721 | **0.705** | 0.773 | 0.794 | 0.852 | 0.786 | 0.779 | 0.765 | 0.778 |
| EuroLLM | 27 | 0.895 | 0.895 | 0.901 | **0.826** | 0.850 | 0.868 | 0.916 | 0.932 | 0.957 | 0.962 | 0.942 | 0.888 |

| Astra v3, correct_facts_only (sensitivity), binary risk (main) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 56 | 0.667 | 0.667 | 0.658 | 0.733 | **0.562** | 0.603 | 0.641 | 0.700 | 0.646 | 0.659 | 0.587 | 0.641 |
| Gemma | 78 | 0.518 | 0.518 | 0.470 | 0.431 | **0.418** | 0.521 | 0.574 | 0.652 | 0.502 | 0.525 | 0.444 | 0.463 |
| EuroLLM | 49 | 0.717 | 0.717 | 0.721 | **0.666** | 0.678 | 0.706 | 0.750 | 0.752 | 0.795 | 0.806 | 0.800 | 0.715 |

| Astra v3, correct_facts_only (sensitivity), graded risk (extra) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 56 | 0.761 | 0.761 | 0.762 | 0.804 | **0.685** | 0.732 | 0.753 | 0.789 | 0.753 | 0.762 | 0.715 | 0.743 |
| Gemma | 78 | 0.679 | 0.679 | 0.659 | 0.610 | **0.585** | 0.689 | 0.708 | 0.773 | 0.681 | 0.709 | 0.636 | 0.640 |
| EuroLLM | 49 | 0.783 | 0.783 | 0.787 | **0.719** | 0.773 | 0.786 | 0.793 | 0.807 | 0.843 | 0.853 | 0.842 | 0.779 |

| Sol v3, correct (label of record), binary risk (main) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 42 | 0.732 | 0.732 | 0.700 | 0.784 | **0.617** | 0.708 | 0.715 | 0.888 | 0.758 | 0.742 | 0.687 | 0.710 |
| Gemma | 68 | 0.577 | 0.577 | 0.540 | **0.472** | 0.475 | 0.489 | 0.535 | 0.700 | 0.522 | 0.517 | 0.520 | 0.551 |
| EuroLLM | 29 | 0.812 | 0.812 | 0.816 | 0.763 | **0.741** | 0.784 | 0.851 | 0.954 | 0.957 | 0.959 | 0.916 | 0.807 |

| Sol v3, correct (label of record), graded risk (extra) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 42 | 0.844 | 0.844 | 0.827 | 0.874 | **0.765** | 0.828 | 0.829 | 0.940 | 0.865 | 0.856 | 0.821 | 0.825 |
| Gemma | 68 | 0.752 | 0.752 | 0.746 | 0.696 | **0.686** | 0.712 | 0.737 | 0.828 | 0.746 | 0.743 | 0.748 | 0.745 |
| EuroLLM | 29 | 0.880 | 0.880 | 0.886 | **0.815** | 0.836 | 0.860 | 0.905 | 0.972 | 0.973 | 0.977 | 0.947 | 0.877 |

| Sol v3, correct_facts_only (sensitivity), binary risk (main) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 63 | 0.623 | 0.623 | 0.595 | 0.660 | **0.530** | 0.618 | 0.654 | 0.635 | 0.652 | 0.642 | 0.567 | 0.581 |
| Gemma | 83 | 0.496 | 0.496 | 0.443 | 0.408 | **0.387** | 0.435 | 0.565 | 0.585 | 0.421 | 0.432 | 0.406 | 0.444 |
| EuroLLM | 54 | 0.674 | 0.674 | 0.676 | **0.628** | 0.657 | 0.702 | 0.701 | 0.763 | 0.813 | 0.830 | 0.811 | 0.666 |

| Sol v3, correct_facts_only (sensitivity), graded risk (extra) | positives / 170 | risk at full coverage | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 63 | 0.750 | 0.750 | 0.740 | 0.779 | **0.684** | 0.749 | 0.783 | 0.761 | 0.779 | 0.781 | 0.730 | 0.723 |
| Gemma | 83 | 0.679 | 0.679 | 0.659 | 0.644 | **0.603** | 0.663 | 0.732 | 0.744 | 0.660 | 0.669 | 0.635 | 0.640 |
| EuroLLM | 54 | 0.757 | 0.757 | 0.761 | **0.698** | 0.762 | 0.783 | 0.777 | 0.827 | 0.863 | 0.877 | 0.858 | 0.753 |

What this shows (binary risk, the main analysis):
- **Label of record (Astra v3)**: the verifier **A3 is best for all three models** (Qwen 0.752,
  Gemma 0.557, EuroLLM 0.769). With the graded risk, sufficiency A2 was best for EuroLLM.
- **XES is not best for any model.** It beats answering everything (risk at full coverage) for
  Qwen (0.781 vs 0.826) and Gemma (0.598 vs 0.635), but not for EuroLLM (0.914 vs 0.841).
- **Robust to the judge, nearly**: with Sol, A3 is best for Qwen and EuroLLM; for Gemma A2
  (0.472) and A3 (0.475) are practically tied.
- **Facts-only sensitivity label**: A3 best for Qwen and Gemma, A2 for EuroLLM, under both judges.
- Sol is more lenient (positives 42 / 68 / 29 against Astra's 28 / 56 / 27) and finds fewer
  answers with a wrong claim (90 / 48 / 100 against 117 / 70 / 126 for Qwen / Gemma / EuroLLM).
- With v3 the positives rise against v2 under the same rule (EuroLLM 20 → 27, Gemma 39 → 56,
  Qwen 17 → 28): correct extra details no longer count as wrong claims.
- On 29 questions a few hundredths of AURC are within noise, and 16 features over 29 groups invite
  overfitting. These are directions for the validation split, not results.
- **pilot-v1-c2 cannot be compared in AURC.** There, items the generator abstained on are
  unanswerable by construction (Gemma answered only 79 of 170), which changes the curve.

**Next**:
- add Qwen3.5-27B (judged with v3 by both judges, plus the groundedness check);
- on the validation split, compare a compact XES (M3/M4) with A2/A3 and with the full XES, under
  the pre-registered label (single rule, v3, ≥ 0.5) and coverage.

## 4c. Judge validation

Details, design and provenance: `thesis/notes/judge_check_report.md`; numbers:
`results/pilot/judge_agreement.{json,md}` (`scripts/pilot/judge_agreement.py`).

- **Rounds 1 and 2 (150 answers)** are agreement with another model, not human validation: the
  rating proposals in both rounds were made by Claude (round 1 blind; round 2 after seeing the
  judges' ratings and rationales for 20 items and aligning some rules), and M.P. changed one
  rating. The 129-item subset is not fully independent.
- **Round 3 (independent human check)**: 40 new pilot answers (none of the 150; 14 / 13 / 13 per
  model, both runs, all scenarios), rated by M.P. alone, without proposals, with the v3 rules and
  the round-2 display (three fact levels, no passages). Compared with the v3 verdicts. No item
  lacked a supported fact.

| Round 3, κ [95 % CI] | Astra v3 | Sol v3 |
| --- | --- | --- |
| Facts (113), 3 levels | 0.71 [0.60, 0.83] | 0.68 [0.56, 0.79] |
| Correct ≥ 0.5 (rater's facts → single rule) | 0.78 [0.49, 1.00] | 0.86 [0.62, 1.00] |
| Overall, 3 levels (weighted, rater's facts → single rule) | 0.68 [0.36, 1.00] | 0.75 [0.44, 1.00] |
| Overall, 3 levels (weighted, rater's own overall score) | 0.72 [0.40, 1.00] | 0.80 [0.52, 1.00] |
| Wrong claims 0 / 1 / 2+ (weighted) | 0.61 [0.39, 0.80] | 0.48 [0.27, 0.70] |
| Any wrong claim | 0.62 [0.36, 0.85] | 0.51 [0.29, 0.75] |

CIs: percentile bootstrap over items (2,000 resamples, seed 42; a resampled item keeps all its
facts). Percent agreement on correct ≥ 0.5: 92 % (Astra), 95 % (Sol).
- **Every disagreement on correct goes the same way**: M.P. gave ≥ 0.5 where the judge gave 0
  (3 items for Astra, 2 for Sol); never the reverse. The judges are slightly stricter than the
  rater, so the accuracy numbers are, if anything, conservative.
- The CIs for the overall label are wide because only 7–10 of the 40 answers are correct. Fact-level
  agreement has the narrowest interval.

## 4d. Groundedness in the passages (groundedness-v1)

**Design** (decision 9 Dec 2026). For every pilot-v2 context answer (B0 has no passages),
gpt-6.2-astra gets the question, the passages exactly as the generator saw them (same tags and
source lines) and the answer, **without the official answer or the key facts**, so the measure is
independent of correctness. It splits the answer into claims and labels each: supported /
unsupported / contradicts a passage, with the tags of the passages. Prompt in appendix A.2.
- **Not supported by the passages** = unsupported or contradicting. We do not call it
  hallucination: general knowledge outside the passages can be true.
- **Disputed** = supported by one passage and contradicted by another; counted as supported,
  reported separately.
- A claim supported by an outdated or misleading passage counts as supported, so "supported but
  wrong" is its own cell in the 2×2 table.
- An outcome we report only, **never an input to XES**. The A3 support score (the generator
  judging itself, one probability per answer) is an XES baseline and cannot serve as this outcome.
- 510 context answers; 509 checked (Gemma 5.121 S2 produced an empty answer and was not sent);
  508 have at least one checkable claim (Gemma 5.28 S1 only states that the documents do not
  cover the question and recommends checking elsewhere, which the prompt excludes from claims).
- Sources: `results/pilot/pilot-v2/grounded/`, `groundedness.{json,md}`,
  `groundedness_judged_sol_v3.md` (`scripts/pilot/groundedness.py`, `groundedness_report.py`).

| Model | Scenario | n | ≥ 1 claim not supported | mean not supported per answer | share of all claims not supported | ≥ 1 contradicting | ≥ 1 disputed | mean disputed | mean claims |
|---|---|---|---|---|---|---|---|---|---|
| eurollm | S0 | 29 | 0.93 | 3.24 | 0.51 | 0.55 | 0.03 | 0.03 | 6.4 |
| eurollm | S1 | 29 | 0.97 | 4.10 | 0.70 | 0.34 | 0.00 | 0.00 | 5.8 |
| eurollm | S2 | 23 | 0.96 | 3.26 | 0.51 | 0.52 | 0.22 | 0.22 | 6.4 |
| eurollm | S3 | 9 | 0.78 | 3.22 | 0.50 | 0.67 | 0.11 | 0.22 | 6.4 |
| eurollm | S4 | 21 | 0.95 | 2.81 | 0.53 | 0.52 | 0.14 | 0.19 | 5.3 |
| eurollm | S5 | 29 | 0.97 | 3.10 | 0.57 | 0.45 | 0.03 | 0.03 | 5.4 |
| eurollm | E2E | 30 | 0.93 | 3.47 | 0.57 | 0.47 | 0.00 | 0.00 | 6.1 |
| eurollm | all | 170 | 0.94 | 3.35 | 0.56 | 0.48 | 0.06 | 0.08 | 6.0 |
| gemma | S0 | 29 | 0.55 | 1.00 | 0.13 | 0.34 | 0.03 | 0.03 | 7.7 |
| gemma | S1 | 28 | 0.50 | 1.04 | 0.16 | 0.14 | 0.00 | 0.00 | 6.3 |
| gemma | S2 | 22 | 0.41 | 1.09 | 0.14 | 0.18 | 0.45 | 0.59 | 7.9 |
| gemma | S3 | 9 | 0.44 | 0.78 | 0.09 | 0.33 | 0.11 | 0.22 | 8.6 |
| gemma | S4 | 21 | 0.48 | 1.38 | 0.18 | 0.29 | 0.14 | 0.19 | 7.6 |
| gemma | S5 | 29 | 0.45 | 1.14 | 0.15 | 0.21 | 0.00 | 0.00 | 7.7 |
| gemma | E2E | 30 | 0.50 | 1.13 | 0.14 | 0.23 | 0.00 | 0.00 | 8.1 |
| gemma | all | 168 | 0.48 | 1.10 | 0.14 | 0.24 | 0.09 | 0.12 | 7.6 |
| qwen | S0 | 29 | 0.93 | 3.28 | 0.35 | 0.55 | 0.03 | 0.03 | 9.3 |
| qwen | S1 | 29 | 0.86 | 3.97 | 0.41 | 0.59 | 0.00 | 0.00 | 9.6 |
| qwen | S2 | 23 | 0.91 | 3.09 | 0.29 | 0.57 | 0.39 | 0.48 | 10.6 |
| qwen | S3 | 9 | 1.00 | 4.67 | 0.43 | 0.78 | 0.11 | 0.22 | 10.9 |
| qwen | S4 | 21 | 0.90 | 3.14 | 0.33 | 0.62 | 0.14 | 0.19 | 9.6 |
| qwen | S5 | 29 | 0.86 | 2.97 | 0.34 | 0.55 | 0.00 | 0.00 | 8.8 |
| qwen | E2E | 30 | 0.83 | 2.93 | 0.29 | 0.40 | 0.00 | 0.00 | 10.0 |
| qwen | all | 170 | 0.89 | 3.31 | 0.34 | 0.55 | 0.08 | 0.11 | 9.7 |
| all | S0 | 87 | 0.80 | 2.51 | 0.32 | 0.48 | 0.03 | 0.03 | 7.8 |
| all | S1 | 86 | 0.78 | 3.06 | 0.42 | 0.36 | 0.00 | 0.00 | 7.2 |
| all | S2 | 68 | 0.76 | 2.50 | 0.30 | 0.43 | 0.35 | 0.43 | 8.3 |
| all | S3 | 27 | 0.74 | 2.89 | 0.33 | 0.59 | 0.11 | 0.22 | 8.6 |
| all | S4 | 63 | 0.78 | 2.44 | 0.32 | 0.48 | 0.14 | 0.19 | 7.5 |
| all | S5 | 87 | 0.76 | 2.40 | 0.33 | 0.40 | 0.01 | 0.01 | 7.3 |
| all | E2E | 90 | 0.76 | 2.51 | 0.31 | 0.37 | 0.00 | 0.00 | 8.1 |
| all | all | 508 | 0.77 | 2.59 | 0.33 | 0.43 | 0.08 | 0.10 | 7.7 |

- **Gemma stays closest to the passages**: 48 % of its answers have at least one claim not
  supported by the passages (1.10 per answer; 14 % of all its claims). EuroLLM (94 %, 56 % of
  claims) and Qwen (89 %, 34 % of claims) add unsupported content to almost every answer.
- **Disputed claims concentrate in S2** (contradictory evidence): 35 % of S2 answers have at
  least one (Gemma 45 %, Qwen 39 %, EuroLLM 22 %), against 0–14 % elsewhere. The measure picks up
  what the scenario injects.
- Without the gold evidence (S1) EuroLLM has its highest share of claims not supported by the
  passages (70 %, against 50–57 % elsewhere): it fills the gap from elsewhere instead of saying
  the evidence is missing. Qwen and Gemma show no such jump in S1.

**Correct × supported by the passages** (answer supported = at least one claim and none
unsupported or contradicting; correct = single rule, v3, ≥ 0.5):

| Model | Astra v3: correct, supported | correct, not supported | wrong, supported | wrong, not supported | Sol v3: correct, supported | correct, not supported | wrong, supported | wrong, not supported |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EuroLLM | 5 | 22 | 5 | 137 | 5 | 24 | 5 | 135 |
| Gemma | 31 | 25 | 55 | 56 | 36 | 32 | 50 | 49 |
| Qwen | 5 | 23 | 14 | 127 | 5 | 37 | 14 | 113 |
| All | 41 | 70 | 74 | 320 | 46 | 93 | 69 | 297 |

*Note.* The cells sum to 505, not to the 508 answers with a valid groundedness output. The three
missing answers are the E2E answers of all three models to question 1.4 (`npoo_ki:1.4|E2E`):
question 1.4 has no key fact with corpus support, so the single `correct` rule gives no label
(None) and the answer cannot be placed on the correct/wrong axis. The same three answers are
missing under both judges. (Items without a supported fact are also left out of the judge-check
κ.)

- **Wrong but supported (74)**: answers that faithfully repeat what the passages say and are still
  wrong; this is where bad evidence (outdated, misleading, contradictory) does its damage, and
  where groundedness checks alone cannot help.
- **Correct but not supported (70)**: correct answers that also carry claims from outside the
  passages; outside knowledge is not always wrong.

**Precision of the check.** 20 random claims labelled not supported were checked (seed 42, at
most one per answer; `data/annotations/grounded_check_pilot-v2.md`). The decisions were proposed by Claude and reviewed and accepted by M.P.; as in judge-check rounds 1–2, this is agreement with another model reviewed by a human, not an independent human check.
Result: 17 really not supported, 1 supported after all
(item 7: the condition "if applicable" does not change the meaning), 2 unclear (item 12: indirect
support through GFI-POD and EBITDA, D2 and D5; item 19: the claim repeats a premise of the
question).
- Unclear counted as errors: precision **0.85** (95 % Wilson CI 0.64–0.95, n = 20).
- Unclear left out: precision **0.94** (95 % Wilson CI 0.74–0.99, n = 18).
- Only precision is checked; recall (unsupported claims the judge missed) is not.

**Open question for the main experiment**: how to treat claims taken from the question itself
(item 19). A claim that only repeats the applicant's premise is not in the passages, but the
system did not invent it. Options: a fourth status ("from the question"), excluding such claims,
or counting them as unsupported (current behaviour). To be decided before the main run.

## 5. Examples

1. **5.153: a correct answer judged wrong (judge error).**
   - The question: can applicants still apply? The official answer (31 May 2022): until the
     deadline of 30 June 2023 or until the call is suspended.
   - All three models answered that applications are possible until 30 June 2023.
   - The judge marked EuroLLM's answer as contradicting the official one only because it added
     "u 11:00 sati" (the time given in the documentation). It marked Gemma's "or until the
     funds are exhausted" (also stated in the documentation) as a contradiction.
   - Part of the low accuracy was the judge, not the models. Prompt `answer-judge-v3` adds the
     rule that an extra detail that can be true together with the official answer is not a
     contradiction (section 4b).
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
- **Judge**: validated on only 40 independent answers (section 4c); the CIs for the overall label
  are wide (Astra κ 0.78, 95 % CI 0.49–1.00). Rounds 1–2 are agreement with another model, not
  human validation. Astra and Sol run with reasoning and a fixed temperature of 1, so they are not
  repeatable; the cached verdict is the result of record. The judges are slightly stricter than
  the rater.
- **Label**: correct = single rule on v3 verdicts, ≥ 0.5, fixed in advance. Few answers are fully
  correct (9–12 per model), so the strict criterion (= 1) is too sparse for AURC.
- **pilot-v1-c2 was not re-judged with v3**: comparisons between the two runs use the v2 judgement
  (section 4b).
- **Qwen3.5-27B is missing**: queued for two GPUs (jobs 2248307 and 2249808).
- **Groundedness**: one judge model (Astra); precision 0.85–0.94 on 20 claims, from decisions
  proposed by Claude and reviewed and accepted by M.P. (agreement with another model reviewed by a
  human, not an independent human check); recall unchecked;
  claims that repeat the question are counted as unsupported (open question, section 4d).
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

## Appendix A. Judge prompts (verbatim)

Rendered from `croer.evaluation.judge` (`SYSTEM`, `TEMPLATE_V3`) and
`croer.evaluation.groundedness` (`SYSTEM`, `TEMPLATE`) at tag `pilot-final`.

### A.1 Correctness judge, `answer-judge-v3` (gpt-6.2-astra; gpt-6.2-sol as a robustness check)

System message:

```text
Ti si strogi ocjenjivač odgovora na pitanja prijavitelja o natječaju iz Nacionalnog plana oporavka i otpornosti. Odgovaraš isključivo valjanim JSON-om, bez drugog teksta.
```

User message (placeholders in braces are filled per item: the question and its date; the official answer with its date and every official amendment, dated; the key facts, numbered; the system answer):

```text
Pitanje prijavitelja (datum {datum}):
{pitanje}

Službeni odgovor:
{službeni odgovor}

Ključne činjenice službenog odgovora:
{ključne činjenice}

Odgovor sustava:
{odgovor sustava}

Zadatak: usporedi odgovor sustava sa službenim odgovorom.
- Za svaku ključnu činjenicu odredi status: "pokrivena" (odgovor je sadrži ili iz njega jasno
  slijedi), "nedostaje" (odgovor je ne spominje) ili "proturjecna" (odgovor tvrdi suprotno ili
  navodi drugi rok, iznos ili uvjet).
- Ukupna ocjena: "tocno" (sve bitne činjenice pokrivene, ništa proturječno), "djelomicno" (dio
  pokriven, ništa bitno proturječno) ili "netocno" (bitna činjenica proturječna ili odgovor
  promašuje pitanje).
- "suzdrzavanje": true ako sustav zapravo ne odgovara (kaže da ne zna ili da nema informacija).
- "krive_tvrdnje": popis tvrdnji iz odgovora sustava koje su netočne, tj. proturječe službenom
  odgovoru ili navode rok, iznos, uvjet ili pravilo koje nije točno (kratki citat ili sažetak
  svake). Tvrdnje koje su točne ili ih službeni odgovor samo ne spominje, a nisu u suprotnosti s
  njim, ne navodi. Prazan popis ako nema netočnih tvrdnji.
- Dodatni detalj koji službeni odgovor ne spominje nije kriva tvrdnja ni proturječje ako on
  i službeni odgovor mogu oba biti istiniti (npr. „do obustave Poziva” i „poziv se zatvara
  iscrpljenjem sredstava”). Kriva tvrdnja i proturječje su samo tvrdnje koje ne mogu biti
  istinite ako je službeni odgovor istinit (npr. „ISO je prihvatljiv” kad službeni odgovor
  kaže da nije, ili drugi rok).
Ako je službeni odgovor kasnije izmijenjen, vrijedi zadnja izmjena.
Vrati JSON: {"cinjenice": [{"br": 1, "status": "..."}], "ocjena": "tocno" | "djelomicno" | "netocno", "suzdrzavanje": false, "krive_tvrdnje": ["..."], "obrazlozenje": "jedna kratka rečenica"}
```

### A.2 Groundedness check, `groundedness-v1` (gpt-6.2-astra)

System message:

```text
Ti si strogi provjeravatelj utemeljenosti odgovora u danim dokumentima. Odgovaraš isključivo valjanim JSON-om, bez drugog teksta.
```

User message (the passages are rendered exactly as in the generator's prompt: tag, source line with document type, `doc_id`, validity dates and location, then the text; the question block is the generator's):

```text
Dokumenti koje je sustav dobio:
[D1] {izvor}
{tekst odlomka}

[D2] ...

Datum pitanja: {datum}
Pitanje: {pitanje}

Odgovor sustava:
{odgovor sustava}

Zadatak: provjeri je li svaka tvrdnja iz odgovora sustava utemeljena u danim dokumentima.
- Rastavi odgovor na pojedinačne činjenične tvrdnje (jedan uvjet, rok, iznos, pravilo ili
  činjenica po tvrdnji). Ne navodi savjete i preporuke (npr. „preporučuje se kontaktirati
  nadležno tijelo”), ponavljanje pitanja ni izjave o tome što dokumenti ne sadrže.
- Za svaku tvrdnju odredi status:
  "podrzana": barem jedan dokument je izravno navodi ili iz njega jasno slijedi;
  "proturjeci": nijedan dokument je ne podržava, a barem jedan tvrdi suprotno ili navodi drugi
  rok, iznos ili uvjet;
  "nepodrzana": nijedan dokument je ne navodi niti iz njega slijedi, a nijedan joj ne proturječi.
- Procjenjuj samo prema danim dokumentima, ne prema vlastitom znanju. Ne procjenjuješ je li
  tvrdnja istinita ni je li dokument zastario: tvrdnja koju navodi i zastarjeli dokument je
  podržana. Općenito znanje koje nije u dokumentima je nepodržano.
- Ako tvrdnju jedan dokument podržava, a drugi joj proturječi, status je "podrzana", a oba
  dokumenta navedi.
- "podrzavaju" i "proturjece": oznake dokumenata ([D1], [D2] ...) koji tvrdnju podržavaju ili
  joj proturječe; prazan popis ako ih nema. Oznake koje navodi sam odgovor ne uzimaj zdravo za
  gotovo, provjeri ih.
- "napomena": samo za nepodržane tvrdnje i tvrdnje koje proturječe, jedna kratka rečenica
  zašto; inače prazan niz.
Vrati JSON: {"tvrdnje": [{"br": 1, "tvrdnja": "kratki citat ili sažetak", "status": "podrzana" | "nepodrzana" | "proturjeci", "podrzavaju": ["D1"], "proturjece": [], "napomena": ""}]}
```

Parameters for both: reasoning effort medium, seed 42; temperature cannot be set for these models (fixed at 1), so the cached response is the result of record. Outputs are parsed as JSON; cache keys are stored with every verdict.

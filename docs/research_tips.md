# Research tips

> Practical conclusions from the literature and from research done on 12 Nov 2026, with a note on
> what each is useful for. Translated from the old repository (`docs/research_tips.md`).
> Details and exact references are in `docs/literature_review.md`.
> Rule: **check every number in this file in the original paper before citing it** (CLAUDE.md
> rule 10: numbers only from `docs/literature_review.md` or the paper itself).
> Tips marked **[superseded]** conflict with `docs/plan.md` (17 Nov 2026); the plan wins. They are
> kept so the reasoning is not lost.

---

## 1. Data and evaluation set

- **[superseded: questions are official, not generated]** Generate questions directly in Croatian,
  do not translate from English. SerbianQA (Rađenović et al., LREC 2026) had to correct 7,484
  machine-translated pairs by hand. Still relevant for any LLM-generated artefact (key facts,
  synthetic S2/S4 edits): write prompts in Croatian.
- **Do not summarise source passages before generating from them**, because facts get lost. In
  SerbianQA about 34% of calls on full dissertation abstracts failed, so they switched to
  summarising.
- **Store the evidence (passage) ID with every question.** The supervisor's paper (Topić et al.)
  lists ground truth only at document level as a limitation.
- **Double annotation of 20–30% of questions + Cohen's kappa.** Both the supervisor's paper and
  SerbianQA list missing inter-annotator agreement as a weakness. (Plan: second annotator on part
  of the 20–25% audit sample.)
- **Rough time estimate:** language revision about 7 pairs per hour, answer labelling about 70 per
  hour (SerbianQA). For 300–600 questions count on about 20–85 hours of checking.
- **Define error types in advance** (wrong, incomplete, ambiguous, unanswerable, unnatural Croatian)
  and track the rejection rate.
- **Natural conflicts are our advantage:** ConflictBank and Tug-of-War create conflicts
  artificially, HoH uses Wikipedia edits. Ours come from official documents and have an official
  correct answer.
- **The date is part of the question** (`as_of_date`): the same query has a different correct
  answer before and after an amendment.
- **"Bez uvida u konkretnu prijavu…"** in the Q&A is not a pure refusal, but most often a partial
  answer. Label it separately (`partial`, `no_prior_opinion`).
- **Template questions overestimate the system** (Dokić et al. list it as a limitation).
  **[superseded in part]** The old tip was to paraphrase questions as an ordinary user would ask
  and keep the original. The plan takes official questions as they are; paraphrases could only be
  a separate robustness experiment.
- **Synthetic questions from one model are biased** (CitizenQuery-UK): if anything is generated
  with an LLM, use a different model family from the one being tested.

## 2. Corpus and document versions

- **Changes in the UzP are highlighted in yellow.** What changed can be reconstructed from the PDF
  of the 2nd amendment (highlight rectangles behind the text, via PyMuPDF). Done:
  `croer.ingestion.guidelines_parser` extracts them with offsets.
- **Dated notices go into the corpus** (closing and suspension of the call), because they are what
  most often makes the Guidelines outdated.
- **Recency weighting can smother semantic similarity** (Chronological Knowledge Retrieval,
  Kostis et al. 2026), so they searched by time windows. Compare three variants: filtering by
  `as_of_date`, ranking by date and retrieval by period. (Plan: the temporal signal t is a
  deterministic rule over `valid_from`/`valid_to`.)
- **Merging identical answers from adjacent periods** leaves only the change points, which is
  useful for showing "the rule changed on 11 May 2022".
- **HoH (ACL 2025):** outdated information in the context strongly reduces accuracy, and the effect
  of evidence order depends strongly on the model. Treat passage order as a variable, not a detail
  (the plan measures explanation stability under order permutation).
- **FreshQA:** the number of evidence pieces matters more than their order.

## 3. Retrieval

- **For Croatian the embedding matters more than the LLM.** Dokić et al. (2026): the multilingual
  qwen3-embedding 0.6B gave about 43 percentage points more than nomic-embed-text, and the 4B
  version brought nothing more. The largest embedding is not needed.
- **BGE-M3 and multilingual-e5-large** reached 100% retrieval accuracy on Slovenian with 128-token
  chunks and top-2 (PandaChat-RAG).
- **Smaller chunks are better for retrieval** (PandaChat: 128 > 256 > 512). The supervisor's
  paper: semantic chunking is best; Hitl et al.: 256 tokens with 64 overlap. (Plan: structure-aware
  segmentation by section and paragraph; chunk size is only a fallback for long paragraphs.)
- **Hybrid BM25 + dense (RRF, k = 60) was best** in the supervisor's paper (recall@5 about 0.96 on
  the general and domain corpus). For regulations and calls BM25 helps because they are full of
  exact terms and article numbers.
- **The MS MARCO reranker was worse in the supervisor's paper** (MRR 0.707). Use a multilingual
  reranker or leave it out (plan: bge-reranker-v2-m3 only if it improves recall@5 in the pilot).
- **Retrieval quality is the main driver of the quality of the whole system** (Hitl et al.). Do not
  optimise the LLM before retrieval is good.
- **Long books and thematically homogeneous documents are hardest** (geospatial books: recall@5 only
  0.231). The UzP is a long document, so keep section headings in passages (heading-aware
  segmentation).
- **Always include a simple non-LLM baseline** (e.g. BM25 + return the best passage). In Dokić et
  al. such baselines beat all models on the simple corpus.

## 4. Generation and models

- **The success threshold is instruction following, not model size** (Dokić et al.: Qwen3.5-0.8B
  95.3% > Llama 3.2-3B). Models of 1–3B often do not follow the format.
- **[superseded]** Llama 3.1 8B gave the best balance of quality, speed, cost and openness in the
  supervisor's paper, so it was the suggested starting model. The plan uses Qwen3.5-9B,
  Gemma 4 12B-it and EuroLLM-9B-Instruct-2512 (`configs/models.yaml`).
- **Some models return empty answers** (Kimi-K2.6 was excluded in the supervisor's paper). Count
  and report empty answers separately; do not drop them silently.
- **Temperature 0, fixed seed, versioned prompts.**
- **The prompt "say if the context is not enough" is not the same as measuring abstention.** The
  supervisor's paper has it in the prompt but does not measure abstention separately. (Plan:
  baseline A1.)
- **The "abstention" prompt is a separate operating point** (Hitl et al.: Mistral is less accurate
  but abstains more). Report the trade-off with a risk–coverage curve, not a single number.

## 5. Reliability: sufficiency, abstention, contradictions

- **Models rarely abstain.** In CitizenQuery-UK less than 2% of answers. Hallucinations are not
  average: there is a long tail of bad answers (SD 0.18–0.36), so report the distribution, not
  only the mean.
- **Sufficient Context (ICLR 2025):** an autorater that decides whether the context is sufficient;
  combined with model confidence it gives selective generation (better accuracy at lower
  coverage). This is the basis of our sufficiency module (plan: baseline A2, signal s).
- **CRAG scoring (+1 / 0 / −1)** penalises hallucination more than abstention. That is exactly what
  we want to show.
- **AbstentionBench:** the primary metric is abstention recall; the LLM judge (Llama 3.1 8B) had
  accuracy 0.82 and κ 0.66 against humans. Our judge also has to be validated on a human sample.
- **RefusalBench:** a ready-made taxonomy of kinds of insufficient context; a good template for our
  categories.
- **Corrective RAG** in a closed corpus: the "Incorrect" action cannot go to the web, so it becomes
  abstention. Cite Corrective RAG as arXiv (no peer-reviewed version was found).
- **Self-RAG** requires training; a prompt-reflection variant would be clearly labelled as such.
  **[superseded]** The old plan had CRAG-style (B4) and Self-RAG-style (B5) baselines; the new plan
  uses A1–A5 instead (`docs/plan.md` §7).
- **MADAM-RAG (multi-agent debate):** gains over the strongest baseline are small. A complex
  multi-agent architecture is not worth it.
- **Tug-of-War:** the "Dunning-Kruger" effect (>50%) holds only on NQ, so do not generalise it.
- **Conflict taxonomy** (Xu et al., EMNLP 2024): context–memory, inter-context, intra-memory. We
  deal mostly with **inter-context** conflicts (two retrieved sources) and **context–memory**
  conflicts (the model knows the old rule).

## 6. Explainability and attribution

- **ContextCite:** a LASSO surrogate over random context ablations. Works with a small number of
  ablations and gives contributive attribution.
- **AttriBoT** speeds up leave-one-out in four ways: caching, hierarchical attribution, proxy models
  and proxy pruning. Useful if LOO on an 8B model is too slow.
- **Document-level Shapley (Nematov et al.)** shows position bias. Control passage order
  (permutations). With k = 5 exact Shapley is 32 subsets (plan §6).
- **Self-consistency is not faithfulness** (Parcalabescu and Frank, CC-SHAP). Do not claim an
  explanation is "faithful" just because it is stable.
- **Corroborative** attribution (a source supports a claim) and **contributive** attribution (a
  source caused the answer) are not the same. We measure contributive attribution and treat the
  citations in the answer as corroborative.
- **Explanation stability:** Kendall τ and Jaccard@k of the top-k sources across paraphrases,
  permutations and seeds (required by the thesis task). (Plan RQ4: Spearman under order
  permutation; Kendall τ / Jaccard@k can be reported alongside.)

## 7. Evaluation and statistics

- **ARES:** PPI (prediction-powered inference) gives confidence intervals from a small human sample
  and a large set of LLM-judge scores. A good way to keep human checking small and the results
  statistically sound.
- **RAGAS:** faithfulness, answer relevance, context precision and context recall. The supervisor's
  paper lists it as future work, so we can use it.
- **NLI faithfulness does not catch incomplete answers** (a limitation of the supervisor's paper).
  So a completeness assessment goes with it (plan: key facts).
- **Combine the tests of the supervisor's group** (Kruskal–Wallis, Wilcoxon, bootstrap, Pareto) and
  Dokić's (exact McNemar, TOST, Holm), and **always use Holm correction** (the p-values in the
  supervisor's paper are not corrected).
- **The LLM judge must not be from the same family as the tested model** (CitizenQuery: the judge
  Llama-3.1-8B was also a tested model, a possible bias).
- **Do not choose the best checkpoint or prompt on the test set** (SerbianQA reported the best result
  per epoch on the same 100 pairs). CLAUDE.md rule 5.
- **MultiHop-RAG:** their 28% includes Null questions. Be careful how accuracy is computed when the
  set contains unanswerable questions.

## 8. Croatian language and resources

- **BERTić** (ELECTRA, 8.39 billion words; counted in words, not tokens); **XLM-R-BERTić** was one
  of the best encoders on SQuAD-sr.
- **HR-LLM (beta)**, CECIIS 2024: a Croatian LLM (FFZG).
- **GaMS3-12B** (2026): a Slovenian model also trained on Croatian, Bosnian and Serbian tokens;
  worth trying as an open model from the same language group.
- **CLASSLA** for lemmatisation (BM25 with and without lemmatisation).
- **Croatian case agreement:** BM25 without lemmatisation misses forms ("prijavitelj",
  "prijavitelja", "prijaviteljima"). An argument for hybrid retrieval.

## 9. Motivation for the introduction

- **Commercial legal AI tools with RAG hallucinate in 17–33% of cases**, although vendors claim they
  are "hallucination-free" (Magesh et al., Stanford, *J. Empirical Legal Studies* 2025).
- **Croatian tools make similar claims without a published method:** Ulpian ("anulira
  halucinacije"), Ana Knjigovotkinja ("99,99% provjereno"); TEB AI porezni asistent, AI Računovođa,
  Zakon.ai and Yure.ai publish no evaluation. Neutral wording: "no publicly available evaluation".
  [CITATION NEEDED: link and access date for each claim before use.]
- **The gov.hr AI assistant** (June 2026) has no published accuracy data. [CITATION NEEDED]
- **The closest Croatian work (Dokić et al. 2026)** does not test versions, contradictions or
  unanswerable questions, and that is the gap we fill.
- **The Rijeka group (Marković, Beliga, Meštrović, ISD 2026)** emphasises reliability and temporal
  validity of legal knowledge, but without experiments. Cite them as related work.

## 10. Publication and the paper

- **The supervisor's group publishes in:** MDPI *Information*, *Data Technologies and Applications*
  (Emerald), CMC.
- **Conferences:**
  - CECIIS (Varaždin, September; the 2026 deadline was 31 May; proceedings in WoS);
  - MIPRO (Opatija; the 2026 full-paper deadline was 16 Feb);
  - NLLP workshop with EMNLP (legal NLP, international).
  Check the 2027 deadlines. (The plan's current workshop options are EACL 2027 SRW and SlavicNLP
  2027, `docs/plan.md` §3.)
- **Publish the dataset** (Hugging Face) and code (GitHub), as Dokić et al. did. This increases the
  chance of acceptance and of citations (subject to the source terms, `docs/decisions.md` Q4).
- **Intellectual property (if there is commercialisation later):** under FER's regulations
  (2025 version) computer programs made as part of study obligations belong to FER (Art. 18), and
  the contribution with the supervisor is agreed in writing (Art. 9). Check with the supervisor
  before any commercial use. [CITATION NEEDED: link to the regulation]

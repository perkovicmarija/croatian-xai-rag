# 2026-11-19: Pilot evidence draft and split change

## Embeddings and candidates
- BGE-M3 (BAAI/bge-m3, revision 5617a9f61b028005a4858fdac845db406aefb181, CLS pooling,
  normalised, max_length 1024) for all corpus passages and questions; CPU job 1881542
  (`scripts/supek/embed_bge_m3_cpu3h.pbs`); output `results/embeddings/bge-m3/`.
- Pilot candidates (`scripts/pilot/evidence_draft.py candidates`): per question the union of the
  top-20 BM25 and top-20 BGE-M3 passages among `valid_doc_ids`: 21–40 candidates per question,
  1,000 in total (`data/interim/pilot_candidates.jsonl`).

## Luna draft
- `gpt-6-luna` 2026-09-22, reasoning_effort none, temperature 0, seed 42, max 400 tokens, prompt
  version `evidence-draft-v1` (`croer.annotation.prompts`): 30 key-fact calls + 1,000 support
  calls = 1,030 calls; all cached.
- The first run (overnight chain) failed with HTTP 429 (request-rate limit, 4 parallel
  requests); rerun with 2 parallel requests and longer backoff: 309 cache hits, 721 network calls.
- Output `data/annotations/pilot_evidence_draft.jsonl` (status `draft`): 102 key facts, 0 parse
  errors. Support: full 4, partial 272, none 724.
- Per question: only 3 questions have a passage rated full support (3.78, 5.28, 5.101); 2 have no
  passage with any support (5.102, 5.106).
- **Observation for the methodology:** official answers rarely restate a single passage; they
  combine several provisions or add an interpretation. S0 ("full evidence") is therefore better
  defined as a set of passages that together cover the key facts, not as one passage. To be
  confirmed after Marija's review.
- Review file for Marija: `data/interim/pilot_review.md` (`scripts/pilot/review_file.py`).

## Split change (one-off, Marija)
The 5 Tranzicija 2022/2024 pairs with cosine ≥ 0.85 in different splits were moved to test and
merged into one topic per pair (`scripts/data/move_semantic_pairs_to_test.py`, recorded in
`splits.json` → `manual_changes`). New counts: T2022 371/123/128, T2024 243/82/81. KI unchanged
(193/64/63); the pilot is unaffected (KI only).

# orynbek2026veritas: VERITAS (preprint)

Orynbek, Iklassova, Serek, preprints.org 202610.0085 (DOI 10.20944/preprints202610.0085.v1),
October 2026. **Not peer reviewed. The PDF could not be downloaded (HTTP 403); everything below
comes from the abstract/search snippet and from `docs/plan.md`. Verify against the PDF before
citing any number.**

## What they do
Benchmark of RAG reliability under evolving knowledge in Kazakh, Russian and English.

## Data
3,000 items across KZ/RU/EN [CITATION NEEDED: check in the PDF]; five evidence conditions:
stable, new, updated, conflicting, unanswerable; a 999-item test set [CITATION NEEDED].
According to `docs/plan.md`, the benchmark was drafted with AI and only 450 of 3,000 items were
human-checked, with one generator [CITATION NEEDED: check in the PDF].

## Main results
Snippet reports 60.06% vs 52.95% for the proposed method vs a baseline [CITATION NEEDED: metric
and setting unknown without the PDF].

## How we differ
- Official questions with official answers (no AI-drafted items); natural outdated and
  contradictory cases from real amendments, plus labelled controlled scenarios.
- Explainability (XAI features, attribution, explanation faithfulness) is central for us; VERITAS
  has no XAI part (per `docs/plan.md`).
- Croatian, administrative/funding domain.

## What we can adopt
- Condition names as a cross-check of our S0–S5 taxonomy (updated ≈ S3 outdated, conflicting ≈
  S2, unanswerable ≈ S1/insufficient).
- Position: the closest competitor; cite as concurrent work and contrast on data provenance.

## To do
Ask Marija to download the PDF manually (browser) into `docs/literature/pdfs/orynbek2026veritas.pdf`.

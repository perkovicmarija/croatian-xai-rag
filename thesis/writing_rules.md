# Writing rules (thesis and papers)

Merged from the old repository (`CLAUDE.md` §8.1 and §10). They apply to `thesis/` and `paper/`.

## Style

- Scientific, impersonal style, no filler, no marketing tone, no exaggeration. Every claim has a
  source or a result.
- **Never invent citations, numbers or results.** If a claim has no source, write
  `[CITATION NEEDED]`. Numbers from the literature come only from `docs/literature_review.md` or
  from the paper itself, and are checked in the paper before use (CLAUDE.md rule 10).
- Do not call anything "new" or "first" without a targeted literature search; write "we found no
  prior work that…" rather than "no prior work exists".
- Every number in the text comes from a result file in the repository; note the file next to it in
  the draft (`thesis/outline.md`).

## Language

The thesis language is **not decided yet** (`docs/decisions.md`, open question 8). The old
repository assumed Croatian; the paper is in English.

- If the thesis is written in **Croatian**: standard Croatian, impersonal ("U radu se predlaže…").
  At first mention, the English term goes in parentheses: *generiranje s dohvatom znanja (engl.
  Retrieval-Augmented Generation, RAG)*. Abstract (Sažetak) and keywords in Croatian and English.
- If the thesis is written in **English**: abstract and keywords in English and Croatian (FER
  requirement to be confirmed). Croatian terms from the data (UzP, Prilog, Pitanja i odgovori)
  are given in Croatian with an English gloss at first mention.
- Format: **Word**, official FER template (Marija, 9 Dec 2026); rules and page order in
  `thesis/word_format.md`, template in `thesis/template/`. LaTeX only for the paper.

## Results and tables

- Every results table states n (questions and scenarios), the confidence interval and the p-value
  after Holm correction; effect sizes are always reported with p-values.
- After every experiment produce a publication-ready table or figure (script in the repository,
  output in `thesis/figures/`) and a note in `thesis/notes/`.
- Natural and synthetic cases are reported separately (CLAUDE.md rule 8).

## Paper

- The workshop paper is drafted in `paper/` and later reused for chapters 3–6.
- The old rule "do not write the paper until Marija says so" still applies to starting a draft;
  collecting results and candidate formulations in `thesis/notes/` happens continuously.

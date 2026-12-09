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

**English is the official thesis language; a Croatian version is written in parallel**
(Marija, 9 Dec 2026; supervisor's agreement and the Student Office e-mail still pending,
`docs/decisions.md` question 8). The paper is in English.

- **English (official version)**: abstract and keywords in English and Croatian (FER requirement
  for English theses, `thesis/word_format.md`). Croatian terms from the data (UzP, Prilog,
  Pitanja i odgovori) are given in Croatian with an English gloss at first mention.
- **Croatian (parallel version)**: same structure, numbers, figures and tables as the English
  one; standard Croatian, impersonal ("U radu se predlaže…"). At first mention, the English term
  goes in parentheses: *generiranje s dohvatom znanja (engl. Retrieval-Augmented Generation,
  RAG)*. Fixed EN↔HR terms go into a shared glossary so both versions use the same wording.
- English is the master: a chapter is translated after its English text is stable, and every
  change to numbers is made in both versions in the same commit. Figures and tables already come
  in EN and HR from the same result files.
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

# Task: merge the old repository into this one

**Done 17 Nov 2026.** Report, conflicts and open items: `thesis/notes/2026-11-17-merge.md`.

Paste the block below into Claude Code (on Supek, in `~/croatian-xai-rag`). It runs once.

```
Read CLAUDE.md, docs/plan.md and docs/data_sources.md first.

There is an older repository with real work that must be merged into this one:
git@github.com:perkovicmarija/croatian-rag-reliability.git

1. Clone it to ~/old-croatian-rag-reliability (do not modify it; it stays as an archive).
2. Read its CLAUDE.md, docs/research_tips.md and thesis/paper_notes.md (and any other docs).
3. Port the code into this repository:
   - the Q&A parser, the UzP parser, notices parsing, topic/duplicate grouping, document-reference
     analysis and all their tests, from the old package rag_hr into src/croer/ingestion
     (and other croer subpackages where they fit); update imports and paths;
   - data/annotations/* (e.g. qa_manual_fixes.jsonl) and anything else under data/ that is in git;
   - document/question JSON schemas from the old CLAUDE.md into docs/schemas.md.
   Keep this repository's layout, configs and rules. Translate comments, docstrings and docs to
   English. Croatian data, prompts and quotes stay Croatian.
4. Do not copy data/raw PDFs into git if they are large or not allowed; list which raw files
   Marija must place in data/raw/ (she downloads fondovieu documents manually, no scraping).
5. Merge useful content from the old docs (research tips, writing rules, paper notes) into
   docs/ and thesis/ of this repository without contradicting docs/plan.md. Where the old docs
   and the new plan disagree (system names B0–B5/P vs B0–B3/A1–A5/XES, thesis language, schedule),
   follow the new plan and list every conflict in thesis/notes/<today>-merge.md for Marija.
6. If docs/literature_review_hr.md exists (Marija's literature review exported from claude.ai,
   in Croatian), translate it faithfully to docs/literature_review.md. Keep every number, author,
   venue and link exactly; do not add papers or numbers. Keep the Croatian original.
7. Run the tests on the login node (CPU only, short). Fix what breaks.
8. Commit in small steps with short English messages (no Claude attribution), then push.
9. Report: what was ported, what was left out and why, open conflicts, and which raw files are
   missing.
```

# Thesis format: FER Word template

The thesis is written in **Word** (Marija, 9 Dec 2026) using the official FER template
`thesis/template/FER_diplomski_predlozak_2026-06.docx` (version "lipanj 2026"). This file
summarises what the template and the FER course instructions (pasted by Marija, 9 Dec 2026)
require, and what that means for the figures and tables generated in this repository.
The official thesis is in **English** (page order: "English thesis" below); a Croatian version
is kept in parallel (Marija, 9 Dec 2026; supervisor's agreement pending, `docs/decisions.md`, question 8).

## Page and text (from the template's styles)

| Item | Value |
| --- | --- |
| Page | A4; margins top/bottom/right 2.5 cm, left 3.0 cm; **text width 15.5 cm (6.1 in)** |
| Body text (`Normal`) | Times New Roman 12 pt, line spacing 1.5, justified, 6 pt before / 3 pt after |
| `Heading 1` / `2` / `3` | Arial bold 18 / 16 / 14 pt, numbered (1., 1.1., 1.1.1.); no depth below 3 |
| `Podnaslov` | Arial bold 12 pt, unnumbered (fourth level; the only heading style allowed in the appendix) |
| Lists | styles `bullet1`, `bullet2`, `bullet1brojevi`, `bullet1slova`, `bullet2brojevi`, `bullet2slova` |
| Figures | paragraph style `slika` (centred), picture "In line with text" |
| Captions | style `Caption`, 11 pt, centred; figures **below** ("Sl. x.y"), tables **above** ("Tablica x.y"); numbering by chapter (Insert Caption, Numbering includes chapter) |
| Equations | number in parentheses at the right margin, style `formula`; cited as "izraz (1)" |
| Code | style `Kôd` (Courier New) for blocks, "Kôd u tekstu" inline; longer listings get a caption "Kôd x.y" |
| References | style `literatura`, numbered list; one citation style used consistently (we use numeric [n]) |
| Unnumbered H1 | Uvod, Zaključak, Literatura, Skraćenice, Privitak: Heading 1 with the number removed by hand |
| Table of contents | automatic (References → Table of Contents) |

Every figure and table must be referenced in the text **before** it appears (cross-reference).
Figures must stay readable in black-and-white print: grey tones, line styles and markers.
For drawn diagrams the template suggests Arial 10 pt (8 pt if needed), prepared at final size
so the text is not rescaled.

## Order of pages

Croatian thesis (template): cover, inner title page, thesis task (from FERWeb), blank page or
acknowledgements, Sažetak (HR title, abstract of about 100 words, keywords), Summary (EN),
Sadržaj, Uvod, chapters, Zaključak, Literatura, **Izjava o korištenju umjetne inteligencije**,
Skraćenice (optional), Privitak (optional).

English thesis (FER instructions): cover (EN), inner title page (EN), task (EN), task (HR),
title/abstract/keywords (EN), title/abstract/keywords (HR), contents, introduction, chapters,
conclusion, references (EN), AI-use statement (EN). Writing in English must be agreed with the
supervisor and reported by e-mail to the Student Office (stuslu@fer.hr); the supervisor enters
the task in both languages. The thesis is then written and defended in English.

## Submission

- Electronic only, via FERWeb, as **PDF/A** plus the editable source (DOCX), both uploaded
  together, **starting from page 4** (blank page or acknowledgements); the first three pages are
  added by the system. No printed copy.
- Extra material (code, figures, etc.) as **one zip file**. Plan: a snapshot of this repository
  at the final tag, without `results/`, `cache/`, secrets and data whose licence does not allow
  redistribution [to check before submission].
- Turnitin is available for the student to check the text.
- Defence: public, 30 minutes in total (presentation plus questions). Final grade =
  (2 × thesis grade + grades of the committee members) / 5, rounded.
- Winter term: no postponement of the defence is possible (only in the summer term).

## AI-use statement (required section)

The template requires a section listing the AI technologies used, their versions and purpose,
a short account of the student's own interventions and corrections, observed limitations or
hallucinations, and a signed statement that AI was used in line with FER policy and did not
replace the student's critical thinking or contribution. Two different things must be kept
apart in that section:

1. **LLMs as objects of study** (generators Qwen3.5-9B, Gemma 4 12B, EuroLLM-9B; judges
   gpt-6.2-astra and gpt-6.2-sol; groundedness check). These are described in the methods
   chapters with versions and settings; the statement only points there.
2. **AI as a working tool** (coding assistant used for code, scripts, analysis and drafting
   notes in this repository). For this, the provenance already recorded in the repository is
   the evidence: e.g. annotation decisions proposed by the assistant and reviewed by M.P. are
   labelled as such (`data/annotations/grounded_check_pilot-v2_key.jsonl`). Keep labelling
   provenance this way so the statement can be written accurately.

## What this means for generated figures and tables

- Figures are produced by `scripts/pilot/make_figures.py` (and later scripts) as PNG 300 dpi
  (inserted into Word) and PDF. Widths must not exceed the text width of **6.1 in**, so they are
  inserted at 100 % and font sizes stay as designed. Current figures already use grey tones,
  hatching, line styles and markers (black-and-white safe).
- Captions are **not** part of the image; they are added in Word with Insert Caption so that
  numbering and cross-references work. Table captions are already written by the script (in the
  Markdown output); figure captions are not yet [to add].
- Tables are inserted as real Word tables (not images), caption above. LaTeX (`.tex`) outputs are
  only for the paper.

"""Verbatim texts for the thesis appendices, generated from their sources (never typed by hand):

- prompts.md: the Croatian prompts of the generator, built by the same functions that built the
  model inputs (src/croer/generation/prompts.py), with placeholders in angle brackets for the
  passage, question and answer: the answer prompt `pilot-v2` (main experiment) and the
  sufficiency, contradiction and support questions;
- prereg.md: the two locked pre-registration sections of docs/decisions.md, verbatim, with the
  SHA-256 of each section and the committed lock it must match.

    PYTHONPATH=src python scripts/thesis/appendix_texts.py
Output: thesis/tables/appendix/{prompts_en,prompts_hr,prereg}.md (included by thesis/draft/*/1[34]_appendix_*.md)
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "main"))
from final_test_eval import PREREG_MARK, prereg_section

from croer import prereg
from croer.generation import prompts as pr

OUT = ROOT / "thesis" / "tables" / "appendix"
DECISIONS = ROOT / "docs" / "decisions.md"
PASSAGE = {"doc_type": "annex", "doc_id": "<doc_id>", "valid_from": "<vrijedi od>",
           "valid_to": "<vrijedi do>", "page": "<str.>", "section": ["<odjeljak>"],
           "text": "<tekst odlomka>"}


def fence(text: str) -> str:
    return "```\n" + text.rstrip() + "\n```\n"


LABELS = {
    "en": ["Answer prompt pilot-v2, system message", "Answer prompt pilot-v2, user message",
           "Sufficiency (signal s, f(S))", "Contradiction (signal c)",
           "Support (signal u_support, A3)"],
    "hr": ["Uputa za odgovor pilot-v2, sistemska poruka",
           "Uputa za odgovor pilot-v2, korisnička poruka", "Dostatnost (signal s, f(S))",
           "Proturječje (signal c)", "Potkrijepljenost (signal u_support, A3)"],
}


def prompts_md(lang: str) -> str:
    two = [PASSAGE, {**PASSAGE, "doc_id": "<doc_id 2>"}]
    msgs = pr.answer_messages("<pitanje>", "<datum>", two, version="pilot-v2")
    texts = [msgs[0]["content"], msgs[1]["content"],
             pr.sufficiency_messages("<pitanje>", "<datum>", two)[0]["content"],
             pr.contradiction_messages(PASSAGE, {**PASSAGE, "doc_id": "<doc_id 2>"})[0]
             ["content"],
             pr.support_messages("<pitanje>", "<datum>", two, "<generirani odgovor>")[0]
             ["content"]]
    md = []
    for label, text in zip(LABELS[lang], texts, strict=True):
        md.append(f"**{label}**\n")
        md.append(fence(text))
    return "\n".join(md)


def section(mark: str) -> str:
    lines = DECISIONS.read_text(encoding="utf-8").splitlines()
    start = next(i for i, x in enumerate(lines) if x.startswith("## ") and mark in x)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
               len(lines))
    return "\n".join(x.rstrip() for x in lines[start:end]).strip() + "\n"


def prereg_md() -> str:
    md = []
    for mark, lock, text in (
            (prereg.RQ4_MARK, prereg.RQ4_LOCK, section(prereg.RQ4_MARK)),
            (PREREG_MARK, ROOT / "configs" / "final_test_preregistration.sha256",
             prereg_section())):
        h = hashlib.sha256(text.encode("utf-8")).hexdigest()
        committed = Path(lock).read_text().split()[0]
        md.append(f"<!-- {mark}: sha256 {h}; committed lock {committed}; "
                  f"{'MATCH' if h == committed else 'MISMATCH'} -->")
        # verbatim Markdown, rendered as text; only the section headings become bold lines
        md.append("\n".join(f"**{x[3:]}**" if x.startswith("## ") else x
                            for x in text.splitlines()) + "\n")
    return "\n".join(md)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "hr"):
        (OUT / f"prompts_{lang}.md").write_text(prompts_md(lang), encoding="utf-8")
    (OUT / "prereg.md").write_text(prereg_md(), encoding="utf-8")
    print((OUT / "prereg.md").read_text(encoding="utf-8").count("MATCH"), "sections checked")
    for ln in (OUT / "prereg.md").read_text(encoding="utf-8").splitlines():
        if ln.startswith("<!--"):
            print(ln)


if __name__ == "__main__":
    main()

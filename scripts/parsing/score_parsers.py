"""Character- and word-level checks of the parser outputs in data/interim/parsing_comparison/.

Reference: the PDF text layer (PyMuPDF get_text). The PDFs are born-digital, so the text layer
has the exact characters; it says nothing about table structure or reading order, which are
judged by hand against source.png (see the note thesis/notes/2026-11-17-azure-setup.md).

Per page and engine:
  diacritics  count of č ć đ š ž (any case) in the output / in the reference
  word_recall share of reference words (multiset) found in the output
  word_prec   share of output words (multiset) found in the reference (merged or split
              words such as "veličinipoduzeća" lower both)
Writes data/interim/parsing_comparison/scores.tsv.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/score_parsers.py
"""

from __future__ import annotations

import re
from collections import Counter

from croer.paths import DATA_DIR

ROOT = DATA_DIR / "interim" / "parsing_comparison"
OUTPUTS = {"pymupdf4llm": "pymupdf4llm.md", "azure_di": "azure_di.md", "docling": "docling.md"}
DIACRITICS = re.compile(r"[čćđšžČĆĐŠŽ]")


def clean(text: str) -> str:
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)  # Azure page-number comments
    text = re.sub(r"<[^>]+>", " ", text)  # html tables, <br>, <mark>, <sup>
    return re.sub(r"[|*#_~`>]", " ", text)


def words(text: str) -> Counter:
    return Counter(re.findall(r"\w+", text))


def main() -> None:
    rows = [["page", "engine", "diacritics_out", "diacritics_ref", "word_recall", "word_prec"]]
    for page_dir in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        ref_text = (page_dir / "pymupdf_text.txt").read_text(encoding="utf-8")
        ref = words(ref_text)
        n_ref_d = len(DIACRITICS.findall(ref_text))
        for engine, fname in OUTPUTS.items():
            f = page_dir / fname
            if not f.exists():
                continue
            out_text = clean(f.read_text(encoding="utf-8"))
            out = words(out_text)
            common = sum((ref & out).values())
            rows.append([page_dir.name, engine, str(len(DIACRITICS.findall(out_text))),
                         str(n_ref_d), f"{common / sum(ref.values()):.3f}",
                         f"{common / max(sum(out.values()), 1):.3f}"])
    (ROOT / "scores.tsv").write_text("\n".join("\t".join(r) for r in rows) + "\n",
                                     encoding="utf-8")
    for r in rows:
        print("  ".join(f"{c:<30}" if i == 0 else f"{c:<14}" for i, c in enumerate(r)))


if __name__ == "__main__":
    main()

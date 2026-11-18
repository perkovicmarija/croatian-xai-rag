"""Audit for missed strikethroughs: horizontal thin segments that cross the middle of at least
one letter (same band as the strike detector) but were not accepted as strikes.

For each such segment: page, coverage, the characters it crosses and how far it runs past them.
Output: data/interim/strike_audit.tsv (one row per rejected candidate). Runs as part of a PBS
job or on the login node (PyMuPDF only).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/strike_audit.py
"""

from __future__ import annotations

import pymupdf

from croer.ingestion import pdf_layout as L
from croer.paths import DATA_DIR, RAW_DIR


def main() -> None:
    rows = [["file", "page", "x0", "x1", "y", "thickness", "coverage", "crossed_text",
             "run_past_text_pt"]]
    accepted = 0
    for f in sorted(RAW_DIR.glob("npoo_*/*/*.pdf")):
        if f.parent.name not in ("guidelines", "annexes"):
            continue
        doc = pymupdf.open(f)
        for i in range(doc.page_count):
            page = doc[i]
            chars = L.page_chars(page)
            thin, yellow = L.page_segments(page)
            accepted += len(L.mark_chars(chars, thin, yellow))
            for s in thin:
                if not s.horizontal or s.strike:
                    continue
                ymid = (s.y0 + s.y1) / 2
                hits = [c for c in chars if not c.c.isspace() and c.size > 0
                        and min(c.x1, s.x1) - max(c.x0, s.x0) > 0.5 * max(c.x1 - c.x0, 0.1)
                        and L.STRIKE_BAND[0] <= (c.baseline - ymid) / c.size <= L.STRIKE_BAND[1]]
                if not hits:
                    continue
                cov = L._merged_length([(max(c.x0, s.x0), min(c.x1, s.x1)) for c in hits]) \
                    / max(s.x1 - s.x0, 0.1)
                past = (s.x1 - s.x0) - (max(c.x1 for c in hits) - min(c.x0 for c in hits))
                rows.append([f.relative_to(RAW_DIR).as_posix(), str(i + 1), f"{s.x0:.1f}",
                             f"{s.x1:.1f}", f"{ymid:.1f}", f"{s.y1 - s.y0:.2f}", f"{cov:.2f}",
                             L.chars_text(sorted(hits, key=lambda c: c.x0))[:80],
                             f"{past:.1f}"])
    out = DATA_DIR / "interim" / "strike_audit.tsv"
    out.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
    print(f"accepted strike segments: {accepted}; rejected candidates: {len(rows) - 1} -> {out}")


if __name__ == "__main__":
    main()

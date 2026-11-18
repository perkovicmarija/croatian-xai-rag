"""Check pages for the layout parser (croer.ingestion.pdf_layout).

    select    the 4 comparison pages + 10 random pages (seed 42) from 10 other guideline and
              annex PDFs -> data/interim/layout_check/pages.json
    assemble  after the Docling job (scripts/supek/docling_layout_check.pbs): markup transfer,
              heading levels, table checks, Azure fallback -> data/interim/layout_check/<id>/
              (blocks.jsonl, clean.md, review.md, summary.json, source.png) and index.tsv

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/layout_check.py select
"""

from __future__ import annotations

import argparse
import json
import random
import re

from croer.paths import DATA_DIR, RAW_DIR

OUT = DATA_DIR / "interim" / "layout_check"
COMPARISON = DATA_DIR / "interim" / "parsing_comparison"


def select() -> list[dict]:
    import pymupdf

    pages = []
    for d in sorted(p for p in COMPARISON.iterdir() if p.is_dir()):
        spec = json.loads((d / "page.json").read_text(encoding="utf-8"))
        pages.append({"id": spec["id"], "file": spec["file"], "page": spec["page"],
                      "kind": "comparison"})
    used = {p["file"] for p in pages}
    pdfs = sorted(p.relative_to(RAW_DIR).as_posix() for p in RAW_DIR.glob("npoo_*/*/*.pdf")
                  if p.parent.name in ("guidelines", "annexes"))
    candidates = [f for f in pdfs if f not in used]
    rng = random.Random(42)
    for f in rng.sample(candidates, 10):
        doc = pymupdf.open(RAW_DIR / f)
        with_text = [i + 1 for i in range(doc.page_count) if doc[i].get_text().strip()]
        n = rng.choice(with_text)
        slug = re.sub(r"[^a-z0-9]+", "_", f.lower().removesuffix(".pdf"))[-40:].strip("_")
        pages.append({"id": f"rand_{slug}_p{n}", "file": f, "page": n, "kind": "random"})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    return pages


def assemble() -> None:
    import pymupdf

    from croer.ingestion.pdf_layout import assemble as run
    from croer.ingestion.pdf_layout import write_outputs
    from croer.provenance import git_hash

    pages = json.loads((OUT / "pages.json").read_text(encoding="utf-8"))
    rows = [["id", "kind", "pdf", "page", "blocks", "tables", "tables_failed", "azure_used",
             "deleted", "added", "output"]]
    for p in pages:
        d = OUT / p["id"]
        pdf = RAW_DIR / p["file"]
        doc = json.loads((d / "docling.json").read_text(encoding="utf-8"))
        blocks, summary = run(pdf, doc)
        write_outputs(blocks, summary, {"source_file": p["file"], "git_hash": git_hash()}, d)
        pymupdf.open(pdf)[p["page"] - 1].get_pixmap(dpi=110).save(d / "source.png")
        tables = [b for b in blocks if b["type"] == "table"]
        rows.append([p["id"], p["kind"], f"data/raw/{p['file']}", str(p["page"]),
                     str(len(blocks)), str(len(tables)),
                     str(sum(not t["table"]["check"]["passed"] for t in tables)),
                     str(sum(t["table"]["source"] == "azure_di" for t in tables)),
                     str(sum(len(b["deleted_text"]) for b in blocks)),
                     str(sum(len(b["added_text"]) for b in blocks)),
                     d.relative_to(DATA_DIR.parent).as_posix()])
        print("  ".join(rows[-1][:10]))
    (OUT / "index.tsv").write_text("\n".join("\t".join(r) for r in rows) + "\n",
                                   encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["select", "assemble"])
    a = ap.parse_args()
    if a.step == "select":
        for p in select():
            print(p["kind"], p["file"], p["page"])
    else:
        assemble()

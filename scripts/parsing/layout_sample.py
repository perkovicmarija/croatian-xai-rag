"""Second manual-check sample of the layout parser: 12 pages, 4 per call, guidelines and annexes
mixed, weighted towards tables and amendment markup.

Per call (seed 42), each slot from a different document where possible, never a page from the
first check (data/interim/layout_check/pages.json):
  1. guidelines page with a table and markup (else: with a table)
  2. guidelines page with markup (deleted or added text; else: with a table)
  3. annex page with a table and markup (else: with a table)
  4. annex page with deleted text (else: with markup; else: with a table)
Output: data/interim/layout_check2/<id>/ (blocks.jsonl, clean.md, review.md, source.png) and
index.tsv. Needs data/processed/<call>/layout/ (scripts/parsing/parse_call_pdfs.py assemble).
"""

from __future__ import annotations

import json
import random

from croer.ingestion.pdf_layout import render
from croer.ingestion.sources import CALLS
from croer.paths import DATA_DIR, PROCESSED_DIR, RAW_DIR

OUT = DATA_DIR / "interim" / "layout_check2"
FIRST = DATA_DIR / "interim" / "layout_check" / "pages.json"


def page_stats(call: str) -> list[dict]:
    pages = {}
    for d in sorted((PROCESSED_DIR / call / "layout").iterdir()):
        for line in (d / "blocks.jsonl").read_text(encoding="utf-8").splitlines():
            b = json.loads(line)
            key = (d.name, b["page"])
            s = pages.setdefault(key, {"doc_id": d.name, "file": b["source_file"],
                                       "page": b["page"], "tables": 0, "deleted": 0,
                                       "added": 0, "failed": 0, "blocks": []})
            s["blocks"].append(b)
            s["deleted"] += len(b["deleted_text"])
            s["added"] += len(b["added_text"])
            if b["type"] == "table":
                s["tables"] += 1
                s["failed"] += not b["table"]["check"]["passed"]
    return list(pages.values())


def main() -> None:
    rng = random.Random(42)
    done = {(p["file"], p["page"]) for p in json.loads(FIRST.read_text(encoding="utf-8"))}
    chosen, picked = [], set()
    for call in sorted(CALLS):
        stats = [s for s in page_stats(call) if (s["file"], s["page"]) not in done]
        uzp = [s for s in stats if "/guidelines/" in s["file"]]
        ann = [s for s in stats if "/annexes/" in s["file"]]
        slots = [
            ("uzp_table_markup", uzp, [lambda s: s["tables"] and (s["deleted"] or s["added"]),
                                       lambda s: s["tables"]]),
            ("uzp_markup", uzp, [lambda s: s["deleted"], lambda s: s["added"],
                                 lambda s: s["tables"]]),
            ("annex_table_markup", ann, [lambda s: s["tables"] and (s["deleted"] or s["added"]),
                                         lambda s: s["tables"]]),
            ("annex_deleted", ann, [lambda s: s["deleted"], lambda s: s["added"],
                                    lambda s: s["tables"]]),
        ]
        used_docs = set()
        for slot, pool, rules in slots:
            pick = None
            for rule in rules:
                cands = [s for s in pool if rule(s) and s["doc_id"] not in used_docs]
                cands = cands or [s for s in pool if rule(s)
                                  and (s["doc_id"], s["page"]) not in picked]
                if cands:
                    pick = rng.choice(sorted(cands, key=lambda s: (s["doc_id"], s["page"])))
                    break
            if pick is None:
                continue
            used_docs.add(pick["doc_id"])
            picked.add((pick["doc_id"], pick["page"]))
            chosen.append({**pick, "slot": slot, "call": call})
    import pymupdf

    rows = [["id", "call", "slot", "pdf", "page", "tables", "failed", "deleted", "added",
             "output"]]
    OUT.mkdir(parents=True, exist_ok=True)
    for s in chosen:
        pid = f"{s['doc_id']}_p{s['page']}"
        d = OUT / pid
        d.mkdir(parents=True, exist_ok=True)
        with (d / "blocks.jsonl").open("w", encoding="utf-8") as fh:
            for b in s["blocks"]:
                fh.write(json.dumps(b, ensure_ascii=False) + "\n")
        (d / "clean.md").write_text(render(s["blocks"], "text"), encoding="utf-8")
        (d / "review.md").write_text(render(s["blocks"], "review"), encoding="utf-8")
        pymupdf.open(RAW_DIR / s["file"])[s["page"] - 1].get_pixmap(dpi=110).save(
            d / "source.png")
        rows.append([pid, s["call"], s["slot"], f"data/raw/{s['file']}", str(s["page"]),
                     str(s["tables"]), str(s["failed"]), str(s["deleted"]), str(s["added"]),
                     d.relative_to(DATA_DIR.parent).as_posix()])
        print("\t".join(rows[-1][:9]))
    (OUT / "index.tsv").write_text("\n".join("\t".join(r) for r in rows) + "\n",
                                   encoding="utf-8")


def refresh() -> None:
    """Re-render the pages already listed in index.tsv from the current layout output."""
    import csv

    rows = list(csv.reader((OUT / "index.tsv").open(encoding="utf-8"), delimiter="\t"))[1:]
    for r in rows:
        pid, call, page = r[0], r[1], int(r[4])
        doc_id = pid.rsplit("_p", 1)[0]
        blocks = [json.loads(x) for x in (PROCESSED_DIR / call / "layout" / doc_id /
                                          "blocks.jsonl").read_text(encoding="utf-8")
                  .splitlines()]
        blocks = [b for b in blocks if b["page"] == page]
        d = OUT / pid
        with (d / "blocks.jsonl").open("w", encoding="utf-8") as fh:
            for b in blocks:
                fh.write(json.dumps(b, ensure_ascii=False) + "\n")
        (d / "clean.md").write_text(render(blocks, "text"), encoding="utf-8")
        (d / "review.md").write_text(render(blocks, "review"), encoding="utf-8")
        print("refreshed", pid)


if __name__ == "__main__":
    import sys

    refresh() if "--refresh" in sys.argv else main()

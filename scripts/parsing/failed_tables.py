"""Group the tables that fail the layout check, rank them for manual review, and prepare
review folders.

Grouping: the same table repeated across versions of one document (same call, same document
kind such as `uzp` or `annex5`, same normalised start of the first non-empty cell, page within
±3) counts as one group.

Q&A references (official answers are document-level only in qa_doc_refs): an answer refers to a
group when qa_doc_refs lists the group's document (uzp / prilog_N) for that answer and the answer
shares at least one 6-word sequence with the table text.

Priority: KI (pilot) first, then by the number of referring answers.

Output: data/interim/failed_tables/groups.tsv and one folder per group
(<rank>_<id>/: table.md from each version, source.png of the first version, refs.txt).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/failed_tables.py
"""

from __future__ import annotations

import json
import re

from croer.ingestion.pdf_layout import render_table
from croer.paths import DATA_DIR, PROCESSED_DIR, RAW_DIR

OUT = DATA_DIR / "interim" / "failed_tables"
CALLS = ["npoo_ki", "npoo_tranzicija_2022", "npoo_tranzicija_2024"]


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def shingles(text: str, n: int = 6) -> set[tuple[str, ...]]:
    w = words(text)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def kind_of(doc_id: str, call: str) -> str:
    return doc_id[len(call) + 1:].split("_")[0]  # uzp, annex3, ...


def failed_tables() -> list[dict]:
    out = []
    for call in CALLS:
        for d in sorted((PROCESSED_DIR / call / "layout").iterdir()):
            for line in (d / "blocks.jsonl").read_text(encoding="utf-8").splitlines():
                b = json.loads(line)
                if b["type"] != "table" or b["table"]["check"]["passed"]:
                    continue
                cells = sorted(b["table"]["cells"], key=lambda c: (c["row"], c["col"]))
                first = next((c["raw_text"] for c in cells if c["raw_text"].strip()), "")
                out.append({"call": call, "doc_id": d.name, "kind": kind_of(d.name, call),
                            "file": b["source_file"], "page": b["page"], "block": b,
                            "sig": " ".join(words(first))[:40],
                            "text": " ".join(c["raw_text"] for c in cells)})
    return out


def group(tables: list[dict]) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for t in tables:
        for g in groups:
            h = g[0]
            if (h["call"], h["kind"], h["sig"]) == (t["call"], t["kind"], t["sig"]) \
                    and abs(h["page"] - t["page"]) <= 3 \
                    and t["doc_id"] not in {x["doc_id"] for x in g}:
                g.append(t)
                break
        else:
            groups.append([t])
    return groups


def qa_refs(call: str) -> list[dict]:
    items = {json.loads(line)["code"]: json.loads(line) for line in
             (PROCESSED_DIR / call / "qa_items.jsonl").read_text(encoding="utf-8").splitlines()}
    out = []
    for line in (PROCESSED_DIR / call / "qa_doc_refs.jsonl").read_text(encoding="utf-8") \
            .splitlines():
        r = json.loads(line)
        it = items.get(r["code"])
        if it and it.get("answer"):
            out.append({"item_no": r["item_no"], "docs": set(r["docs"]),
                        "sh": shingles(it["answer"])})
    return out


def main() -> None:
    import pymupdf

    tables = failed_tables()
    groups = group(tables)
    refs = {c: qa_refs(c) for c in CALLS}
    rows = []
    for g in groups:
        h = g[0]
        doc_key = "uzp" if h["kind"] == "uzp" else "prilog_" + h["kind"].removeprefix("annex")
        sh = set().union(*(shingles(t["text"]) for t in g))
        hits = [r["item_no"] for r in refs[h["call"]] if doc_key in r["docs"] and r["sh"] & sh]
        rows.append({"group": g, "qa": hits})
    rows.sort(key=lambda r: (r["group"][0]["call"] != "npoo_ki", -len(r["qa"]),
                             r["group"][0]["doc_id"], r["group"][0]["page"]))
    OUT.mkdir(parents=True, exist_ok=True)
    lines = [["rank", "id", "call", "kind", "versions", "pages", "qa_refs", "docling_reasons",
              "azure_reasons", "folder"]]
    for i, r in enumerate(rows, 1):
        g = r["group"]
        h = g[0]
        gid = f"{i:03d}_{h['doc_id']}_p{h['page']}"
        d = OUT / gid
        d.mkdir(exist_ok=True)
        md = []
        for t in g:
            tb = t["block"]["table"]
            md.append(f"## {t['doc_id']} p. {t['page']} (source {tb['source']}; docling "
                      f"{tb['docling_check']['reasons']}; azure "
                      f"{(tb['azure'] or {}).get('check', {}).get('reasons')})\n\n"
                      + render_table(tb["cells"], "raw_text"))
        (d / "table.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")
        (d / "refs.txt").write_text("\n".join(r["qa"]) + "\n", encoding="utf-8")
        pymupdf.open(RAW_DIR / h["file"])[h["page"] - 1].get_pixmap(dpi=110).save(
            d / "source.png")
        az = (h["block"]["table"]["azure"] or {}).get("check", {}).get("reasons")
        lines.append([str(i), gid, h["call"], h["kind"], str(len(g)),
                      ",".join(f"{t['doc_id'].split('_')[-1]}:{t['page']}" for t in g),
                      str(len(r["qa"])), "+".join(h["block"]["table"]["docling_check"]
                                                  ["reasons"]),
                      "+".join(az) if az else "-", d.relative_to(DATA_DIR.parent).as_posix()])
    (OUT / "groups.tsv").write_text("\n".join("\t".join(x) for x in lines) + "\n",
                                    encoding="utf-8")
    print(f"{len(tables)} failing tables in {len(groups)} groups")
    for x in lines[1:]:
        print("\t".join(x[:9]))


if __name__ == "__main__":
    main()

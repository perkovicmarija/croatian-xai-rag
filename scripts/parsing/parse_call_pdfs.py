"""Parse all guideline (UzP) and annex PDFs of the three NPOO calls with the layout parser.

    list      write data/interim/docling/<call>/docs.json (one entry per PDF, doc_id from the
              raw manifest) -> input for scripts/supek/docling_call.pbs (one job per call)
    assemble  after Docling: croer.ingestion.pdf_layout per document ->
              data/processed/<call>/layout/<doc_id>/ (blocks.jsonl, clean.md, review.md,
              summary.json) and data/processed/layout_report.json

Legal acts are not parsed here (they will be parsed from HTML by article).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/parsing/parse_call_pdfs.py list
"""

from __future__ import annotations

import argparse
import json
import re
import sys

from croer.data.manifest import read_manifest
from croer.ingestion.forms_parser import form_slug
from croer.ingestion.sources import CALLS
from croer.paths import DATA_DIR, PROCESSED_DIR, RAW_DIR

DOCLING_DIR = DATA_DIR / "interim" / "docling"


def doc_id(call: str, rel: str, version: str) -> str:
    name = rel.rsplit("/", 1)[-1]
    kind = "uzp" if "/guidelines/" in rel else form_slug(name)
    return f"{call}_{kind}_{version}"


def list_docs() -> dict[str, list[dict]]:
    manifest = {e.path: e.meta for e in read_manifest()}
    out = {}
    for call in sorted(CALLS):
        docs = []
        for p in sorted((RAW_DIR / call).glob("*/*.pdf")):
            if p.parent.name not in ("guidelines", "annexes"):
                continue
            rel = p.relative_to(RAW_DIR).as_posix()
            meta = manifest[rel]
            docs.append({"id": doc_id(call, rel, meta["version"]), "file": rel,
                         "version_id": meta["version"], "valid_from": meta["valid_from"] or None,
                         "valid_to": meta["valid_to"] or None,
                         "doc_type": meta["doc_type"],
                         "source_url": meta["source_page"] or CALLS[call]["source_url"],
                         "retrieved_at": meta["retrieved_at"] or None,
                         "call": call, "call_code": CALLS[call]["call_code"]})
        ids = [d["id"] for d in docs]
        if len(ids) != len(set(ids)):
            sys.exit(f"duplicate doc ids in {call}: {ids}")
        (DOCLING_DIR / call).mkdir(parents=True, exist_ok=True)
        (DOCLING_DIR / call / "docs.json").write_text(json.dumps(docs, ensure_ascii=False,
                                                                 indent=1), encoding="utf-8")
        out[call] = docs
    return out


def assemble(calls: list[str]) -> None:
    from croer.ingestion.pdf_layout import assemble as run
    from croer.ingestion.pdf_layout import write_outputs
    from croer.provenance import git_hash

    report_path = PROCESSED_DIR / "layout_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for call in calls:
        docs = json.loads((DOCLING_DIR / call / "docs.json").read_text(encoding="utf-8"))
        for d in docs:
            dj = DOCLING_DIR / call / d["id"] / "docling.json"
            doc = json.loads(dj.read_text(encoding="utf-8"))
            blocks, summary = run(RAW_DIR / d["file"], doc)
            meta = {k: d[k] for k in ("call", "call_code", "doc_type", "version_id",
                                      "valid_from", "valid_to", "source_url", "retrieved_at")}
            meta = {"doc_id": d["id"], **meta, "source_file": d["file"], "synthetic": False,
                    "git_hash": git_hash()}
            out = PROCESSED_DIR / call / "layout" / d["id"]
            write_outputs(blocks, summary, meta, out)
            tables = [b for b in blocks if b["type"] == "table"]
            heads = [b for b in blocks if b["type"] in ("section_header", "title")]
            report[d["id"]] = {
                "call": call, "file": d["file"], "pages": len(summary["pages"]),
                "blocks": len(blocks), "tables": len(tables),
                "tables_failed": [{"page": t["page"], "reasons": t["table"]["docling_check"]
                                   ["reasons"], "azure_reasons": (t["table"]["azure"] or {})
                                   .get("check", {}).get("reasons")}
                                  for t in tables if not t["table"]["check"]["passed"]],
                "tables_azure": [t["page"] for t in tables if t["table"]["source"] == "azure_di"],
                "deleted": sum(len(b["deleted_text"]) for b in blocks),
                "added": sum(len(b["added_text"]) for b in blocks),
                "headings": len(heads),
                "headings_numbered": [{"page": h["page"], "level": h["level"],
                                       "text": h["text"][:80]}
                                      for h in heads if h["level_source"] == "numbering"
                                      and "." in (h["numbering"] or "")],
                "headings_single_number": sum(1 for h in heads if h["level_source"] == "numbering"
                                              and "." not in (h["numbering"] or "")),
                "out": out.relative_to(DATA_DIR.parent).as_posix(),
            }
            r = report[d["id"]]
            print(f"{d['id']:42s} p={r['pages']:3d} tab={r['tables']:3d} "
                  f"fail={len(r['tables_failed'])} az={len(r['tables_azure'])} "
                  f"del={r['deleted']:3d} add={r['added']:3d} dec_head={len(r['headings_numbered'])}",
                  flush=True)
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                   encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["list", "assemble"])
    ap.add_argument("--call", action="append", choices=sorted(CALLS))
    a = ap.parse_args()
    if a.step == "list":
        for call, docs in list_docs().items():
            print(call, len(docs), [d["id"] for d in docs])
    else:
        assemble(a.call or sorted(CALLS))

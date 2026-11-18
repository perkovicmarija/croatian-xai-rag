"""Run Docling on a list of PDF pages and save the document JSON (CPU job; no network).

Input: a JSON list of {"id", "file" (relative to data/raw), "page"} (or "pages": [first, last];
omit both for the whole document). Output: <out-root>/<id>/docling.json + docling_meta.json.
Options match the parsing comparison: no OCR (born-digital PDFs), TableFormer accurate,
cell matching on. Models from $DOCLING_ARTIFACTS_PATH.
"""

from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import os
import time
from pathlib import Path

from croer.paths import RAW_DIR
from croer.provenance import git_hash


def converter():
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
    from docling.document_converter import DocumentConverter, PdfFormatOption

    opts = PdfPipelineOptions(artifacts_path=os.environ.get("DOCLING_ARTIFACTS_PATH"))
    opts.do_ocr = False
    opts.do_table_structure = True
    opts.table_structure_options.mode = TableFormerMode.ACCURATE
    opts.table_structure_options.do_cell_matching = True
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(
        pipeline_options=opts)})
    return conv, opts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=Path, required=True)
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--skip-existing", action="store_true",
                    help="skip entries whose docling.json exists (resume after a time-out)")
    args = ap.parse_args()
    conv, opts = converter()
    for spec in json.loads(args.pages.read_text(encoding="utf-8")):
        out = args.out_root / spec["id"]
        if args.skip_existing and (out / "docling.json").exists():
            continue
        out.mkdir(parents=True, exist_ok=True)
        kw = {}
        if "page" in spec:
            kw["page_range"] = (spec["page"], spec["page"])
        elif "pages" in spec:
            kw["page_range"] = tuple(spec["pages"])
        t0 = time.monotonic()
        res = conv.convert(RAW_DIR / spec["file"], **kw)
        (out / "docling.json").write_text(json.dumps(res.document.export_to_dict(),
                                                     ensure_ascii=False), encoding="utf-8")
        meta = {"file": spec["file"], **kw, "seconds": round(time.monotonic() - t0, 2),
                "docling": md.version("docling"),
                "docling_ibm_models": md.version("docling-ibm-models"),
                "options": {"do_ocr": False,
                            "table_structure_options": repr(opts.table_structure_options)},
                "git_hash": git_hash()}
        (out / "docling_meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print(spec["id"], meta["seconds"], flush=True)


if __name__ == "__main__":
    main()

"""Run one PDF parser on the four hardest table pages and save its raw output.

Output: data/interim/parsing_comparison/<page_id>/<engine>.{md,txt,json} plus meta_<engine>.json
(engine and API versions, runtime, git hash) and source.png (the page rendered by PyMuPDF).

Each engine runs in the environment that has it:
  pymupdf  dev venv, login node (CPU, seconds):
      PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python \
          scripts/parsing/compare_parsers.py --engine pymupdf
  azure    container on the login node (network only; the dev venv has no SSL):
      apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF \
          python3 scripts/parsing/compare_parsers.py --engine azure
  docling  PBS job (scripts/supek/docling_compare.pbs), venv $WORK/venvs/docling

Azure calls go through croer.azure (cached: re-running sends nothing).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from croer.paths import DATA_DIR, RAW_DIR
from croer.provenance import git_hash

OUT_DIR = DATA_DIR / "interim" / "parsing_comparison"

# Page numbers are 1-based, as printed on the page.
PAGES = [
    {"id": "ki_uzp_p12_intensity",
     "file": "npoo_ki/guidelines/NPOO.C1.1.2._R2-I5.01_UzP_KI_2.izmjena_Poziva.pdf", "page": 12,
     "why": "KI UzP: aid intensity by NUTS 2 region; two-row header with merged cells, "
            "two region names in one cell, boxed bold notes below the table"},
    {"id": "terug2_uzp3_p24_intensity",
     "file": "npoo_tranzicija_2024/guidelines/UZP_TERUG2_3_izmjena.pdf", "page": 24,
     "why": "Tranzicija 2024 UzP (3rd amendment): two coloured intensity tables, merged "
            "row/column headers, values with italic formulas (40 + 20 + 15), footnote marker "
            "in a header cell, footnote at page bottom"},
    {"id": "ki_prilog3_p14_scoring",
     "file": "npoo_ki/annexes/Prilog 3. Postupak dodjele bespovratnih sredstava_ki_2.izmjena "
             "Poziva.pdf", "page": 14,
     "why": "KI Prilog 3: scoring criteria; bullet lists inside cells, points ranges (0-3), "
            "merged total/threshold rows (60, 42), list of minimum points after the table"},
    {"id": "terug2_prilog3_p4_eligibility",
     "file": "npoo_tranzicija_2024/annexes/Prilog 3_kriteriji postupka dodjeleTERUG2_2_izmjena"
             ".pdf", "page": 4,
     "why": "Tranzicija 2024 Prilog 3 (2nd amendment): eligibility criteria with amendment "
            "markup: struck-through old year (2023.) next to new text, yellow highlights, "
            "long multi-paragraph cells, footnote"},
]


def run_pymupdf(pdf: Path, page: int, out: Path) -> dict:
    import pymupdf
    import pymupdf4llm

    doc = pymupdf.open(pdf)
    p = doc[page - 1]
    p.get_pixmap(dpi=110).save(out / "source.png")
    (out / "pymupdf_text.txt").write_text(p.get_text(), encoding="utf-8")
    tables = [t.to_markdown() for t in p.find_tables().tables]
    (out / "pymupdf_tables.md").write_text("\n\n".join(tables), encoding="utf-8")
    md = pymupdf4llm.to_markdown(doc, pages=[page - 1])
    (out / "pymupdf4llm.md").write_text(md, encoding="utf-8")
    return {"pymupdf": pymupdf.VersionBind, "pymupdf4llm": pymupdf4llm.__version__,
            "outputs": ["pymupdf_text.txt", "pymupdf_tables.md", "pymupdf4llm.md"]}


def run_azure(pdf: Path, page: int, out: Path) -> dict:
    from croer.azure import AzureLayout

    di = AzureLayout()
    rec = di.analyze(pdf, pages=str(page), output_content_format="markdown")
    res = rec["response"]["analyzeResult"]
    (out / "azure_di.md").write_text(res["content"], encoding="utf-8")
    (out / "azure_di.json").write_text(json.dumps(rec["response"], ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    return {"model_id": res.get("modelId"), "api_version": res.get("apiVersion"),
            "cache_key": rec["key"], "cached": rec["cached"], "usage": rec["usage"],
            "outputs": ["azure_di.md", "azure_di.json"]}


def run_docling(pdf: Path, page: int, out: Path) -> dict:
    import importlib.metadata as md
    import os

    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
    from docling.document_converter import DocumentConverter, PdfFormatOption

    opts = PdfPipelineOptions(artifacts_path=os.environ.get("DOCLING_ARTIFACTS_PATH"))
    opts.do_ocr = False  # born-digital PDFs; PyMuPDF does not OCR either
    opts.do_table_structure = True
    opts.table_structure_options.mode = TableFormerMode.ACCURATE
    opts.table_structure_options.do_cell_matching = True
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(
        pipeline_options=opts)})
    res = conv.convert(pdf, page_range=(page, page))
    (out / "docling.md").write_text(res.document.export_to_markdown(), encoding="utf-8")
    (out / "docling.json").write_text(
        json.dumps(res.document.export_to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    return {"docling": md.version("docling"), "docling_ibm_models": md.version("docling-ibm-models"),
            "options": {"do_ocr": False, "artifacts_path": str(opts.artifacts_path),
                        "table_structure_options": repr(opts.table_structure_options)},
            "outputs": ["docling.md", "docling.json"]}


ENGINES = {"pymupdf": run_pymupdf, "azure": run_azure, "docling": run_docling}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=ENGINES, required=True)
    args = ap.parse_args()
    for spec in PAGES:
        out = OUT_DIR / spec["id"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "page.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
        t0 = time.monotonic()
        meta = ENGINES[args.engine](RAW_DIR / spec["file"], spec["page"], out)
        meta.update({"engine": args.engine, "seconds": round(time.monotonic() - t0, 2),
                     "git_hash": git_hash(), "source": spec["file"], "page": spec["page"]})
        (out / f"meta_{args.engine}.json").write_text(json.dumps(meta, ensure_ascii=False,
                                                                 indent=1), encoding="utf-8")
        print(spec["id"], args.engine, f"{meta['seconds']}s")


if __name__ == "__main__":
    main()

"""Canonical project paths. Import these instead of hard-coding paths."""

from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"  # never modified (docs/data_sources.md, data rules)
PROCESSED_DIR: Path = DATA_DIR / "processed"  # parser outputs, corpus, eval set (not in git)
ANNOTATIONS_DIR: Path = DATA_DIR / "annotations"  # manual work, always in git
SPLITS_DIR: Path = DATA_DIR / "splits"
RAW_MANIFEST: Path = DATA_DIR / "raw_manifest.tsv"

CORPUS_PATH: Path = PROCESSED_DIR / "corpus.jsonl"
EVAL_PATH: Path = PROCESSED_DIR / "eval.jsonl"

CONFIGS_DIR: Path = PROJECT_ROOT / "configs"
RESULTS_DIR: Path = PROJECT_ROOT / "results"
CACHE_DIR: Path = PROJECT_ROOT / "cache"

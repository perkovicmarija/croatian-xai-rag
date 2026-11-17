"""Checksum manifest for data/raw/.

data/raw/ must never change (docs/data_sources.md, data rules). Raw files are not
committed to git, so a committed manifest (relative path, size, sha256) is what proves
that the files used in an experiment are the original downloads.

Besides the checksum columns the manifest carries hand-curated provenance metadata
(``META_COLUMNS``: call, document type, version, validity dates, source page, retrieval
date, acquisition, notes). Only path, size and sha256 are checked; refreshing the manifest
keeps the metadata of known files and marks new files with a TODO note.

Usage:
    python -m croer.data.manifest            # write/refresh the manifest
    python -m croer.data.manifest --check    # verify files against it
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path

from croer.paths import RAW_DIR, RAW_MANIFEST

CORE_COLUMNS = ("path", "size_bytes", "sha256")
META_COLUMNS = (
    "call",
    "doc_type",
    "version",
    "valid_from",
    "valid_to",
    "source_page",
    "retrieved_at",
    "acquisition",
    "notes",
)
HEADER = "\t".join(CORE_COLUMNS + META_COLUMNS)
LEGACY_HEADER = "\t".join(CORE_COLUMNS)
NEW_FILE_NOTE = "TODO: fill metadata"


@dataclass(frozen=True)
class ManifestEntry:
    path: str  # POSIX path relative to data/raw/
    size_bytes: int
    sha256: str
    # Provenance metadata; not part of equality, so diff() compares only the file itself.
    meta: dict[str, str] = field(default_factory=dict, compare=False, hash=False)


def sha256_of(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk_size):
            h.update(block)
    return h.hexdigest()


def scan(raw_dir: Path = RAW_DIR) -> list[ManifestEntry]:
    """Hash every file under raw_dir (ignores .gitkeep)."""
    entries = []
    for p in sorted(raw_dir.rglob("*")):
        if p.is_file() and p.name != ".gitkeep":
            rel = p.relative_to(raw_dir).as_posix()
            entries.append(ManifestEntry(rel, p.stat().st_size, sha256_of(p)))
    return entries


def write_manifest(entries: list[ManifestEntry], path: Path = RAW_MANIFEST) -> None:
    lines = [HEADER]
    for e in entries:
        values = [e.meta.get(c, "") for c in META_COLUMNS]
        if any(("\t" in v or "\n" in v) for v in values):
            raise ValueError(f"tab or newline in metadata of {e.path}")
        lines.append("\t".join([e.path, str(e.size_bytes), e.sha256, *values]))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_manifest(path: Path = RAW_MANIFEST) -> list[ManifestEntry]:
    """Read the manifest; also accepts the old three-column format."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] not in (HEADER, LEGACY_HEADER):
        raise ValueError(f"Unexpected manifest header in {path}")
    n_cols = len(lines[0].split("\t"))
    entries = []
    for n, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        cols = line.split("\t")
        if len(cols) != n_cols:
            raise ValueError(f"{path}:{n}: expected {n_cols} columns, got {len(cols)}")
        rel, size, digest, *meta = cols
        entries.append(ManifestEntry(rel, int(size), digest, dict(zip(META_COLUMNS, meta))))
    return entries


def refresh(actual: list[ManifestEntry], previous: list[ManifestEntry]) -> list[ManifestEntry]:
    """Scanned entries with metadata carried over by path; new files get a TODO note."""
    old = {e.path: e.meta for e in previous}
    return [
        ManifestEntry(a.path, a.size_bytes, a.sha256, old.get(a.path) or {"notes": NEW_FILE_NOTE})
        for a in actual
    ]


def diff(expected: list[ManifestEntry], actual: list[ManifestEntry]) -> list[str]:
    """Human-readable list of differences; empty list means identical."""
    exp = {e.path: e for e in expected}
    act = {a.path: a for a in actual}
    problems = [f"missing: {p}" for p in sorted(exp.keys() - act.keys())]
    problems += [f"not in manifest: {p}" for p in sorted(act.keys() - exp.keys())]
    problems += [f"changed: {p}" for p in sorted(exp.keys() & act.keys()) if exp[p] != act[p]]
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify instead of writing")
    args = parser.parse_args(argv)

    actual = scan()
    if args.check:
        problems = diff(read_manifest(), actual)
        for p in problems:
            print(p)
        print("OK" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0

    previous = read_manifest() if RAW_MANIFEST.exists() else []
    write_manifest(refresh(actual, previous))
    print(f"Wrote {len(actual)} entries to {RAW_MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Checksum manifest for data/raw/.

data/raw/ must never change (docs/data_sources.md, data rules). Raw files are not
committed to git, so a committed manifest (relative path, size, sha256) is what proves
that the files used in an experiment are the original downloads.

Usage:
    python -m croer.data.manifest            # write/refresh the manifest
    python -m croer.data.manifest --check    # verify files against it
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

from croer.paths import RAW_DIR, RAW_MANIFEST

HEADER = "path\tsize_bytes\tsha256"


@dataclass(frozen=True)
class ManifestEntry:
    path: str  # POSIX path relative to data/raw/
    size_bytes: int
    sha256: str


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
    lines = [HEADER] + [f"{e.path}\t{e.size_bytes}\t{e.sha256}" for e in entries]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_manifest(path: Path = RAW_MANIFEST) -> list[ManifestEntry]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError(f"Unexpected manifest header in {path}")
    entries = []
    for line in lines[1:]:
        if line.strip():
            rel, size, digest = line.split("\t")
            entries.append(ManifestEntry(rel, int(size), digest))
    return entries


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

    write_manifest(actual)
    print(f"Wrote {len(actual)} entries to {RAW_MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

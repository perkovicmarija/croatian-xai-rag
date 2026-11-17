"""Provenance helpers for result records (CLAUDE.md rule 11: git hash in every result)."""

from __future__ import annotations

import subprocess

from croer.paths import PROJECT_ROOT


def git_hash(root=PROJECT_ROOT) -> str:
    """Current commit hash; works without the git binary (e.g. inside the container)."""
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    git = root / ".git"
    head = (git / "HEAD").read_text().strip()
    if not head.startswith("ref: "):
        return head
    ref = head[5:]
    if (git / ref).exists():
        return (git / ref).read_text().strip()
    for line in (git / "packed-refs").read_text().splitlines():
        if line.endswith(" " + ref):
            return line.split()[0]
    raise RuntimeError(f"cannot resolve {ref}")

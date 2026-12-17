"""Pre-registration sections of docs/decisions.md and their locks (SHA-256 of the section,
committed under configs/). Generic version of the final-test lock in
scripts/main/final_test_eval.py, used by RQ4 (section "PRE-REGISTRATION: RQ4 explanations",
lock configs/rq4_preregistration.sha256). The final-test code keeps its own copy unchanged."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from croer.paths import PROJECT_ROOT

DECISIONS = PROJECT_ROOT / "docs" / "decisions.md"
RQ4_MARK = "PRE-REGISTRATION: RQ4 explanations"
RQ4_LOCK = PROJECT_ROOT / "configs" / "rq4_preregistration.sha256"


def section(mark: str, path: Path = DECISIONS) -> str | None:
    """The '## <mark>' section (to the next '## '), lines right-stripped, as in final_test_eval."""
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, x in enumerate(lines) if x.startswith("## ") and mark in x), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
               len(lines))
    return "\n".join(x.rstrip() for x in lines[start:end]).strip() + "\n"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_lock(mark: str, lock: Path) -> str:
    s = section(mark)
    if s is None:
        raise SystemExit(f"no section '## {mark}' in {DECISIONS}")
    if "TBD" in s:
        raise SystemExit("the section still contains TBD")
    h = sha(s)
    lock.write_text(h + "\n", encoding="utf-8")
    return h


def check_lock(mark: str, lock: Path) -> str:
    """Refuse unless the section exists, has no TBD, the lock file is committed and clean, and the
    section's hash equals the lock. Returns the hash."""
    s = section(mark)
    if s is None:
        raise SystemExit(f"refusing the test split: no section '## {mark}'")
    if "TBD" in s:
        raise SystemExit("refusing the test split: the pre-registration still contains TBD")
    rel = str(lock.relative_to(PROJECT_ROOT))
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=PROJECT_ROOT,
                             capture_output=True, check=False).returncode == 0
    dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=PROJECT_ROOT,
                           capture_output=True, text=True, check=False).stdout.strip()
    if not lock.exists() or not tracked or dirty:
        raise SystemExit(f"refusing the test split: {rel} missing, untracked or not committed")
    h = sha(s)
    if lock.read_text(encoding="utf-8").split()[0] != h:
        raise SystemExit(f"refusing the test split: section hash {h} does not match {rel}")
    return h

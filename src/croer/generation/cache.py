"""Disk cache for local LLM calls (CLAUDE.md rule 6): one append-only JSONL file per model under
cache/llm/ (SQLite locking is unreliable on Lustre). Key = SHA-256 of model id, model revision,
call kind, the exact prompt (messages or token ids) and the sampling parameters. One process
writes a model's file at a time (one PBS job per model)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from croer.paths import CACHE_DIR


def cache_key(**spec) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


class LLMCache:
    def __init__(self, model: str, root: Path | None = None):
        root = root or CACHE_DIR / "llm"
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / (model.replace("/", "__") + ".jsonl")
        self.data: dict[str, dict] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:  # a line cut by a killed job
                    continue
                self.data[r["k"]] = r["v"]
        self.hits = self.misses = 0

    def get_many(self, keys: list[str]) -> dict[str, dict]:
        out = {k: self.data[k] for k in keys if k in self.data}
        self.hits += len(out)
        self.misses += len(set(keys) - set(out))
        return out

    def put_many(self, items: dict[str, dict]) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            for k, v in items.items():
                fh.write(json.dumps({"k": k, "v": v}, ensure_ascii=False) + "\n")
        self.data.update(items)

"""Shared plumbing for Azure calls: secrets, disk cache, HTTP with retry, usage log.

Design rules (CLAUDE.md rule 6):
- every call is cached on disk; the key is a SHA-256 over the model, model version, API version,
  request path and request parameters (the endpoint host and the key are never part of it);
- a cached call is never sent again; a per-key lock stops two processes sending the same call;
- every request that reaches the network is appended to the usage log (tokens, pages, cost).

Only the standard library is used, so the module runs both in the dev venv and in the container.
Secrets are read from .env and never printed, logged or written to the cache.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from croer.paths import CONFIGS_DIR, PROJECT_ROOT

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}
# 400 means the request itself is invalid (e.g. an unsupported parameter); it is deterministic
# for the same key, so it is cached as well and never re-sent.
CACHEABLE_ERROR_STATUS = {400}


class AzureError(RuntimeError):
    def __init__(self, status: int, body: Any):
        self.status = status
        self.body = body
        super().__init__(f"Azure HTTP {status}: {json.dumps(body, ensure_ascii=False)[:500]}")


def load_env(path: Path | None = None) -> dict[str, str]:
    """Read KEY=VALUE lines from .env (falls back to os.environ). Never prints values."""
    path = path or PROJECT_ROOT / ".env"
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            values[k.strip().removeprefix("export ").strip()] = v.strip().strip("'\"")
    return {**values, **{k: v for k, v in os.environ.items() if k.startswith("AZURE_")}}


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or CONFIGS_DIR / "azure.yaml").read_text(encoding="utf-8"))


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def cache_key(spec: dict) -> str:
    """SHA-256 of the canonical JSON of everything that defines the call."""
    return hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()


def now_iso() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


@dataclass
class HttpResponse:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8")) if self.body else None


def urllib_transport(
    method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float
) -> HttpResponse:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return HttpResponse(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return HttpResponse(e.code, {k.lower(): v for k, v in e.headers.items()}, e.read())


Transport = Callable[[str, str, dict, "bytes | None", float], HttpResponse]


@dataclass
class RetryPolicy:
    max_attempts: int = 6
    base_delay: float = 2.0
    max_delay: float = 60.0
    timeout: float = 120.0

    def delay(self, attempt: int, headers: dict[str, str]) -> float:
        for h, scale in (("retry-after-ms", 1e-3), ("retry-after", 1.0)):
            if h in headers:
                with contextlib.suppress(ValueError):
                    return min(float(headers[h]) * scale, self.max_delay)
        return min(self.base_delay * 2**attempt, self.max_delay) * (0.5 + random.random() / 2)


def send_with_retry(
    transport: Transport,
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None,
    policy: RetryPolicy,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[HttpResponse, int]:
    """Send one request, retrying on throttling, server errors and network errors."""
    last_exc: Exception | None = None
    for attempt in range(policy.max_attempts):
        try:
            resp = transport(method, url, headers, body, policy.timeout)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            if isinstance(e, urllib.error.URLError) and not isinstance(e.reason, OSError):
                raise  # configuration error (e.g. no SSL support), not a network failure
            last_exc, resp = e, None
        if resp is not None and resp.status not in RETRY_STATUS:
            return resp, attempt + 1
        if attempt + 1 < policy.max_attempts:
            sleep(policy.delay(attempt, resp.headers if resp else {}))
    if resp is not None:
        return resp, policy.max_attempts
    raise ConnectionError(f"no response after {policy.max_attempts} attempts: {last_exc!r}")


@dataclass
class DiskCache:
    root: Path

    def path(self, service: str, key: str) -> Path:
        return self.root / service / key[:2] / f"{key}.json"

    def get(self, service: str, key: str) -> dict | None:
        p = self.path(service, key)
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def put(self, service: str, key: str, record: dict) -> None:
        p = self.path(service, key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)  # atomic: a half-written file is never read as a cache hit

    @contextlib.contextmanager
    def lock(self, service: str, key: str):
        p = self.path(service, key).with_suffix(".lock")
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX)
            except OSError:  # filesystem without flock support: continue unlocked
                pass
            yield


@dataclass
class UsageLog:
    path: Path

    def append(self, entry: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def summary(self) -> dict:
        tot: dict[str, dict] = {}
        if not self.path.exists():
            return tot
        for line in self.path.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            s = tot.setdefault(e["model"], {"calls": 0, "cost_usd": 0.0, "cost_unknown": 0})
            s["calls"] += 1
            for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "pages"):
                s[k] = s.get(k, 0) + (e.get(k) or 0)
            if e.get("cost_usd") is None:
                s["cost_unknown"] += 1
            else:
                s["cost_usd"] += e["cost_usd"]
        return tot


@dataclass
class AzureBase:
    """Common state of the Azure clients."""

    config: dict = field(default_factory=load_config)
    env: dict = field(default_factory=load_env)
    transport: Transport = urllib_transport
    policy: RetryPolicy = field(default_factory=RetryPolicy)
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        self.cache = DiskCache(PROJECT_ROOT / self.config["cache_dir"])
        self.usage = UsageLog(PROJECT_ROOT / self.config["usage_log"])
        self.stats = {"cache_hits": 0, "network_calls": 0}

    def secret(self, env_name: str) -> str:
        if env_name not in self.env or not self.env[env_name]:
            raise KeyError(f"{env_name} is not set in .env")
        return self.env[env_name]

    def cached_call(
        self,
        service: str,
        spec: dict,
        do_request: Callable[[], tuple[int, Any, int]],
        usage_fn: Callable[[Any], dict],
    ) -> dict:
        """Return the cached record for `spec`, or run `do_request` once and cache it.

        `do_request` returns (http_status, json_body, attempts). The record holds the spec
        (no secrets), the response and the usage; errors other than 400 are raised uncached.
        """
        key = cache_key(spec)
        hit = self.cache.get(service, key)
        if hit is None:
            with self.cache.lock(service, key):
                hit = self.cache.get(service, key)  # another process may have finished it
                if hit is None:
                    t0 = time.monotonic()
                    status, body, attempts = do_request()
                    elapsed = round(time.monotonic() - t0, 3)
                    self.stats["network_calls"] += 1
                    usage = usage_fn(body) if status == 200 else {}
                    self.usage.append(
                        {"ts": now_iso(), "service": service, "key": key,
                         "model": spec.get("model"), "model_version": spec.get("model_version"),
                         "status": status, "attempts": attempts, "seconds": elapsed, **usage}
                    )
                    if status != 200 and status not in CACHEABLE_ERROR_STATUS:
                        raise AzureError(status, body)
                    hit = {"key": key, "created_at": now_iso(), "spec": spec,
                           "status": status, "response": body, "usage": usage,
                           "seconds": elapsed}
                    self.cache.put(service, key, hit)
                    hit = {**hit, "cached": False}
                    return self._check(hit)
        self.stats["cache_hits"] += 1
        return self._check({**hit, "cached": True})

    @staticmethod
    def _check(record: dict) -> dict:
        if record["status"] != 200:
            raise AzureError(record["status"], record["response"])
        return record

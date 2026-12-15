"""Azure OpenAI chat completions (judge models) through the shared cache.

Usage:
    from croer.azure import AzureChat
    chat = AzureChat()
    rec = chat.complete([{"role": "user", "content": "..."}], temperature=0, seed=42)
    rec["response"]["choices"][0]["message"]["content"]
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from croer.azure.core import AzureBase, cache_key, send_with_retry


@dataclass
class AzureChat(AzureBase):
    deployment: str = "judge"

    @property
    def dep_cfg(self) -> dict:
        return self.config["openai"]["deployments"][self.deployment]

    def _url(self) -> str:
        cfg = self.config["openai"]
        base = self.secret(cfg["endpoint_env"]).rstrip("/")
        if cfg["api"] != "v1":
            raise ValueError(f"unsupported openai api: {cfg['api']}")
        return f"{base}/openai/v1/chat/completions"

    def spec(self, messages: list[dict], params: dict) -> dict:
        """Everything that defines the call (the cache key is a hash of this)."""
        return {
            "service": "openai.chat",
            "api": self.config["openai"]["api"],
            "deployment_role": self.deployment,
            "model": self.dep_cfg["model"],
            "model_version": self.dep_cfg["model_version"],
            "messages": messages,
            "params": params,
        }

    def usage_fn(self, body: dict) -> dict:
        u = body.get("usage") or {}
        out = {
            "prompt_tokens": u.get("prompt_tokens"),
            "completion_tokens": u.get("completion_tokens"),
            "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens"),
            "response_model": body.get("model"),
        }
        price = self.dep_cfg.get("price_per_1m_tokens") or {}
        if None in (price.get("input"), price.get("output"), out["prompt_tokens"]):
            out["cost_usd"] = None
        else:
            cached = out["cached_tokens"] or 0
            cached_price = price.get("cached_input")
            if cached_price is None:
                cached_price = price["input"]
            out["cost_usd"] = (
                (out["prompt_tokens"] - cached) * price["input"]
                + cached * cached_price
                + (out["completion_tokens"] or 0) * price["output"]
            ) / 1e6
        return out

    def complete(self, messages: list[dict], repeat: int | None = None,
                 cache_only: bool = False, **params) -> dict | None:
        """One cached chat completion. `params` go into the request body unchanged.

        `repeat` (e.g. 0..4) is part of the cache key only and is never sent: it allows a
        deliberate repeatability test of an otherwise identical call. `cache_only`: return the
        cached record, or None without any request (e.g. once a run's budget is spent).
        """
        spec = self.spec(messages, params)
        if repeat is not None:
            spec["repeat"] = repeat
        if cache_only:
            hit = self.cache.get("openai.chat", cache_key(spec))
            if hit is None:
                return None
            self.stats["cache_hits"] += 1
            return self._check({**hit, "cached": True})
        key = self.secret(self.config["openai"]["key_env"])
        deployment = self.secret(self.dep_cfg["deployment_env"])

        def do_request():
            body = json.dumps({"model": deployment, "messages": messages, **params}).encode()
            headers = {"api-key": key, "Content-Type": "application/json"}
            resp, attempts = send_with_retry(
                self.transport, "POST", self._url(), headers, body, self.policy, self.sleep
            )
            return resp.status, resp.json(), attempts

        return self.cached_call("openai.chat", spec, do_request, self.usage_fn)


def message_text(record: dict) -> str:
    return record["response"]["choices"][0]["message"].get("content") or ""

"""Azure Document Intelligence (prebuilt-layout) through the shared cache.

The cache key holds the SHA-256 of the file bytes, the model id, the API version and the
analysis parameters, so the same pages of the same file are never analysed (or billed) twice.
"""

from __future__ import annotations

import hashlib
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from croer.azure.core import AzureBase, AzureError, cache_key, send_with_retry

CONTENT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
                 ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


@dataclass
class AzureLayout(AzureBase):
    model_id: str = "prebuilt-layout"
    poll_interval: float = 2.0
    max_polls: int = 300

    def spec(self, file_sha256: str, file_name: str, params: dict) -> dict:
        return {
            "service": "di.analyze",
            "model": self.model_id,
            "model_version": None,  # known only from the response (analyzeResult.modelId)
            "api_version": self.config["document_intelligence"]["api_version"],
            "file_sha256": file_sha256,
            "file_name": file_name,  # informative only; the hash identifies the content
            "params": params,
        }

    def usage_fn(self, body: dict) -> dict:
        res = body.get("analyzeResult") or {}
        pages = len(res.get("pages") or [])
        price = (self.config["document_intelligence"].get("price_per_1000_pages") or {}).get(
            self.model_id)
        return {"pages": pages, "response_model": res.get("modelId"),
                "api_version": res.get("apiVersion"),
                "cost_usd": None if price is None else pages * price / 1000}

    def _spec_for(self, path: Path, pages: str | None, output_content_format: str):
        data = Path(path).read_bytes()
        params = {"outputContentFormat": output_content_format}
        if pages:
            params["pages"] = pages
        return data, params, self.spec(hashlib.sha256(data).hexdigest(), Path(path).name, params)

    def cached(self, path: Path, pages: str | None = None,
               output_content_format: str = "markdown") -> dict | None:
        """The cached record for this call, or None. Never touches the network."""
        _, _, spec = self._spec_for(path, pages, output_content_format)
        hit = self.cache.get("di.analyze", cache_key(spec))
        return None if hit is None or hit["status"] != 200 else {**hit, "cached": True}

    def analyze(self, path: Path, pages: str | None = None,
                output_content_format: str = "markdown") -> dict:
        """Analyse `path` (optionally only `pages`, e.g. "3,7-8"). Returns the cache record."""
        path = Path(path)
        data, params, spec = self._spec_for(path, pages, output_content_format)
        cfg = self.config["document_intelligence"]
        key = self.secret(cfg["key_env"])
        base = self.secret(cfg["endpoint_env"]).rstrip("/")

        def do_request():
            query = urllib.parse.urlencode({"api-version": cfg["api_version"], **params})
            url = f"{base}/documentintelligence/documentModels/{self.model_id}:analyze?{query}"
            headers = {"Ocp-Apim-Subscription-Key": key,
                       "Content-Type": CONTENT_TYPES[path.suffix.lower()]}
            resp, attempts = send_with_retry(
                self.transport, "POST", url, headers, data, self.policy, self.sleep)
            if resp.status != 202:
                return resp.status, resp.json(), attempts
            op_url = resp.headers["operation-location"]
            for _ in range(self.max_polls):
                self.sleep(self.poll_interval)
                r, a = send_with_retry(self.transport, "GET", op_url,
                                       {"Ocp-Apim-Subscription-Key": key}, None, self.policy,
                                       self.sleep)
                attempts += a
                body = r.json()
                if r.status != 200:
                    return r.status, body, attempts
                if body.get("status") == "succeeded":
                    return 200, body, attempts
                if body.get("status") == "failed":
                    raise AzureError(500, body)  # not cached: a failed analysis may be transient
            raise TimeoutError("Document Intelligence analysis did not finish")

        return self.cached_call("di.analyze", spec, do_request, self.usage_fn)


__all__ = ["AzureLayout"]

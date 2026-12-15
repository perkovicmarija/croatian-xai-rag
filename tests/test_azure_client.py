"""Azure client: caching, retry and usage logging, with a fake transport (no network)."""

import json

import pytest

from croer.azure import AzureChat, AzureError, AzureLayout, cache_key
from croer.azure.core import HttpResponse, RetryPolicy

ENV = {"AZURE_OPENAI_ENDPOINT": "https://example.invalid", "AZURE_OPENAI_KEY": "k",
       "AZURE_OPENAI_DEPLOYMENT_JUDGE": "dep", "AZURE_DI_ENDPOINT": "https://di.invalid",
       "AZURE_DI_KEY": "k2"}


def config(tmp_path, price=None):
    return {"cache_dir": str(tmp_path / "cache"), "usage_log": str(tmp_path / "usage.jsonl"),
            "openai": {"endpoint_env": "AZURE_OPENAI_ENDPOINT", "key_env": "AZURE_OPENAI_KEY",
                       "api": "v1", "deployments": {"judge": {
                           "deployment_env": "AZURE_OPENAI_DEPLOYMENT_JUDGE", "model": "m",
                           "model_version": "v1",
                           "price_per_1m_tokens": price or {"input": None, "output": None}}}},
            "document_intelligence": {"endpoint_env": "AZURE_DI_ENDPOINT",
                                      "key_env": "AZURE_DI_KEY", "api_version": "2024-11-30",
                                      "price_per_1000_pages": {"prebuilt-layout": 10.0}}}


def ok_body(text="ok"):
    return {"model": "m-2026", "choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2}}


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, headers, body))
        status, payload, hdrs = self.responses.pop(0)
        return HttpResponse(status, hdrs, json.dumps(payload).encode())


def make_chat(tmp_path, responses, price=None):
    t = FakeTransport(responses)
    chat = AzureChat(config=config(tmp_path, price), env=ENV, transport=t,
                     policy=RetryPolicy(max_attempts=3), sleep=lambda s: None)
    return chat, t


MSG = [{"role": "user", "content": "Koji je rok?"}]


def test_same_call_is_sent_once(tmp_path):
    chat, t = make_chat(tmp_path, [(200, ok_body(), {})])
    a = chat.complete(MSG, temperature=0, seed=42)
    b = chat.complete(MSG, temperature=0, seed=42)
    assert len(t.calls) == 1
    assert (a["cached"], b["cached"]) == (False, True)
    assert a["response"] == b["response"]


def test_different_params_are_different_calls(tmp_path):
    chat, t = make_chat(tmp_path, [(200, ok_body(), {}), (200, ok_body(), {})])
    chat.complete(MSG, temperature=0)
    chat.complete(MSG, temperature=0, seed=42)
    assert len(t.calls) == 2


def test_cache_key_ignores_dict_order():
    assert cache_key({"a": 1, "b": [1, 2]}) == cache_key({"b": [1, 2], "a": 1})


def test_secrets_are_not_in_cache_or_log(tmp_path):
    chat, _ = make_chat(tmp_path, [(200, ok_body(), {})])
    chat.complete(MSG)
    files = list((tmp_path / "cache").rglob("*.json")) + [tmp_path / "usage.jsonl"]
    for f in files:
        text = f.read_text()
        assert "example.invalid" not in text and '"dep"' not in text


def test_retry_on_429_then_success(tmp_path):
    chat, t = make_chat(tmp_path, [(429, {"error": "x"}, {"retry-after": "1"}),
                                   (200, ok_body(), {})])
    rec = chat.complete(MSG)
    assert len(t.calls) == 2 and rec["status"] == 200
    log = [json.loads(x) for x in (tmp_path / "usage.jsonl").read_text().splitlines()]
    assert log[0]["attempts"] == 2 and log[0]["prompt_tokens"] == 10


def test_400_is_cached_and_raised(tmp_path):
    chat, t = make_chat(tmp_path, [(400, {"error": {"message": "unsupported"}}, {})])
    with pytest.raises(AzureError):
        chat.complete(MSG, logprobs=True)
    with pytest.raises(AzureError):
        chat.complete(MSG, logprobs=True)
    assert len(t.calls) == 1


def test_500_is_not_cached(tmp_path):
    chat, t = make_chat(tmp_path, [(500, {}, {})] * 3 + [(200, ok_body(), {})])
    with pytest.raises(AzureError):
        chat.complete(MSG)
    assert chat.complete(MSG)["status"] == 200
    assert len(t.calls) == 4


def test_cost_when_prices_known(tmp_path):
    chat, _ = make_chat(tmp_path, [(200, ok_body(), {})], price={"input": 1.0, "output": 10.0})
    rec = chat.complete(MSG)
    assert rec["usage"]["cost_usd"] == pytest.approx((10 * 1.0 + 2 * 10.0) / 1e6)
    assert chat.usage.summary()["m"]["calls"] == 1


def test_layout_polls_and_caches(tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    result = {"status": "succeeded", "analyzeResult": {"modelId": "prebuilt-layout",
                                                       "apiVersion": "2024-11-30",
                                                       "pages": [{}, {}], "content": "x"}}
    t = FakeTransport([(202, {}, {"operation-location": "https://di.invalid/op/1"}),
                       (200, {"status": "running"}, {}), (200, result, {})])
    di = AzureLayout(config=config(tmp_path), env=ENV, transport=t, sleep=lambda s: None,
                     policy=RetryPolicy(max_attempts=2))
    a = di.analyze(pdf, pages="1-2")
    b = di.analyze(pdf, pages="1-2")
    assert len(t.calls) == 3 and b["cached"]
    assert a["usage"]["pages"] == 2 and a["usage"]["cost_usd"] == pytest.approx(0.02)
    assert "pages=1-2" in t.calls[0][1]


def test_config_errors_are_not_retried(tmp_path):
    import urllib.error

    calls = []

    def bad(*a):
        calls.append(a)
        raise urllib.error.URLError("unknown url type: https")

    chat = AzureChat(config=config(tmp_path), env=ENV, transport=bad, sleep=lambda s: None)
    with pytest.raises(urllib.error.URLError):
        chat.complete(MSG)
    assert len(calls) == 1


def test_repeat_index_is_in_key_but_not_sent(tmp_path):
    chat, t = make_chat(tmp_path, [(200, ok_body(), {}), (200, ok_body(), {})])
    chat.complete(MSG, seed=42, repeat=0)
    chat.complete(MSG, seed=42, repeat=1)
    chat.complete(MSG, seed=42, repeat=1)
    assert len(t.calls) == 2
    assert all(b"repeat" not in call[3] for call in t.calls)


def test_cache_only_never_sends(tmp_path):
    chat, t = make_chat(tmp_path, [(200, ok_body("a"), {})])
    assert chat.complete(MSG, cache_only=True, temperature=0) is None
    assert t.calls == []
    chat.complete(MSG, temperature=0)
    rec = chat.complete(MSG, cache_only=True, temperature=0)
    assert rec["cached"] and len(t.calls) == 1

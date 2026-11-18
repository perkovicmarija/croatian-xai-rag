# 2026-11-17: Azure setup, judge probe and shared Azure client

## Resources

- Resource group `rg-croer`, region Sweden Central (decision log, `docs/decisions.md`).
- Azure OpenAI deployment of `gpt-6-luna`, version 2026-09-22, Global Standard, 100K TPM:
  judge candidate. The other candidate is the open-weight `gpt-oss-120b`; the final judge is
  chosen on 150 manually rated examples.
- Document Intelligence (prebuilt-layout), used for the PDF parsing comparison
  (`thesis/notes/2026-11-17-parsing-comparison.md`).
- Secrets live only in `.env` (git-ignored, chmod 600). Configuration without secrets:
  `configs/azure.yaml`.

## Network

- **Compute nodes have no internet** (PBS job 1880193, `scripts/supek/net_check.pbs`: Azure,
  GitHub and Hugging Face all returned no connection). Azure calls therefore run on the login
  node, which only sends network traffic.
- The dev venv's Python has no SSL on the login node (`libssl.so.3` missing), so Azure scripts
  run with the container's Python 3.12.3 (OpenSSL 3.0.13), without `--nv`. Details:
  `docs/supek.md` ("Network and Azure").

## Shared client (`src/croer/azure/`)

- `AzureChat` (chat completions, v1 API `{endpoint}/openai/v1/chat/completions`) and
  `AzureLayout` (Document Intelligence analyze + polling), both on `AzureBase` (`core.py`).
- Disk cache `cache/azure/<service>/<key[:2]>/<key>.json` (not in git). Key = SHA-256 over the
  canonical JSON of model, model version, API version, messages or file hash, and all
  parameters. The endpoint, key and deployment name are never part of the key, the cache or the
  log. A cached call is never sent again; a per-key file lock stops two processes sending the
  same call. HTTP 400 (invalid request, e.g. an unsupported parameter) is cached too, since it is
  deterministic; 401/403/404/5xx are not.
- Retry with exponential backoff and jitter (max 6 attempts, honours `retry-after(-ms)`) on 408,
  409, 429, 5xx and network errors. Configuration errors (such as missing SSL support) are not
  retried.
- Usage log `cache/azure/usage.jsonl`: one line per request that reached the network (tokens,
  reasoning tokens, cached tokens, pages, attempts, seconds, cost). **Prices are not yet in
  `configs/azure.yaml`** (null), so `cost_usd` is null until they are filled in from the Azure
  pricing page.
- Tests: `tests/test_azure_client.py` (fake transport, no network): same call sent once,
  parameters change the key, secrets not in cache or log, retry on 429, 400 cached, 500 not
  cached, cost formula, Document Intelligence polling and caching.
- `croer.provenance.git_hash()` reads `.git/` directly, because the container has no `git`.

## Judge probe (`scripts/azure/probe_judge.py`)

One question: "Koji je glavni grad Hrvatske? Odgovori jednom riječju." with
`max_completion_tokens=256`, eight parameter variants. Summary in
`results/azure_probe/judge_probe.json` (not in git). Re-running the script sent nothing new
(8 cache hits, 0 network calls).

- Response `model`: **`gpt-6-luna-2026-09-22`** (matches the configured version).
  `system_fingerprint`: null.
- Tokens: 21 prompt tokens; 6 completion tokens (0 reasoning) for the baseline call; with
  `seed=42` (default reasoning) 22 completion tokens, of which 10 reasoning.

| Variant | Accepted | Note |
| --- | --- | --- |
| baseline (no extra parameters) | yes | answer "Zagreb" |
| `temperature=0` | **no** (400) | "'temperature' does not support 0 with this model. Only the default (1) value is supported." |
| `seed=42` | yes | |
| `logprobs=True, top_logprobs=5` | **no** (400) | "'logprobs' is not supported with this model." |
| `reasoning_effort="none"` | yes | |
| `reasoning_effort="none"`, `temperature=0` | yes | |
| `reasoning_effort="none"`, `logprobs`, `top_logprobs=5` | yes | logprobs returned |
| `reasoning_effort="none"`, `temperature=0`, `seed=42`, `logprobs`, `top_logprobs=5` | yes | logprobs returned |

So `temperature=0` and `logprobs` work **only with `reasoning_effort="none"`**; `seed` is
accepted in every mode. With `top_logprobs=5`, the first token ("Z") came back with a single
candidate at logprob 0, so it is not yet known whether useful alternatives are returned on
harder prompts. Whether `seed` + `temperature=0` gives repeatable outputs has not been tested
(it needs repeated identical calls, which the cache deliberately prevents; a deliberate
repeatability test would need a `repeat` index in the cache key).

Usage so far (from the log): 8 chat calls (2 rejected with 400), 126 prompt and 52 completion
tokens; Document Intelligence 4 pages.

## Repeatability (18 Nov 2026, `scripts/azure/judge_repeatability.py`)

Same prompt 5 times ("Objasni u četiri do pet rečenica razliku između potpore male vrijednosti (de
minimis) i potpore dodijeljene prema Uredbi o općem skupnom izuzeću (GBER)..."), with
`reasoning_effort="none"`, `temperature=0`, `seed=42`, `max_completion_tokens=400`. Each repeat
has its own cache entry (`repeat` index in the cache key, never sent). Result
(`results/azure_probe/judge_repeatability.json`): **4 of 5 outputs identical** (239 completion
tokens), **the 5th differs** (215 tokens) from character 54 on. Response model
`gpt-6-luna-2026-09-22` in all five; `system_fingerprint` null. So the API is not
deterministic even with seed and temperature 0, and the cached output is the result of record.

Prices since 18 Nov: 0.10 / 0.50 USD per 1M input / output tokens, provisional (OpenAI price
list; check in Azure Cost Management).

## Open points

- Confirm the provisional prices in Azure Cost Management; Document Intelligence price is null.
- Judge choice: 150 manually rated examples, `gpt-6-luna` against `gpt-oss-120b`.

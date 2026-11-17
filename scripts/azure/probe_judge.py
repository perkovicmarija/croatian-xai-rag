"""Probe the judge deployment: one short Croatian question, then which parameters it accepts.

Run on the login node (compute nodes have no internet):
    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/azure/probe_judge.py
(the container, because the dev venv's Python has no SSL support on the login node).
Every call goes through the cache, so re-running sends nothing new. Prints no secrets.
Writes a summary to results/azure_probe/judge_probe.json.
"""

import json

from croer.azure import AzureChat, AzureError, message_text
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

MESSAGES = [{"role": "user", "content": "Koji je glavni grad Hrvatske? Odgovori jednom riječju."}]
BASE = {"max_completion_tokens": 256}
VARIANTS = {
    "baseline": {},
    "temperature_0": {"temperature": 0},
    "seed_42": {"seed": 42},
    "logprobs": {"logprobs": True, "top_logprobs": 5},
    "reasoning_none": {"reasoning_effort": "none"},
    "reasoning_none_temperature_0": {"reasoning_effort": "none", "temperature": 0},
    "reasoning_none_logprobs": {"reasoning_effort": "none", "logprobs": True, "top_logprobs": 5},
    "reasoning_none_all": {"reasoning_effort": "none", "temperature": 0, "seed": 42,
                           "logprobs": True, "top_logprobs": 5},
}


def main() -> None:
    chat = AzureChat()
    out = {"git_hash": git_hash(),
           "configured_model": chat.dep_cfg["model"],
           "configured_version": chat.dep_cfg["model_version"], "variants": {}}
    for name, extra in VARIANTS.items():
        try:
            rec = chat.complete(MESSAGES, **BASE, **extra)
            resp = rec["response"]
            lp = (resp["choices"][0].get("logprobs") or {}).get("content")
            out["variants"][name] = {
                "accepted": True, "cached": rec["cached"], "answer": message_text(rec),
                "response_model": resp.get("model"),
                "system_fingerprint": resp.get("system_fingerprint"),
                "finish_reason": resp["choices"][0].get("finish_reason"),
                "usage": resp.get("usage"),
                "logprobs_returned": bool(lp),
                "first_token_top_logprobs": lp[0].get("top_logprobs") if lp else None,
            }
        except AzureError as e:
            err = e.body.get("error", e.body) if isinstance(e.body, dict) else e.body
            out["variants"][name] = {"accepted": False, "status": e.status,
                                     "error": err.get("message") if isinstance(err, dict) else err}
        v = out["variants"][name]
        print(f"{name:32s} accepted={v['accepted']} "
              + (f"answer={v.get('answer')!r} model={v.get('response_model')} "
                 f"usage={json.dumps(v.get('usage'))} logprobs={v.get('logprobs_returned')}"
                 if v["accepted"] else f"status={v['status']} error={v['error']}"))
    out["stats"] = chat.stats
    path = RESULTS_DIR / "azure_probe" / "judge_probe.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("stats:", chat.stats, "->", path.relative_to(RESULTS_DIR.parent))


if __name__ == "__main__":
    main()

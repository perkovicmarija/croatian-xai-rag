"""Repeatability of the judge: the same prompt 5 times with seed=42, temperature=0,
reasoning_effort="none". Each repeat has its own cache entry (`repeat` index, never sent).

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/azure/judge_repeatability.py

Writes results/azure_probe/judge_repeatability.json.
"""

import hashlib
import json

from croer.azure import AzureChat, message_text
from croer.paths import RESULTS_DIR
from croer.provenance import git_hash

PROMPT = ("Objasni u četiri do pet rečenica razliku između potpore male vrijednosti (de minimis) "
          "i potpore dodijeljene prema Uredbi o općem skupnom izuzeću (GBER). Odgovori na "
          "hrvatskom jeziku.")
PARAMS = {"reasoning_effort": "none", "temperature": 0, "seed": 42,
          "max_completion_tokens": 400}
N = 5


def main() -> None:
    chat = AzureChat()
    runs = []
    for i in range(N):
        rec = chat.complete([{"role": "user", "content": PROMPT}], repeat=i, **PARAMS)
        r = rec["response"]
        text = message_text(rec)
        runs.append({"repeat": i, "cached": rec["cached"], "model": r.get("model"),
                     "system_fingerprint": r.get("system_fingerprint"),
                     "completion_tokens": r["usage"]["completion_tokens"],
                     "sha256": hashlib.sha256(text.encode()).hexdigest()[:16], "text": text})
        print(i, runs[-1]["sha256"], runs[-1]["completion_tokens"], runs[-1]["model"])
    distinct = sorted({r["sha256"] for r in runs})
    out = {"git_hash": git_hash(), "prompt": PROMPT, "params": PARAMS, "n": N,
           "identical": len(distinct) == 1, "distinct_outputs": len(distinct), "runs": runs,
           "stats": chat.stats}
    path = RESULTS_DIR / "azure_probe" / "judge_repeatability.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("identical:", out["identical"], "distinct:", len(distinct), chat.stats)


if __name__ == "__main__":
    main()

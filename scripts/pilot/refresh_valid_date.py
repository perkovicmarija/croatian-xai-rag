"""Rebuild the draft candidates of pilot questions whose valid_doc_ids changed after the rule of
19 Nov 2026 (amended answers: as_of_date = date of the latest amendment, valid_doc_ids for that
date; in the pilot only KI 5.28). Detection: a draft candidate outside the question's current
valid_doc_ids. For such a question:
- candidates are recomputed (evidence_draft.candidates_for) and judged by Luna against the
  valid answer (latest amendment's text; same SUPPORT prompt and parameters as the draft);
- the old candidates stay in the draft as `candidates_superseded` (with their as_of_date);
- data/interim/pilot_candidates.jsonl is updated for that question.
Key facts are not touched (for amended answers they already come from the latest amendment,
scripts/pilot/refresh_amended_facts.py). Idempotent: judge calls are cached.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/refresh_valid_date.py
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evidence_draft import (
    CANDIDATES,
    DRAFT,
    PARAMS,
    WORKERS,
    candidates_for,
    load_jsonl,
    parse_json,
    pilot_questions,
)

from croer.paths import CORPUS_PATH


def main() -> None:
    from croer.annotation import prompts as P
    from croer.azure import AzureChat, message_text
    from croer.azure.core import RetryPolicy
    from croer.provenance import git_hash
    from croer.review.store import valid_answer

    chat = AzureChat()
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    qs = {q["question_id"]: q for q in pilot_questions()}
    passages = {p["passage_id"]: p for p in load_jsonl(CORPUS_PATH)}
    draft = load_jsonl(DRAFT)
    cand_file = {r["question_id"]: r for r in load_jsonl(CANDIDATES)}
    for d in draft:
        q = qs[d["question_id"]]
        valid = set(q["valid_doc_ids"])
        if all(c["doc_id"] in valid for c in d["candidates"]):
            continue
        new = candidates_for(q)
        ref = " ".join(valid_answer(q).split())

        def judge(c, q=q, ref=ref):
            p = passages[c["passage_id"]]
            src = f"{p['doc_id']}, str. {p['page'] or '-'}, {' > '.join(p['section'][-2:])}"
            r = chat.complete([{"role": "system", "content": P.SYSTEM},
                               {"role": "user", "content": P.SUPPORT.format(
                                   question=" ".join(q["question"].split()), answer=ref,
                                   source=src, passage=p["text"])}], **PARAMS)
            return r, parse_json(message_text(r))

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            res = list(pool.map(judge, new["candidates"]))
        out = []
        for c, (r, parsed) in zip(new["candidates"], res):
            out.append({**c, "support": (parsed or {}).get("podrska"),
                        "rationale": (parsed or {}).get("obrazlozenje"),
                        "parse_error": None if parsed else message_text(r),
                        "judge_cache_key": r["key"]})
        if "candidates_superseded" not in d:
            d["candidates_superseded"] = d["candidates"]
            d["candidates_superseded_as_of_date"] = q.get("answer_date")
        d["candidates"] = out
        d["candidates_as_of_date"] = q["as_of_date"]
        d["support_reference"] = "latest_amendment"
        d["valid_version_status"] = q["valid_version_status"]
        d["candidates_refreshed"] = {"date": "2026-11-19", "git_hash": git_hash(),
                                     "reason": "as_of_date = latest amendment (decision 19 Nov)"}
        cand_file[d["question_id"]] = new
        cnt = {s: sum(c["support"] == s for c in out) for s in ("potpuna", "djelomicna", "nema")}
        print(d["question_id"], q.get("answer_date"), "->", q["as_of_date"], len(out),
              "candidates", cnt)
    DRAFT.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in draft),
                     encoding="utf-8")
    order = [r["question_id"] for r in load_jsonl(CANDIDATES)]
    CANDIDATES.write_text("".join(json.dumps(cand_file[q], ensure_ascii=False) + "\n"
                                  for q in order), encoding="utf-8")
    print("stats", chat.stats, "->", DRAFT)


if __name__ == "__main__":
    main()

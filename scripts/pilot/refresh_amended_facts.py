"""Re-extract the key facts of pilot questions whose official answer was amended later
(1.4, 4.2, 5.28) from the VALID answer (after the latest amendment; decision 19 Nov 2026: the
reference is the latest amendment), and re-judge the support of their candidate passages against
the valid answer (the latest amendment's text). The facts and support labels first made from the
superseded answer stay in the draft (`key_facts_superseded`, `support_superseded`), so the review
app can show them. Idempotent: a second run
only re-reads the cached Luna call.

    apptainer exec -B /lustre --env PYTHONPATH=$PWD/src $SIF python3 scripts/pilot/refresh_amended_facts.py
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from evidence_draft import (
    DRAFT,
    PARAMS,
    WORKERS,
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

    chat = AzureChat()
    chat.policy = RetryPolicy(max_attempts=10, base_delay=5.0, max_delay=120.0)
    qs = {q["question_id"]: q for q in pilot_questions()}
    draft = load_jsonl(DRAFT)
    for d in draft:
        q = qs[d["question_id"]]
        if not q.get("answer_amendments"):
            continue
        amend = "\n".join(f"Izmjena {a.get('item_no')} ({a.get('date') or '?'}): "
                          + " ".join((a.get("text") or "").split())
                          for a in q["answer_amendments"])
        user = P.KEY_FACTS_AMENDED.format(question=" ".join(q["question"].split()),
                                          answer=" ".join((q["answer"] or "").split()),
                                          amendments=amend)
        rec = chat.complete([{"role": "system", "content": P.SYSTEM},
                             {"role": "user", "content": user}], **PARAMS)
        text = message_text(rec)
        parsed = parse_json(text)
        if "key_facts_superseded" not in d:
            d["key_facts_superseded"] = d["key_facts"]
            d["key_facts_superseded_cache_key"] = d["key_facts_cache_key"]
        d["key_facts"] = (parsed or {}).get("kljucne_cinjenice", [])
        d["key_facts_parse_error"] = None if parsed else text
        d["key_facts_cache_key"] = rec["key"]
        d["key_facts_source"] = "latest_amendment"
        d["key_facts_prompt_version"] = P.KEY_FACTS_AMENDED_VERSION
        d["key_facts_refreshed"] = {"date": "2026-11-19", "git_hash": git_hash()}
        # support of every candidate against the valid answer
        valid = " ".join((q["answer_amendments"][-1].get("text") or "").split())
        passages = {p["passage_id"]: p for p in load_jsonl(CORPUS_PATH)
                    if p["doc_id"] in set(q["valid_doc_ids"])}

        def judge(c, q=q, valid=valid, passages=passages):
            p = passages[c["passage_id"]]
            src = f"{p['doc_id']}, str. {p['page'] or '-'}, {' > '.join(p['section'][-2:])}"
            r = chat.complete([{"role": "system", "content": P.SYSTEM},
                               {"role": "user", "content": P.SUPPORT.format(
                                   question=" ".join(q["question"].split()), answer=valid,
                                   source=src, passage=p["text"])}], **PARAMS)
            return r, parse_json(message_text(r))

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            res = list(pool.map(judge, d["candidates"]))
        for c, (r, parsed) in zip(d["candidates"], res):
            if "support_superseded" not in c:
                c["support_superseded"] = c["support"]
                c["rationale_superseded"] = c["rationale"]
            c["support"] = (parsed or {}).get("podrska")
            c["rationale"] = (parsed or {}).get("obrazlozenje")
            c["parse_error"] = None if parsed else message_text(r)
            c["judge_cache_key"] = r["key"]
        d["support_reference"] = "latest_amendment"
        print(d["question_id"], "support:",
              {s: sum(c["support"] == s for c in d["candidates"])
               for s in ("potpuna", "djelomicna", "nema")},
              "superseded:", {s: sum(c["support_superseded"] == s for c in d["candidates"])
                              for s in ("potpuna", "djelomicna", "nema")})
        print(d["question_id"], "superseded:", [f["cinjenica"] for f in d["key_facts_superseded"]])
        print("   valid:", [f["cinjenica"] for f in d["key_facts"]])
    DRAFT.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in draft) + "\n",
                     encoding="utf-8")
    print("stats", chat.stats, "->", DRAFT)


if __name__ == "__main__":
    main()

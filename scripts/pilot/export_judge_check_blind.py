"""Readable, blind export of the judge-check sample (Marija, 8 Dec 2026):
data/annotations/judge_check_blind.md (not committed). Same numbering as the review app: item
number = position in judge_check_sample.jsonl, fact numbers = the app's (`br`). Only the valid
official answer, the key facts with corpus support and the system answer; no model, scenario,
run, judge verdicts or passages.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/export_judge_check_blind.py
"""

import json

from croer.paths import ANNOTATIONS_DIR

SAMPLE = ANNOTATIONS_DIR / "judge_check_sample.jsonl"
OUT = ANNOTATIONS_DIR / "judge_check_blind.md"


def main() -> None:
    items = [json.loads(x) for x in SAMPLE.read_text(encoding="utf-8").splitlines()]
    lines = ["# Judge check: blind sample", "",
             (f"{len(items)} items, numbered as in the review app. Valid official answer only; key "
             "facts with evidence in the documents only."), ""]
    for n, it in enumerate(items, 1):
        am = it.get("answer_amendments") or []
        valid = am[-1]["text"] if am else it["official_answer"]
        date = am[-1].get("date") if am else it.get("answer_date")
        lines += [f"## {n}. {it['question_id']}", "",
                  f"**Pitanje** (datum {it['as_of_date']}):", "",
                  " ".join(it["question"].split()), "",
                  f"**Službeni odgovor** (važeća verzija, {date}):", "",
                  " ".join(valid.split()), "", "**Ključne činjenice s dokazom:**", ""]
        facts = [f for f in it["key_facts"] if f.get("corpus_support", "supported") == "supported"]
        lines += [f"{f['br']}. {f['cinjenica']}" for f in facts] or ["(nema činjenica s dokazom)"]
        lines += ["", "**Odgovor sustava:**", "", " ".join(it["system_answer"].split()), "",
                  "---", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(len(items), "items ->", OUT)


if __name__ == "__main__":
    main()

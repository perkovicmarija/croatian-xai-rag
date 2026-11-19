"""Build the evaluation set: every official question of the three calls.

One record per question (data/processed/eval.jsonl):
question_id, call, call_code, code, item_no, category_no, category_name, question, answer,
answer_amendments, answer_date (date of the first official answer), as_of_date (date of the VALID
answer: the latest amendment's date when the answer was amended, else answer_date; null when
missing or withdrawn, with as_of_date_issue), as_of_date_source, withdrawn, withdrawn_date, topic_id (per call), external_refs, external_only,
doc_refs, valid_doc_ids, valid_version_status, answer_verbatim_in_docs.

valid_doc_ids: for every document family of the call (UzP, each annex, each form, the call page)
the version valid on as_of_date (valid_from <= date < valid_to), plus every notice published on or
before that date. Retrieval for a question searches only these documents; the other versions are
used only for scenario S3 (Marija, 18 Nov 2026). valid_version_status:
* "exact": every family has a version valid on the date;
* "later_version_only": for some family the version valid on the date is not in the corpus
  (e.g. KI answers before the 2nd amendment of 11.05.2022: the original and the 1st amendment
  are no longer published); the earliest available version is listed instead and the family is
  named in missing_valid_versions;
* "reconstructed_probable" / "reconstructed_exact": the valid version is reconstructed from the
  markup of a later amendment (KI before 11.05.2022; weakest confidence among the families);
* "no_date": no answer date.

Amended answers (Marija, 19 Nov 2026): the reference is the latest amendment, so as_of_date is
the latest amendment's date and valid_doc_ids are computed for that date (KI 5.28: amended
13.05.2022, after the 2nd amendment of 11.05.2022). An amendment without a date keeps
answer_date (as_of_date_source "answer_amendment_undated").

    PYTHONPATH=src python -m croer.data.eval_set
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from croer.ingestion.sources import CALLS
from croer.paths import PROCESSED_DIR


def family(doc: dict) -> str:
    v = doc.get("version_id") or ""
    did = doc["doc_id"]
    return did[: -(len(v) + 1)] if v and did.endswith("_" + v) else did


def load_docs(path: Path) -> dict[str, list[dict]]:
    by_call: dict[str, list[dict]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        by_call[d["call"]].append(d)
    return by_call


def valid_docs(docs: list[dict], date: str | None) -> tuple[list[str], str, list[str]]:
    if not date:
        return [], "no_date", []
    ids, missing, reconstructed = [], [], []
    families: dict[str, list[dict]] = defaultdict(list)
    for d in docs:
        if d.get("doc_type") == "notice":
            if d.get("valid_from") and d["valid_from"] <= date:
                ids.append(d["doc_id"])
            continue
        families[family(d)].append(d)
    for fam, versions in sorted(families.items()):
        versions = sorted(versions, key=lambda d: d.get("valid_from") or "")
        hit = [d for d in versions if (d.get("valid_from") or "") <= date
               and (not d.get("valid_to") or date < d["valid_to"])]
        if hit:
            ids.append(hit[-1]["doc_id"])
            if hit[-1].get("reconstructed_from_markup"):
                reconstructed.append(hit[-1].get("reconstruction_confidence") or "?")
        elif versions and versions[0].get("valid_from") and date < versions[0]["valid_from"]:
            ids.append(versions[0]["doc_id"])
            missing.append(fam)
        elif versions:  # after the last validity end (call closed): last version
            ids.append(versions[-1]["doc_id"])
    if missing:
        status = "later_version_only"
    elif reconstructed:
        # KI before 11.05.2022: versions reconstructed from the 2nd amendment's markup; the
        # weakest confidence of the families decides ("probable" < "exact" < "unchanged")
        status = "reconstructed_" + min(reconstructed, key=["probable", "exact",
                                                              "unchanged"].index)
    else:
        status = "exact"
    return ids, status, missing


def build(call: str, docs: list[dict]) -> list[dict]:
    base = PROCESSED_DIR / call
    refs = {json.loads(x)["code"]: json.loads(x) for x in
            (base / "qa_doc_refs.jsonl").read_text(encoding="utf-8").splitlines()}
    out = []
    for line in (base / "qa_items.jsonl").read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        r = refs.get(q["code"], {})
        answer_date = q.get("answer_date")
        date, source = answer_date, "answer"
        amends = q.get("amendments") or []
        if amends and not q.get("withdrawn") and answer_date:
            last = amends[-1].get("date")
            if last:
                date, source = max(last, answer_date), "latest_amendment"
            else:
                source = "answer_amendment_undated"
        issue = None
        if q.get("withdrawn"):
            issue = "answer withdrawn"
        elif not date:
            issue = "answer date missing in the source"
        ids, status, missing = valid_docs(docs, date)
        out.append({
            "question_id": f"{call}:{q['item_no']}",
            "call": call, "call_code": CALLS[call]["call_code"], "code": q["code"],
            "item_no": q["item_no"], "category_no": q.get("category_no"),
            "category_name": q.get("category_name"), "question": q["question"],
            "answer": q.get("answer"), "answer_amendments": q.get("amendments") or [],
            "answer_date": answer_date, "as_of_date": date, "as_of_date_source": source,
            "as_of_date_issue": issue,
            "withdrawn": bool(q.get("withdrawn")), "withdrawn_date": q.get("withdrawn_date"),
            "topic_id": q.get("topic_id"),
            "external_refs": r.get("external_refs", []),
            "external_only": bool(r.get("external_only", False)),
            "doc_refs": sorted(r.get("docs", {})),
            "valid_doc_ids": ids, "valid_version_status": status,
            "missing_valid_versions": missing,
        })
    ids = [x["question_id"] for x in out]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate question ids in {call}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docs", type=Path, default=PROCESSED_DIR / "corpus_docs.jsonl")
    ap.add_argument("--out", type=Path, default=PROCESSED_DIR / "eval.jsonl")
    args = ap.parse_args(argv)
    docs = load_docs(args.docs)
    corpus_path = args.docs.with_name("corpus.jsonl")
    total = []
    for call in sorted(CALLS):
        recs = build(call, docs[call])
        total += recs
        st = defaultdict(int)
        for r in recs:
            st[r["valid_version_status"]] += 1
        print(call, len(recs), dict(st))
    # official answers that appear verbatim in a corpus document (the answer quotes the UzP, a
    # form or a notice): not a leak of Q&A text into the corpus, but such questions are
    # flagged so analyses can treat them separately
    from croer.data.checks import check_no_gold_answer_in_corpus

    passages = [json.loads(x) for x in corpus_path.read_text(encoding="utf-8").splitlines()]
    hits: dict[str, set[str]] = defaultdict(set)
    for msg in check_no_gold_answer_in_corpus(
            passages, [{"qid": r["question_id"], "gold_answer": r["answer"]} for r in total]):
        qid, doc = msg.split(": gold_answer found in ")
        hits[qid].add(doc)
    for r in total:
        r["answer_verbatim_in_docs"] = sorted(hits.get(r["question_id"], ()))
    print(f"answers found verbatim in corpus documents: {len(hits)} questions")
    with args.out.open("w", encoding="utf-8") as fh:
        for r in total:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(total)} questions -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

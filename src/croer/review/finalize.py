"""Build the reviewed annotations from the review decisions, in the format the pilot reads
(croer.data.scenarios.REVIEWED, scripts/pilot/judge_answers.py, scripts/pilot/retrieval_eval.py):
one record per question with `gold_passage_ids`, `key_facts` and the draft candidates.

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/finalize_review.py

Strict by default: every question must be done and pass the same checks as the app's "Gotovo"
button, every draft fact must be unchanged since it was reviewed, and every evidence passage must
be in the corpus and in the question's valid_doc_ids. Nothing is written if anything fails. An
existing output that would change is only replaced with --force (annotations are never
overwritten silently). --allow-incomplete (only with an explicit --out) writes the done
questions, for checks during the review.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from croer.paths import ANNOTATIONS_DIR, CORPUS_PATH, EVAL_PATH
from croer.review.store import build_final, default_decisions_path, load_jsonl, sha256

DRAFT = ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl"
OUT = ANNOTATIONS_DIR / "pilot_evidence.jsonl"


def default_fact_support(inp: Path) -> Path:
    """pilot_evidence_draft.jsonl -> data/annotations/pilot_fact_support.jsonl"""
    stem = inp.stem
    for suffix in ("_evidence_draft", "_draft"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    return ANNOTATIONS_DIR / f"{stem}_fact_support.jsonl"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--input", default=str(DRAFT))
    ap.add_argument("--annotator", default="M.P.")
    ap.add_argument("--decisions")
    ap.add_argument("--out")
    ap.add_argument("--eval", default=str(EVAL_PATH))
    ap.add_argument("--corpus", default=str(CORPUS_PATH))
    ap.add_argument("--fact-support",
                    help="corpus_support of key facts (default: <prefix>_fact_support.jsonl in "
                         "data/annotations/, optional; facts not listed are supported)")
    ap.add_argument("--id-map", action="append", default=None,
                    help="passage id map(s) from scripts/data/map_passage_ids.py, applied in "
                         "order (default: data/annotations/passage_id_map_*.jsonl, sorted)")
    ap.add_argument("--allow-incomplete", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.allow_incomplete and not a.out:
        print("--allow-incomplete needs an explicit --out (the pilot reads the default output)")
        return 2
    inp = Path(a.input)
    dec = Path(a.decisions) if a.decisions else default_decisions_path(inp, a.annotator,
                                                                      ANNOTATIONS_DIR)
    out = Path(a.out) if a.out else OUT
    if not dec.exists():
        print(f"no decisions file: {dec}")
        return 2
    drafts = load_jsonl(inp)
    decisions = {r["question_id"]: r for r in load_jsonl(dec)}
    # corpus rebuilds shift positional passage ids: map the reviewed ids (decisions stay as
    # reviewed) and the draft candidates to the current corpus
    maps = [Path(x) for x in a.id_map] if a.id_map is not None else sorted(
        ANNOTATIONS_DIR.glob("passage_id_map_*.jsonl"))
    remap: dict[str, str] = {}
    for mp in maps:
        step = {r["old"]: r["new"] for r in load_jsonl(mp) if r["new"]}
        remap = {k: step.get(v, v) for k, v in remap.items()} | {
            k: v for k, v in step.items() if k not in remap}
    if remap:
        decisions = {q: {**r, "evidence": {remap.get(p, p): src for p, src in
                                           (r.get("evidence") or {}).items()},
                         "evidence_reviewed_ids": r.get("evidence") or {}}
                     for q, r in decisions.items()}
        drafts = [{**d, "candidates": [{**c, "passage_id": remap.get(c["passage_id"],
                                                                    c["passage_id"])}
                                       for c in d.get("candidates", [])]} for d in drafts]
    want = {d["question_id"] for d in drafts}
    questions = {q["question_id"]: q for q in load_jsonl(Path(a.eval)) if q["question_id"] in want}
    corpus_docs = {p["passage_id"]: p["doc_id"] for p in load_jsonl(Path(a.corpus))}
    from croer.provenance import git_hash

    sources = {"draft": {"path": str(inp), "sha256": sha256(inp)},
               "decisions": {"path": str(dec), "sha256": sha256(dec)}}
    for mp in maps:
        sources.setdefault("passage_id_maps", []).append({"path": str(mp), "sha256": sha256(mp)})
    fs_path = Path(a.fact_support) if a.fact_support else default_fact_support(inp)
    support = {}
    if fs_path.exists():
        support = {r["question_id"]: r for r in load_jsonl(fs_path)}
        sources["fact_support"] = {"path": str(fs_path), "sha256": sha256(fs_path)}
    unknown = sorted(set(support) - {d["question_id"] for d in drafts})
    recs, errors = build_final(drafts, decisions, questions, corpus_docs, sources, git_hash(),
                               allow_incomplete=a.allow_incomplete, fact_support=support)
    errors += [f"{q}: fact support for a question not in the input" for q in unknown]
    if errors:
        print(f"{len(errors)} problem(s), nothing written:")
        print("\n".join(f"  {e}" for e in errors))
        return 1
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
    if out.exists() and out.read_text(encoding="utf-8") != text and not a.force:
        print(f"{out} exists and would change; rerun with --force to replace it")
        return 1
    out.write_text(text, encoding="utf-8")
    n_gold = sum(len(r["gold_passage_ids"]) for r in recs)
    cs = {k: sum(f["corpus_support"] == k for r in recs for f in r["key_facts"])
          for k in ("supported", "unsupported", "contradicted")}
    print(f"key facts by corpus_support: {cs}")
    print(f"{len(recs)} questions, {n_gold} gold passages, "
          f"{sum(r['no_evidence'] for r in recs)} without evidence, "
          f"{sum(len(r['key_facts']) for r in recs)} key facts -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

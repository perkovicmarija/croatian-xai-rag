"""Data side of the annotation review app (no Streamlit here, so it is testable).

Inputs (read-only): an evidence draft JSONL (one record per question: `question_id`, `key_facts`,
`candidates`, optionally `key_facts_superseded`), the eval set and the corpus.

Output: a decisions JSONL, one record per started question, rewritten atomically after every
change. Schema (`review-decisions-v1`):

    question_id, status ("in_progress" | "done"), verified_by, started_at, updated_at, done_at,
    input {path, sha256 of the draft when the record was last changed},
    facts {"<index into draft key_facts>": {draft_text, decision ("correct"|"drop"|"fix"|null),
           text (the correction, for "fix")}},
    missing_facts (free text, one fact per line, optional "vrsta:" prefix),
    evidence {"<passage_id>": source ("candidate"|"other_candidate"|"answer_match"|"search")},
    no_evidence (bool), note, app_version

`build_final` turns the decisions into the reviewed annotations the pilot reads
(data/annotations/pilot_evidence.jsonl: `gold_passage_ids`, `key_facts`, ...).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from croer.retrieval.bm25 import bm25_scores_tokens, tokenize

APP_VERSION = "review-decisions-v1"
FINAL_VERSION = "reviewed-evidence-v2"  # v2 (8 Dec 2026): fact refs and corpus_support
DECISIONS = ("correct", "drop", "fix")
FACT_KINDS = ("rok", "iznos", "da_ne", "uvjet", "dokument", "ostalo")
SUPPORT_ORDER = {"potpuna": 0, "djelomicna": 1, "nema": 2, None: 3}
RELEVANT = ("potpuna", "djelomicna")


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]


def default_decisions_path(input_path: Path, annotator: str, ann_dir: Path) -> Path:
    """pilot_evidence_draft.jsonl -> pilot_review_decisions.jsonl; a second annotator gets a
    suffix (pilot_review_decisions_ab.jsonl for "A.B.")."""
    stem = Path(input_path).stem
    for suffix in ("_evidence_draft", "_draft"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    slug = re.sub(r"[^a-z0-9]+", "", annotator.lower())
    tail = "" if annotator == "M.P." else f"_{slug}"
    return Path(ann_dir) / f"{stem}_review_decisions{tail}.jsonl"


def valid_answer(q: dict) -> str:
    """The reference answer: the latest amendment if the official answer was amended."""
    am = q.get("answer_amendments") or []
    return (am[-1].get("text") if am else q.get("answer")) or ""


def best_rank(c: dict) -> int:
    return min(c.get("rank_bm25") or 10**6, c.get("rank_dense") or 10**6)


def sort_candidates(cands: list[dict]) -> list[dict]:
    return sorted(cands, key=lambda c: (SUPPORT_ORDER.get(c.get("support"), 3), best_rank(c),
                                        c["passage_id"]))


def parse_missing(text: str) -> list[dict]:
    """One fact per line; an optional "vrsta:" prefix (rok, iznos, ...) sets its kind."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip(" -\t")
        if not line:
            continue
        m = re.match(r"^(\w+)\s*:\s*(.+)$", line)
        if m and m.group(1).lower() in FACT_KINDS:
            out.append({"vrsta": m.group(1).lower(), "cinjenica": m.group(2).strip()})
        else:
            out.append({"vrsta": "ostalo", "cinjenica": line})
    return out


def problems(rec: dict | None, draft: dict) -> list[str]:
    """What still blocks marking the question as done (messages in Croatian, shown in the app)."""
    rec = rec or {}
    out = []
    facts = rec.get("facts", {})
    for i, f in enumerate(draft.get("key_facts") or []):
        d = facts.get(str(i), {})
        if d.get("decision") not in DECISIONS:
            out.append(f"Činjenica {i + 1}: odaberi Točno / Izbaci / Ispravi.")
        elif d["decision"] == "fix" and not (d.get("text") or "").strip():
            out.append(f"Činjenica {i + 1}: upiši ispravak.")
    if not final_facts(rec, draft):
        out.append("Nema nijedne ključne činjenice (zadrži, ispravi ili dodaj barem jednu).")
    ev = rec.get("evidence") or {}
    if ev and rec.get("no_evidence"):
        out.append("Označeni su dokazi, a i „Nijedan odlomak ne sadrži odgovor“: odaberi jedno.")
    if not ev and not rec.get("no_evidence"):
        out.append("Označi barem jedan dokaz ili „Nijedan odlomak ne sadrži odgovor“.")
    return out


def final_facts(rec: dict, draft: dict) -> list[dict]:
    out = []
    facts = rec.get("facts", {})
    for i, f in enumerate(draft.get("key_facts") or []):
        d = facts.get(str(i), {})
        if d.get("decision") == "correct":
            out.append({"vrsta": f.get("vrsta", "ostalo"), "cinjenica": f.get("cinjenica", ""),
                        "origin": "draft", "ref": f"draft:{i + 1}"})
        elif d.get("decision") == "fix" and (d.get("text") or "").strip():
            out.append({"vrsta": f.get("vrsta", "ostalo"), "cinjenica": d["text"].strip(),
                        "origin": "fixed", "draft_text": f.get("cinjenica", ""),
                        "ref": f"draft:{i + 1}"})
    out += [{**f, "origin": "added", "ref": f"added:{j + 1}"}
            for j, f in enumerate(parse_missing(rec.get("missing_facts", "")))]
    return out


CORPUS_SUPPORT = ("supported", "unsupported", "contradicted")


def apply_fact_support(facts: list[dict], support: dict | None, qid: str) -> list[str]:
    """Set `corpus_support` on every final fact from a fact-support record ({default, facts:
    [{ref, corpus_support, note}]}; refs as in final_facts: "draft:N" = the app's fact N,
    "added:N"). Facts not listed get the default ("supported"). Returns errors."""
    errors = []
    default = (support or {}).get("default", "supported")
    by_ref = {x["ref"]: x for x in (support or {}).get("facts", [])}
    refs = {f["ref"] for f in facts}
    for ref, x in by_ref.items():
        if ref not in refs:
            errors.append(f"{qid}: fact support for {ref}, which is not a final fact")
        if x.get("corpus_support") not in CORPUS_SUPPORT:
            errors.append(f"{qid}: bad corpus_support {x.get('corpus_support')!r} for {ref}")
    for f in facts:
        x = by_ref.get(f["ref"], {})
        f["corpus_support"] = x.get("corpus_support", default)
        if x.get("note"):
            f["corpus_support_note"] = x["note"]
        if x.get("tags"):
            f["tags"] = list(x["tags"])  # e.g. "derived_from_omission" (3.77)
    return errors


@dataclass
class DecisionStore:
    """Decisions file, one record per question, rewritten atomically after every change. Every
    operation re-reads the file, so the file is the only state."""

    path: Path
    annotator: str
    input_path: Path
    order: list[str] = field(default_factory=list)

    def load(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        return {r["question_id"]: r for r in load_jsonl(self.path)}

    def save_all(self, recs: dict[str, dict]) -> None:
        pos = {q: i for i, q in enumerate(self.order)}
        rows = sorted(recs.values(), key=lambda r: (pos.get(r["question_id"], 10**6),
                                                    r["question_id"]))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self.path.name}.")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.path)

    def get(self, qid: str) -> dict | None:
        return self.load().get(qid)

    def update(self, qid: str, draft: dict, fn) -> dict:
        """Apply fn(record) to the question's record (created if missing) and save. A done
        question stays done while it still has no problems."""
        recs = self.load()
        t = now()
        rec = recs.get(qid) or {"question_id": qid, "status": "in_progress",
                                "verified_by": self.annotator, "started_at": t,
                                "facts": {}, "missing_facts": "", "evidence": {},
                                "no_evidence": False, "note": "", "done_at": None}
        fn(rec)
        rec.update(updated_at=t, verified_by=self.annotator, app_version=APP_VERSION,
                   input={"path": str(self.input_path), "sha256": sha256(self.input_path)})
        if rec["status"] == "done" and problems(rec, draft):
            rec["status"], rec["done_at"] = "in_progress", None
        recs[qid] = rec
        self.save_all(recs)
        return rec

    def mark_done(self, qid: str, draft: dict) -> list[str]:
        probs = problems(self.get(qid), draft)
        if not probs:
            self.update(qid, draft, lambda r: r.update(status="done", done_at=now()))
        return probs


def status(rec: dict | None) -> str:
    return "not_started" if not rec else rec.get("status", "in_progress")


class PassageSearch:
    """BM25 (surface tokens) restricted to a set of documents, for adding passages the draft did
    not propose. Raw tokens, not lemmas: no CLASSLA/torch in the review app."""

    def __init__(self, passages: list[dict]):
        self.passages = passages
        self.tokens = [tokenize(" ".join(p.get("section") or []) + "\n" + p["text"])
                       for p in passages]

    def search(self, query: str, doc_ids: set[str], k: int = 10,
               exclude: set[str] | None = None) -> list[tuple[dict, float]]:
        q = tokenize(query)
        idx = [i for i, p in enumerate(self.passages) if p["doc_id"] in doc_ids
               and p["passage_id"] not in (exclude or set())]
        if not q or not idx:
            return []
        sc = bm25_scores_tokens(q, [self.tokens[i] for i in idx])
        top = sorted(range(len(idx)), key=lambda j: (-sc[j], self.passages[idx[j]]["passage_id"]))
        return [(self.passages[idx[j]], float(sc[j])) for j in top[:k] if sc[j] > 0]


def build_final(drafts: list[dict], decisions: dict[str, dict], questions: dict[str, dict],
                corpus_docs: dict[str, str], sources: dict, git: str | None = None,
                allow_incomplete: bool = False,
                fact_support: dict[str, dict] | None = None) -> tuple[list[dict], list[str]]:
    """Reviewed annotations in the format the pilot reads (gold_passage_ids, key_facts). Returns
    (records, errors); with errors nothing should be written. Every question must be done unless
    allow_incomplete (then only done questions are written)."""
    out, errors = [], []
    for d in drafts:
        qid = d["question_id"]
        rec = decisions.get(qid)
        if status(rec) != "done":
            if not allow_incomplete:
                errors.append(f"{qid}: not done ({status(rec)})")
            continue
        for i, f in enumerate(d.get("key_facts") or []):
            seen = rec["facts"].get(str(i), {}).get("draft_text")
            if seen is not None and seen != f.get("cinjenica"):
                errors.append(f"{qid}: draft fact {i + 1} changed after the review")
        probs = problems(rec, d)
        errors += [f"{qid}: {p}" for p in probs]
        gold = list(rec.get("evidence") or {})
        bad = [p for p in gold if p not in corpus_docs]
        errors += [f"{qid}: evidence passage not in the corpus: {p}" for p in bad]
        q = questions.get(qid)
        if q is None:
            errors.append(f"{qid}: not in the eval set")
            continue
        valid = set(q.get("valid_doc_ids") or [])
        errors += [f"{qid}: evidence passage outside valid_doc_ids: {p}" for p in gold
                   if p in corpus_docs and corpus_docs[p] not in valid]
        facts = final_facts(rec, d)
        errors += apply_fact_support(facts, (fact_support or {}).get(qid), qid)
        dropped = [{"vrsta": f.get("vrsta"), "cinjenica": f.get("cinjenica")}
                   for i, f in enumerate(d.get("key_facts") or [])
                   if rec["facts"].get(str(i), {}).get("decision") == "drop"]
        out.append({
            "question_id": qid, "status": "reviewed", "annotation_version": FINAL_VERSION,
            "gold_passage_ids": gold, "gold_sources": rec.get("evidence") or {},
            **({"gold_passage_ids_reviewed": list(rec["evidence_reviewed_ids"])}
               if rec.get("evidence_reviewed_ids") is not None
               and list(rec["evidence_reviewed_ids"]) != gold else {}),
            "no_evidence": bool(rec.get("no_evidence")),
            "key_facts": facts, "key_facts_dropped": dropped,
            "key_facts_reference": d.get("key_facts_source", "official_answer"),
            "note": rec.get("note", ""), "verified_by": rec["verified_by"],
            "verified_at": rec.get("done_at"), "valid_version_status":
                d.get("valid_version_status", q.get("valid_version_status")),
            "candidates": d.get("candidates", []), "sources": sources, "git_hash": git})
    return out, errors

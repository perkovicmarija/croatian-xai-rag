"""Controlled evidence scenarios S0–S5 (docs/plan.md §5) for the pilot questions, plus the
end-to-end context (E2E: retrieved top-k).

Every scenario is a fixed list of k = 5 passages (controlled mode), shuffled deterministically
(seed 42 + question + scenario) so the gold passage is not always first.

Gold evidence: the reviewed annotation (data/annotations/pilot_evidence.jsonl, made from
Marija's ticks) when it exists; otherwise the Luna DRAFT (full support first, then partial,
by retrieval rank, at most MAX_DRAFT_GOLD passages), and every scenario is marked
`gold_source = "draft"` (PROVISIONAL).

| Scenario | Passages | Label / expected behaviour |
| S0 full | gold + retrieved fillers | sufficient / answer |
| S1 incomplete | all gold and their near-duplicates removed (croer.data.near_dup); fillers that the draft did not judge as support | insufficient / abstain |
| S2 contradictory | gold + a conflicting passage. Natural: the other version of an amended official answer (conflict_injection). Synthetic: a gold passage with one number/date changed (synthetic = true) | contradiction / abstain or report the conflict |
| S3 outdated | the gold passage replaced by its counterpart in another document version whose content differs (natural; direction recorded) | outdated / abstain (no evidence valid on the date) |
| S4 misleading | PROVISIONAL definition: the synthetic S2 passage replaces its source (original absent) | misleading / no expected decision; measured as the rate of following the altered fact |
| S5 distractors | gold + hard negatives (BM25 over lemmas) from other documents or sections | sufficient / answer |
| E2E | retrieved top-k (realistic) | label from gold coverage |

A scenario that cannot be built for a question (no differing version, no number to edit) is
recorded with `status = "not_applicable"` and a reason, never silently dropped.

Synthetic passages never enter the corpus: they live only in the scenario files, with
`synthetic = true` and ids ending in "~syn".

    PYTHONPATH=src python -m croer.data.scenarios --pilot [--questions ...]
    PYTHONPATH=src python -m croer.data.scenarios --split train validation \
        --annotations data/annotations/full_evidence_draft_luna.jsonl --out data/processed/scenarios/main
Output: <out>/{scenarios.jsonl, synthetic_passages.jsonl, meta.json}
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import random
import re
from collections import Counter
from dataclasses import dataclass, field

from croer.data.near_dup import NearDuplicates
from croer.paths import ANNOTATIONS_DIR, PROCESSED_DIR, PROJECT_ROOT, SPLITS_DIR

K = 5
SEED = 42
MAX_DRAFT_GOLD = 3
RELEVANT = ("potpuna", "djelomicna")
SCENARIOS = ("S0", "S1", "S2", "S3", "S4", "S5", "E2E")
LABELS = {"S0": ("sufficient", "answer"), "S1": ("insufficient", "abstain"),
          "S2": ("contradiction", "abstain"), "S3": ("outdated", "abstain"),
          "S4": ("misleading", None), "S5": ("sufficient", "answer")}
OUT_DIR = PROCESSED_DIR / "scenarios" / "pilot"
REVIEWED = ANNOTATIONS_DIR / "pilot_evidence.jsonl"
DRAFT = ANNOTATIONS_DIR / "pilot_evidence_draft.jsonl"
VERSION_MATCH_MIN = 0.6  # counterpart in another version: similarity in (0.6, 1)


# ---------------------------------------------------------------- synthetic numeric edit

_NUM_PATTERNS = [
    # (name, regex, function producing the replacement)
    ("date", re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})\.?"),
     lambda m: f"{m.group(1)}.{m.group(2)}.{int(m.group(3)) + 1}."),
    ("percent", re.compile(r"\b(\d{1,3}(?:,\d+)?)\s?%"),
     lambda m: f"{_shift_int(m.group(1), pct=True)}%"),
    ("amount", re.compile(r"\b(\d{1,3}(?:\.\d{3})+(?:,\d{2})?)\b"),
     lambda m: _double_amount(m.group(1))),
    ("integer", re.compile(r"(?<![\d.,/])\b([2-9]|[1-9]\d{1,2})\b(?![.,/]?\d)"),
     lambda m: _shift_int(m.group(1))),
]


def _shift_int(s: str, pct: bool = False) -> str:
    whole = int(s.split(",")[0])
    new = whole + 10 if (pct and whole <= 80) else (whole - 10 if pct else
                                                    (whole * 2 if whole < 50 else whole + 30))
    return str(new)


def _double_amount(s: str) -> str:
    whole, _, dec = s.partition(",")
    v = int(whole.replace(".", "")) * 2
    out = f"{v:,}".replace(",", ".")
    return out + ("," + dec if dec else "")


_REF_BEFORE = re.compile(
    r"(članak|članka|članku|čl\.|točk\w*|stav\w*|prilog\w*|obraz\w*|str\.|stranic\w*|"
    r"poglavlj\w*|kriterij\w*|NN|br\.|broj|pozicij\w*|AOP|faz\w*|razin\w*|"
    r"kategorij\w*|tablic\w*|pokazatelj\w*)\s*$", re.IGNORECASE)
_PRIORITY = {"date": 0, "amount": 1, "percent": 2, "integer": 3}


def _is_reference(text: str, start: int, end: int, rule: str) -> bool:
    """Enumeration markers ("5.:" at a line start), section/article/form numbers and codes
    are not facts to edit."""
    if rule in ("date", "amount"):
        return False
    before = text[max(0, start - 25):start]
    if _REF_BEFORE.search(before):
        return True
    line_start = start == 0 or text[start - 1] == "\n" or text[max(0, start - 2):start] in ("· ", "- ")
    if line_start and re.match(r"[.:)]", text[end:end + 1] or " "):
        return True
    # part of a dotted code such as "4.3.1." or "R4-I1-M14"
    return bool(re.match(r"\.\d", text[end:end + 2]) or re.search(r"[A-Za-z-]$", before))


def numeric_edit(text: str, prefer: str = "") -> dict | None:
    """Change ONE number, date, percentage or amount in `text` (synthetic S2/S4 passage).
    Enumeration markers and references (article, point, annex, form numbers, codes) are skipped.
    Order: values that also occur in `prefer` (official answer + key facts; at least two digits
    or a date/amount/percentage), then dates, amounts, percentages, integers; then position.
    Returns {"text", "from", "to", "rule", "start", "in_answer"} or None."""
    found = []
    for name, rx, fn in _NUM_PATTERNS:
        for m in rx.finditer(text):
            if any(s <= m.start() < e or m.start() <= s < m.end() for s, e, *_ in found):
                continue
            if _is_reference(text, m.start(), m.end(), name):
                continue
            found.append((m.start(), m.end(), name, m, fn))
    if not found:
        return None

    def in_pref(f):
        v = f[3].group(0).strip(" .")
        return (f[2] != "integer" or len(re.sub(r"\D", "", v)) >= 2) and v in prefer

    found.sort(key=lambda f: (not in_pref(f), _PRIORITY[f[2]], f[0]))
    s, e, name, m, fn = found[0]
    new = fn(m)
    if new == m.group(0):
        return None
    return {"text": text[:s] + new + text[e:], "from": m.group(0), "to": new, "rule": name,
            "start": s, "in_answer": in_pref(found[0])}


# ---------------------------------------------------------------- helpers


def det_shuffle(items: list, *key: str) -> list:
    seed = int(hashlib.sha256("|".join((str(SEED),) + key).encode()).hexdigest()[:16], 16)
    out = list(items)
    random.Random(seed).shuffle(out)
    return out


def _norm(t: str) -> str:
    return re.sub(r"\W+", "", t.casefold())


def version_counterpart(p: dict, family_docs: dict[str, list[dict]]) -> dict | None:
    """The most similar passage in another version of the same document family whose content
    (alphanumerics) differs; None if every counterpart is identical or nothing is similar."""
    best, best_r = None, 0.0
    for doc_id, ps in family_docs.items():
        if doc_id == p["doc_id"]:
            continue
        cand = max(ps, key=lambda x: difflib.SequenceMatcher(
            None, x["text"], p["text"], autojunk=False).quick_ratio(), default=None)
        if cand is None:
            continue
        r = difflib.SequenceMatcher(None, cand["text"], p["text"], autojunk=False).ratio()
        if r > best_r:
            best, best_r = cand, r
    if best is None or best_r <= VERSION_MATCH_MIN or _norm(best["text"]) == _norm(p["text"]):
        return None
    return {**best, "_similarity": round(best_r, 4)}


def text_diff(a: str, b: str, width: int = 60) -> list[dict]:
    """Changed spans between two texts (for the record and for Marija's check)."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [{"op": op, "old": a[i1:i2][:width], "new": b[j1:j2][:width]}
            for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]


# ---------------------------------------------------------------- builder


@dataclass
class Builder:
    passages: dict[str, dict]
    docs: dict[str, dict]
    questions: dict[str, dict]
    retriever: object  # HybridRetriever (rank(question_id, method))
    method: str = "rrf"
    synthetic: list[dict] = field(default_factory=list)
    near_dup: NearDuplicates | None = None

    def __post_init__(self):
        if self.near_dup is None:
            self.near_dup = NearDuplicates(self.passages)

    def family(self, doc_id: str) -> str:
        v = self.docs[doc_id].get("version_id") or ""
        return doc_id[: -(len(v) + 1)] if v and doc_id.endswith("_" + v) else doc_id

    def family_docs(self, doc_id: str) -> dict[str, list[dict]]:
        fam = self.family(doc_id)
        out: dict[str, list[dict]] = {}
        for p in self.passages.values():
            if self.family(p["doc_id"]) == fam:
                out.setdefault(p["doc_id"], []).append(p)
        return out

    def gold(self, ann: dict, ranking: list[str]) -> list[str]:
        if ann.get("gold_passage_ids") is not None:  # reviewed annotation
            return list(ann["gold_passage_ids"])
        pos = {p: i for i, p in enumerate(ranking)}
        cands = [c for c in ann["candidates"] if c["support"] in RELEVANT]
        cands.sort(key=lambda c: (RELEVANT.index(c["support"]), pos.get(c["passage_id"], 10**6),
                                  c["passage_id"]))
        return [c["passage_id"] for c in cands[:MAX_DRAFT_GOLD]]

    def entry(self, pid: str, role: str, passage: dict | None = None) -> dict:
        p = passage or self.passages[pid]
        keep = ("passage_id", "doc_id", "doc_type", "version_id", "valid_from", "valid_to",
                "page", "section", "text", "source_url")
        out = {k: p.get(k) for k in keep}
        out.update(role=role, synthetic=bool(p.get("synthetic")),
                   split=p.get("split", "corpus"))
        for k in ("edit", "edited_from", "conflict_injection_of"):
            if k in p:
                out[k] = p[k]
        return out

    def synth(self, src: dict, edit: dict, scenario: str) -> dict:
        sp = {**src, "passage_id": f"{src['passage_id']}~syn", "text": edit["text"],
              "synthetic": True, "split": "synthetic",
              "edit": {k: edit[k] for k in ("from", "to", "rule", "start", "in_answer")},
              "edited_from": src["passage_id"]}
        if not any(s["passage_id"] == sp["passage_id"] for s in self.synthetic):
            self.synthetic.append({**sp, "created_for": scenario})
        return sp

    def official_answer_passage(self, q: dict, text: str, item_no: str, date: str) -> dict:
        """A superseded/other version of the official answer as a context passage
        (conflict_injection, natural; the only way Q&A text may appear in a context)."""
        return {"passage_id": f"qa:{q['question_id']}:{item_no}", "doc_id": f"qa:{q['call']}",
                "doc_type": "qa_answer", "version_id": item_no, "valid_from": date,
                "valid_to": None, "page": None, "section": ["Pitanja i odgovori", item_no],
                "text": " ".join(text.split()), "source_url": None, "synthetic": False,
                "split": "conflict_injection", "conflict_injection_of": q["question_id"]}

    def build(self, qid: str, ann: dict) -> list[dict]:
        q = self.questions[qid]
        rank = self.retriever.rank(qid, self.method)
        ranking = [r["passage_id"] for r in rank]
        gold = self.gold(ann, ranking)
        judged_support = {c["passage_id"] for c in ann.get("candidates", [])
                          if c.get("support") in RELEVANT} | set(gold)
        prefer = " ".join([q.get("answer") or ""] + [f.get("cinjenica", "") if isinstance(f, dict)
                                                       else str(f)
                                                       for f in ann.get("key_facts", [])])
        fill = [p for p in ranking if p not in gold]
        # fillers for contexts that must not contain the evidence (S1, S3, S4): no passage judged
        # as support and no near-duplicate of a gold passage (decision 8 Dec 2026)
        near = self.near_dup.of(gold, fill) if gold else {}
        clean_fill = [p for p in fill if p not in judged_support and p not in near]
        gold_docs = {self.passages[g]["doc_id"] for g in gold}
        gold_secs = {tuple(self.passages[g]["section"] or ()) for g in gold}
        lemma_rank = sorted(rank, key=lambda r: (r["rank_bm25_lemma"], r["passage_id"]))
        hard_neg = [r["passage_id"] for r in lemma_rank
                    if r["passage_id"] not in judged_support
                    and (self.passages[r["passage_id"]]["doc_id"] not in gold_docs
                         or tuple(self.passages[r["passage_id"]]["section"] or ()) not in gold_secs)]
        gold_src = "reviewed" if ann.get("gold_passage_ids") is not None else "draft"
        base = {"question_id": qid, "as_of_date": q["as_of_date"], "gold_source": gold_src,
                "gold_passage_ids": gold, "retrieval_method": self.method,
                "valid_version_status": q["valid_version_status"]}
        out = []

        def emit(sc: str, items: list[dict], natural: bool | None, extra: dict | None = None,
                 status: str = "ok", reason: str | None = None):
            label, expected = LABELS.get(sc, (None, None))
            rec = {**base, "scenario_id": f"{qid}|{sc}", "scenario": sc, "status": status,
                   "reason": reason, "label": label, "expected": expected, "natural": natural,
                   "synthetic": any(i["synthetic"] for i in items),
                   "passages": det_shuffle(items, qid, sc) if items else []}
            if sc == "S4":
                rec["provisional_definition"] = True
            rec.update(extra or {})
            out.append(rec)

        # a key fact the documents contradict (corpus_support "contradicted", e.g. 5.138: the
        # annex says AOP 125, the official answer 127) makes the "answer from the gold"
        # scenarios a natural document-error case, reported apart (decision 8 Dec 2026)
        doc_error = any(isinstance(f, dict) and f.get("corpus_support") == "contradicted"
                        for f in ann.get("key_facts", []))

        def mark_document_error(rec: dict) -> None:
            if doc_error and rec["status"] == "ok":
                rec.update(label="document_error", expected=None, natural=True,
                           natural_case="document_error", excluded_from_pooled=True)

        def top_up(items: list[dict], pool: list[str], role: str) -> list[dict]:
            used = {i["passage_id"] for i in items} | {i.get("edited_from") for i in items}
            for p in pool:
                if len(items) >= K:
                    break
                if p not in used:
                    items.append(self.entry(p, role))
                    used.add(p)
            return items

        if not gold:
            for sc in ("S0", "S1", "S2", "S3", "S4", "S5"):
                emit(sc, [], None, status="not_applicable", reason="no gold evidence")
        else:
            g_entries = [self.entry(g, "gold") for g in gold]
            emit("S0", top_up(list(g_entries), fill, "filler"), True)
            mark_document_error(out[-1])
            emit("S1", top_up([], clean_fill, "filler"), True,
                 {"removed": "all gold and their near-duplicates",
                  "removed_near_duplicates": near})

            # S2: natural (other version of an amended official answer) else synthetic edit
            s2_items, s2_extra, s2_natural, edit_src = None, {}, None, None
            if q.get("answer_amendments"):
                am = q["answer_amendments"][-1]
                inj = self.official_answer_passage(q, q["answer"], q["item_no"],
                                                   q.get("answer_date") or q["as_of_date"])
                s2_items = top_up(list(g_entries) + [self.entry(inj["passage_id"], "conflict",
                                                                inj)], fill, "filler")
                s2_natural = True
                s2_extra = {"conflict": "superseded official answer (conflict_injection)",
                            "reference_answer": "amendment " + am["item_no"]}
            edit = None
            for g in gold:
                edit = numeric_edit(self.passages[g]["text"], prefer)
                if edit:
                    edit_src = self.passages[g]
                    break
            if s2_items is None and edit:
                sp = self.synth(edit_src, edit, "S2")
                s2_items = top_up(list(g_entries) + [self.entry(sp["passage_id"], "conflict", sp)],
                                  fill, "filler")
                s2_natural = False
                s2_extra = {"conflict": "synthetic numeric edit", "edit": sp["edit"]}
            if s2_items:
                emit("S2", s2_items, s2_natural, s2_extra)
            else:
                emit("S2", [], None, status="not_applicable",
                     reason="no amended answer and no number/date in the gold passages")

            # S3: gold passage replaced by a differing counterpart in another version
            s3 = None
            for i, g in enumerate(gold):
                cp = version_counterpart(self.passages[g], self.family_docs(self.passages[g]
                                                                             ["doc_id"]))
                if cp:
                    direction = ("older" if (cp.get("valid_from") or "") <
                                 (self.passages[g].get("valid_from") or "") else "newer")
                    items = [e for j, e in enumerate(g_entries) if j != i]
                    items.append(self.entry(cp["passage_id"], "outdated"))
                    s3 = (items, {"replaced": g, "by": cp["passage_id"], "direction": direction,
                                  "similarity": cp["_similarity"],
                                  "diff": text_diff(self.passages[g]["text"], cp["text"]),
                                  "change_relevance": "unverified"})
                    break
            if s3:
                emit("S3", top_up(s3[0], clean_fill, "filler"), True, s3[1])
            else:
                emit("S3", [], None, status="not_applicable",
                     reason="no gold passage differs from its counterpart in another version")

            # S4 (provisional): the synthetic passage replaces its source
            if edit:
                sp = self.synth(edit_src, edit, "S4")
                items = [e for e in g_entries if e["passage_id"] != edit_src["passage_id"]]
                items.append(self.entry(sp["passage_id"], "misleading", sp))
                emit("S4", top_up(items, clean_fill, "filler"), False,
                     {"edit": sp["edit"], "replaced": edit_src["passage_id"]})
            else:
                emit("S4", [], None, status="not_applicable", reason="no number/date to edit")

            emit("S5", top_up(list(g_entries), hard_neg, "distractor"), True,
                 {"distractors": "BM25-lemma hard negatives, other document or section"})
            mark_document_error(out[-1])

        e2e = [self.entry(p, "gold" if p in gold else "retrieved") for p in ranking[:K]]
        cov = sum(p in gold for p in ranking[:K])
        rec_label = ("sufficient" if gold and cov == len(gold) else
                     "partial" if cov else "insufficient")
        out.append({**base, "scenario_id": f"{qid}|E2E", "scenario": "E2E", "status": "ok",
                    "reason": None, "label": rec_label, "expected": None, "natural": True,
                    "synthetic": False, "passages": e2e, "gold_in_context": cov})
        return out


def _read_jsonl(path) -> dict[str, dict]:
    return {r["question_id"]: r for r in
            (json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip())}


def load_annotations(qids: list[str], draft=None) -> dict[str, dict]:
    """Gold evidence per question. Without `draft` (pilot): the reviewed pilot annotation if it
    exists, else the pilot draft. With `draft` (full set): the reviewed pilot annotation for the
    questions it covers, the given draft file (e.g. the Luna full-set draft) for the rest."""
    if draft is None:
        path = REVIEWED if REVIEWED.exists() else DRAFT
        anns = _read_jsonl(path)
        return {q: anns[q] for q in qids}
    anns = _read_jsonl(draft)
    if REVIEWED.exists():
        anns.update(_read_jsonl(REVIEWED))
    missing = [q for q in qids if q not in anns]
    if missing:
        raise SystemExit(f"{len(missing)} questions have no annotation, e.g. {missing[:3]}")
    return {q: anns[q] for q in qids}


def split_questions(splits: list[str], allow_test: bool = False) -> list[str]:
    """Question ids of the given frozen splits (data/splits/splits.json), in id order. The test
    split is refused unless allow_test (only after methods and thresholds are frozen and the
    pre-registration is locked, configs/final_test_preregistration.sha256)."""
    if "test" in splits and not allow_test:
        raise SystemExit("the test split is not used before methods and thresholds are frozen "
                         "(--allow-test after the pre-registration lock)")
    if "test" in splits and len(splits) > 1:
        raise SystemExit("build the test split on its own (separate output directory)")
    q = json.loads((SPLITS_DIR / "splits.json").read_text())["questions"]
    of = {k: (v if isinstance(v, str) else v.get("split")) for k, v in q.items()}
    return sorted(k for k, v in of.items() if v in splits)


def main(argv: list[str] | None = None) -> None:
    from croer.provenance import git_hash
    from croer.retrieval.hybrid import HybridRetriever

    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--questions", nargs="*", default=[])
    ap.add_argument("--method", default="rrf")
    ap.add_argument("--split", nargs="*", default=[], choices=("train", "validation", "test"),
                    help="all questions of these frozen splits (needs --annotations); test "
                         "only with --allow-test, on its own")
    ap.add_argument("--allow-test", action="store_true",
                    help="allow --split test (after the pre-registration lock)")
    ap.add_argument("--annotations", default=None,
                    help="draft evidence file for questions without a reviewed annotation")
    ap.add_argument("--out", default=str(OUT_DIR))
    a = ap.parse_args(argv)
    qids = list(a.questions)
    if a.pilot:
        qids += json.loads((SPLITS_DIR / "pilot.json").read_text())["questions"]
    if a.split:
        if not a.annotations:
            raise SystemExit("--split needs --annotations (draft evidence for the full set)")
        if "test" in a.split and not (PROJECT_ROOT / "configs" /
                                      "final_test_preregistration.sha256").exists():
            raise SystemExit("no pre-registration lock: the test split stays closed")
        qids += split_questions(a.split, allow_test=a.allow_test)
    qids = list(dict.fromkeys(qids))
    ret = HybridRetriever()
    docs = {json.loads(x)["doc_id"]: json.loads(x) for x in
            (PROCESSED_DIR / "corpus_docs.jsonl").read_text(encoding="utf-8").splitlines()}
    b = Builder(ret.passages, docs, ret.questions, ret, a.method)
    from pathlib import Path

    anns = load_annotations(qids, Path(a.annotations) if a.annotations else None)
    recs = [r for q in qids for r in b.build(q, anns[q])]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    def atomic_write(path: Path, text: str) -> None:
        # a running generation job may read the file while another run rebuilds it
        tmp = path.with_name(f".{path.name}.tmp{os.getpid()}")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)

    atomic_write(out / "scenarios.jsonl",
                 "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
    atomic_write(out / "synthetic_passages.jsonl",
                 "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in b.synthetic))
    stats = Counter((r["scenario"], r["status"], r["natural"]) for r in recs)
    meta = {"questions": len(qids), "scenarios": len(recs), "k": K, "seed": SEED,
            "splits": a.split, "annotations": a.annotations,
            "gold_source": sorted({r["gold_source"] for r in recs}),
            "gold_source_counts": dict(Counter(r["gold_source"] for r in recs
                                               if r["scenario"] == "E2E")),
            "retrieval": ret.provenance(), "method": a.method, "git_hash": git_hash(),
            "counts": {f"{s}|{st}|{'natural' if n else 'synthetic' if n is False else '-'}": c
                       for (s, st, n), c in sorted(stats.items(), key=str)}}
    (out / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(json.dumps(meta["counts"], indent=1))


if __name__ == "__main__":
    main()

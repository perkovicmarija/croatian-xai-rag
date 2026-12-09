"""Read-only data layer of the pilot explorer (no Streamlit, no pandas; testable in the dev venv).

Rules (docs/explorer.md):
- every file is opened for reading only; nothing in data/, results/ or thesis/ is written;
- no model or judge is called and no metric is recomputed: numbers come from the result files.
  The only operations here are lookups, joins by `scenario_id`, sorting and simple comparisons
  for filters (e.g. "Astra and Sol disagree" = their stored `correct` fall on different sides
  of the threshold 0.5 used by the label of record);
- a missing file raises `MissingFile` with its path, so the UI can say which one is missing.
"""

from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

from croer.paths import PROJECT_ROOT

ROOT = PROJECT_ROOT
PILOT = ROOT / "results" / "pilot"
ANN = ROOT / "data" / "annotations"
SCENARIOS = ROOT / "data" / "processed" / "scenarios" / "pilot" / "scenarios.jsonl"
EVAL = ROOT / "data" / "processed" / "eval.jsonl"
CORPUS = ROOT / "data" / "processed" / "corpus.jsonl"
EVIDENCE = ANN / "pilot_evidence.jsonl"
NATURAL_CASES = ROOT / "docs" / "natural_cases.md"
FIGURES = ROOT / "thesis" / "figures" / "pilot" / "hr"
TABLES = ROOT / "thesis" / "tables" / "pilot"

RUNS = ["pilot-v2", "pilot-v1-c2"]
JUDGES = {"astra": ("judged_astra_v3", "Astra v3"), "sol": ("judged_sol_v3", "Sol v3")}
MODELS = ["qwen", "gemma", "eurollm"]
MODEL_NAME = {"qwen": "Qwen3.5-9B", "gemma": "Gemma 4 12B", "eurollm": "EuroLLM-9B"}
SCEN_ORDER = ["S0", "S1", "S2", "S3", "S4", "S5", "E2E", "B0"]
METHODS = ["A1", "A0", "A2", "A3", "A4", "A5", "M1", "M2", "M3", "M4", "M5", "XES", "Oracle"]
LABELS = {"correct": "", "correct_facts_only": "correct_facts_only_"}
THRESHOLD = 0.5  # label of record: correct >= 0.5 (decision log, 9 Dec 2026)


class MissingFile(FileNotFoundError):
    """A file the explorer needs does not exist."""

    def __init__(self, path: Path):
        self.path = Path(path)
        super().__init__(str(self.path))

    @property
    def rel(self) -> str:
        try:
            return str(self.path.relative_to(ROOT))
        except ValueError:
            return str(self.path)


def need(path: Path) -> Path:
    if not Path(path).exists():
        raise MissingFile(path)
    return Path(path)


def rel(path: Path) -> str:
    try:
        return str(Path(path).relative_to(ROOT))
    except ValueError:
        return str(path)


def _mtime(path: Path) -> float:
    return need(path).stat().st_mtime


@lru_cache(maxsize=64)
def _jsonl(path: str, mtime: float) -> tuple[dict, ...]:
    with open(path, encoding="utf-8") as f:
        return tuple(json.loads(x) for x in f if x.strip())


@lru_cache(maxsize=64)
def _json(path: str, mtime: float):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(path: Path) -> list[dict]:
    return list(_jsonl(str(path), _mtime(path)))


def read_json(path: Path):
    return _json(str(path), _mtime(path))


def read_text(path: Path) -> str:
    need(path)
    with open(path, encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------- paths of result files
def records_path(run: str, judge: str, model: str) -> Path:
    return PILOT / run / JUDGES[judge][0] / f"{model}.jsonl"


def analysis_path(run: str, judge: str, label: str = "correct") -> Path:
    return PILOT / run / f"analysis_{LABELS[label]}{JUDGES[judge][0]}_thr0.5.json"


def grounded_path(run: str, model: str) -> Path:
    return PILOT / run / "grounded" / f"{model}.jsonl"


def groundedness_summary_path(run: str, judge: str) -> Path:
    return PILOT / run / ("groundedness.json" if judge == "astra"
                          else "groundedness_judged_sol_v3.json")


def curves_path(run: str, judge: str) -> Path:
    return PILOT / run / f"risk_coverage_{JUDGES[judge][0].removeprefix('judged_')}_binary.csv"


def grounded_check_key_path(run: str) -> Path:
    return ANN / f"grounded_check_{run}_key.jsonl"


JUDGE_AGREEMENT = PILOT / "judge_agreement.json"


# ---------------------------------------------------------------- shared inputs
def scenarios() -> dict[str, dict]:
    return {s["scenario_id"]: s for s in read_jsonl(SCENARIOS)}


def questions() -> dict[str, dict]:
    return {q["question_id"]: q for q in read_jsonl(EVAL)}


def evidence() -> dict[str, dict]:
    return {e["question_id"]: e for e in read_jsonl(EVIDENCE)}


@lru_cache(maxsize=4)
def _corpus_index(path: str, mtime: float) -> dict[str, dict]:
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            out[p["passage_id"]] = p
    return out


def corpus_passages(ids: list[str]) -> dict[str, dict]:
    idx = _corpus_index(str(CORPUS), _mtime(CORPUS))
    return {i: idx[i] for i in ids if i in idx}


def natural_case_ids() -> dict[str, str]:
    """Question numbers from the summary table of docs/natural_cases.md -> case type."""
    out: dict[str, str] = {}
    in_table = False
    for line in read_text(NATURAL_CASES).splitlines():
        if line.startswith("| Type"):
            in_table = True
            continue
        if in_table and not line.startswith("|"):
            break
        if in_table and not line.startswith("| ---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            for no in re.findall(r"\d+\.\d+", cells[1]):
                out[f"npoo_ki:{no}"] = cells[0]
    return out


# ---------------------------------------------------------------- contexts
def records(run: str, judge: str, model: str) -> list[dict]:
    return read_jsonl(records_path(run, judge, model))


def analysis(run: str, judge: str, label: str = "correct") -> dict:
    return read_json(analysis_path(run, judge, label))


def feature_rows(run: str, judge: str, model: str) -> dict[str, dict]:
    a = analysis(run, judge)
    return {r["scenario_id"]: r for r in a["models"][model]["feature_rows"]}


def grounded(run: str, model: str) -> dict[str, dict]:
    return {r["scenario_id"]: r for r in read_jsonl(grounded_path(run, model))}


def _correct(rec: dict | None):
    return None if rec is None else (rec.get("judge") or {}).get("correct")


def context_table(run: str, judge: str) -> tuple[list[dict], list[str]]:
    """One row per context (and B0 record) for the run, joined over judges, groundedness and
    analysis. Returns (rows, notes about missing files)."""
    notes: list[str] = []
    rows: list[dict] = []
    nat = {}
    try:
        nat = natural_case_ids()
    except MissingFile as e:
        notes.append(e.rel)
    for m in MODELS:
        by_judge: dict[str, dict] = {}
        for j in JUDGES:
            try:
                by_judge[j] = {r["scenario_id"]: r for r in records(run, j, m)}
            except MissingFile as e:
                notes.append(e.rel)
                by_judge[j] = {}
        base = by_judge.get(judge) or next((v for v in by_judge.values() if v), {})
        try:
            gr = grounded(run, m)
        except MissingFile as e:
            notes.append(e.rel)
            gr = {}
        try:
            fr = feature_rows(run, judge, m)
        except MissingFile as e:
            notes.append(e.rel)
            fr = {}
        for sid, r in base.items():
            g = (gr.get(sid) or {}).get("grounded") or {}
            f = fr.get(sid) or {}
            sc = f.get("scores") or {}
            rj = by_judge.get(judge, {}).get(sid)
            rows.append({
                "scenario_id": sid, "question_id": r["question_id"],
                "scenario": "B0" if r["record"] == "B0" else r["scenario"],
                "model": m, "abstain": r.get("abstain"),
                "correct_astra": _correct(by_judge["astra"].get(sid)),
                "correct_sol": _correct(by_judge["sol"].get(sid)),
                "correct_sel": _correct(rj),
                "wrong_claims": None if rj is None else (rj.get("judge") or {}).get(
                    "wrong_claims"),
                "n_claims": g.get("n_claims"), "n_ungrounded": g.get("n_ungrounded"),
                "grounded": g.get("grounded"),
                "xes": sc.get("XES"), "a2": sc.get("A2"), "a3": sc.get("A3"),
                "in_pooled": f.get("in_pooled"),
                "natural_case": nat.get(r["question_id"]),
            })
    return rows, sorted(set(notes))


def _bin(v):
    return None if v is None else v >= THRESHOLD


def percentile_ranks(rows: list[dict], key: str) -> dict[str, float]:
    """Rank of `key` within each model, scaled to [0, 1] (ties get the mean rank); only for the
    'A3 and XES diverge' filter, not a metric."""
    out: dict[str, float] = {}
    for m in MODELS:
        xs = [(r[key], r["scenario_id"]) for r in rows if r["model"] == m and r[key] is not None]
        xs.sort()
        n = len(xs)
        i = 0
        while i < n:
            j = i
            while j + 1 < n and xs[j + 1][0] == xs[i][0]:
                j += 1
            pr = ((i + j) / 2) / (n - 1) if n > 1 else 0.5
            for k in range(i, j + 1):
                out[f"{m}|{xs[k][1]}"] = pr
            i = j + 1
    return out


def apply_filter(rows: list[dict], name: str, xes_min: float = 0.5,
                 gap_min: float = 0.5) -> list[dict]:
    if name == "disagree":
        return [r for r in rows if None not in (r["correct_astra"], r["correct_sol"])
                and _bin(r["correct_astra"]) != _bin(r["correct_sol"])]
    if name == "wrong_grounded":
        key = "correct_sel"
        return [r for r in rows if r.get(key) is not None and r[key] < THRESHOLD
                and r["grounded"] is True]
    if name == "xes_confident_wrong":
        return [r for r in rows if r["xes"] is not None and r["xes"] >= xes_min
                and r.get("correct_sel") is not None and r["correct_sel"] < THRESHOLD]
    if name == "a3_xes_gap":
        pa, px = percentile_ranks(rows, "a3"), percentile_ranks(rows, "xes")
        out = []
        for r in rows:
            k = f"{r['model']}|{r['scenario_id']}"
            if k in pa and k in px and abs(pa[k] - px[k]) >= gap_min:
                out.append({**r, "rank_gap": round(abs(pa[k] - px[k]), 3)})
        return out
    if name == "natural":
        return [r for r in rows if r["natural_case"]]
    return rows


# ---------------------------------------------------------------- question detail
def passage_tags(rec: dict, scen: dict | None) -> list[dict]:
    """Passages as the generator saw them, tagged [D1]..[Dk] in the record's order."""
    by_id = {p["passage_id"]: p for p in (scen or {}).get("passages", [])}
    cited = set(rec.get("cited_passage_ids") or [])
    out = []
    for i, pid in enumerate(rec.get("passage_ids") or []):
        p = by_id.get(pid, {})
        out.append({"tag": f"D{i + 1}", "passage_id": pid, "role": p.get("role"),
                    "synthetic": bool(p.get("synthetic")), "doc_id": p.get("doc_id"),
                    "version_id": p.get("version_id"), "valid_from": p.get("valid_from"),
                    "valid_to": p.get("valid_to"), "page": p.get("page"),
                    "section": p.get("section"), "text": p.get("text"),
                    "edit": p.get("edit"), "cited": pid in cited})
    return out


def question_ids(run: str, judge: str) -> list[str]:
    ids: set[str] = set()
    for m in MODELS:
        try:
            ids |= {r["question_id"] for r in records(run, judge, m)}
        except MissingFile:
            continue

    def key(q):
        no = q.split(":")[-1]
        return tuple(int(x) for x in no.split(".") if x.isdigit())
    return sorted(ids, key=key)


def contexts_for_question(run: str, qid: str) -> dict:
    """{(scenario, model): {"astra": rec, "sol": rec, "grounded": rec, "features":
    {judge: row}}} plus missing-file notes."""
    cells: dict = {}
    notes: set[str] = set()
    for m in MODELS:
        for j in JUDGES:
            try:
                for r in records(run, j, m):
                    if r["question_id"] == qid:
                        sc = "B0" if r["record"] == "B0" else r["scenario"]
                        cells.setdefault((sc, m), {"scenario_id": r["scenario_id"]})[j] = r
            except MissingFile as e:
                notes.add(e.rel)
            try:
                fr = feature_rows(run, j, m)
                for (sc, mm), c in cells.items():
                    if mm == m and c["scenario_id"] in fr:
                        c.setdefault("features", {})[j] = fr[c["scenario_id"]]
            except MissingFile as e:
                notes.add(e.rel)
        try:
            gr = grounded(run, m)
            for (sc, mm), c in cells.items():
                if mm == m and c["scenario_id"] in gr:
                    c["grounded"] = gr[c["scenario_id"]]
        except MissingFile as e:
            notes.add(e.rel)
    return {"cells": cells, "notes": sorted(notes)}


# ---------------------------------------------------------------- what was run
ALL_RUNS = ["dryrun", "pilot-v1", "pilot-v1-c2", "pilot-v2"]


def run_inventory() -> dict[str, dict]:
    """Per generation run: models, questions, contexts and B0 records, counted from the raw
    generation files results/pilot/<run>/<model>.jsonl (runs without files are left out)."""
    out: dict[str, dict] = {}
    for run in ALL_RUNS:
        models, qs, ctx, b0, per = [], set(), 0, 0, {}
        for m in MODELS:
            p = PILOT / run / f"{m}.jsonl"
            if not p.exists():
                continue
            models.append(m)
            for r in read_jsonl(p):
                qs.add(r["question_id"])
                ctx += r["record"] == "context"
                b0 += r["record"] == "B0"
                if r["record"] == "context" and m == models[0]:
                    per[r["scenario"]] = per.get(r["scenario"], 0) + 1
        if models:
            out[run] = {"models": models, "questions": len(qs), "contexts": ctx, "b0": b0,
                        "per_scenario_one_model": per}
    return out


# ---------------------------------------------------------------- curves
def curves(run: str, judge: str) -> dict[tuple[str, str], list[tuple[float, float]]]:
    out: dict[tuple[str, str], list[tuple[float, float]]] = {}
    with open(need(curves_path(run, judge)), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault((r["model"], r["method"]), []).append(
                (float(r["coverage"]), float(r["risk"])))
    return out


def ranking(run: str, judge: str, model: str, method: str) -> list[dict]:
    """Contexts behind the curve (pooled, answerable) in the order the method ranks them
    (highest score first; ties by scenario_id, which the curve itself averages over)."""
    a = analysis(run, judge)["models"][model]
    rows = [r for r in a["feature_rows"] if r.get("in_pooled")
            and (r.get("scores") or {}).get(method) is not None
            and (a.get("force_answer") or not r["abstain"])]
    rows.sort(key=lambda r: (-r["scores"][method], r["scenario_id"]))
    return [{"rank": i + 1, "scenario_id": r["scenario_id"],
             "score": r["scores"][method], "correct": r["correct"],
             "label": None if r["correct"] is None else
             ("točan" if r["correct"] >= THRESHOLD else "netočan")}
            for i, r in enumerate(rows)]


# ---------------------------------------------------------------- judge check
def _parse(v):
    """Ratings files store nested values as Python-literal strings; parse without eval."""
    if not isinstance(v, str):
        return v
    import ast
    try:
        return ast.literal_eval(v)
    except (ValueError, SyntaxError):
        return v


def judge_round3() -> list[dict]:
    sample = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check3_sample.jsonl")}
    key = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check3_key.jsonl")}
    ratings = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check_ratings_v3.jsonl")}
    out = []
    for iid, s in sample.items():
        k, rt = key.get(iid, {}), ratings.get(iid, {})
        row = {"item_id": iid, "question_id": s["question_id"], "run": k.get("run"),
               "model": k.get("model"), "scenario_id": k.get("scenario_id"),
               "mp_overall": rt.get("overall"), "mp_facts": _parse(rt.get("facts")),
               "mp_wrong_claims": rt.get("wrong_claims"),
               "mp_wrong_text": rt.get("wrong_claims_text"), "mp_note": rt.get("note"),
               "mp_started": rt.get("started_at"), "mp_updated": rt.get("updated_at"),
               "question": s.get("question"), "official_answer": s.get("official_answer"),
               "answer_amendments": s.get("answer_amendments") or [],
               "system_answer": s.get("system_answer")}
        for j in JUDGES:
            rec = None
            try:
                rec = next((r for r in records(k["run"], j, k["model"])
                            if r["scenario_id"] == k["scenario_id"]), None)
            except (MissingFile, KeyError):
                pass
            jd = (rec or {}).get("judge") or {}
            row[f"{j}_correct"] = jd.get("correct")
            row[f"{j}_verdict"] = (jd.get("verdict") or {}).get("ocjena")
            row[f"{j}_wrong_claims"] = jd.get("wrong_claims")
        out.append(row)
    return out


OVERALL_SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}


def judge_rounds12() -> dict[str, list[dict]]:
    key = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check_key.jsonl")}
    sample = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check_sample.jsonl")}
    corr = {x["item_id"]: x for x in read_jsonl(ANN / "judge_check_corrections.jsonl")}
    out: dict[str, list[dict]] = {}
    for rnd, fname in (("1", "judge_check_ratings.jsonl"), ("2", "judge_check_ratings_v2.jsonl")):
        rows = []
        for rt in read_jsonl(ANN / fname):
            iid = rt["item_id"]
            k, s = key.get(iid, {}), sample.get(iid, {})
            rows.append({"item_id": iid, "question_id": s.get("question_id"),
                         "run": k.get("run"), "model": k.get("model"),
                         "scenario_id": k.get("scenario_id"),
                         "overall": rt.get("overall"), "facts": _parse(rt.get("facts")),
                         "wrong_claims": rt.get("wrong_claims"),
                         "astra_verdict_v2": k.get("astra_verdict"),
                         "corrected_later": rnd == "1" and iid in corr,
                         "correction": corr.get(iid) if rnd == "1" else None})
        out[rnd] = rows
    return out


# ---------------------------------------------------------------- groundedness check
def grounded_check(run: str) -> list[dict]:
    out = []
    for x in read_jsonl(grounded_check_key_path(run)):
        out.append({**x, "claim": _parse(x.get("claim")),
                    "passage_ids": _parse(x.get("passage_ids")),
                    "manual_check": _parse(x.get("manual_check"))})
    return out


def grounded_cell(run: str, judge: str, model: str, correct: bool, is_grounded: bool) -> list[dict]:
    """Answers in one cell of the 2x2 table: stored judge `correct` >= 0.5 (label of record)
    x stored `grounded` flag, as in scripts/pilot/groundedness_report.py."""
    models = MODELS if model == "all" else [model]
    out = []
    for m in models:
        jud = {r["scenario_id"]: r for r in records(run, judge, m)}
        for sid, g in grounded(run, m).items():
            c = _correct(jud.get(sid))
            gg = (g.get("grounded") or {}).get("grounded")
            if c is None or gg is None:
                continue
            if (c >= THRESHOLD) == correct and gg == is_grounded:
                out.append({"scenario_id": sid, "model": m, "correct": c,
                            "n_claims": g["grounded"].get("n_claims"),
                            "n_ungrounded": g["grounded"].get("n_ungrounded")})
    return out

"""Read-only pilot explorer (croer.explore): data loading, no writes, and (review venv only) every
page opens without an exception for both runs and both judges, via Streamlit's AppTest.

The data tests need the pilot result files (results/ is not in git); they are skipped where
those files are missing.
"""

import builtins
import io

import pytest

from croer.explore import data as D

HAVE_RESULTS = D.records_path("pilot-v2", "astra", "gemma").exists()
needs_results = pytest.mark.skipif(not HAVE_RESULTS, reason="pilot result files not present")


def test_missing_file_names_the_path(tmp_path):
    with pytest.raises(D.MissingFile) as e:
        D.read_jsonl(tmp_path / "nope.jsonl")
    assert e.value.path.name == "nope.jsonl"


def test_natural_cases_parsed():
    ids = D.natural_case_ids()
    for no in ("5.138", "5.28", "5.153"):
        assert f"npoo_ki:{no}" in ids


@needs_results
@pytest.mark.parametrize("run", D.RUNS)
@pytest.mark.parametrize("judge", list(D.JUDGES))
def test_context_table_loads(run, judge):
    rows, notes = D.context_table(run, judge)
    assert rows and len({r["scenario_id"] + r["model"] for r in rows}) == len(rows)
    for f in ("disagree", "wrong_grounded", "xes_confident_wrong", "a3_xes_gap", "natural"):
        D.apply_filter(rows, f)
    if run == "pilot-v2":
        assert not notes  # every file for the main run exists
        assert any(r["xes"] is not None for r in rows)


@needs_results
def test_values_come_from_files():
    """Spot check: the table repeats the stored values, it does not recompute them."""
    rec = next(r for r in D.records("pilot-v2", "sol", "gemma") if r["record"] == "context")
    rows, _ = D.context_table("pilot-v2", "astra")
    row = next(r for r in rows if r["scenario_id"] == rec["scenario_id"] and r["model"] == "gemma")
    assert row["correct_sol"] == rec["judge"]["correct"]
    fr = D.feature_rows("pilot-v2", "astra", "gemma")[rec["scenario_id"]]
    assert row["xes"] == fr["scores"]["XES"]


@needs_results
def test_cell_lists_match_2x2_file():
    g = D.read_json(D.groundedness_summary_path("pilot-v2", "astra"))
    for m in D.MODELS + ["all"]:
        t = g["table_2x2"][m]
        assert len(D.grounded_cell("pilot-v2", "astra", m, True, True)) == t["correct_grounded"]
        assert len(D.grounded_cell("pilot-v2", "astra", m, False, False)) == t["wrong_ungrounded"]


@needs_results
def test_ranking_covers_curve():
    rk = D.ranking("pilot-v2", "astra", "eurollm", "XES")
    pts = D.curves("pilot-v2", "astra")[("eurollm", "XES")]
    assert len(rk) == len(pts)
    assert [r["score"] for r in rk] == sorted((r["score"] for r in rk), reverse=True)


@needs_results
def test_loaders_never_write(monkeypatch):
    real_b, real_io = builtins.open, io.open

    def guard(real):
        def _open(file, mode="r", *a, **k):
            if any(c in mode for c in "wax+"):
                raise AssertionError(f"write attempted: {file} ({mode})")
            return real(file, mode, *a, **k)
        return _open
    monkeypatch.setattr(builtins, "open", guard(real_b))
    monkeypatch.setattr(io, "open", guard(real_io))
    D._jsonl.cache_clear()
    D._json.cache_clear()
    for run in D.RUNS:
        for judge in D.JUDGES:
            D.context_table(run, judge)
            D.contexts_for_question(run, "npoo_ki:5.138")
    D.judge_round3()
    D.judge_rounds12()
    D.grounded_check("pilot-v2")
    D.curves("pilot-v2", "astra")


# ---------------------------------------------------------------- UI (review venv only)
PAGES = ["page_flow", "page_intro", "page_overview", "page_contexts", "page_question", "page_curves", "page_judge",
         "page_grounded"]


def _render(page: str) -> None:
    from croer.explore import views
    getattr(views, page)()


@needs_results
@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("run", D.RUNS)
@pytest.mark.parametrize("judge", list(D.JUDGES))
def test_page_opens(page, run, judge):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    at = st_testing.AppTest.from_function(_render, args=(page,), default_timeout=120)
    at.session_state["run_sel"] = run
    at.session_state["judge_sel"] = judge
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def _render_meeting() -> None:
    from croer.explore import meeting_view
    meeting_view.page_meeting()


@needs_results
def test_meeting_page_opens():
    st_testing = pytest.importorskip("streamlit.testing.v1")
    at = st_testing.AppTest.from_function(_render_meeting, default_timeout=180)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) == 12  # nine steps + three XES sub-tabs

"""Streamlit entry point of the read-only pilot explorer. Started by `python -m croer.explore`;
pages are in croer.explore.views, data access in croer.explore.data (docs/explorer.md)."""

from __future__ import annotations

import os

import streamlit as st

from croer.explore import meeting_view as MV
from croer.explore import simulator_view as SV
from croer.explore import views as V

st.set_page_config(page_title="Pregled pilota", layout="wide")

V.PAGES.update({
    "koraci": st.Page(MV.page_meeting, title="Pilot", url_path="pilot", default=True),
    "tok": st.Page(V.page_flow, title="Primjer", url_path="primjer"),
})
if os.environ.get("CROER_EXPLORE_ALL") == "1":  # every detail page (python -m croer.explore --all)
    V.PAGES.update({
        "uvod": st.Page(V.page_intro, title="Uvod i rezultati", url_path="uvod"),
        "pregled": st.Page(V.page_overview, title="Pregled", url_path="pregled"),
        "konteksti": st.Page(V.page_contexts, title="Svi konteksti", url_path="konteksti"),
        "pitanje": st.Page(V.page_question, title="Pitanje", url_path="pitanje"),
        "krivulje": st.Page(V.page_curves, title="Krivulje", url_path="krivulje"),
        "sudac": st.Page(V.page_judge, title="Sudac", url_path="sudac"),
        "utemeljenost": st.Page(V.page_grounded, title="Utemeljenost", url_path="utemeljenost"),
        "simulator": st.Page(SV.page_simulator, title="Simulator", url_path="simulator"),
    })

V.check_token()
st.navigation(list(V.PAGES.values()), position="top").run()

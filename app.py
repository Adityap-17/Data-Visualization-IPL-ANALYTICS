"""IPL Analytics dashboard - entry point.

Run with:  streamlit run app.py

This file sets up navigation and the sidebar filters shared by every page.
The pages themselves live in the pages/ folder.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="IPL Analytics", page_icon="🏏", layout="wide",
                   initial_sidebar_state="expanded")

from src import dashboard_utils as du  # noqa: E402

bundle = du.get_data()

navigation = st.navigation([
    st.Page("pages/1_Overview.py", title="Overview", default=True),
    st.Page("pages/2_Team_Analysis.py", title="Team Analysis"),
    st.Page("pages/3_Player_Analysis.py", title="Player Analysis"),
    st.Page("pages/4_Match_Insights.py", title="Match Insights"),
    st.Page("pages/5_Advanced_Insights.py", title="Advanced Insights"),
    st.Page("pages/6_Data_Explorer.py", title="Data Explorer"),
    st.Page("pages/7_About.py", title="About and Methods"),
])

du.render_global_sidebar(bundle)
navigation.run()
du.render_data_source_sidebar()

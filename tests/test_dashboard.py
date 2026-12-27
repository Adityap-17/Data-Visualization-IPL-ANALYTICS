"""Dashboard tests using Streamlit's AppTest (no browser needed).

Each page is executed headlessly; filters are driven through session state and
the resulting KPI tiles and warnings are checked.
Filter widget keys end in `_0` (the reset counter's initial value).
"""
from __future__ import annotations

import re

import pytest

from src import config as cfg

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

pytestmark = pytest.mark.skipif(not cfg.CLEAN_DELIVERIES.exists(), reason="run python run_pipeline.py first")

PAGES = ["1_Overview", "2_Team_Analysis", "3_Player_Analysis", "4_Match_Insights",
         "5_Advanced_Insights", "6_Data_Explorer", "7_About"]
SEASONS = "flt_seasons_0"


def run_page(name: str) -> AppTest:
    return AppTest.from_file(str(cfg.ROOT_DIR / "pages" / f"{name}.py"), default_timeout=240).run()


def kpi_values(at: AppTest) -> list[str]:
    return [re.search(r"class='value'>([^<]+)", m.value).group(1)
            for m in at.markdown if "class='kpi" in m.value]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_errors(page):
    at = run_page(page)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error


def test_overview_kpis_and_charts():
    at = run_page("1_Overview")
    assert kpi_values(at) == ["577", "175,372", "6,707", "9"]
    assert len(at.get("plotly_chart")) == 4          # four required charts


def test_season_filter_changes_numbers():
    at = run_page("1_Overview")
    at.session_state[SEASONS] = [2015, 2016]
    at.run()
    matches, runs, wickets, seasons = kpi_values(at)
    assert matches == "119" and seasons == "2"        # 59 + 60 matches


def test_team_filter_changes_numbers():
    at = run_page("1_Overview")
    at.sidebar.multiselect(key="flt_overview_teams_0").set_value(["Mumbai Indians"]).run()
    assert kpi_values(at)[0] == "140"                 # Mumbai Indians played 140 matches


def test_empty_season_selection_shows_message():
    at = run_page("1_Overview")
    at.session_state[SEASONS] = []
    at.run()
    assert any("No season selected" in w.value for w in at.warning)
    assert not at.exception


def test_head_to_head_same_team_warns():
    at = run_page("2_Team_Analysis")
    at.sidebar.selectbox(key="flt_team_b_0").set_value("Chennai Super Kings").run()   # team A default is CSK
    assert any("two different teams" in w.value for w in at.warning)


def test_head_to_head_runs_for_two_teams():
    at = run_page("2_Team_Analysis")
    at.sidebar.selectbox(key="flt_team_b_0").set_value("Kolkata Knight Riders").run()
    assert not at.exception and not at.warning


def test_player_selector_updates_card():
    at = run_page("3_Player_Analysis")
    assert at.sidebar.selectbox(key="flt_player_0").value == "V Kohli"
    at.sidebar.selectbox(key="flt_player_0").set_value("SL Malinga").run()
    assert not at.exception
    values = kpi_values(at)
    assert values[0] == "98" and "143" in values       # matches and wickets


def test_match_filters_do_not_break_page():
    at = run_page("4_Match_Insights")
    at.sidebar.multiselect(key="flt_match_venues_0").set_value(["Wankhede Stadium"]).run()
    assert not at.exception
    at.sidebar.checkbox(key="flt_include_dl_0").set_value(False).run()
    assert not at.exception


def test_pages_offer_csv_downloads():
    for page in ("1_Overview", "2_Team_Analysis", "3_Player_Analysis", "4_Match_Insights", "6_Data_Explorer"):
        assert len(run_page(page).get("download_button")) >= 1, page


def test_data_explorer_datasets():
    at = run_page("6_Data_Explorer")
    for name in ["Matches", "Deliveries (every ball)", "Batting innings", "Bowling innings", "Innings summary"]:
        at.sidebar.selectbox(key="flt_explorer_dataset_0").set_value(name).run()
        assert not at.exception, name

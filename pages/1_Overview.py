"""Page 1 - Overview: tournament totals and season trends."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402
from src import visualizations as viz  # noqa: E402

bundle = du.get_data()
du.page_header("Overview", "Matches, runs and wickets across IPL seasons 2008 to 2016.")

seasons = du.active_seasons(bundle)
teams = du.sidebar_multiselect("Teams", bundle.teams, "overview_teams",
                               help="Leave empty for all teams. With teams selected, runs are "
                                    "runs scored by those teams and wickets are wickets they took.")

matches = du.filter_matches(bundle, seasons, teams)
du.stop_if_empty(matches)
innings = du.filter_innings(bundle, matches["match_id"])

if teams:
    scored = innings[innings["batting_team"].isin(teams)]    # runs scored by the selected teams
    taken = innings[innings["bowling_team"].isin(teams)]     # wickets taken by the selected teams
    scope = "Runs scored and wickets taken by the selected teams."
else:
    scored = taken = innings
    scope = "Both innings of every match."
du.filter_caption(seasons, bundle, scope)

# --- KPI cards ---------------------------------------------------------------
du.kpi_cards([
    ("Matches played", len(matches), f"{int(matches['is_no_result'].sum())} with no result"),
    ("Runs scored", int(scored["runs"].sum()), "regular innings, extras included", "gold"),
    ("Wickets taken", int(taken["wickets"].sum()), "run outs included, retired hurt not", "cyan"),
    ("Seasons", matches["season"].nunique(), f"{min(matches['season'])} to {max(matches['season'])}", "green"),
])

# --- Per-season table ------------------------------------------------------------
per_season = matches.groupby("season").size().rename("matches").reset_index()
runs_s = scored.groupby("season")["runs"].sum().rename("runs").reset_index()
wkts_s = taken.groupby("season")["wickets"].sum().rename("wickets").reset_index()

# Averages use completed matches only: no-result innings are partial.
done_ids = set(matches.loc[~matches["is_no_result"], "match_id"])
done = scored[scored["match_id"].isin(done_ids)]
by_season = done.groupby("season")
denominator = by_season.size() if teams else by_season["match_id"].nunique()
avg_s = (by_season["runs"].sum() / denominator).rename("avg_runs_per_match").reset_index()
season_table = per_season.merge(runs_s, on="season", how="left").merge(wkts_s, on="season", how="left") \
                         .merge(avg_s, on="season", how="left")

st.markdown("### Season trends")
left, right = st.columns(2)
with left:
    du.plot(viz.line_chart(season_table, "season", "matches", "Matches per season",
                           "Season", "Number of matches"), key="ov_matches")
with right:
    du.plot(viz.bar_chart(season_table, "season", "runs", "Total runs per season",
                          "Season", "Runs scored"), key="ov_runs")
left, right = st.columns(2)
with left:
    du.plot(viz.bar_chart(season_table, "season", "wickets", "Total wickets per season",
                          "Season", "Wickets taken"), key="ov_wkts")
with right:
    label = "Average runs scored per match" if teams else "Average runs per match (both innings)"
    du.plot(viz.line_chart(season_table, "season", "avg_runs_per_match", label,
                           "Season", "Runs per match"), key="ov_avg")
du.note("Average runs per match uses matches with a result. No-result matches have partial "
        "innings and are left out of the averages (not of the totals).")
du.data_block(season_table, "season summary", "overview_season_summary.csv", "dl_overview")

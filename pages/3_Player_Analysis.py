"""Page 3 - Player Analysis: leaderboards, scatter, player card, caps, trends."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402
from src import visualizations as viz  # noqa: E402
from src.player_analysis import (orange_cap, player_profile, player_season_stats,  # noqa: E402
                                 purple_cap, top_run_scorers, top_wicket_takers)

bundle = du.get_data()
du.page_header("Player analysis", "Batting and bowling performances of individual players.")

seasons = du.active_seasons(bundle)
teams = du.sidebar_multiselect("Teams", bundle.teams, "player_teams",
                               help="Count only performances made while playing for these teams.")

bat_i, bowl_i = du.player_innings(bundle, seasons, teams)
if bat_i.empty and bowl_i.empty:
    st.info("No player data for the current filters. Widen the season or team selection.")
    st.stop()
bat = du.batting_table(seasons, teams)
bowl = du.bowling_table(seasons, teams)
du.filter_caption(seasons, bundle, ("Team filter: " + ", ".join(teams) + ".") if teams else
                  "Statistics exclude super overs.")

# default player = top run scorer under the current filters
default_player = bat.nlargest(1, "runs")["player"].iloc[0] if len(bat) else bundle.players[0]
player_options = sorted(set(bat["player"]) | set(bowl["player"]))
player = st.sidebar.selectbox("Player", player_options, key=du.wkey("player"),
                              index=player_options.index(default_player) if default_player in player_options else 0)

# --- Leaderboards ------------------------------------------------------------------------
left, right = st.columns(2)
with left:
    top_bat = top_run_scorers(bat, 10)
    du.plot(viz.hbar_chart(top_bat, "runs", "player", "Top 10 run scorers", "Total runs", "Player",
                           text="runs", hover={"innings": True, "average": ":.1f", "strike_rate": ":.1f"}),
            key="pl_top_runs")
with right:
    top_bowl = top_wicket_takers(bowl, 10)
    du.plot(viz.hbar_chart(top_bowl, "wickets", "player", "Top 10 wicket takers", "Wickets", "Player",
                           text="wickets", single_color=du.T["cyan"],
                           hover={"economy": ":.2f", "average": ":.1f", "best_bowling": True}),
            key="pl_top_wkts")
du.note("Wickets are those credited to the bowler. Run outs are not counted for the bowler. "
        "Ties in runs are ordered by strike rate; ties in wickets by economy.")
du.data_block(top_bat[["player", "matches", "innings", "runs", "average", "strike_rate", "sixes", "fours"]],
              "top run scorers", "top_run_scorers.csv", "dl_pl_runs")
du.data_block(top_bowl[["player", "matches", "overs", "runs_conceded", "wickets", "average", "economy",
                        "best_bowling"]], "top wicket takers", "top_wicket_takers.csv", "dl_pl_wkts")

# --- Strike rate vs average --------------------------------------------------------------------
st.markdown("### Strike rate vs batting average")
max_runs = int(max(bat["runs"].max(), 100)) if len(bat) else 100
min_runs = st.slider("Minimum runs scored", 0, min(max_runs, 3000), min(500, max_runs // 2), step=50,
                     key=du.wkey("min_runs"), help="Hide players with too few runs to judge fairly.")
pool = bat[(bat["runs"] >= min_runs)].dropna(subset=["average", "strike_rate"])
du.plot(viz.scatter_chart(pool, "average", "strike_rate", "Strike rate vs batting average",
                          "Batting average (runs per dismissal)", "Strike rate (runs per 100 balls)",
                          hover_name="player", size="runs",
                          hover={"runs": True, "innings": True, "average": ":.2f", "strike_rate": ":.2f"}),
        key="pl_scatter")
du.note("Batting average = runs / times dismissed, so players who were never dismissed have no average "
        "and are not plotted. Bubble size shows total runs.")
du.data_block(pool[["player", "runs", "innings", "average", "strike_rate"]], "scatter data",
              "strike_rate_vs_average.csv", "dl_pl_scatter")

# --- Individual player card --------------------------------------------------------------------------
st.markdown(f"### Player card: {player}")
profile = player_profile(bat_i, bowl_i, player)
if profile["matches"] == 0:
    st.info(f"{player} has no recorded batting or bowling in the current filters.")
else:
    f = du.format_value
    du.kpi_cards([
        ("Matches", profile["matches"], "batted or bowled"),
        ("Runs", f(profile["runs"], 0), f"{f(profile['innings'], 0)} innings", "gold"),
        ("Batting average", f(profile["average"]), "runs per dismissal", "gold"),
        ("Strike rate", f(profile["strike_rate"]), "runs per 100 balls", "gold"),
        ("Highest score", f(profile["highest_score"]), "* = not out", "gold"),
    ])
    st.write("")
    du.kpi_cards([
        ("Fours", f(profile["fours"], 0)), ("Sixes", f(profile["sixes"], 0)),
        ("Wickets", f(profile["wickets"], 0), f"best {f(profile['best_bowling'])}", "cyan"),
        ("Bowling economy", f(profile["economy"]), "runs per over", "cyan"),
        ("Bowling average", f(profile["bowling_average"]), "runs per wicket", "cyan"),
    ])
    st.caption("n/a means the player did not bat (or bowl) in the selection, which is different from zero.")

# --- Caps ---------------------------------------------------------------------------------------------------
st.markdown("### Orange Cap and Purple Cap winners")
season_bat = bundle.bat[bundle.bat["season"].isin(seasons)]
season_bowl = bundle.bowl[bundle.bowl["season"].isin(seasons)]
orange, purple = orange_cap(season_bat), purple_cap(season_bowl)
left, right = st.columns(2)
with left:
    orange["season_label"] = orange["season"].astype(str)
    fig = viz.bar_chart(orange, "season_label", "runs", "Orange Cap: most runs in a season", "Season",
                        "Runs", text="player", hover={"strike_rate": ":.1f", "innings": True, "season_label": False})
    fig.update_traces(marker_color=du.T["orange"], textangle=-90, textposition="inside")
    du.plot(fig, key="pl_orange")
with right:
    purple["season_label"] = purple["season"].astype(str)
    fig = viz.bar_chart(purple, "season_label", "wickets", "Purple Cap: most wickets in a season", "Season",
                        "Wickets", text="player", hover={"economy": ":.2f", "season_label": False})
    fig.update_traces(marker_color="#A78BFA", textangle=-90, textposition="inside")
    du.plot(fig, key="pl_purple")
du.note("Caps use the season filter but ignore the team filter. Orange Cap ties go to the higher "
        "strike rate; Purple Cap ties go to the better economy.")
du.data_block(orange[["season", "player", "runs", "innings", "strike_rate"]], "Orange Cap winners",
              "orange_cap_winners.csv", "dl_pl_orange")
du.data_block(purple[["season", "player", "wickets", "runs_conceded", "economy"]], "Purple Cap winners",
              "purple_cap_winners.csv", "dl_pl_purple")

# --- Performance over seasons ---------------------------------------------------------------------------------
st.markdown(f"### {player} across seasons")
by_season = player_season_stats(bat_i, bowl_i, player)
metrics = {"Runs": "runs", "Batting average": "average", "Strike rate": "strike_rate",
           "Wickets": "wickets", "Economy": "economy"}
available = {k: v for k, v in metrics.items() if v in by_season and by_season[v].notna().any()}
if not available:
    st.info(f"No season-wise data for {player} in the current filters.")
else:
    metric_label = st.selectbox("Metric", list(available), key=du.wkey("player_metric"))
    column = available[metric_label]
    du.plot(viz.line_chart(by_season.dropna(subset=[column]), "season", column,
                           f"{player}: {metric_label.lower()} per season", "Season", metric_label,
                           hover={"innings": True} if "innings" in by_season else None),
            key="pl_seasons")
    du.data_block(by_season, f"{player} by season", "player_by_season.csv", "dl_pl_seasons")

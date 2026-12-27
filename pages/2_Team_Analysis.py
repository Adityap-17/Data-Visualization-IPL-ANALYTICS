"""Page 2 - Team Analysis: win %, toss, home vs away, head-to-head, season trends."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402
from src import visualizations as viz  # noqa: E402
from src.calculations import team_summary  # noqa: E402
from src.team_analysis import (head_to_head, home_away_summary, team_season_table,  # noqa: E402
                               toss_by_team, toss_decision_impact, toss_overall)

bundle = du.get_data()
du.page_header("Team analysis", "How each franchise performed: wins, toss, home advantage and rivalries.")

seasons = du.active_seasons(bundle)
teams = du.sidebar_multiselect("Teams", bundle.teams, "team_teams",
                               help="Leave empty to include every team in the charts.")
st.sidebar.markdown("**Head-to-head**")
default_a = bundle.teams.index("Chennai Super Kings") if "Chennai Super Kings" in bundle.teams else 0
default_b = bundle.teams.index("Mumbai Indians") if "Mumbai Indians" in bundle.teams else 1
team_a = st.sidebar.selectbox("Team A", bundle.teams, index=default_a, key=du.wkey("team_a"))
team_b = st.sidebar.selectbox("Team B", bundle.teams, index=default_b, key=du.wkey("team_b"))

matches = du.filter_matches(bundle, seasons)
du.stop_if_empty(matches)
du.filter_caption(seasons, bundle, "Percentages exclude no-result matches.")


def pick(df: pd.DataFrame, column: str = "team") -> pd.DataFrame:
    """Apply the optional team filter to a per-team table."""
    return df[df[column].isin(teams)] if teams else df


# --- 1. Win percentage ----------------------------------------------------------
st.markdown("### Win percentage per team")
summary = pick(team_summary(matches))
summary = summary[summary["played"] > 0].sort_values("win_pct", ascending=False)
du.plot(viz.win_percentage_chart(summary), key="team_win_pct")
du.note("Hover a bar to see matches played. Teams with few matches (for example the short-lived "
        "franchises) can show extreme percentages that are less reliable.")
du.data_block(summary, "team records", "team_win_percentage.csv", "dl_team_win")

# --- 2. Toss ------------------------------------------------------------------------
st.markdown("### Toss winner vs match winner")
overall = toss_overall(matches)
du.kpi_cards([
    ("Matches with a winner", overall["matches"], "no-results excluded"),
    ("Toss winner also won", overall["toss_winner_won"], "matches", "gold"),
    ("Toss-to-match conversion", f"{overall['conversion_pct']:.1f}%", "50% would mean no advantage", "cyan"),
])
left, right = st.columns([3, 2])
with left:
    by_team = pick(toss_by_team(matches))
    du.plot(viz.toss_conversion_chart(by_team), key="team_toss_team")
with right:
    impact = toss_decision_impact(matches)
    impact["label"] = impact["toss_winner_win_pct"].round(1).astype(str) + "%"
    fig = viz.bar_chart(impact, "toss_decision", "toss_winner_win_pct", "Toss winner's win % by decision",
                        "Decision after winning the toss", "Matches won (%)", text="label",
                        hover={"matches": True, "toss_winner_won": True, "label": False})
    fig.add_hline(y=50, line_dash="dot", line_color="#9AA3CF")
    du.plot(fig, key="team_toss_decision")
du.data_block(by_team, "toss conversion by team", "toss_conversion.csv", "dl_team_toss")

# --- 3. Home vs away ----------------------------------------------------------------------
st.markdown("### Home vs away performance")
home_away = pick(home_away_summary(matches))
du.plot(viz.home_away_chart(home_away), key="team_home_away")
counts = matches["venue_type"].value_counts()
du.note("Method: a ground is a franchise's home ground in a season if it played at least "
        f"{du.cfg.HOME_VENUE_MIN_MATCHES} matches there that season (visitors play at a ground once or "
        "twice). Franchises that moved or split home games get several home grounds. Matches abroad "
        "(2009 in South Africa, part of 2014 in the UAE) are neutral. In the selected seasons: "
        f"{counts.get('Home/Away', 0)} matches classified home/away, {counts.get('Neutral', 0)} neutral, "
        f"{counts.get('Unclassified', 0)} unclassified (secondary or shared grounds) and left out.")
du.data_block(home_away, "home and away records", "home_away.csv", "dl_team_home")

# --- 4. Head to head --------------------------------------------------------------------------
st.markdown("### Head-to-head comparison")
if team_a == team_b:
    st.warning("Choose two different teams in the sidebar (Team A and Team B).")
else:
    h2h = head_to_head(matches, bundle.innings, team_a, team_b)
    if h2h["matches"] == 0:
        st.info(f"{team_a} and {team_b} did not play each other in the selected seasons.")
    else:
        du.kpi_cards([
            ("Matches played", h2h["matches"], f"{h2h['no_result']} with no result"),
            (f"{team_a} wins", h2h["wins"][team_a], "", "gold"),
            (f"{team_b} wins", h2h["wins"][team_b], "", "cyan"),
        ])
        scoring = h2h["scoring"].copy()
        left, right = st.columns(2)
        with left:
            scoring["label"] = scoring["win_pct"].round(1).astype(str) + "%"
            du.plot(viz.bar_chart(scoring, "team", "win_pct", "Head-to-head win percentage", "Team",
                                  "Win percentage (%)", color="team", text="label",
                                  hover={"wins": True, "label": False}), key="team_h2h_win")
        with right:
            du.plot(viz.bar_chart(scoring, "team", "average_score", "Average score in these matches",
                                  "Team", "Average runs per innings", color="team",
                                  hover={"highest_score": True, "total_runs": True, "innings": True}),
                    key="team_h2h_avg")
        du.plot(viz.bar_chart(h2h["season_wins"], "season", "wins", "Head-to-head wins by season",
                              "Season", "Wins", color="team", barmode="group"), key="team_h2h_season")
        table_cols = ["team", "wins", "win_pct", "total_runs", "average_score", "highest_score"]
        du.table(scoring[table_cols])
        du.data_block(h2h["match_table"][["match_id", "date", "season", "team1", "team2", "winner",
                                          "win_type", "win_margin", "venue"]],
                      "matches between the two teams", "head_to_head_matches.csv", "dl_team_h2h")

# --- 5. Seasons ------------------------------------------------------------------------------------
st.markdown("### Team performance across seasons")
season_table = pick(team_season_table(matches))
du.plot(viz.line_chart(season_table, "season", "won", "Wins per season", "Season", "Matches won",
                       color="team", height=460, hover={"played": True, "win_pct": ":.1f"}),
        key="team_season_wins")
du.note("A team that did not play in a season has no point for it. A point at 0 means it played and won nothing.")
du.data_block(season_table, "team results by season", "team_season_results.csv", "dl_team_season")

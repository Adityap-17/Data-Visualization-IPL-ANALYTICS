"""Page 4 - Match Insights: venues, phases, batting first vs chasing, records."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402
from src import visualizations as viz  # noqa: E402
from src.calculations import phase_summary  # noqa: E402
from src.match_analysis import (bat_first_by_season, bat_first_vs_chase, highest_team_scores,  # noqa: E402
                                pom_leaders, venue_scoring, winning_margins)

bundle = du.get_data()
du.page_header("Match insights", "Scoring conditions, match phases and what wins matches.")

seasons = du.active_seasons(bundle)
venues = du.sidebar_multiselect("Venues", bundle.venues, "match_venues",
                                help="Leave empty for all venues.")
teams = du.sidebar_multiselect("Teams", bundle.teams, "match_teams",
                               help="Matches involving these teams. Phase charts then show these teams batting.")
include_dl = st.sidebar.checkbox("Include rain-affected (Duckworth-Lewis) matches", value=True,
                                 key=du.wkey("include_dl"))

matches = du.filter_matches(bundle, seasons, teams, venues)
if not include_dl:
    matches = matches[~matches["is_dl_applied"]]
du.stop_if_empty(matches)
ids = set(matches["match_id"])
extra = f"{len(matches)} matches selected."
if include_dl:
    extra += f" {int(matches['is_dl_applied'].sum())} used Duckworth-Lewis."
du.filter_caption(seasons, bundle, extra)

# --- 1. Venue averages ------------------------------------------------------------------------
st.markdown("### Average first-innings score by venue")
min_matches = st.slider("Minimum matches at a venue", 1, 20, 3, key=du.wkey("min_venue_matches"))
venue_table = venue_scoring(matches, min_matches)
if venue_table.empty:
    st.info("No venue has that many completed matches in the current selection. Lower the minimum.")
else:
    du.plot(viz.venue_chart(venue_table), key="mi_venue")
    du.note("Completed matches only (normal results and ties). The label shows the average and the "
            "number of matches (n). Venues with few matches are noisy.")
    du.data_block(venue_table, "venue scoring", "venue_scoring.csv", "dl_mi_venue")

# --- 2. Phases -----------------------------------------------------------------------------------------
st.markdown("### Powerplay, middle and death overs")
deliveries = bundle.deliveries[bundle.deliveries["match_id"].isin(ids)]
if teams:
    deliveries = deliveries[deliveries["batting_team"].isin(teams)]
phases = phase_summary(deliveries)
metric_label = st.radio("Measure", ["Run rate", "Total runs", "Legal balls"], horizontal=True, key=du.wkey("phase_metric"))
metric = {"Run rate": "run_rate", "Total runs": "runs", "Legal balls": "legal_balls"}[metric_label]
du.plot(viz.phase_chart(phases, metric), key="mi_phase")
du.note("Powerplay = overs 1-6, middle = 7-15, death = 16-20. Run rate = runs / (legal balls / 6). "
        "Wides and no-balls add runs but not balls. Super overs are excluded."
        + (" Showing the selected teams batting." if teams else ""))
du.data_block(phases, "phase summary", "phase_summary.csv", "dl_mi_phase")

# --- 3. Batting first vs chasing -----------------------------------------------------------------------------
st.markdown("### Batting first vs chasing")
result = bat_first_vs_chase(matches)
if result["matches"] == 0:
    st.info("No matches decided in regular play in the current selection.")
else:
    left, right = st.columns([2, 3])
    with left:
        du.plot(viz.donut_chart(["Batting first won", "Chasing won"],
                                [result["bat_first_wins"], result["chase_wins"]],
                                "Share of wins"), key="mi_bat_chase")
    with right:
        trend = bat_first_by_season(matches).melt("season", ["bat_first_pct", "chase_pct"],
                                                  var_name="side", value_name="win_pct")
        trend["side"] = trend["side"].map({"bat_first_pct": "Batting first", "chase_pct": "Chasing"})
        du.plot(viz.line_chart(trend, "season", "win_pct", "Win percentage by season", "Season",
                               "Matches won (%)", color="side"), key="mi_bat_chase_trend")
    du.kpi_cards([
        ("Batting first wins", f"{result['bat_first_pct']:.1f}%", f"{result['bat_first_wins']} of {result['matches']}"),
        ("Chasing wins", f"{result['chase_pct']:.1f}%", f"{result['chase_wins']} of {result['matches']}", "cyan"),
    ])
    du.note(f"Only matches decided in regular play are counted. {result['excluded_ties']} tied matches "
            f"(settled by a super over) and {result['excluded_no_result']} no-result matches are excluded "
            "from the denominator, because the first-innings/second-innings contest did not decide them.")

# --- 4. Player of the match ------------------------------------------------------------------------------------------
st.markdown("### Player of the match leaders")
pom = pom_leaders(matches, 10)
du.plot(viz.hbar_chart(pom, "awards", "player", "Most Player of the Match awards (top 10)",
                       "Awards", "Player", text="awards"), key="mi_pom")
du.data_block(pom, "player of the match leaders", "player_of_match_leaders.csv", "dl_mi_pom")

# --- 5. Highest team scores -------------------------------------------------------------------------------------------------
st.markdown("### Highest team scores")
inn = du.filter_innings(bundle, ids)
if teams:
    inn = inn[inn["batting_team"].isin(teams)]
top_scores = highest_team_scores(inn, matches, 10)
chart_df = top_scores.assign(label=lambda d: d["batting_team"] + " v " + d["bowling_team"] + " (" + d["season"].astype(str) + ")")
fig = viz.hbar_chart(chart_df, "runs", "label", "Top 10 team innings", "Runs", "Innings", text="runs",
                     color="batting_team", hover={"wickets": True, "venue": True, "result": True, "label": False})
du.plot(fig, key="mi_scores")
du.data_block(top_scores, "highest team scores", "highest_team_scores.csv", "dl_mi_scores")

# --- 6. Winning margins -----------------------------------------------------------------------------------------------------------
st.markdown("### Winning margins")
margins = winning_margins(matches, include_dl)
left, right = st.columns(2)
with left:
    du.plot(viz.histogram_chart(margins["runs"]["win_margin"], "Wins by runs (batting first)",
                                "Winning margin (runs)", 20), key="mi_margin_runs")
with right:
    du.plot(viz.histogram_chart(margins["wickets"]["win_margin"], "Wins by wickets (chasing)",
                                "Wickets remaining at the finish", 10), key="mi_margin_wkts")
du.kpi_cards([
    ("Wins by runs", len(margins["runs"]), f"median margin {margins['runs']['win_margin'].median():.0f} runs"
     if len(margins["runs"]) else "none"),
    ("Wins by wickets", len(margins["wickets"]), f"median {margins['wickets']['win_margin'].median():.0f} wickets left"
     if len(margins["wickets"]) else "none", "cyan"),
])
du.note("Ties and no-result matches have no winning margin, so they are not in these charts. "
        "Duckworth-Lewis margins are not directly comparable; untick the sidebar box to remove them.")
cols = ["match_id", "season", "winner", "loser", "win_type", "win_margin", "is_dl_applied", "venue"]
du.data_block(matches[matches["result"] == "normal"][cols], "match results", "match_results.csv", "dl_mi_margins")

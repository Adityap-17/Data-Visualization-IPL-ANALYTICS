"""Page 5 - Advanced Insights: records and deeper breakdowns."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402
from src import visualizations as viz  # noqa: E402
from src.calculations import safe_div, team_summary  # noqa: E402
from src.match_analysis import (best_bowling_figures, chasing_teams, completed,  # noqa: E402
                                highest_chases, highest_individual_scores, venue_scoring)
from src.team_analysis import team_season_table, toss_decision_impact, toss_overall

bundle = du.get_data()
du.page_header("Advanced insights", "Records, chasing, toss, venues and season-by-season comparisons.")

seasons = du.active_seasons(bundle)
matches = du.filter_matches(bundle, seasons)
du.stop_if_empty(matches)
bat_i, bowl_i = du.player_innings(bundle, seasons)
du.filter_caption(seasons, bundle)

tabs = st.tabs(["Successful teams", "Batting records", "Bowling records", "Chasing", "Toss", "Venues", "Seasons"])

with tabs[0]:
    summary = team_summary(matches)
    summary = summary[summary["played"] > 0].sort_values("won", ascending=False)
    du.plot(viz.hbar_chart(summary, "won", "team", "Most successful teams: matches won", "Matches won",
                           "Team", color="team", text="won",
                           hover={"played": True, "win_pct": ":.1f", "team": False}), key="adv_teams")
    du.note("Tied matches settled by a super over count as a win for the super-over winner.")
    du.data_block(summary, "team records", "successful_teams.csv", "dl_adv_teams")

with tabs[1]:
    scores = highest_individual_scores(bat_i, matches, 10)
    scores["label"] = scores["player"] + " " + scores["score"]
    du.plot(viz.hbar_chart(scores.assign(runs=scores["score"].str.rstrip("*").astype(int)), "runs", "label",
                           "Highest individual scores (* = not out)", "Runs", "Innings", text="score",
                           hover={"balls": True, "fours": True, "sixes": True, "venue": True, "label": False}),
            key="adv_hs")
    du.data_block(scores.drop(columns="label"), "highest individual scores", "highest_scores.csv", "dl_adv_hs")
    bat = du.batting_table(seasons)
    left, right = st.columns(2)
    with left:
        sixes = bat.nlargest(10, "sixes")
        du.plot(viz.hbar_chart(sixes, "sixes", "player", "Most sixes", "Sixes", "Player", text="sixes",
                               hover={"runs": True, "innings": True}), key="adv_sixes")
    with right:
        fours = bat.nlargest(10, "fours")
        du.plot(viz.hbar_chart(fours, "fours", "player", "Most fours", "Fours", "Player", text="fours",
                               single_color=du.T["cyan"], hover={"runs": True, "innings": True}), key="adv_fours")
    du.note("A four or six is counted when the batter's runs on the ball equal 4 or 6. The data does not "
            "separate boundaries from four or six runs run, so counts may be very slightly high.")

with tabs[2]:
    best = best_bowling_figures(bowl_i, matches, 10)
    best["wickets"] = best["figures"].str.split("/").str[0].astype(int)
    best["label"] = best["player"] + " " + best["figures"]
    du.plot(viz.hbar_chart(best, "wickets", "label", "Best bowling performances in an innings", "Wickets",
                           "Bowler and figures (wickets/runs)", text="figures", single_color=du.T["cyan"],
                           hover={"team": True, "season": True, "label": False}), key="adv_best_bowling")
    du.data_block(best.drop(columns=["label", "wickets"]), "best bowling", "best_bowling.csv", "dl_adv_bowl")

with tabs[3]:
    chase = chasing_teams(matches)
    chase["label"] = chase["chase_win_pct"].round(1).astype(str) + "%"
    du.plot(viz.hbar_chart(chase, "chase_win_pct", "team", "Most successful chasing teams",
                           "Chases won (%)", "Team", color="team", text="label",
                           hover={"chases": True, "chase_wins": True, "label": False, "team": False}),
            key="adv_chase")
    du.note("Chasing success counts matches decided in regular play where the team batted second.")
    top_chases = highest_chases(matches, 10)
    st.markdown("#### Highest successful run chases")
    du.table(top_chases.assign(date=top_chases["date"].dt.strftime("%Y-%m-%d")))
    du.data_block(chase, "chasing records", "chasing_teams.csv", "dl_adv_chase")

with tabs[4]:
    overall = toss_overall(matches)
    impact = toss_decision_impact(matches)
    du.kpi_cards([("Toss winners who won", f"{overall['conversion_pct']:.1f}%",
                   f"{overall['toss_winner_won']} of {overall['matches']} matches")] +
                 [(row["toss_decision"], f"{row['toss_winner_win_pct']:.1f}%",
                   f"{row['toss_winner_won']} of {row['matches']} wins", "cyan" if i else "gold")
                  for i, row in impact.reset_index(drop=True).iterrows()])
    impact["label"] = impact["toss_winner_win_pct"].round(1).astype(str) + "%"
    fig = viz.bar_chart(impact, "toss_decision", "toss_winner_win_pct", "Does the toss decision matter?",
                        "Decision after winning the toss", "Toss winner's win percentage", text="label")
    fig.add_hline(y=50, line_dash="dot", line_color="#9AA3CF")
    du.plot(fig, key="adv_toss")
    du.note("These are descriptive percentages. See the statistical notebook for whether the gap is larger than chance.")

with tabs[5]:
    min_m = st.slider("Minimum matches at a venue", 1, 20, 5, key=du.wkey("adv_venue_min"))
    venues = venue_scoring(matches, min_m)
    inn = bundle.innings.merge(completed(matches)[["match_id", "venue"]], on="match_id")
    wk = inn.groupby("venue").agg(avg_wickets_per_innings=("wickets", "mean"),
                                  total_runs=("runs", "sum"), balls=("legal_balls", "sum")).reset_index()
    wk["run_rate"] = safe_div(wk["total_runs"], wk["balls"] / 6)
    venues = venues.merge(wk[["venue", "avg_wickets_per_innings", "run_rate"]], on="venue", how="left")
    if venues.empty:
        st.info("No venue has that many completed matches. Lower the minimum.")
    else:
        du.plot(viz.scatter_chart(venues, "avg_first_innings", "bat_first_win_pct",
                                  "Venue scoring vs advantage of batting first",
                                  "Average first-innings score", "Batting-first win percentage (%)",
                                  hover_name="venue", size="matches",
                                  hover={"matches": True, "run_rate": ":.2f", "avg_wickets_per_innings": ":.1f"}),
                key="adv_venue")
        du.note("Bubble size = matches played. Batting-first win percentage uses matches decided in regular play.")
        du.data_block(venues, "venue batting and bowling trends", "venue_trends.csv", "dl_adv_venue")

with tabs[6]:
    st.markdown("#### Win percentage by team and season")
    table = team_season_table(matches)
    table = table[table["played"] > 0]
    matrix = table.pivot(index="team", columns="season", values="win_pct")
    matrix = matrix.loc[matrix.mean(axis=1).sort_values(ascending=False).index]
    du.plot(viz.heatmap_chart(matrix, "Season-wise team performance", "Season", "Team"), key="adv_heatmap")
    du.note("Blank cells mean the team did not play that season. A cell at 0 means it played and won nothing.")
    du.data_block(table, "team results by season", "team_season_comparison.csv", "dl_adv_season")

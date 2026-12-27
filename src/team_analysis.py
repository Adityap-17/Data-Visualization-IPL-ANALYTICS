"""Team-level analysis: toss, home/away, head-to-head and season trends.

Functions take the *enriched* matches table (``enrich_matches``) and return
DataFrames or plain dicts; they never plot.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .calculations import safe_div, team_long, team_summary


def decided_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Matches that produced a winner (normal results and super-over ties)."""
    return matches[matches["winner"].notna()]


def toss_overall(matches: pd.DataFrame) -> dict:
    """How often the toss winner also won the match."""
    d = decided_matches(matches)
    n = len(d)
    won = int(d["toss_winner_won_match"].astype(bool).sum()) if n else 0
    return {"matches": n, "toss_winner_won": won, "conversion_pct": safe_div(won, n) * 100}


def toss_by_team(matches: pd.DataFrame) -> pd.DataFrame:
    """Per team: tosses won and how many of those matches the team went on to win."""
    long = team_long(decided_matches(matches))
    won_toss = long[long["toss_winner"] == long["team"]]
    out = (won_toss.groupby("team")
           .agg(tosses_won=("match_id", "size"), won_after_toss=("won", "sum"))
           .reset_index())
    out["conversion_pct"] = safe_div(out["won_after_toss"], out["tosses_won"]) * 100
    return out.sort_values("conversion_pct", ascending=False).reset_index(drop=True)


def toss_decision_impact(matches: pd.DataFrame) -> pd.DataFrame:
    """Win % of the toss winner depending on choosing to bat or field."""
    d = decided_matches(matches)
    out = (d.groupby("toss_decision")
           .agg(matches=("match_id", "size"),
                toss_winner_won=("toss_winner_won_match", lambda s: int(s.astype(bool).sum())))
           .reset_index())
    out["toss_winner_win_pct"] = safe_div(out["toss_winner_won"], out["matches"]) * 100
    out["toss_decision"] = out["toss_decision"].map({"bat": "Chose to bat", "field": "Chose to field"})
    return out


def home_away_summary(matches: pd.DataFrame) -> pd.DataFrame:
    """Win % at home vs away. Only matches whose host could be identified count.

    Neutral (overseas) and unclassified matches are excluded; see
    ``feature_engineering.add_host_info`` for the method.
    """
    d = matches[(matches["venue_type"] == "Home/Away") & matches["winner"].notna()]
    long = team_long(d)
    long["location"] = np.where(long["team"] == long["host_team"], "Home", "Away")
    out = (long.groupby(["team", "location"])
           .agg(played=("match_id", "size"), won=("won", "sum")).reset_index())
    out["win_pct"] = safe_div(out["won"], out["played"]) * 100
    return out


def team_season_table(matches: pd.DataFrame) -> pd.DataFrame:
    """Wins, matches with a result and win % per team and season."""
    return team_summary(matches, by=["season"])


def head_to_head(matches: pd.DataFrame, innings: pd.DataFrame, team_a: str, team_b: str) -> dict:
    """All-time record and scoring between two teams.

    Scoring figures use only matches that had a result, so rain-affected
    no-result innings do not distort the averages.
    """
    pair = matches[((matches["team1"] == team_a) & (matches["team2"] == team_b)) |
                   ((matches["team1"] == team_b) & (matches["team2"] == team_a))]
    pair = pair.sort_values(["date", "match_id"])
    decided = decided_matches(pair)
    wins = {t: int((decided["winner"] == t).sum()) for t in (team_a, team_b)}
    played = len(decided)

    sc = innings[innings["match_id"].isin(decided["match_id"]) &
                 innings["batting_team"].isin([team_a, team_b])]
    scoring = (sc.groupby("batting_team")["runs"]
               .agg(total_runs="sum", average_score="mean", highest_score="max", innings="size")
               .reindex([team_a, team_b]).reset_index()
               .rename(columns={"batting_team": "team"}))
    scoring["wins"] = scoring["team"].map(wins)
    scoring["win_pct"] = safe_div(scoring["wins"], played) * 100

    by_season = (decided.groupby(["season", "winner"]).size().unstack(fill_value=0)
                 .reindex(columns=[team_a, team_b], fill_value=0)
                 .reindex(sorted(pair["season"].unique()), fill_value=0))
    by_season = by_season.reset_index().melt("season", var_name="team", value_name="wins")
    return {"matches": len(pair), "no_result": int(pair["is_no_result"].sum()),
            "played": played, "wins": wins, "scoring": scoring,
            "season_wins": by_season, "match_table": pair}

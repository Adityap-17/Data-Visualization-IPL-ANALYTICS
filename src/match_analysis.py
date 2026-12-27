"""Match-level analysis: venues, phases, batting first vs chasing, records."""
from __future__ import annotations

import pandas as pd

from .calculations import safe_div


def completed(matches: pd.DataFrame) -> pd.DataFrame:
    """Matches with two (near) complete innings: normal results and ties."""
    return matches[matches["result"].isin(["normal", "tie"])]


def venue_scoring(matches: pd.DataFrame, min_matches: int = 1) -> pd.DataFrame:
    """Per-venue scoring conditions. Uses completed matches only."""
    c = completed(matches)
    decided = c[c["result"] == "normal"]
    g = (c.groupby("venue")
         .agg(matches=("match_id", "size"),
              avg_first_innings=("first_innings_score", "mean"),
              avg_second_innings=("second_innings_score", "mean"),
              avg_match_runs=("match_runs", "mean"),
              highest_first_innings=("first_innings_score", "max"))
         .reset_index())
    bf = (decided.groupby("venue")["batted_first_won"]
          .agg(decided_matches="size", bat_first_wins=lambda s: int(s.astype(bool).sum()))
          .reset_index())
    out = g.merge(bf, on="venue", how="left")
    out["bat_first_win_pct"] = safe_div(out["bat_first_wins"], out["decided_matches"]) * 100
    out = out[out["matches"] >= min_matches]
    return out.sort_values("avg_first_innings", ascending=False).reset_index(drop=True)


def bat_first_vs_chase(matches: pd.DataFrame) -> dict:
    """Share of matches won by the team batting first vs chasing.

    Denominator: matches decided in regular play. Ties settled by super over and
    no-result matches are excluded because the result was not decided by the
    first-innings/second-innings contest alone.
    """
    d = matches[matches["result"] == "normal"]
    n = len(d)
    bf = int(d["batted_first_won"].astype(bool).sum()) if n else 0
    return {"matches": n, "bat_first_wins": bf, "chase_wins": n - bf,
            "bat_first_pct": safe_div(bf, n) * 100, "chase_pct": safe_div(n - bf, n) * 100,
            "excluded_ties": int(matches["is_tie"].sum()),
            "excluded_no_result": int(matches["is_no_result"].sum())}


def bat_first_by_season(matches: pd.DataFrame) -> pd.DataFrame:
    d = matches[matches["result"] == "normal"]
    out = (d.groupby("season")["batted_first_won"]
           .agg(matches="size", bat_first_wins=lambda s: int(s.astype(bool).sum()))
           .reset_index())
    out["bat_first_pct"] = safe_div(out["bat_first_wins"], out["matches"]) * 100
    out["chase_pct"] = 100 - out["bat_first_pct"]
    return out


def pom_leaders(matches: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    s = matches["player_of_match"].dropna().value_counts().head(n)
    return s.rename_axis("player").reset_index(name="awards")


def highest_team_scores(innings: pd.DataFrame, matches: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Top team innings totals with match context."""
    ctx = matches[["match_id", "date", "venue", "winner"]]
    out = innings.merge(ctx, on="match_id").nlargest(n, "runs")
    out["result"] = (out["winner"] == out["batting_team"]).map({True: "Won", False: "Lost"})
    out.loc[out["winner"].isna(), "result"] = "No result"
    return out[["batting_team", "runs", "wickets", "bowling_team", "venue", "date", "season",
                "result"]].reset_index(drop=True)


def winning_margins(matches: pd.DataFrame, include_dl: bool = True) -> dict:
    """Win margins in normal results, split by runs and wickets.

    Duckworth-Lewis matches are optional because their margins are not
    comparable with ordinary matches.
    """
    d = matches[matches["result"] == "normal"]
    if not include_dl:
        d = d[~d["is_dl_applied"]]
    return {"runs": d[d["win_type"] == "runs"], "wickets": d[d["win_type"] == "wickets"]}


def highest_chases(matches: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Biggest totals successfully chased (decided in regular play)."""
    d = matches[(matches["result"] == "normal") & matches["chasing_won"].astype("boolean").fillna(False)]
    out = d.nlargest(n, "second_innings_score")
    return out[["second_innings_team", "second_innings_score", "first_innings_team",
                "first_innings_score", "venue", "date", "season"]].reset_index(drop=True)


def chasing_teams(matches: pd.DataFrame) -> pd.DataFrame:
    """Per team: matches chasing (decided in regular play), wins and success %."""
    d = matches[matches["result"] == "normal"]
    out = (d.groupby("second_innings_team")["chasing_won"]
           .agg(chases="size", chase_wins=lambda s: int(s.astype(bool).sum()))
           .reset_index().rename(columns={"second_innings_team": "team"}))
    out["chase_win_pct"] = safe_div(out["chase_wins"], out["chases"]) * 100
    return out.sort_values("chase_win_pct", ascending=False).reset_index(drop=True)


def best_bowling_figures(bw: pd.DataFrame, matches: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Best bowling innings: most wickets, then fewest runs."""
    ctx = matches[["match_id", "date"]]
    out = (bw.merge(ctx, on="match_id")
           .sort_values(["wickets", "runs"], ascending=[False, True]).head(n))
    out["figures"] = out["wickets"].astype(str) + "/" + out["runs"].astype(str)
    return out[["player", "figures", "team", "date", "season"]].reset_index(drop=True)


def highest_individual_scores(bi: pd.DataFrame, matches: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    ctx = matches[["match_id", "date", "venue"]]
    out = bi.merge(ctx, on="match_id").nlargest(n, ["runs"])
    out["score"] = out["runs"].astype(str) + (~out["dismissed"]).map({True: "*", False: ""})
    return out[["player", "score", "balls", "fours", "sixes", "team", "venue", "date"]].reset_index(drop=True)

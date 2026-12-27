"""Player-level analysis built on the batting/bowling innings tables."""
from __future__ import annotations

import pandas as pd

from .calculations import batting_summary, bowling_summary, economy_rate, safe_div


def top_run_scorers(bs: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return bs.nlargest(n, ["runs", "strike_rate"]).reset_index(drop=True)


def top_wicket_takers(ws: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    # Most wickets; ties broken by the better (lower) economy.
    return ws.sort_values(["wickets", "economy"], ascending=[False, True]).head(n).reset_index(drop=True)


def orange_cap(bi: pd.DataFrame) -> pd.DataFrame:
    """Highest run scorer of each season (ties: higher strike rate wins)."""
    s = (bi.groupby(["season", "player"])
         .agg(runs=("runs", "sum"), balls=("balls", "sum"), innings=("match_id", "size"))
         .reset_index())
    s["strike_rate"] = safe_div(s["runs"], s["balls"]) * 100
    s = s.sort_values(["season", "runs", "strike_rate"], ascending=[True, False, False])
    return s.drop_duplicates("season").reset_index(drop=True)


def purple_cap(bw: pd.DataFrame) -> pd.DataFrame:
    """Highest wicket taker of each season (ties: better economy wins)."""
    s = (bw.groupby(["season", "player"])
         .agg(wickets=("wickets", "sum"), runs_conceded=("runs", "sum"),
              legal_balls=("legal_balls", "sum"))
         .reset_index())
    s["economy"] = economy_rate(s["runs_conceded"], s["legal_balls"])
    s = s.sort_values(["season", "wickets", "economy"], ascending=[True, False, True])
    return s.drop_duplicates("season").reset_index(drop=True)


def player_season_stats(bi: pd.DataFrame, bw: pd.DataFrame, player: str) -> pd.DataFrame:
    """One row per season for a player: batting and bowling figures side by side."""
    bat = batting_summary_by_season(bi[bi["player"] == player])
    bowl = bowling_summary_by_season(bw[bw["player"] == player])
    return bat.merge(bowl, on="season", how="outer").sort_values("season").reset_index(drop=True)


def batting_summary_by_season(bi: pd.DataFrame) -> pd.DataFrame:
    if bi.empty:
        return pd.DataFrame(columns=["season", "runs", "innings", "average", "strike_rate"])
    s = (bi.groupby("season")
         .agg(runs=("runs", "sum"), innings=("match_id", "size"), balls=("balls", "sum"),
              dismissals=("dismissed", "sum"))
         .reset_index())
    s["average"] = safe_div(s["runs"], s["dismissals"])
    s["strike_rate"] = safe_div(s["runs"], s["balls"]) * 100
    return s[["season", "runs", "innings", "average", "strike_rate"]]


def bowling_summary_by_season(bw: pd.DataFrame) -> pd.DataFrame:
    if bw.empty:
        return pd.DataFrame(columns=["season", "wickets", "economy"])
    s = (bw.groupby("season")
         .agg(wickets=("wickets", "sum"), runs_conceded=("runs", "sum"),
              legal_balls=("legal_balls", "sum"))
         .reset_index())
    s["economy"] = economy_rate(s["runs_conceded"], s["legal_balls"])
    return s[["season", "wickets", "economy"]]


def player_profile(bi: pd.DataFrame, bw: pd.DataFrame, player: str) -> dict:
    """Headline numbers for the individual-player card. Missing values stay None.

    `matches` = matches in which the player batted (incl. non-striker) or bowled;
    the data has no playing XI, so players who only fielded are not counted.
    """
    bat_p, bowl_p = bi[bi["player"] == player], bw[bw["player"] == player]
    bs, ws = batting_summary(bat_p), bowling_summary(bowl_p)
    b = bs.iloc[0] if len(bs) else None
    w = ws.iloc[0] if len(ws) else None

    def val(row, col):
        if row is None:
            return None
        v = row[col]
        return None if pd.isna(v) else v

    return {
        "matches": len(set(bat_p["match_id"]) | set(bowl_p["match_id"])),
        "runs": val(b, "runs"), "innings": val(b, "innings"), "average": val(b, "average"),
        "strike_rate": val(b, "strike_rate"), "fours": val(b, "fours"), "sixes": val(b, "sixes"),
        "highest_score": val(b, "highest_score_label"), "fifties": val(b, "fifties"),
        "hundreds": val(b, "hundreds"),
        "wickets": val(w, "wickets"), "economy": val(w, "economy"),
        "bowling_average": val(w, "average"), "best_bowling": val(w, "best_bowling"),
        "overs": val(w, "overs"),
    }

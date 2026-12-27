"""Match-level features and home-venue identification.

All functions return new DataFrames and never modify their inputs.
Super overs are excluded from every innings-level figure.
"""
from __future__ import annotations

import pandas as pd

from . import config as cfg


def regular_deliveries(deliveries: pd.DataFrame) -> pd.DataFrame:
    """Deliveries of the two normal innings (super overs removed)."""
    return deliveries.loc[~deliveries["is_super_over"]]


def innings_summary(deliveries: pd.DataFrame) -> pd.DataFrame:
    """One row per regular innings: team, runs, wickets, legal balls.

    `wickets` counts every batter dismissal except retired hurt (i.e. wickets
    that fell), not only those credited to the bowler.
    """
    reg = regular_deliveries(deliveries)
    out = (reg.groupby(["match_id", "inning"], sort=True)
           .agg(season=("season", "first"),
                batting_team=("batting_team", "first"),
                bowling_team=("bowling_team", "first"),
                runs=("total_runs", "sum"),
                wickets=("is_batter_out", "sum"),
                legal_balls=("is_legal_delivery", "sum"),
                fours=("batsman_runs", lambda s: int((s == 4).sum())),
                sixes=("batsman_runs", lambda s: int((s == 6).sum())))
           .reset_index())
    out["wickets"] = out["wickets"].astype(int)
    out["legal_balls"] = out["legal_balls"].astype(int)
    return out


def build_match_features(matches: pd.DataFrame, deliveries: pd.DataFrame) -> pd.DataFrame:
    """Add innings scores and batting-first / chasing outcome columns to matches."""
    inn = innings_summary(deliveries)
    first = inn[inn["inning"] == 1].set_index("match_id")
    second = inn[inn["inning"] == 2].set_index("match_id")

    f = matches.copy()
    f["first_innings_team"] = f["match_id"].map(first["batting_team"])
    f["second_innings_team"] = f["match_id"].map(second["batting_team"])
    f["first_innings_score"] = f["match_id"].map(first["runs"])
    f["second_innings_score"] = f["match_id"].map(second["runs"])
    f["first_innings_wickets"] = f["match_id"].map(first["wickets"])
    f["second_innings_wickets"] = f["match_id"].map(second["wickets"])
    f["match_runs"] = f["first_innings_score"].add(f["second_innings_score"])

    # Batting-first vs chasing is only defined for matches decided in regular
    # play. Ties (decided by a super over) and no-results are left missing.
    decided = f["result"].eq("normal")
    f["batted_first_won"] = ((f["winner"] == f["first_innings_team"])
                             .astype("boolean").where(decided))
    f["chasing_won"] = (~f["batted_first_won"].astype("boolean")).where(decided)
    return f


def identify_home_venues(matches: pd.DataFrame,
                         min_matches: int = cfg.HOME_VENUE_MIN_MATCHES) -> pd.DataFrame:
    """Home grounds per franchise and season (data-driven).

    A venue is a team's home ground in a season when the team played at least
    `min_matches` matches there. Matches played outside India are excluded:
    2009 (South Africa) and part of 2014 (UAE) were effectively neutral.
    Franchises that moved or split their home games (e.g. Mumbai Indians at
    Wankhede and DY Patil) therefore get several home venues in that season.
    """
    in_india = matches.loc[~matches["city"].isin(cfg.OVERSEAS_CITIES)]
    long = pd.concat([
        in_india[["season", "venue", "team1"]].rename(columns={"team1": "team"}),
        in_india[["season", "venue", "team2"]].rename(columns={"team2": "team"}),
    ])
    counts = long.groupby(["team", "season", "venue"]).size().reset_index(name="matches_at_venue")
    return counts[counts["matches_at_venue"] >= min_matches].reset_index(drop=True)


def add_host_info(matches: pd.DataFrame, home_venues: pd.DataFrame) -> pd.DataFrame:
    """Add `host_team` and `venue_type` to the matches table.

    venue_type is one of:
      * "Home/Away"      - exactly one of the two teams has the venue as home ground
      * "Neutral"        - played outside India (2009 South Africa, 2014 UAE)
      * "Unclassified"   - neither or both teams qualify as home (e.g. a one-off
                           ground, or a ground shared by two franchises)
    """
    homes = set(map(tuple, home_venues[["team", "season", "venue"]].values.tolist()))
    t1 = [(t, s, v) in homes for t, s, v in zip(matches["team1"], matches["season"], matches["venue"])]
    t2 = [(t, s, v) in homes for t, s, v in zip(matches["team2"], matches["season"], matches["venue"])]
    t1, t2 = pd.Series(t1, index=matches.index), pd.Series(t2, index=matches.index)
    overseas = matches["city"].isin(cfg.OVERSEAS_CITIES)

    out = matches.copy()
    out["host_team"] = pd.Series(pd.NA, index=out.index, dtype="object")
    out.loc[t1 & ~t2 & ~overseas, "host_team"] = out["team1"]
    out.loc[t2 & ~t1 & ~overseas, "host_team"] = out["team2"]
    out["venue_type"] = "Unclassified"
    out.loc[out["host_team"].notna(), "venue_type"] = "Home/Away"
    out.loc[overseas, "venue_type"] = "Neutral"
    return out


def enrich_matches(matches: pd.DataFrame, deliveries: pd.DataFrame) -> pd.DataFrame:
    """Matches with innings features and host information (used by the dashboard)."""
    feats = build_match_features(matches, deliveries)
    return add_host_info(feats, identify_home_venues(matches))

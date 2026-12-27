"""Cricket-specific calculations. Pure functions: no plotting, no Streamlit.

Inputs are the *regular-innings* deliveries (super overs already removed, see
``feature_engineering.regular_deliveries``) produced by the cleaning pipeline.

Formulas (all documented in README and the About page)
-----------------------------------------------------
batting average = runs / times dismissed          (missing when never dismissed)
strike rate     = runs / balls faced * 100
economy         = runs conceded / (legal balls / 6)
bowling average = runs conceded / wickets credited to the bowler
bowling s/r     = legal balls / wickets credited to the bowler
win %           = wins / matches with a result * 100   (no-results excluded)
run rate        = runs / (legal balls / 6)

A value that cannot be computed (division by zero) is returned as NaN, never 0,
so "unavailable" is never confused with "zero".
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as cfg

BALLS_PER_OVER = cfg.BALLS_PER_OVER


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def safe_div(numerator, denominator):
    """Division that returns NaN (never inf, never an error) when the divisor is 0."""
    num = pd.to_numeric(numerator, errors="coerce")
    den = pd.to_numeric(denominator, errors="coerce")
    if isinstance(num, (pd.Series, pd.DataFrame)) or isinstance(den, (pd.Series, pd.DataFrame)):
        with np.errstate(divide="ignore", invalid="ignore"):
            out = num / den
        return out.replace([np.inf, -np.inf], np.nan)
    return np.nan if (den == 0 or pd.isna(den)) else num / den


def overs_label(legal_balls) -> str | pd.Series:
    """Cricket notation for overs: 25 legal balls -> '4.1'."""
    if isinstance(legal_balls, pd.Series):
        return (legal_balls // BALLS_PER_OVER).astype(int).astype(str) + "." + \
               (legal_balls % BALLS_PER_OVER).astype(int).astype(str)
    return f"{int(legal_balls) // BALLS_PER_OVER}.{int(legal_balls) % BALLS_PER_OVER}"


def economy_rate(runs_conceded, legal_balls):
    return safe_div(runs_conceded, safe_div(legal_balls, BALLS_PER_OVER))


# --------------------------------------------------------------------------- #
# Batting
# --------------------------------------------------------------------------- #
def batting_innings(reg: pd.DataFrame) -> pd.DataFrame:
    """One row per (match, innings, player) who came to the crease.

    A batter "batted" if they faced a ball, were at the non-striker's end, or
    were dismissed. This captures not-out non-strikers who never faced a ball.
    """
    key = ["match_id", "inning", "batter"]
    flagged = reg.assign(_four=reg["batsman_runs"].eq(4), _six=reg["batsman_runs"].eq(6))
    bat = (flagged.groupby(key, sort=False)
           .agg(season=("season", "first"), team=("batting_team", "first"),
                runs=("batsman_runs", "sum"), balls=("batter_faced", "sum"),
                fours=("_four", "sum"), sixes=("_six", "sum"))
           .reset_index().rename(columns={"batter": "player"}))

    cols = ["match_id", "inning", "season", "batting_team"]
    non_strikers = (reg[cols + ["non_striker"]]
                    .drop_duplicates(["match_id", "inning", "non_striker"])
                    .rename(columns={"non_striker": "player", "batting_team": "team"}))
    out_rows = reg.loc[reg["is_batter_out"], cols + ["player_dismissed"]]
    dismissed = (out_rows.drop_duplicates(["match_id", "inning", "player_dismissed"])
                 .rename(columns={"player_dismissed": "player", "batting_team": "team"}))

    present = pd.concat([bat[["match_id", "inning", "player", "season", "team"]],
                         non_strikers, dismissed], ignore_index=True)
    present = present.drop_duplicates(["match_id", "inning", "player"], keep="first")
    out = present.merge(bat[["match_id", "inning", "player", "runs", "balls", "fours", "sixes"]],
                        on=["match_id", "inning", "player"], how="left")
    for col in ("runs", "balls", "fours", "sixes"):
        out[col] = out[col].fillna(0).astype(int)
    out_keys = set(zip(dismissed["match_id"], dismissed["inning"], dismissed["player"]))
    out["dismissed"] = [(m, i, p) in out_keys
                        for m, i, p in zip(out["match_id"], out["inning"], out["player"])]
    return out


def batting_summary(bi: pd.DataFrame) -> pd.DataFrame:
    """Career-style batting table (one row per player) from batting_innings."""
    if bi.empty:
        return pd.DataFrame(columns=[
            "player", "matches", "innings", "runs", "balls_faced", "dismissals", "not_outs",
            "average", "strike_rate", "fours", "sixes", "highest_score", "highest_score_label",
            "fifties", "hundreds"])
    tmp = bi.assign(_fifty=bi["runs"].between(50, 99), _hundred=bi["runs"] >= 100)
    s = (tmp.groupby("player")
         .agg(matches=("match_id", "nunique"), innings=("match_id", "size"),
              runs=("runs", "sum"), balls_faced=("balls", "sum"),
              dismissals=("dismissed", "sum"), fours=("fours", "sum"), sixes=("sixes", "sum"),
              fifties=("_fifty", "sum"), hundreds=("_hundred", "sum"))
         .reset_index())
    s["not_outs"] = s["innings"] - s["dismissals"]
    s["average"] = safe_div(s["runs"], s["dismissals"])
    s["strike_rate"] = safe_div(s["runs"], s["balls_faced"]) * 100

    # Highest score; for equal scores a not-out innings is preferred (183* > 183).
    best = (bi.sort_values(["player", "runs", "dismissed"], ascending=[True, False, True])
            .drop_duplicates("player")[["player", "runs", "dismissed"]]
            .rename(columns={"runs": "highest_score", "dismissed": "_hs_out"}))
    s = s.merge(best, on="player", how="left")
    s["highest_score_label"] = s["highest_score"].astype(int).astype(str) + \
        np.where(s["_hs_out"], "", "*")
    return s.drop(columns="_hs_out")


# --------------------------------------------------------------------------- #
# Bowling
# --------------------------------------------------------------------------- #
def bowling_innings(reg: pd.DataFrame) -> pd.DataFrame:
    """One row per (match, innings, bowler) with legal balls, runs and wickets."""
    out = (reg.groupby(["match_id", "inning", "bowler"], sort=False)
           .agg(season=("season", "first"), team=("bowling_team", "first"),
                legal_balls=("is_legal_delivery", "sum"),
                runs=("bowler_runs_conceded", "sum"),
                wickets=("is_bowler_wicket", "sum"))
           .reset_index().rename(columns={"bowler": "player"}))
    for col in ("legal_balls", "wickets"):
        out[col] = out[col].astype(int)
    return out


def bowling_summary(bw: pd.DataFrame) -> pd.DataFrame:
    """Career-style bowling table (one row per bowler) from bowling_innings."""
    if bw.empty:
        return pd.DataFrame(columns=[
            "player", "matches", "innings", "legal_balls", "overs", "runs_conceded", "wickets",
            "average", "economy", "strike_rate", "four_wicket_hauls", "five_wicket_hauls",
            "best_bowling"])
    tmp = bw.assign(_four=bw["wickets"].eq(4), _five=bw["wickets"] >= 5)
    s = (tmp.groupby("player")
         .agg(matches=("match_id", "nunique"), innings=("match_id", "size"),
              legal_balls=("legal_balls", "sum"), runs_conceded=("runs", "sum"),
              wickets=("wickets", "sum"), four_wicket_hauls=("_four", "sum"),
              five_wicket_hauls=("_five", "sum"))
         .reset_index())
    s["overs"] = overs_label(s["legal_balls"])
    s["average"] = safe_div(s["runs_conceded"], s["wickets"])
    s["economy"] = economy_rate(s["runs_conceded"], s["legal_balls"])
    s["strike_rate"] = safe_div(s["legal_balls"], s["wickets"])
    # Best figures: most wickets, then fewest runs.
    best = (bw.sort_values(["player", "wickets", "runs"], ascending=[True, False, True])
            .drop_duplicates("player"))
    best["best_bowling"] = best["wickets"].astype(str) + "/" + best["runs"].astype(str)
    return s.merge(best[["player", "best_bowling"]], on="player", how="left")


def player_matches(reg: pd.DataFrame) -> pd.Series:
    """Matches in which a player batted (incl. non-striker) or bowled.

    The data has no playing XI, so a player who neither batted nor bowled in a
    match (e.g. only fielded) cannot be counted. This slightly under-counts.
    """
    pairs = pd.concat([reg[["match_id", "batter"]].rename(columns={"batter": "player"}),
                       reg[["match_id", "non_striker"]].rename(columns={"non_striker": "player"}),
                       reg[["match_id", "bowler"]].rename(columns={"bowler": "player"})])
    return pairs.drop_duplicates().groupby("player").size().rename("matches")


# --------------------------------------------------------------------------- #
# Phases (powerplay / middle / death)
# --------------------------------------------------------------------------- #
PHASE_ORDER = [name for name, _, _ in cfg.PHASES]


def phase_summary(reg: pd.DataFrame, by: list[str] | None = None) -> pd.DataFrame:
    """Runs, legal balls, wickets and run rate per phase (optionally per `by` columns)."""
    keys = (by or []) + ["phase"]
    s = (reg.groupby(keys, observed=True)
         .agg(runs=("total_runs", "sum"), legal_balls=("is_legal_delivery", "sum"),
              wickets=("is_batter_out", "sum"))
         .reset_index())
    s["run_rate"] = safe_div(s["runs"], s["legal_balls"] / BALLS_PER_OVER)
    s["phase"] = pd.Categorical(s["phase"], PHASE_ORDER, ordered=True)
    return s.sort_values(keys).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Teams
# --------------------------------------------------------------------------- #
def team_long(matches: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match (one per team) keeping every match column."""
    a = matches.assign(team=matches["team1"], opponent=matches["team2"])
    b = matches.assign(team=matches["team2"], opponent=matches["team1"])
    long = pd.concat([a, b], ignore_index=True)
    long["decided"] = long["winner"].notna()
    long["won"] = long["team"] == long["winner"]
    return long


def team_summary(matches: pd.DataFrame, by: list[str] | None = None) -> pd.DataFrame:
    """Matches, results and win % per team. No-result matches are excluded from win %.

    Matches tied in regular play and settled by a super over count as a win for
    the super-over winner (as in official IPL records) and are shown in `super_over`.
    """
    long = team_long(matches)
    keys = ["team"] + (by or [])
    s = (long.groupby(keys)
         .agg(matches=("match_id", "size"), no_result=("is_no_result", "sum"),
              played=("decided", "sum"), won=("won", "sum"), super_over=("is_tie", "sum"))
         .reset_index())
    s["lost"] = s["played"] - s["won"]
    s["win_pct"] = safe_div(s["won"], s["played"]) * 100
    return s

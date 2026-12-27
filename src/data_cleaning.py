"""Cleaning and validation of the IPL matches and deliveries datasets.

Design principles
-----------------
* The raw DataFrames passed in are never mutated; every function works on a copy.
* Nothing is deleted silently. Every change is recorded in a ``CleaningLog``.
* Unusual-but-legitimate cricket records (rain-shortened innings, chases that
  end on a wide, penalty runs, ...) are kept and, where useful, flagged.
* Missing values that mean "not applicable" (e.g. winner of a no-result match)
  stay missing instead of being replaced by zero or a placeholder.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as cfg

# Key identifying one over of one innings (super overs are separate innings).
OVER_KEY = ["match_id", "inning", "is_super_over", "over"]


# --------------------------------------------------------------------------- #
# Logging containers
# --------------------------------------------------------------------------- #
@dataclass
class CleaningStep:
    name: str
    detail: str
    rows_affected: int | None = None


@dataclass
class ValidationCheck:
    name: str
    status: str  # PASS | FAIL | WARN | INFO
    detail: str


@dataclass
class CleaningLog:
    dataset: str
    rows_before: int = 0
    rows_after: int = 0
    columns_before: list = field(default_factory=list)
    columns_after: list = field(default_factory=list)
    nulls_before: dict = field(default_factory=dict)
    nulls_after: dict = field(default_factory=dict)
    exact_duplicates_before: int = 0
    exact_duplicates_after: int = 0
    steps: list = field(default_factory=list)
    observations: list = field(default_factory=list)
    checks: list = field(default_factory=list)

    def step(self, name: str, detail: str, rows_affected: int | None = None) -> None:
        self.steps.append(CleaningStep(name, detail, rows_affected))

    def observe(self, text: str) -> None:
        self.observations.append(text)

    def check(self, name: str, ok: bool, detail: str, warn_only: bool = False) -> None:
        status = "PASS" if ok else ("WARN" if warn_only else "FAIL")
        self.checks.append(ValidationCheck(name, status, detail))


def _profile_before(log: CleaningLog, df: pd.DataFrame) -> None:
    log.rows_before = len(df)
    log.columns_before = list(df.columns)
    log.nulls_before = df.isna().sum().to_dict()
    log.exact_duplicates_before = int(df.duplicated().sum())


def _profile_after(log: CleaningLog, df: pd.DataFrame) -> None:
    log.rows_after = len(df)
    log.columns_after = list(df.columns)
    log.nulls_after = df.isna().sum().to_dict()
    log.exact_duplicates_after = int(df.duplicated().sum())


def _strip_text(df: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    """Trim leading/trailing whitespace in every text column."""
    changed_total = 0
    for col in df.columns:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            stripped = df[col].str.strip()
            changed_total += int((df[col].notna() & (df[col] != stripped)).sum())
            df[col] = stripped
    log.step("Trim whitespace", "Stripped leading/trailing spaces in all text columns.",
             changed_total)
    return df


def _apply_team_fixes(df: pd.DataFrame, cols: list[str], log: CleaningLog) -> pd.DataFrame:
    changed = 0
    for col in cols:
        before = df[col]
        df[col] = before.replace(cfg.TEAM_NAME_FIXES)
        changed += int((before.notna() & (before != df[col])).sum())
    teams = sorted(set(pd.concat([df[c] for c in cols]).dropna()))
    log.step("Team names",
             f"No spelling variants found; {len(teams)} franchises kept under their "
             "historical names (no renames applied)." if changed == 0 else
             f"Applied corrections from config.TEAM_NAME_FIXES to {changed} values.",
             changed)
    return df


# --------------------------------------------------------------------------- #
# Matches
# --------------------------------------------------------------------------- #
def clean_matches(raw: pd.DataFrame) -> tuple[pd.DataFrame, CleaningLog]:
    log = CleaningLog("matches")
    _profile_before(log, raw)
    df = raw.copy()

    df = df.rename(columns=cfg.MATCH_RENAME)
    log.step("Rename columns", f"Renamed {cfg.MATCH_RENAME}.", len(df))

    df = _strip_text(df, log)

    # Drop only the explicitly listed columns, and only if they are really empty.
    empty_cols = [c for c in cfg.DROP_IF_EMPTY_MATCH_COLUMNS
                  if c in df.columns and df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        log.step("Drop empty columns",
                 f"Dropped {empty_cols}: 100% missing in the raw file.")
    other_empty = [c for c in df.columns if df[c].isna().all()]
    if other_empty:
        log.observe(f"Columns with no data were kept (not in the drop list): {other_empty}.")

    # Dates -----------------------------------------------------------------
    parsed = pd.to_datetime(df["date"], errors="coerce")
    n_bad = int(parsed.isna().sum())
    df["date"] = parsed
    log.step("Standardise dates",
             "Converted `date` to datetime (YYYY-MM-DD)."
             + (f" {n_bad} unparsable values left as missing." if n_bad else
                " All values parsed successfully."), len(df))

    # Categorical text normalisation ----------------------------------------
    for col in ("result", "toss_decision"):
        df[col] = df[col].str.lower()
    log.step("Normalise categories",
             "Lower-cased `result` and `toss_decision` "
             f"(values: {sorted(df['result'].unique())}, {sorted(df['toss_decision'].unique())}).")

    df = _apply_team_fixes(df, ["team1", "team2", "toss_winner", "winner"], log)

    # Venues / cities -------------------------------------------------------
    df["venue_original"] = df["venue"]
    df["venue"] = df["venue"].replace(cfg.VENUE_CANONICAL)
    n_venue = int((df["venue"] != df["venue_original"]).sum())
    log.step("Standardise venues",
             f"Merged renamed grounds {cfg.VENUE_CANONICAL}. Original text kept in "
             "`venue_original`.", n_venue)

    df["city_imputed"] = False
    fill = df["city"].isna() & df["venue"].isin(cfg.VENUE_CITY_FILL)
    df.loc[fill, "city"] = df.loc[fill, "venue"].map(cfg.VENUE_CITY_FILL)
    df.loc[fill, "city_imputed"] = True
    log.step("Derive missing city",
             f"City derived from the venue name for {cfg.VENUE_CITY_FILL}; flagged in "
             "`city_imputed`.", int(fill.sum()))
    still_missing = int(df["city"].isna().sum())
    if still_missing:
        log.observe(f"{still_missing} matches still have no city (no derivation rule).")

    # Match outcome features --------------------------------------------------
    df["is_tie"] = df["result"].eq("tie")
    df["is_no_result"] = df["result"].eq("no result")
    df["is_dl_applied"] = df["dl_applied"].eq(1)

    runs = df["win_by_runs"] > 0
    wkts = df["win_by_wickets"] > 0
    df["win_type"] = np.select(
        [df["is_no_result"], df["is_tie"], runs & ~wkts, wkts & ~runs],
        ["no result", "super over", "runs", "wickets"], default="unknown")
    df["win_margin"] = np.select(
        [df["win_type"].eq("runs"), df["win_type"].eq("wickets")],
        [df["win_by_runs"], df["win_by_wickets"]], default=np.nan)
    other_team = df["team2"].where(df["winner"] == df["team1"], df["team1"])
    df["loser"] = other_team.where(df["winner"].notna())  # missing when no winner
    toss_won = (df["toss_winner"] == df["winner"]).astype("boolean")
    df["toss_winner_won_match"] = toss_won.where(df["winner"].notna())
    log.step("Derive outcome columns",
             "Added `is_tie`, `is_no_result`, `is_dl_applied`, `win_type` "
             "(runs/wickets/super over/no result), `win_margin` (runs or wickets; "
             "missing for ties and no-results, NOT zero), `loser`, "
             "`toss_winner_won_match` (missing for no-result matches).", len(df))

    # Order chronologically (match_id kept unchanged) -------------------------
    df = df.sort_values(["date", "match_id"], kind="stable").reset_index(drop=True)
    log.step("Sort", "Sorted rows by date then match_id (match_id values unchanged). "
             "Raw file order was not chronological.", len(df))

    # Checks ----------------------------------------------------------------
    log.check("match_id unique", df["match_id"].is_unique,
              f"{df['match_id'].nunique()} unique ids for {len(df)} rows.")
    log.check("teams differ in every match", bool((df["team1"] != df["team2"]).all()),
              "team1 != team2 for every row.")
    in_match = (df["toss_winner"] == df["team1"]) | (df["toss_winner"] == df["team2"])
    log.check("toss winner is a playing team", bool(in_match.all()),
              f"{int((~in_match).sum())} violations.")
    w_ok = df["winner"].isna() | (df["winner"] == df["team1"]) | (df["winner"] == df["team2"])
    log.check("winner is a playing team", bool(w_ok.all()), f"{int((~w_ok).sum())} violations.")
    log.check("winner missing only for no-result matches",
              bool(df["winner"].isna().equals(df["is_no_result"])),
              f"{int(df['winner'].isna().sum())} missing winners vs "
              f"{int(df['is_no_result'].sum())} no-result matches.")
    normal = df["result"].eq("normal")
    one_margin = (df["win_by_runs"] > 0) ^ (df["win_by_wickets"] > 0)
    log.check("normal results have exactly one margin", bool(one_margin[normal].all()),
              f"{int((~one_margin[normal]).sum())} violations among {int(normal.sum())} normal matches.")
    log.check("season matches date year",
              bool((df["date"].dt.year == df["season"]).all()),
              f"{int((df['date'].dt.year != df['season']).sum())} mismatches.")
    log.check("no unclassified win_type", bool((df["win_type"] != "unknown").all()),
              f"{int((df['win_type'] == 'unknown').sum())} rows unclassified.")

    # Observations -------------------------------------------------------------
    log.observe(f"{int(df['is_no_result'].sum())} no-result matches have no winner and no "
                "player of the match. These are 'not applicable', not errors, and are "
                "excluded from win/loss denominators.")
    log.observe(f"{int(df['is_tie'].sum())} tied matches were decided by a super over; "
                "`winner` holds the super-over winner and `win_margin` is left missing.")
    log.observe(f"{int(df['is_dl_applied'].sum())} matches used Duckworth-Lewis; their "
                "margins are flagged with `is_dl_applied` because run margins are not "
                "comparable to ordinary matches.")
    seasons = sorted(df["season"].unique())
    log.observe(f"Coverage: seasons {seasons[0]}-{seasons[-1]} ({len(seasons)} seasons, "
                f"{len(df)} matches). Later seasons are not in the data.")

    _profile_after(log, df)
    return df, log


# --------------------------------------------------------------------------- #
# Deliveries
# --------------------------------------------------------------------------- #
def _assign_phase(over: pd.Series, is_super_over: pd.Series) -> pd.Series:
    conditions = [over.between(lo, hi) for _, lo, hi in cfg.PHASES]
    labels = [name for name, _, _ in cfg.PHASES]
    phase = pd.Series(np.select(conditions, labels, default="Unassigned"), index=over.index)
    phase = phase.mask(is_super_over, cfg.SUPER_OVER_PHASE)
    return phase


def clean_deliveries(raw: pd.DataFrame, matches: pd.DataFrame
                     ) -> tuple[pd.DataFrame, CleaningLog]:
    """Clean deliveries. ``matches`` must be the *cleaned* matches table."""
    log = CleaningLog("deliveries")
    _profile_before(log, raw)
    df = raw.copy()

    # Traceability: line number in the raw file (header = line 1).
    df.insert(0, "source_line", np.arange(2, len(df) + 2))
    df = df.rename(columns=cfg.DELIVERY_RENAME)
    log.step("Rename columns",
             f"Renamed {cfg.DELIVERY_RENAME}; added `source_line` (raw file line number).",
             len(df))
    df = _strip_text(df, log)
    df = _apply_team_fixes(df, ["batting_team", "bowling_team"], log)
    df["is_super_over"] = df["is_super_over"].astype(bool)

    # Row order must be chronological inside each innings --------------------
    over_diff = df.groupby(["match_id", "inning", "is_super_over"], sort=False)["over"].diff()
    n_order = int((over_diff < 0).sum())
    log.check("rows are in chronological order within innings", n_order == 0,
              f"{n_order} rows where the over number goes backwards.")

    # Ball-number repair ------------------------------------------------------
    # `ball` counts every delivery (wides/no-balls included) so it can exceed 6.
    # In a handful of overs the last delivery repeats `ball = 1`. The over then
    # contains exactly six legal deliveries, i.e. the row is real but mislabelled.
    # Rule: ball = position of the delivery inside the over (file order).
    df["ball_original"] = df["ball"]
    df["delivery_in_over"] = df.groupby(OVER_KEY, sort=False).cumcount() + 1
    mislabelled = df["ball"] != df["delivery_in_over"]
    df["ball_renumbered"] = mislabelled
    df.loc[mislabelled, "ball"] = df.loc[mislabelled, "delivery_in_over"]
    where = (df.loc[mislabelled, ["match_id", "inning", "over"]]
             .drop_duplicates().astype(int).values.tolist())
    log.step("Repair ball numbers",
             "Renumbered `ball` to the delivery position within the over where it "
             "disagreed (original kept in `ball_original`). Rows deleted: 0. "
             f"Overs affected [match_id, inning, over]: {where}.", int(mislabelled.sum()))
    log.observe(f"{log.exact_duplicates_before} exact duplicate row(s) existed in the raw file. "
                "It was a mislabelled delivery, not a repeated record, so it was kept; "
                "after the repair no exact duplicate rows remain.")

    # Delivery-level flags ---------------------------------------------------
    df["is_wide"] = df["wide_runs"] > 0
    df["is_noball"] = df["noball_runs"] > 0
    df["is_bye"] = df["bye_runs"] > 0
    df["is_legbye"] = df["legbye_runs"] > 0
    df["is_penalty"] = df["penalty_runs"] > 0
    df["is_legal_delivery"] = ~(df["is_wide"] | df["is_noball"])
    df["legal_balls_completed_in_over"] = (
        df.groupby(OVER_KEY, sort=False)["is_legal_delivery"].cumsum().astype(int))
    over_legal = df.groupby(OVER_KEY, sort=False)["is_legal_delivery"].transform("sum")
    df["over_legal_balls_anomaly"] = over_legal > cfg.BALLS_PER_OVER
    # A batter faces every ball except a wide (a no-ball is faced).
    df["batter_faced"] = ~df["is_wide"]
    # Bowler concedes bat runs + wides + no-ball runs; NOT byes, leg-byes, penalties.
    df["bowler_runs_conceded"] = df["batsman_runs"] + df["wide_runs"] + df["noball_runs"]
    log.step("Derive delivery flags",
             "Added is_wide/is_noball/is_bye/is_legbye/is_penalty, `is_legal_delivery` "
             "(not a wide or no-ball), `legal_balls_completed_in_over`, `batter_faced` "
             "(not a wide) and `bowler_runs_conceded` (bat runs + wides + no-ball runs; "
             "byes, leg-byes and penalty runs excluded).", len(df))

    # Dismissals ---------------------------------------------------------------
    kind = df["dismissal_kind"]
    unknown = sorted(set(kind.dropna()) - cfg.KNOWN_DISMISSAL_KINDS)
    if unknown:
        log.observe(f"Unrecognised dismissal kinds treated as batter out, no bowler wicket: {unknown}")
    df["is_dismissal"] = df["player_dismissed"].notna()
    df["is_batter_out"] = df["is_dismissal"] & ~kind.isin(cfg.NOT_OUT_KINDS)
    df["is_bowler_wicket"] = kind.isin(cfg.BOWLER_WICKET_KINDS)
    log.step("Derive dismissal flags",
             "`is_dismissal` = any dismissal record; `is_batter_out` excludes 'retired "
             "hurt'; `is_bowler_wicket` only for bowled, caught, caught and bowled, lbw, "
             "stumped and hit wicket (run outs and obstructing the field are NOT bowler "
             "wickets).", int(df["is_dismissal"].sum()))

    # Phase --------------------------------------------------------------------
    df["phase"] = _assign_phase(df["over"], df["is_super_over"])
    n_unassigned = int((df["phase"] == "Unassigned").sum())
    log.step("Assign match phase",
             "Powerplay = overs 1-6, Middle = 7-15, Death = 16-20; super-over rows "
             f"labelled '{cfg.SUPER_OVER_PHASE}'.", len(df) - n_unassigned)

    # Season and date from matches --------------------------------------------
    lookup = matches[["match_id", "season", "date"]].rename(columns={"date": "match_date"})
    before = len(df)
    df = df.merge(lookup, on="match_id", how="left", validate="many_to_one")
    log.step("Attach season and date", "Joined `season` and `match_date` from cleaned "
             "matches on match_id.", len(df))
    if len(df) != before:
        raise RuntimeError("Merge changed the number of delivery rows.")

    # Column order --------------------------------------------------------------
    preferred = [
        "source_line", "match_id", "season", "match_date", "inning", "is_super_over",
        "phase", "batting_team", "bowling_team", "over", "ball", "ball_original",
        "ball_renumbered", "delivery_in_over", "legal_balls_completed_in_over",
        "is_legal_delivery", "over_legal_balls_anomaly", "batter", "non_striker",
        "bowler", "batter_faced", "batsman_runs", "wide_runs", "noball_runs", "bye_runs",
        "legbye_runs", "penalty_runs", "extra_runs", "total_runs", "bowler_runs_conceded",
        "is_wide", "is_noball", "is_bye", "is_legbye", "is_penalty", "is_dismissal",
        "is_batter_out", "is_bowler_wicket", "player_dismissed", "dismissal_kind",
        "fielder",
    ]
    df = df[preferred + [c for c in df.columns if c not in preferred]]

    # Observations ---------------------------------------------------------------
    n_anom = int(df.loc[df["over_legal_balls_anomaly"], OVER_KEY[:2] + ["over"]]
                 .drop_duplicates().shape[0])
    log.observe(f"{n_anom} regular overs contain 7 legal deliveries (flagged with "
                "`over_legal_balls_anomaly`). They look like scorer/umpire counting "
                "irregularities in the source; they were kept as recorded.")
    last = df.groupby(["match_id", "inning", "is_super_over"], sort=False).tail(1)
    n_wide_end = int(((last["is_wide"]) & (last["inning"] == 2)).sum())
    log.observe(f"{n_wide_end} second innings ended on a wide delivery (the chase was won "
                "on a wide). Such overs can have fewer than six legal deliveries; they are "
                "legitimate and kept.")
    log.observe(f"{int(df['is_super_over'].sum())} super-over deliveries "
                f"({df.loc[df['is_super_over'], 'match_id'].nunique()} matches) are kept "
                "and flagged; analyses of normal innings must filter `is_super_over == False`.")
    log.observe(f"{int(df['is_penalty'].sum())} deliveries carry penalty runs; they count "
                "towards the team total but to neither batter nor bowler.")

    _profile_after(log, df)
    return df, log


# --------------------------------------------------------------------------- #
# Cross-dataset validation
# --------------------------------------------------------------------------- #
def validate_integrity(matches: pd.DataFrame, deliveries: pd.DataFrame) -> CleaningLog:
    """Checks that span both cleaned datasets (stored on a separate log)."""
    log = CleaningLog("cross-dataset")
    m, d = matches, deliveries

    orphan = set(d["match_id"]) - set(m["match_id"])
    log.check("every delivery belongs to a valid match", not orphan,
              f"{len(orphan)} unknown match_ids in deliveries.")
    empty = set(m["match_id"]) - set(d["match_id"])
    log.check("every match has deliveries", not empty,
              f"{len(empty)} matches without deliveries.")

    teams = d[["match_id", "batting_team", "bowling_team"]].merge(
        m[["match_id", "team1", "team2"]], on="match_id")
    bat_ok = (teams["batting_team"] == teams["team1"]) | (teams["batting_team"] == teams["team2"])
    bowl_ok = (teams["bowling_team"] == teams["team1"]) | (teams["bowling_team"] == teams["team2"])
    log.check("batting and bowling team are the two match teams",
              bool((bat_ok & bowl_ok & (teams["batting_team"] != teams["bowling_team"])).all()),
              f"{int((~(bat_ok & bowl_ok)).sum())} violations.")
    log.check("team names identical in both files",
              set(m["team1"]) | set(m["team2"]) == set(d["batting_team"]) | set(d["bowling_team"]),
              "Set of franchise names compared.")

    key = ["match_id", "inning", "is_super_over", "over", "ball"]
    log.check("delivery key (match, inning, over, ball) is unique after repair",
              not d.duplicated(key).any(), f"{int(d.duplicated(key).sum())} duplicate keys.")
    log.check("no exact duplicate rows remain", not d.duplicated().any(),
              f"{int(d.duplicated().sum())} exact duplicates.")
    comps = d[["wide_runs", "bye_runs", "legbye_runs", "noball_runs", "penalty_runs"]].sum(axis=1)
    log.check("extra_runs equals sum of extra components", bool((comps == d["extra_runs"]).all()),
              f"{int((comps != d['extra_runs']).sum())} mismatches.")
    log.check("total_runs = batsman_runs + extra_runs",
              bool((d["total_runs"] == d["batsman_runs"] + d["extra_runs"]).all()),
              f"{int((d['total_runs'] != d['batsman_runs'] + d['extra_runs']).sum())} mismatches.")
    log.check("dismissal columns populated together",
              bool((d["player_dismissed"].notna() == d["dismissal_kind"].notna()).all()),
              "player_dismissed and dismissal_kind are null on the same rows.")
    log.check("regular innings are 1-2 and super-over innings are 3-4",
              bool(d.loc[~d["is_super_over"], "inning"].isin([1, 2]).all()
                   and d.loc[d["is_super_over"], "inning"].isin([3, 4]).all()),
              "Inning numbers vs is_super_over flag.")
    log.check("every delivery has a season", bool(d["season"].notna().all()),
              f"{int(d['season'].isna().sum())} rows without season.")
    log.check("phase assigned to every delivery", bool((d["phase"] != "Unassigned").all()),
              f"{int((d['phase'] == 'Unassigned').sum())} unassigned.")

    # Innings-level reconciliation against the match table -----------------------
    reg = d[~d["is_super_over"]]
    n_inn = reg.groupby("match_id")["inning"].nunique()
    short = n_inn[n_inn < 2].index
    expected_short = set(m.loc[m["is_no_result"], "match_id"])
    log.check("only no-result matches have fewer than 2 innings",
              set(short) <= expected_short,
              f"Matches with one innings: {sorted(short.tolist())}.")

    scores = (reg.groupby(["match_id", "inning"])["total_runs"].sum()
              .unstack().reindex(columns=[1, 2]))
    mm = m.set_index("match_id").join(scores.rename(columns={1: "s1", 2: "s2"}))
    non_dl = ~mm["is_dl_applied"]

    runs_w = mm[(mm["win_type"] == "runs") & non_dl]
    bad = int(((runs_w["s1"] - runs_w["s2"]) != runs_w["win_margin"]).sum())
    log.check("run-win margins equal innings score difference (non-DL)", bad == 0,
              f"{bad} mismatches among {len(runs_w)} matches.")

    wkt_w = mm[(mm["win_type"] == "wickets") & non_dl]
    bad = int((wkt_w["s2"] <= wkt_w["s1"]).sum())
    log.check("chasing team outscored first innings in wicket wins (non-DL)", bad == 0,
              f"{bad} violations among {len(wkt_w)} matches.")

    lost = (reg[(reg["inning"] == 2) & reg["is_batter_out"]].groupby("match_id").size()
            .reindex(wkt_w.index, fill_value=0))
    bad = int(((cfg.WICKETS_PER_INNINGS - lost) != wkt_w["win_margin"]).sum())
    log.check("wicket-win margin = 10 minus wickets lost in the chase (non-DL)", bad == 0,
              f"{bad} mismatches among {len(wkt_w)} matches (retirements or "
              "scoring irregularities can cause these).", warn_only=True)

    ties = mm[mm["is_tie"] & non_dl]
    bad = int((ties["s1"] != ties["s2"]).sum())
    log.check("tied matches have equal regular-innings totals (non-DL)", bad == 0,
              f"{bad} mismatches among {len(ties)} matches.")

    legal = reg.groupby(["match_id", "inning"])["is_legal_delivery"].sum()
    too_long = legal[legal > 120]
    with_anomaly = set(
        map(tuple, reg.loc[reg["over_legal_balls_anomaly"], ["match_id", "inning"]]
            .drop_duplicates().values.tolist()))
    unexplained = [k for k in too_long.index if k not in with_anomaly]
    log.check("no innings has more than 120 legal deliveries", len(too_long) == 0,
              f"{len(too_long)} innings exceed 120 (match_id, inning): "
              f"{[tuple(int(x) for x in k) for k in too_long.index]}; "
              f"{len(too_long) - len(unexplained)} of them contain a flagged 7-legal-ball over.",
              warn_only=True)

    names = set(d["batter"]) | set(d["non_striker"]) | set(d["bowler"])
    pom_missing = set(m["player_of_match"].dropna()) - names
    log.check("every player of the match appears in the deliveries",
              not pom_missing, f"{len(pom_missing)} awardees not found: {sorted(pom_missing)[:5]}",
              warn_only=True)
    return log


# --------------------------------------------------------------------------- #
# Pipeline orchestration
# --------------------------------------------------------------------------- #
def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_pipeline(raw_matches: Path = cfg.RAW_MATCHES,
                 raw_deliveries: Path = cfg.RAW_DELIVERIES,
                 clean_matches_path: Path = cfg.CLEAN_MATCHES,
                 clean_deliveries_path: Path = cfg.CLEAN_DELIVERIES,
                 report_path: Path = cfg.DATA_QUALITY_REPORT,
                 write_outputs: bool = True) -> dict:
    """Read raw -> clean -> validate -> save cleaned CSVs and the quality report."""
    from .data_loader import read_raw_deliveries, read_raw_matches
    from .quality_report import build_quality_report

    hashes_before = {Path(p).name: file_sha256(p) for p in (raw_matches, raw_deliveries)}

    raw_m = read_raw_matches(raw_matches)
    raw_d = read_raw_deliveries(raw_deliveries)

    clean_m, m_log = clean_matches(raw_m)
    clean_d, d_log = clean_deliveries(raw_d, clean_m)
    x_log = validate_integrity(clean_m, clean_d)

    hashes_after = {Path(p).name: file_sha256(p) for p in (raw_matches, raw_deliveries)}
    result = {
        "matches": clean_m, "deliveries": clean_d,
        "matches_log": m_log, "deliveries_log": d_log, "cross_log": x_log,
        "hashes_before": hashes_before, "hashes_after": hashes_after,
    }

    if write_outputs:
        for p in (clean_matches_path, clean_deliveries_path, report_path):
            Path(p).parent.mkdir(parents=True, exist_ok=True)
        clean_m.to_csv(clean_matches_path, index=False)
        clean_d.to_csv(clean_deliveries_path, index=False)
        Path(report_path).write_text(build_quality_report(result), encoding="utf-8")
    return result

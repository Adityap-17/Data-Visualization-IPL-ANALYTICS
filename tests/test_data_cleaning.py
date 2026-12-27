"""Tests for src/data_cleaning.py.

Synthetic frames test the rules in isolation; the last class checks the real
processed files against the raw files (skipped if the pipeline has not been run).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config as cfg  # noqa: E402
from src.data_cleaning import clean_deliveries, clean_matches  # noqa: E402


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def make_match(mid=1, **kw):
    row = dict(id=mid, season=2010, city="Mumbai", date="2010-04-01", team1="A", team2="B",
               toss_winner="A", toss_decision="bat", result="normal", dl_applied=0,
               winner="A", win_by_runs=10, win_by_wickets=0, player_of_match="P1",
               venue="Wankhede Stadium", umpire1="U1", umpire2="U2", umpire3=float("nan"))
    row.update(kw)
    return row


def make_ball(ball, over=1, mid=1, inning=1, **kw):
    row = dict(match_id=mid, inning=inning, batting_team="A", bowling_team="B", over=over,
               ball=ball, batsman="X", non_striker="Y", bowler="Z", is_super_over=0,
               wide_runs=0, bye_runs=0, legbye_runs=0, noball_runs=0, penalty_runs=0,
               batsman_runs=0, extra_runs=0, total_runs=0, player_dismissed=None,
               dismissal_kind=None, fielder=None)
    row.update(kw)
    return row


def deliveries(rows):
    clean_m, _ = clean_matches(pd.DataFrame([make_match()]))
    clean_d, _ = clean_deliveries(pd.DataFrame(rows), clean_m)
    return clean_d


# --------------------------------------------------------------------------- #
# Matches
# --------------------------------------------------------------------------- #
class TestCleanMatches:
    def test_no_result_keeps_missing_values_not_zero(self):
        raw = pd.DataFrame([make_match(result="no result", winner=None, win_by_runs=0,
                                       player_of_match=None)])
        df, _ = clean_matches(raw)
        row = df.iloc[0]
        assert pd.isna(row["winner"]) and pd.isna(row["win_margin"])
        assert pd.isna(row["toss_winner_won_match"])
        assert row["is_no_result"] and row["win_type"] == "no result"

    def test_run_and_wicket_margins(self):
        raw = pd.DataFrame([make_match(1, win_by_runs=25, win_by_wickets=0),
                            make_match(2, winner="B", win_by_runs=0, win_by_wickets=6)])
        df = clean_matches(raw)[0].set_index("match_id")
        assert (df.loc[1, "win_type"], df.loc[1, "win_margin"]) == ("runs", 25)
        assert (df.loc[2, "win_type"], df.loc[2, "win_margin"]) == ("wickets", 6)
        assert df.loc[2, "loser"] == "A"

    def test_tie_has_winner_but_no_margin(self):
        raw = pd.DataFrame([make_match(result="tie", win_by_runs=0)])
        row = clean_matches(raw)[0].iloc[0]
        assert row["is_tie"] and row["win_type"] == "super over" and pd.isna(row["win_margin"])

    def test_venue_merge_keeps_original(self):
        old = "Punjab Cricket Association Stadium, Mohali"
        df, _ = clean_matches(pd.DataFrame([make_match(venue=old)]))
        assert df.loc[0, "venue"] == cfg.VENUE_CANONICAL[old]
        assert df.loc[0, "venue_original"] == old

    def test_missing_city_derived_and_flagged(self):
        raw = pd.DataFrame([make_match(city=None, venue="Dubai International Cricket Stadium")])
        row = clean_matches(raw)[0].iloc[0]
        assert row["city"] == "Dubai" and row["city_imputed"]

    def test_only_listed_empty_columns_are_dropped(self):
        raw = pd.DataFrame([make_match(city=None, venue="Some Ground")])
        df, log = clean_matches(raw)
        assert "umpire3" not in df.columns      # listed in config -> dropped
        assert "city" in df.columns             # empty but not listed -> kept
        assert any("city" in o for o in log.observations)

    def test_empty_column_dropped_and_rows_kept(self):
        raw = pd.DataFrame([make_match(1), make_match(2, date="2010-03-01")])
        df, log = clean_matches(raw)
        assert "umpire3" not in df.columns
        assert len(df) == len(raw) and log.rows_after == 2
        assert df["date"].is_monotonic_increasing  # sorted by date

    def test_raw_frame_not_mutated(self):
        raw = pd.DataFrame([make_match()])
        snapshot = raw.copy()
        clean_matches(raw)
        pd.testing.assert_frame_equal(raw, snapshot)


# --------------------------------------------------------------------------- #
# Deliveries
# --------------------------------------------------------------------------- #
class TestCleanDeliveries:
    def test_repeated_ball_number_is_renumbered_not_dropped(self):
        # Over 1: a wide plus six legal balls = 7 deliveries, but the last one repeats ball 1.
        rows = [make_ball(1, wide_runs=1, extra_runs=1, total_runs=1)] + \
               [make_ball(b) for b in range(2, 7)] + [make_ball(1)]
        df = deliveries(rows)
        assert len(df) == 7                                  # nothing deleted
        assert df["ball"].tolist() == [1, 2, 3, 4, 5, 6, 7]  # repaired
        assert df["ball_renumbered"].sum() == 1
        assert df["ball_original"].iloc[-1] == 1             # original preserved
        assert df["is_legal_delivery"].sum() == 6

    def test_legal_ball_and_runs_conceded_rules(self):
        rows = [
            make_ball(1, wide_runs=1, extra_runs=1, total_runs=1),                        # wide
            make_ball(2, noball_runs=1, batsman_runs=4, extra_runs=1, total_runs=5),      # no-ball + 4
            make_ball(3, bye_runs=2, extra_runs=2, total_runs=2),                         # byes
            make_ball(4, legbye_runs=1, extra_runs=1, total_runs=1),                      # leg-bye
            make_ball(5, penalty_runs=5, extra_runs=5, total_runs=5),                     # penalty
            make_ball(6, batsman_runs=6, total_runs=6),                                   # six
        ]
        df = deliveries(rows).set_index("ball")
        assert df["is_legal_delivery"].tolist() == [False, False, True, True, True, True]
        assert df["batter_faced"].tolist() == [False, True, True, True, True, True]
        assert df["bowler_runs_conceded"].tolist() == [1, 5, 0, 0, 0, 6]

    def test_wicket_credit_rules(self):
        rows = [
            make_ball(1, player_dismissed="X", dismissal_kind="bowled"),
            make_ball(2, player_dismissed="X", dismissal_kind="run out"),
            make_ball(3, player_dismissed="X", dismissal_kind="retired hurt"),
            make_ball(4, player_dismissed="X", dismissal_kind="caught and bowled"),
            make_ball(5, player_dismissed="X", dismissal_kind="obstructing the field"),
            make_ball(6),
        ]
        df = deliveries(rows).set_index("ball")
        assert df["is_bowler_wicket"].tolist() == [True, False, False, True, False, False]
        assert df["is_batter_out"].tolist() == [True, True, False, True, True, False]
        assert df["is_dismissal"].sum() == 5

    def test_phase_boundaries_and_super_over(self):
        rows = [make_ball(1, over=o) for o in (1, 6, 7, 15, 16, 20)]
        rows.append(make_ball(1, over=1, inning=3, is_super_over=1))
        phases = deliveries(rows)["phase"].tolist()
        assert phases == ["Powerplay", "Powerplay", "Middle", "Middle", "Death", "Death",
                          "Super Over"]

    def test_season_attached_and_row_count_preserved(self):
        df = deliveries([make_ball(b) for b in range(1, 7)])
        assert (df["season"] == 2010).all() and len(df) == 6


# --------------------------------------------------------------------------- #
# Real data (runs only after `python run_pipeline.py`)
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def frames():
    from src.data_loader import (load_clean_deliveries, load_clean_matches,
                                 read_raw_deliveries, read_raw_matches)
    return (read_raw_matches(), read_raw_deliveries(),
            load_clean_matches(), load_clean_deliveries())


@pytest.mark.skipif(not (cfg.CLEAN_DELIVERIES.exists() and cfg.RAW_DELIVERIES.exists()),
                    reason="run python run_pipeline.py first")
class TestRealData:

    def test_no_rows_lost(self, frames):
        rm, rd, cm, cd = frames
        assert len(cm) == len(rm) and len(cd) == len(rd)

    def test_runs_conserved(self, frames):
        _, rd, _, cd = frames
        assert cd["total_runs"].sum() == rd["total_runs"].sum()
        assert cd["batsman_runs"].sum() == rd["batsman_runs"].sum()

    def test_bowler_wickets_match_raw_dismissal_kinds(self, frames):
        _, rd, _, cd = frames
        expected = rd["dismissal_kind"].isin(cfg.BOWLER_WICKET_KINDS).sum()
        assert cd["is_bowler_wicket"].sum() == expected
        assert not (cd["is_bowler_wicket"] & cd["dismissal_kind"].eq("run out")).any()

    def test_every_match_has_two_regular_innings_or_is_no_result(self, frames):
        _, _, cm, cd = frames
        n = cd[~cd["is_super_over"]].groupby("match_id")["inning"].nunique()
        short = set(n[n < 2].index)
        assert short <= set(cm.loc[cm["is_no_result"], "match_id"])

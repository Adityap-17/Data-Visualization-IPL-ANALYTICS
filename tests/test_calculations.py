"""Tests for src/calculations.py and the feature/analysis modules.

Part 1 uses a tiny hand-built match so every expected number can be checked by hand.
Part 2 cross-checks the real data against an independent plain-Python loop over the raw CSV.
"""
from __future__ import annotations

import csv
import math
from collections import Counter

import numpy as np
import pandas as pd
import pytest

from src import config as cfg
from src.calculations import (batting_innings, batting_summary, bowling_innings, bowling_summary,
                              economy_rate, overs_label, phase_summary, safe_div, team_summary)
from src.feature_engineering import (add_host_info, build_match_features, identify_home_venues,
                                     regular_deliveries)
from src.match_analysis import bat_first_vs_chase
from src.player_analysis import orange_cap, purple_cap


# --------------------------------------------------------------------------- #
# Hand-built innings
# --------------------------------------------------------------------------- #
def ball(over, n, batter, bowler, runs=0, wide=0, noball=0, bye=0, legbye=0, out=None, kind=None,
         non_striker="NS", inning=1, team="A", opp="B"):
    extras = wide + noball + bye + legbye
    legal = wide == 0 and noball == 0
    bowler_wicket = kind in cfg.BOWLER_WICKET_KINDS
    return dict(match_id=1, season=2010, inning=inning, over=over, ball=n,
                phase="Powerplay" if over <= 6 else "Middle" if over <= 15 else "Death",
                batting_team=team, bowling_team=opp, batter=batter, non_striker=non_striker, bowler=bowler,
                batsman_runs=runs, wide_runs=wide, noball_runs=noball, total_runs=runs + extras,
                bowler_runs_conceded=runs + wide + noball, is_legal_delivery=legal,
                batter_faced=wide == 0, is_batter_out=out is not None and kind != "retired hurt",
                is_bowler_wicket=bowler_wicket, player_dismissed=out, dismissal_kind=kind,
                is_super_over=False)


@pytest.fixture()
def reg():
    rows = [
        # over 1 by Z: X scores 4, 6, then a wide, then 1 (no-ball + 2 off the bat), 0, bowled
        ball(1, 1, "X", "Z", runs=4),
        ball(1, 2, "X", "Z", runs=6),
        ball(1, 3, "X", "Z", wide=1),
        ball(1, 4, "X", "Z", runs=2, noball=1),
        ball(1, 5, "X", "Z", runs=0, bye=1),
        ball(1, 6, "X", "Z", runs=1),
        ball(1, 7, "Y", "Z", runs=0, out="Y", kind="bowled", non_striker="X"),
        # over 2 by W: run out (not bowler's), then a retired hurt (not a dismissal)
        ball(2, 1, "X", "W", runs=0, out="X", kind="run out", non_striker="V"),
        ball(2, 2, "V", "W", runs=3),
        ball(2, 3, "V", "W", runs=0, out="V", kind="retired hurt", non_striker="U"),
    ]
    return pd.DataFrame(rows)


class TestHelpers:
    def test_safe_div_returns_nan_for_zero(self):
        assert math.isnan(safe_div(5, 0))
        s = safe_div(pd.Series([10, 5, 0]), pd.Series([2, 0, 0]))
        assert s.iloc[0] == 5 and s.iloc[1:].isna().all()

    def test_overs_label(self):
        assert overs_label(25) == "4.1" and overs_label(24) == "4.0" and overs_label(5) == "0.5"

    def test_economy(self):
        assert economy_rate(30, 24) == pytest.approx(7.5)   # 30 runs in 4 overs


class TestBatting:
    def test_innings_and_totals(self, reg):
        bi = batting_innings(reg).set_index("player")
        x = bi.loc["X"]
        # runs 4+6+2+1 = 13; balls faced = every ball except the wide = 5 (4,6,nb,bye,1) + 1 (run-out ball) = 6
        assert x.runs == 13 and x.balls == 6 and x.fours == 1 and x.sixes == 1 and x.dismissed
        assert bi.loc["Y"].runs == 0 and bi.loc["Y"].balls == 1 and bi.loc["Y"].dismissed

    def test_not_out_non_striker_counts_an_innings(self, reg):
        bi = batting_innings(reg).set_index("player")
        assert "NS" in bi.index and bi.loc["NS"].runs == 0 and not bi.loc["NS"].dismissed
        assert "U" in bi.index   # only ever the non-striker

    def test_retired_hurt_is_not_a_dismissal(self, reg):
        bi = batting_innings(reg).set_index("player")
        assert not bi.loc["V"].dismissed

    def test_average_and_strike_rate(self, reg):
        s = batting_summary(batting_innings(reg)).set_index("player")
        assert s.loc["X", "average"] == pytest.approx(13 / 1)            # one dismissal (run out)
        assert s.loc["X", "strike_rate"] == pytest.approx(13 / 6 * 100)
        assert math.isnan(s.loc["V", "average"])                        # never dismissed -> NaN, not 0
        assert s.loc["X", "highest_score_label"] == "13"
        assert s.loc["V", "highest_score_label"] == "3*"                # not out


class TestBowling:
    def test_figures(self, reg):
        bw = bowling_innings(reg).set_index("player")
        z = bw.loc["Z"]
        # legal balls: 1,2,4? (no-ball is illegal) -> balls 1,2,5,6,7 = 5 legal ; wide and no-ball are not
        assert z.legal_balls == 5
        # runs conceded: 4+6 +(wide 1) +(2 bat +1 nb) + 0 (bye not charged) + 1 + 0 = 15
        assert z.runs == 15 and z.wickets == 1

    def test_run_out_and_retired_hurt_not_bowler_wickets(self, reg):
        bw = bowling_innings(reg).set_index("player")
        assert bw.loc["W", "wickets"] == 0

    def test_summary_rates(self, reg):
        s = bowling_summary(bowling_innings(reg)).set_index("player")
        assert s.loc["Z", "economy"] == pytest.approx(15 / (5 / 6))
        assert s.loc["Z", "average"] == pytest.approx(15)
        assert s.loc["Z", "strike_rate"] == pytest.approx(5)
        assert math.isnan(s.loc["W", "average"])                        # no wickets -> NaN
        assert s.loc["Z", "best_bowling"] == "1/15"


class TestPhasesAndTeams:
    def test_phase_run_rate(self, reg):
        p = phase_summary(reg).set_index("phase")
        assert p.loc["Powerplay", "runs"] == reg["total_runs"].sum()
        assert p.loc["Powerplay", "legal_balls"] == int(reg["is_legal_delivery"].sum())
        assert p.loc["Powerplay", "run_rate"] == pytest.approx(
            p.loc["Powerplay", "runs"] / (p.loc["Powerplay", "legal_balls"] / 6))

    def test_team_summary_excludes_no_result(self):
        m = pd.DataFrame([
            dict(match_id=1, season=2010, team1="A", team2="B", winner="A", is_no_result=False, is_tie=False),
            dict(match_id=2, season=2010, team1="A", team2="B", winner="B", is_no_result=False, is_tie=False),
            dict(match_id=3, season=2010, team1="A", team2="B", winner=None, is_no_result=True, is_tie=False),
            dict(match_id=4, season=2010, team1="B", team2="A", winner="A", is_no_result=False, is_tie=True),
        ])
        s = team_summary(m).set_index("team")
        assert s.loc["A", "matches"] == 4 and s.loc["A", "played"] == 3 and s.loc["A", "won"] == 2
        assert s.loc["A", "win_pct"] == pytest.approx(200 / 3)
        assert s.loc["A", "no_result"] == 1 and s.loc["B", "won"] == 1


class TestFeaturesAndAnalysis:
    def test_home_venue_rule_and_overseas_neutral(self):
        rows = []
        for i in range(4):   # A plays 4 matches at its own ground in India
            rows.append(dict(season=2010, venue="A-Ground", city="Mumbai", team1="A", team2=f"T{i}"))
        rows.append(dict(season=2010, venue="A-Ground", city="Mumbai", team1="B", team2="A"))
        rows.append(dict(season=2010, venue="Far-Ground", city="Durban", team1="A", team2="B"))
        m = pd.DataFrame(rows)
        homes = identify_home_venues(m)
        assert set(homes["team"]) == {"A"} and set(homes["venue"]) == {"A-Ground"}
        out = add_host_info(m, homes)
        assert out["venue_type"].tolist() == ["Home/Away"] * 5 + ["Neutral"]
        assert out["host_team"].iloc[0] == "A"

    def test_bat_first_vs_chase_excludes_ties_and_no_results(self):
        m = pd.DataFrame([
            dict(result="normal", batted_first_won=True, is_tie=False, is_no_result=False),
            dict(result="normal", batted_first_won=False, is_tie=False, is_no_result=False),
            dict(result="normal", batted_first_won=False, is_tie=False, is_no_result=False),
            dict(result="tie", batted_first_won=pd.NA, is_tie=True, is_no_result=False),
            dict(result="no result", batted_first_won=pd.NA, is_tie=False, is_no_result=True),
        ])
        m["batted_first_won"] = m["batted_first_won"].astype("boolean")
        r = bat_first_vs_chase(m)
        assert r["matches"] == 3 and r["bat_first_wins"] == 1 and r["chase_wins"] == 2
        assert r["excluded_ties"] == 1 and r["excluded_no_result"] == 1

    def test_cap_winners_and_tiebreaks(self):
        bi = pd.DataFrame([
            dict(season=2010, player="P", match_id=1, runs=50, balls=40),
            dict(season=2010, player="Q", match_id=1, runs=50, balls=25),   # same runs, better strike rate
        ])
        assert orange_cap(bi).iloc[0]["player"] == "Q"
        bw = pd.DataFrame([
            dict(season=2010, player="P", wickets=3, runs=30, legal_balls=24, match_id=1),
            dict(season=2010, player="Q", wickets=3, runs=20, legal_balls=24, match_id=1),  # same wickets, better economy
        ])
        assert purple_cap(bw).iloc[0]["player"] == "Q"


# --------------------------------------------------------------------------- #
# Real data cross-check
# --------------------------------------------------------------------------- #
needs_data = pytest.mark.skipif(not (cfg.CLEAN_DELIVERIES.exists() and cfg.RAW_DELIVERIES.exists()),
                                reason="run python run_pipeline.py first")


@pytest.fixture(scope="module")
def real():
    from src.data_loader import load_clean_deliveries, load_clean_matches
    d = load_clean_deliveries()
    reg = regular_deliveries(d)
    return {"matches": load_clean_matches(), "deliveries": d, "reg": reg,
            "bs": batting_summary(batting_innings(reg)), "ws": bowling_summary(bowling_innings(reg))}


@pytest.fixture(scope="module")
def raw_counters():
    """Independent computation straight from the raw CSV with no pandas."""
    runs, balls, outs = Counter(), Counter(), Counter()
    conceded, legal, wickets = Counter(), Counter(), Counter()
    with open(cfg.RAW_DELIVERIES, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["is_super_over"] == "1":
                continue
            bat, wide, nb, br = r["batsman"], int(r["wide_runs"]), int(r["noball_runs"]), int(r["batsman_runs"])
            runs[bat] += br
            balls[bat] += wide == 0
            if r["player_dismissed"] and r["dismissal_kind"] != "retired hurt":
                outs[r["player_dismissed"]] += 1
            bowler = r["bowler"]
            conceded[bowler] += br + wide + nb
            legal[bowler] += wide == 0 and nb == 0
            wickets[bowler] += r["dismissal_kind"] in cfg.BOWLER_WICKET_KINDS
    return dict(runs=runs, balls=balls, outs=outs, conceded=conceded, legal=legal, wickets=wickets)


@needs_data
class TestAgainstRawData:
    def test_every_batter_matches_independent_calculation(self, real, raw_counters):
        c = raw_counters
        bad = [r.player for r in real["bs"].itertuples()
               if (r.runs, r.balls_faced, r.dismissals) != (c["runs"][r.player], c["balls"][r.player], c["outs"][r.player])]
        assert not bad, f"mismatches: {bad[:5]}"

    def test_every_bowler_matches_independent_calculation(self, real, raw_counters):
        c = raw_counters
        bad = [r.player for r in real["ws"].itertuples()
               if (r.runs_conceded, r.legal_balls, r.wickets) != (c["conceded"][r.player], c["legal"][r.player], c["wickets"][r.player])]
        assert not bad, f"mismatches: {bad[:5]}"

    def test_sample_record_opening_match_top_score(self, real):
        """Hand check of one record: the highest score in match 1, counted ball by ball."""
        d = real["reg"]
        one = d[(d.match_id == 1) & (d.inning == 1)]
        top = one.groupby("batter")["batsman_runs"].sum().idxmax()
        runs = one[one.batter == top]["batsman_runs"].sum()
        faced = one[(one.batter == top) & one.batter_faced].shape[0]
        bi = batting_innings(real["reg"])
        row = bi[(bi.match_id == 1) & (bi.player == top)].iloc[0]
        assert (row.runs, row.balls) == (runs, faced) == (158, 73) and not row.dismissed

    def test_season_totals_add_up(self, real):
        d = real["reg"]
        assert d.groupby("season")["total_runs"].sum().sum() == d["total_runs"].sum()
        assert d["is_legal_delivery"].sum() + (~d["is_legal_delivery"]).sum() == len(d)

    def test_team_wins_equal_matches_with_winner(self, real):
        s = team_summary(real["matches"])
        assert s["won"].sum() == real["matches"]["winner"].notna().sum()
        assert (s["won"] + s["lost"] == s["played"]).all()

    def test_win_percentages_between_0_and_100(self, real):
        s = team_summary(real["matches"])
        assert s["win_pct"].between(0, 100).all()

    def test_match_features_use_regular_innings_only(self, real):
        f = build_match_features(real["matches"], real["deliveries"])
        assert f["first_innings_score"].max() == 263
        assert f.loc[f.is_no_result, "second_innings_score"].isna().sum() >= 2

"""Page 7 - About and Methods: data source, formulas, assumptions, data-quality notes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402

bundle = du.get_data()
du.page_header("About and methods", "Where the numbers come from and exactly how they are calculated.")

m = bundle.matches
du.kpi_cards([
    ("Matches", len(m), f"seasons {min(bundle.seasons)} to {max(bundle.seasons)}"),
    ("Deliveries", len(bundle.deliveries), "regular innings, super overs excluded", "gold"),
    ("Players", len(bundle.players), "batted or bowled", "cyan"),
    ("Teams", len(bundle.teams), "historical franchise names", "green"),
])

st.markdown("### Data source")
st.write("Two Kaggle IPL datasets: a matches file (one row per match) and a deliveries file (one row per ball). "
         "The raw files are never modified. A cleaning pipeline writes separate cleaned copies and a "
         "data-quality report (`reports/data_quality_report.md`).")
du.note("Coverage is 2008 to 2016 only. Nothing in this dashboard describes later seasons.")

st.markdown("### Formulas")
st.markdown("""
| Measure | Formula |
|---|---|
| Batting average | runs / times dismissed (blank if never dismissed) |
| Strike rate | runs / balls faced x 100 |
| Economy | runs conceded / (legal balls / 6) |
| Bowling average | runs conceded / wickets credited to the bowler |
| Bowling strike rate | legal balls / wickets credited to the bowler |
| Win percentage | wins / matches with a result x 100 |
| Run rate | runs / (legal balls / 6) |
""")

st.markdown("### Cricket rules applied")
st.markdown("""
- **Legal ball**: not a wide and not a no-ball. A ball faced is any ball except a wide.
- **Runs conceded by a bowler**: runs off the bat + wides + no-ball runs. Byes, leg-byes and penalty runs are not charged to the bowler.
- **Bowler's wickets**: bowled, caught, caught and bowled, lbw, stumped, hit wicket. Run outs and obstructing the field are not credited to the bowler. Retired hurt is not a dismissal.
- **Innings batted**: the batter faced a ball, stood at the non-striker's end or was dismissed.
- **Matches played (players)**: matches in which the player batted or bowled. The data has no team sheets, so players who only fielded are not counted.
- **Super overs** are excluded from all innings statistics.
- **Wickets in the overview** are all wickets that fell (including run outs), not only bowler wickets.
""")

st.markdown("### Methods and assumptions")
st.markdown(f"""
- **No-result matches** ({int(m['is_no_result'].sum())}) have no winner and are left out of win percentages and averages. They are not treated as zeros.
- **Tied matches** ({int(m['is_tie'].sum())}) were settled by a super over: they count as a win for the super-over winner in team records, and are excluded from the batting-first vs chasing comparison.
- **Duckworth-Lewis matches** ({int(m['is_dl_applied'].sum())}) are included and flagged. Match Insights has a switch to exclude them.
- **Home and away**: a ground is a franchise's home ground in a season if it played at least {du.cfg.HOME_VENUE_MIN_MATCHES} matches there that season. Matches in South Africa (2009) and the UAE (2014) are neutral. {int((m['venue_type'] == 'Unclassified').sum())} matches could not be classified and are excluded from the home/away chart.
- **Team names** are the historical names in the data (for example Delhi Daredevils, Deccan Chargers, Sunrisers Hyderabad stay separate).
- **Venues**: the two names of the Mohali ground are merged.
""")

st.markdown("### Data-quality warnings")
st.markdown("""
- One innings (match 165, first innings) has 121 legal balls and three overs have 7 legal balls. They are kept as recorded and flagged in the cleaned data.
- Eight balls in the raw file had a repeated ball number; they were renumbered, not removed.
- Four and six counts rely on the batter's runs on the ball equalling 4 or 6.
- Small samples (short-lived franchises, players with few innings) give unstable percentages and averages.
""")

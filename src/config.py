"""Central configuration for the IPL analytics project.

Everything that is a *rule* or a *path* lives here so the cleaning and
analysis code contains no hidden assumptions.
"""
from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
REPORTS_DIR = ROOT_DIR / "reports"

RAW_MATCHES = RAW_DIR / "matches.csv"
RAW_DELIVERIES = RAW_DIR / "deliveries.csv"
CLEAN_MATCHES = PROCESSED_DIR / "cleaned_matches.csv"
CLEAN_DELIVERIES = PROCESSED_DIR / "cleaned_deliveries.csv"
DATA_QUALITY_REPORT = REPORTS_DIR / "data_quality_report.md"

# --------------------------------------------------------------------------- #
# Column renames (raw name -> project name). Only columns that are renamed.
# --------------------------------------------------------------------------- #
MATCH_RENAME = {"id": "match_id"}
DELIVERY_RENAME = {"batsman": "batter"}

# Columns dropped when (and only when) they contain no data at all.
# Any other all-missing column is kept and reported, never dropped silently.
DROP_IF_EMPTY_MATCH_COLUMNS = ["umpire3"]

# Team-name corrections (raw -> corrected). Historical franchise names are
# kept as they are (decision: "Historical names only"), so this is empty.
# The hook exists so a future correction is a one-line change.
TEAM_NAME_FIXES: dict[str, str] = {}

# --------------------------------------------------------------------------- #
# Venue / city standardisation
# --------------------------------------------------------------------------- #
# Same ground, renamed between 2015 and 2016 -> one canonical name.
# The raw value is always preserved in the `venue_original` column.
VENUE_CANONICAL = {
    "Punjab Cricket Association Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium, Mohali"
    ),
}

# City is missing for these venues in the raw data; the city is part of the
# venue's own name, so it is derived (and flagged with `city_imputed`).
VENUE_CITY_FILL = {"Dubai International Cricket Stadium": "Dubai"}

# --------------------------------------------------------------------------- #
# Cricket rules
# --------------------------------------------------------------------------- #
# Match phases (overs are 1-indexed in this dataset: 1..20)
PHASES = (
    ("Powerplay", 1, 6),
    ("Middle", 7, 15),
    ("Death", 16, 20),
)
SUPER_OVER_PHASE = "Super Over"

# Dismissals credited to the bowler as a wicket.
BOWLER_WICKET_KINDS = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)
# Dismissal records that do NOT mean the batter is out.
NOT_OUT_KINDS = frozenset({"retired hurt"})
# Everything else (run out, obstructing the field) = batter out, no bowler wicket.
KNOWN_DISMISSAL_KINDS = BOWLER_WICKET_KINDS | NOT_OUT_KINDS | {
    "run out",
    "obstructing the field",
}

BALLS_PER_OVER = 6
WICKETS_PER_INNINGS = 10

# --------------------------------------------------------------------------- #
# Dtypes applied when cleaned CSVs are read back
# --------------------------------------------------------------------------- #
MATCH_DATE_COLUMNS = ["date"]
MATCH_BOOL_COLUMNS = ["is_tie", "is_no_result", "is_dl_applied", "city_imputed"]
MATCH_NULLABLE_BOOL_COLUMNS = ["toss_winner_won_match"]
DELIVERY_DATE_COLUMNS = ["match_date"]
DELIVERY_BOOL_COLUMNS = [
    "is_super_over", "is_legal_delivery", "is_wide", "is_noball", "is_bye",
    "is_legbye", "is_penalty", "batter_faced", "is_dismissal",
    "is_batter_out", "is_bowler_wicket", "ball_renumbered",
    "over_legal_balls_anomaly",
]

# --------------------------------------------------------------------------- #
# Home / away identification (see feature_engineering.identify_home_venues)
# --------------------------------------------------------------------------- #
# Cities outside India. The whole 2009 season (South Africa) and part of 2014
# (UAE) were played there, so no franchise had a home advantage in them.
OVERSEAS_CITIES = frozenset({
    "Bloemfontein", "Cape Town", "Centurion", "Durban", "East London",
    "Johannesburg", "Kimberley", "Port Elizabeth",      # South Africa
    "Abu Dhabi", "Dubai", "Sharjah",                    # UAE
})
# A ground is a team's home ground in a season if the team played at least this
# many matches there: a visiting team plays at a given ground only once or twice
# in a league season, a home team plays there many times.
HOME_VENUE_MIN_MATCHES = 3

# --------------------------------------------------------------------------- #
# Dashboard theme
# --------------------------------------------------------------------------- #
THEME = {
    "bg": "#0E1330", "panel": "#161C3F", "panel_alt": "#1D2550", "border": "#2C3569",
    "text": "#E8EBFA", "muted": "#9AA3CF", "orange": "#FF7A1A", "gold": "#F7B801",
    "cyan": "#38BDF8", "green": "#34D399", "red": "#F87171",
}
# Distinct, dark-background-friendly colours for the 13 franchises.
TEAM_COLORS = {
    "Chennai Super Kings": "#F7D308", "Mumbai Indians": "#3B82F6",
    "Royal Challengers Bangalore": "#DC2626", "Kolkata Knight Riders": "#A855F7",
    "Delhi Daredevils": "#38BDF8", "Kings XI Punjab": "#FDA4AF",
    "Rajasthan Royals": "#EC4899", "Deccan Chargers": "#94A3B8",
    "Sunrisers Hyderabad": "#FB923C", "Pune Warriors": "#22D3EE",
    "Rising Pune Supergiants": "#818CF8", "Gujarat Lions": "#2DD4BF",
    "Kochi Tuskers Kerala": "#84CC16",
}

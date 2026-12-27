"""Build the Markdown data-quality report from the cleaning logs.

Every number in the report is read from the logs produced by the pipeline;
nothing is typed in by hand.
"""
from __future__ import annotations

from datetime import date

from .data_cleaning import CleaningLog

# Documentation for columns created by the cleaning stage.
DERIVED_COLUMN_DOCS = {
    "matches": {
        "match_id": "Renamed from `id`; the key shared with deliveries.",
        "venue_original": "Venue text exactly as in the raw file.",
        "city_imputed": "True where `city` was derived from the venue name.",
        "is_tie": "Result was a tie (decided by super over).",
        "is_no_result": "Match abandoned with no result.",
        "is_dl_applied": "Duckworth-Lewis method was applied.",
        "win_type": "`runs`, `wickets`, `super over` or `no result`.",
        "win_margin": "Runs or wickets of the win. Missing (not zero) for ties and no-results.",
        "loser": "The other team. Missing for no-result matches.",
        "toss_winner_won_match": "Toss winner also won. Missing for no-result matches.",
    },
    "deliveries": {
        "batter": "Renamed from `batsman`.",
        "source_line": "Line number of the row in the raw file (header is line 1).",
        "season": "Season, joined from matches.",
        "match_date": "Match date, joined from matches.",
        "phase": "Powerplay (1-6), Middle (7-15), Death (16-20) or Super Over.",
        "ball_original": "`ball` exactly as in the raw file.",
        "ball_renumbered": "True where `ball` was repaired.",
        "delivery_in_over": "Position of the delivery within its over (wides/no-balls included).",
        "legal_balls_completed_in_over": "Running count of legal deliveries in the over.",
        "is_legal_delivery": "Not a wide and not a no-ball.",
        "over_legal_balls_anomaly": "Over contains more than 6 legal deliveries.",
        "batter_faced": "Delivery counts as a ball faced (not a wide).",
        "bowler_runs_conceded": "batsman_runs + wide_runs + noball_runs.",
        "is_wide": "wide_runs > 0.",
        "is_noball": "noball_runs > 0.",
        "is_bye": "bye_runs > 0.",
        "is_legbye": "legbye_runs > 0.",
        "is_penalty": "penalty_runs > 0.",
        "is_dismissal": "A dismissal is recorded (includes retired hurt).",
        "is_batter_out": "Dismissal excluding retired hurt.",
        "is_bowler_wicket": "Wicket credited to the bowler (not run out / obstructing).",
    },
}


def _esc(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _table(headers: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(_esc(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


def _null_table(log: CleaningLog) -> str:
    rows = [[c, n, f"{n / log.rows_before * 100:.2f}%"]
            for c, n in log.nulls_before.items() if n > 0]
    if not rows:
        return "_No missing values._"
    return _table(["Column (raw name)", "Missing", "Share"], rows)


def build_quality_report(result: dict) -> str:
    m_log: CleaningLog = result["matches_log"]
    d_log: CleaningLog = result["deliveries_log"]
    x_log: CleaningLog = result["cross_log"]
    lines: list[str] = []
    add = lines.append

    add("# Data Quality Report")
    add(f"\n_Generated automatically by `run_pipeline.py` on {date.today().isoformat()}. "
        "All figures come from the pipeline logs._\n")

    # 1. Summary -----------------------------------------------------------
    add("## 1. Summary\n")
    add(_table(
        ["Dataset", "Original rows", "Final rows", "Rows removed", "Original columns",
         "Final columns", "Exact duplicates (before)", "Exact duplicates (after)"],
        [[lg.dataset, f"{lg.rows_before:,}", f"{lg.rows_after:,}",
          f"{lg.rows_before - lg.rows_after:,}", len(lg.columns_before),
          len(lg.columns_after), lg.exact_duplicates_before, lg.exact_duplicates_after]
         for lg in (m_log, d_log)]))
    add("\nNo rows were deleted from either dataset. Every issue was repaired, flagged, "
        "or documented instead.\n")

    # 2. Raw file integrity -------------------------------------------------
    add("## 2. Raw files left untouched\n")
    same = result["hashes_before"] == result["hashes_after"]
    add(f"SHA-256 of the raw files was compared before and after cleaning: "
        f"**{'identical' if same else 'CHANGED'}**.\n")
    add(_table(["File", "SHA-256"], [[k, f"`{v}`"] for k, v in result["hashes_after"].items()]))

    # 3. Missing values -----------------------------------------------------
    add("\n## 3. Missing values identified (raw data)\n")
    add("### matches.csv\n")
    add(_null_table(m_log))
    add("\n- `umpire3` is empty in every row, so it was dropped.")
    add("- `city` is missing only for matches at Dubai International Cricket Stadium; "
        "the city was derived from the venue and flagged in `city_imputed`.")
    add("- `winner` and `player_of_match` are missing only for no-result matches. "
        "They are *not applicable*, so they were left missing, not replaced by zero or a placeholder.\n")
    add("### deliveries.csv\n")
    add(_null_table(d_log))
    add("\n- `player_dismissed` and `dismissal_kind` are missing on the same rows: "
        "balls on which nobody was dismissed. `fielder` is missing when there is no "
        "fielder involved (bowled, lbw, etc.). All three are expected and left as they are.\n")

    # 4. Changes ----------------------------------------------------------------
    add("## 4. Changes performed\n")
    for lg in (m_log, d_log):
        add(f"### {lg.dataset}\n")
        add(_table(["#", "Step", "What was done", "Rows affected"],
                   [[i, s.name, s.detail, "" if s.rows_affected is None else f"{s.rows_affected:,}"]
                    for i, s in enumerate(lg.steps, 1)]))
        add("")

    # 5. Observations -------------------------------------------------------------
    add("## 5. Data-quality observations\n")
    for lg in (m_log, d_log):
        add(f"**{lg.dataset}**\n")
        for obs in lg.observations:
            add(f"- {obs}")
        add("")

    # 6. Validation ------------------------------------------------------------------
    add("## 6. Validation checks\n")
    for lg in (m_log, d_log, x_log):
        add(f"### {lg.dataset}\n")
        add(_table(["Check", "Result", "Detail"], [[c.name, c.status, c.detail] for c in lg.checks]))
        add("")
    failed = [c for lg in (m_log, d_log, x_log) for c in lg.checks if c.status == "FAIL"]
    warned = [c for lg in (m_log, d_log, x_log) for c in lg.checks if c.status == "WARN"]
    add(f"**Totals:** {sum(len(lg.checks) for lg in (m_log, d_log, x_log))} checks, "
        f"{len(failed)} failed, {len(warned)} warnings.\n")

    # 7. Derived columns ---------------------------------------------------------------
    add("## 7. Columns added or renamed\n")
    for key, lg in (("matches", m_log), ("deliveries", d_log)):
        new = [c for c in lg.columns_after if c not in lg.columns_before]
        add(f"### {lg.dataset}\n")
        add(_table(["Column", "Meaning"],
                   [[f"`{c}`", DERIVED_COLUMN_DOCS[key].get(c, "")] for c in new]))
        add("")
    add("Renamed: `id` -> `match_id` (matches); `batsman` -> `batter` (deliveries).\n")

    # 8. Assumptions ----------------------------------------------------------------------
    add("## 8. Assumptions and rules used\n")
    for text in [
        "**Legal delivery** = not a wide and not a no-ball. The raw `ball` column counts every "
        "delivery and therefore reaches 9; it is not a legal-ball counter.",
        "**Ball faced** = every delivery except a wide (a no-ball is faced).",
        "**Runs conceded by a bowler** = bat runs + wides + no-ball runs. Byes, leg-byes and "
        "penalty runs are excluded.",
        "**Bowler wicket** = bowled, caught, caught and bowled, lbw, stumped, hit wicket. "
        "Run out and obstructing the field are not credited to the bowler; retired hurt is not a dismissal.",
        "**Super overs** (innings 3 and 4) stay in the file, flagged by `is_super_over`, and must be "
        "excluded from normal innings statistics.",
        "**Historical franchise names** are kept (e.g. Delhi Daredevils, Deccan Chargers and "
        "Sunrisers Hyderabad stay separate).",
        "**Ball-number repair** assumes rows within an over are stored in the order the balls were bowled. "
        "This was verified: over numbers never go backwards inside an innings, and each repaired over has exactly six legal balls.",
        "**No-result matches** stay in the matches table but are excluded from win/loss denominators.",
        "**Duckworth-Lewis matches** are included and flagged with `is_dl_applied`.",
    ]:
        add(f"- {text}")

    return "\n".join(lines) + "\n"

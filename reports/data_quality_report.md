# Data Quality Report

_Generated automatically by `run_pipeline.py` on 2026-12-26. All figures come from the pipeline logs._

## 1. Summary

| Dataset | Original rows | Final rows | Rows removed | Original columns | Final columns | Exact duplicates (before) | Exact duplicates (after) |
|---|---|---|---|---|---|---|---|
| matches | 577 | 577 | 0 | 18 | 26 | 0 | 0 |
| deliveries | 136,598 | 136,598 | 0 | 21 | 41 | 1 | 0 |

No rows were deleted from either dataset. Every issue was repaired, flagged, or documented instead.

## 2. Raw files left untouched

SHA-256 of the raw files was compared before and after cleaning: **identical**.

| File | SHA-256 |
|---|---|
| matches.csv | `4ecb092f33dd1c4248661b5dc229074fc7e56ad274528b1144fd45ee8f7df575` |
| deliveries.csv | `7d87317ff5f894d31576fa4c686148d3908617038bc440b5a809a324fb7ad6d0` |

## 3. Missing values identified (raw data)

### matches.csv

| Column (raw name) | Missing | Share |
|---|---|---|
| city | 7 | 1.21% |
| winner | 3 | 0.52% |
| player_of_match | 3 | 0.52% |
| umpire3 | 577 | 100.00% |

- `umpire3` is empty in every row, so it was dropped.
- `city` is missing only for matches at Dubai International Cricket Stadium; the city was derived from the venue and flagged in `city_imputed`.
- `winner` and `player_of_match` are missing only for no-result matches. They are *not applicable*, so they were left missing, not replaced by zero or a placeholder.

### deliveries.csv

| Column (raw name) | Missing | Share |
|---|---|---|
| player_dismissed | 129871 | 95.08% |
| dismissal_kind | 129871 | 95.08% |
| fielder | 131727 | 96.43% |

- `player_dismissed` and `dismissal_kind` are missing on the same rows: balls on which nobody was dismissed. `fielder` is missing when there is no fielder involved (bowled, lbw, etc.). All three are expected and left as they are.

## 4. Changes performed

### matches

| # | Step | What was done | Rows affected |
|---|---|---|---|
| 1 | Rename columns | Renamed {'id': 'match_id'}. | 577 |
| 2 | Trim whitespace | Stripped leading/trailing spaces in all text columns. | 0 |
| 3 | Drop empty columns | Dropped ['umpire3']: 100% missing in the raw file. |  |
| 4 | Standardise dates | Converted `date` to datetime (YYYY-MM-DD). All values parsed successfully. | 577 |
| 5 | Normalise categories | Lower-cased `result` and `toss_decision` (values: ['no result', 'normal', 'tie'], ['bat', 'field']). |  |
| 6 | Team names | No spelling variants found; 13 franchises kept under their historical names (no renames applied). | 0 |
| 7 | Standardise venues | Merged renamed grounds {'Punjab Cricket Association Stadium, Mohali': 'Punjab Cricket Association IS Bindra Stadium, Mohali'}. Original text kept in `venue_original`. | 35 |
| 8 | Derive missing city | City derived from the venue name for {'Dubai International Cricket Stadium': 'Dubai'}; flagged in `city_imputed`. | 7 |
| 9 | Derive outcome columns | Added `is_tie`, `is_no_result`, `is_dl_applied`, `win_type` (runs/wickets/super over/no result), `win_margin` (runs or wickets; missing for ties and no-results, NOT zero), `loser`, `toss_winner_won_match` (missing for no-result matches). | 577 |
| 10 | Sort | Sorted rows by date then match_id (match_id values unchanged). Raw file order was not chronological. | 577 |

### deliveries

| # | Step | What was done | Rows affected |
|---|---|---|---|
| 1 | Rename columns | Renamed {'batsman': 'batter'}; added `source_line` (raw file line number). | 136,598 |
| 2 | Trim whitespace | Stripped leading/trailing spaces in all text columns. | 0 |
| 3 | Team names | No spelling variants found; 13 franchises kept under their historical names (no renames applied). | 0 |
| 4 | Repair ball numbers | Renumbered `ball` to the delivery position within the over where it disagreed (original kept in `ball_original`). Rows deleted: 0. Overs affected [match_id, inning, over]: [[24, 2, 7], [43, 1, 19], [151, 2, 2], [162, 1, 4], [277, 1, 20], [308, 1, 5], [408, 1, 17], [475, 2, 6]]. | 8 |
| 5 | Derive delivery flags | Added is_wide/is_noball/is_bye/is_legbye/is_penalty, `is_legal_delivery` (not a wide or no-ball), `legal_balls_completed_in_over`, `batter_faced` (not a wide) and `bowler_runs_conceded` (bat runs + wides + no-ball runs; byes, leg-byes and penalty runs excluded). | 136,598 |
| 6 | Derive dismissal flags | `is_dismissal` = any dismissal record; `is_batter_out` excludes 'retired hurt'; `is_bowler_wicket` only for bowled, caught, caught and bowled, lbw, stumped and hit wicket (run outs and obstructing the field are NOT bowler wickets). | 6,727 |
| 7 | Assign match phase | Powerplay = overs 1-6, Middle = 7-15, Death = 16-20; super-over rows labelled 'Super Over'. | 136,598 |
| 8 | Attach season and date | Joined `season` and `match_date` from cleaned matches on match_id. | 136,598 |

## 5. Data-quality observations

**matches**

- 3 no-result matches have no winner and no player of the match. These are 'not applicable', not errors, and are excluded from win/loss denominators.
- 6 tied matches were decided by a super over; `winner` holds the super-over winner and `win_margin` is left missing.
- 15 matches used Duckworth-Lewis; their margins are flagged with `is_dl_applied` because run margins are not comparable to ordinary matches.
- Coverage: seasons 2008-2016 (9 seasons, 577 matches). Later seasons are not in the data.

**deliveries**

- 1 exact duplicate row(s) existed in the raw file. It was a mislabelled delivery, not a repeated record, so it was kept; after the repair no exact duplicate rows remain.
- 3 regular overs contain 7 legal deliveries (flagged with `over_legal_balls_anomaly`). They look like scorer/umpire counting irregularities in the source; they were kept as recorded.
- 10 second innings ended on a wide delivery (the chase was won on a wide). Such overs can have fewer than six legal deliveries; they are legitimate and kept.
- 68 super-over deliveries (6 matches) are kept and flagged; analyses of normal innings must filter `is_super_over == False`.
- 2 deliveries carry penalty runs; they count towards the team total but to neither batter nor bowler.

## 6. Validation checks

### matches

| Check | Result | Detail |
|---|---|---|
| match_id unique | PASS | 577 unique ids for 577 rows. |
| teams differ in every match | PASS | team1 != team2 for every row. |
| toss winner is a playing team | PASS | 0 violations. |
| winner is a playing team | PASS | 0 violations. |
| winner missing only for no-result matches | PASS | 3 missing winners vs 3 no-result matches. |
| normal results have exactly one margin | PASS | 0 violations among 568 normal matches. |
| season matches date year | PASS | 0 mismatches. |
| no unclassified win_type | PASS | 0 rows unclassified. |

### deliveries

| Check | Result | Detail |
|---|---|---|
| rows are in chronological order within innings | PASS | 0 rows where the over number goes backwards. |

### cross-dataset

| Check | Result | Detail |
|---|---|---|
| every delivery belongs to a valid match | PASS | 0 unknown match_ids in deliveries. |
| every match has deliveries | PASS | 0 matches without deliveries. |
| batting and bowling team are the two match teams | PASS | 0 violations. |
| team names identical in both files | PASS | Set of franchise names compared. |
| delivery key (match, inning, over, ball) is unique after repair | PASS | 0 duplicate keys. |
| no exact duplicate rows remain | PASS | 0 exact duplicates. |
| extra_runs equals sum of extra components | PASS | 0 mismatches. |
| total_runs = batsman_runs + extra_runs | PASS | 0 mismatches. |
| dismissal columns populated together | PASS | player_dismissed and dismissal_kind are null on the same rows. |
| regular innings are 1-2 and super-over innings are 3-4 | PASS | Inning numbers vs is_super_over flag. |
| every delivery has a season | PASS | 0 rows without season. |
| phase assigned to every delivery | PASS | 0 unassigned. |
| only no-result matches have fewer than 2 innings | PASS | Matches with one innings: [242, 487]. |
| run-win margins equal innings score difference (non-DL) | PASS | 0 mismatches among 252 matches. |
| chasing team outscored first innings in wicket wins (non-DL) | PASS | 0 violations among 301 matches. |
| wicket-win margin = 10 minus wickets lost in the chase (non-DL) | PASS | 0 mismatches among 301 matches (retirements or scoring irregularities can cause these). |
| tied matches have equal regular-innings totals (non-DL) | PASS | 0 mismatches among 6 matches. |
| no innings has more than 120 legal deliveries | WARN | 1 innings exceed 120 (match_id, inning): [(165, 1)]; 1 of them contain a flagged 7-legal-ball over. |
| every player of the match appears in the deliveries | PASS | 0 awardees not found: [] |

**Totals:** 28 checks, 0 failed, 1 warnings.

## 7. Columns added or renamed

### matches

| Column | Meaning |
|---|---|
| `match_id` | Renamed from `id`; the key shared with deliveries. |
| `venue_original` | Venue text exactly as in the raw file. |
| `city_imputed` | True where `city` was derived from the venue name. |
| `is_tie` | Result was a tie (decided by super over). |
| `is_no_result` | Match abandoned with no result. |
| `is_dl_applied` | Duckworth-Lewis method was applied. |
| `win_type` | `runs`, `wickets`, `super over` or `no result`. |
| `win_margin` | Runs or wickets of the win. Missing (not zero) for ties and no-results. |
| `loser` | The other team. Missing for no-result matches. |
| `toss_winner_won_match` | Toss winner also won. Missing for no-result matches. |

### deliveries

| Column | Meaning |
|---|---|
| `source_line` | Line number of the row in the raw file (header is line 1). |
| `season` | Season, joined from matches. |
| `match_date` | Match date, joined from matches. |
| `phase` | Powerplay (1-6), Middle (7-15), Death (16-20) or Super Over. |
| `ball_original` | `ball` exactly as in the raw file. |
| `ball_renumbered` | True where `ball` was repaired. |
| `delivery_in_over` | Position of the delivery within its over (wides/no-balls included). |
| `legal_balls_completed_in_over` | Running count of legal deliveries in the over. |
| `is_legal_delivery` | Not a wide and not a no-ball. |
| `over_legal_balls_anomaly` | Over contains more than 6 legal deliveries. |
| `batter` | Renamed from `batsman`. |
| `batter_faced` | Delivery counts as a ball faced (not a wide). |
| `bowler_runs_conceded` | batsman_runs + wide_runs + noball_runs. |
| `is_wide` | wide_runs > 0. |
| `is_noball` | noball_runs > 0. |
| `is_bye` | bye_runs > 0. |
| `is_legbye` | legbye_runs > 0. |
| `is_penalty` | penalty_runs > 0. |
| `is_dismissal` | A dismissal is recorded (includes retired hurt). |
| `is_batter_out` | Dismissal excluding retired hurt. |
| `is_bowler_wicket` | Wicket credited to the bowler (not run out / obstructing). |

Renamed: `id` -> `match_id` (matches); `batsman` -> `batter` (deliveries).

## 8. Assumptions and rules used

- **Legal delivery** = not a wide and not a no-ball. The raw `ball` column counts every delivery and therefore reaches 9; it is not a legal-ball counter.
- **Ball faced** = every delivery except a wide (a no-ball is faced).
- **Runs conceded by a bowler** = bat runs + wides + no-ball runs. Byes, leg-byes and penalty runs are excluded.
- **Bowler wicket** = bowled, caught, caught and bowled, lbw, stumped, hit wicket. Run out and obstructing the field are not credited to the bowler; retired hurt is not a dismissal.
- **Super overs** (innings 3 and 4) stay in the file, flagged by `is_super_over`, and must be excluded from normal innings statistics.
- **Historical franchise names** are kept (e.g. Delhi Daredevils, Deccan Chargers and Sunrisers Hyderabad stay separate).
- **Ball-number repair** assumes rows within an over are stored in the order the balls were bowled. This was verified: over numbers never go backwards inside an innings, and each repaired over has exactly six legal balls.
- **No-result matches** stay in the matches table but are excluded from win/loss denominators.
- **Duckworth-Lewis matches** are included and flagged with `is_dl_applied`.

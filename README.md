# IPL Analytics: Match Data Analysis and Interactive Dashboard

An end-to-end data analytics project on the Indian Premier League (seasons **2008-2016**):
raw Kaggle data -> cleaning -> cricket-specific statistics -> exploratory and statistical analysis -> an
interactive Streamlit dashboard.

![Overview page](docs/screenshots/overview.png)

## 1. Project introduction
The project turns two raw CSV files (one row per match, one row per ball) into a trustworthy analytical
dataset and a seven-page dashboard. It demonstrates data cleaning, validation, domain-correct metric design,
statistical testing and dashboard development.

## 2. Problem statement
Raw ball-by-ball data is easy to misread. `ball` counts wides and no-balls, super overs are mixed with normal
innings, run outs are not bowler wickets, and "no result" matches have no winner. Naive aggregation gives wrong
averages, strike rates and win percentages. The goal is to analyse IPL history **correctly** and let a user
explore it interactively.

## 3. Objectives
- Inspect, clean and validate both datasets without modifying the originals.
- Compute batting, bowling, team and match statistics with correct cricket rules.
- Explore seasons, teams, players, venues and results; test the main claims statistically.
- Deliver a modern dark dashboard with filters, tooltips, CSV downloads and clear empty-data messages.
- Verify everything with automated tests and independent cross-checks.

## 4. Technology stack
Python 3.10+, pandas, NumPy, SciPy, Plotly (Express and Graph Objects), Seaborn, Matplotlib, Streamlit,
Jupyter, pytest.

## 5. Dataset description
| File | Rows | Content |
|---|---|---|
| `matches.csv` | 577 | one row per match: season, date, teams, venue, city, toss, result, winner, margin, player of the match, umpires |
| `deliveries.csv` | 136,598 | one row per ball: innings, over, ball, batter, bowler, runs, extras, dismissal details |

Join key: `matches.id` = `deliveries.match_id`. Coverage: **9 seasons (2008-2016)**, 13 franchises.
Source: Kaggle IPL matches and deliveries datasets (not redistributed with any claim of ownership).

## 6. Data cleaning process
Run by `python run_pipeline.py`; the full audit trail is in `reports/data_quality_report.md`.
- Raw files are never modified (SHA-256 verified before and after).
- **No rows are deleted** (577 -> 577 and 136,598 -> 136,598). Problems are repaired, flagged or documented.
- Eight mislabelled ball numbers (a repeated `ball = 1`) are renumbered; the one "exact duplicate" row turned out
  to be a real delivery and was kept.
- `umpire3` (100% empty) dropped; seven missing Dubai cities derived from the venue and flagged; the two names of
  the Mohali ground merged (original kept in `venue_original`).
- Missing values that mean "not applicable" stay missing: a no-result match has no winner and no margin (never 0).
- Super overs are flagged (`is_super_over`) and excluded from innings statistics.
- 28 validation checks run on every pipeline execution (0 failures; 1 documented warning).

## 7. Feature engineering
Legal delivery, ball faced, runs conceded by the bowler, bowler-credited wicket, batter-out, match phase,
innings scores, batting-first/chasing outcome, win type and margin, host team and venue type.
See section 7 of the data-quality report for every added column.

## 8. Statistical calculations
| Measure | Formula |
|---|---|
| Batting average | runs / times dismissed (missing if never dismissed) |
| Strike rate | runs / balls faced x 100 |
| Economy | runs conceded / (legal balls / 6) |
| Bowling average | runs conceded / wickets credited to the bowler |
| Bowling strike rate | legal balls / wickets credited to the bowler |
| Win % | wins / matches with a result x 100 |
| Run rate | runs / (legal balls / 6) |

Rules: a **legal ball** is not a wide or no-ball; a **ball faced** is any ball except a wide; the bowler is charged
bat runs + wides + no-ball runs (not byes, leg-byes or penalties); **bowler wickets** are bowled, caught, caught and
bowled, lbw, stumped, hit wicket (run outs and obstructing the field are not); retired hurt is not a dismissal;
tied matches settled by a super over count as a win for the super-over winner but are excluded from the
batting-first vs chasing comparison; Duckworth-Lewis matches are included and flagged.

**Home/away method:** a ground is a franchise's home ground in a season if it played at least 3 matches there that
season. Matches abroad (2009 South Africa, part of 2014 UAE) are neutral. 453 matches are classified home/away,
77 neutral and 47 unclassified.

## 9. Dashboard features
| Page | Contents |
|---|---|
| Overview | KPI tiles (matches, runs, wickets, seasons); matches, runs, wickets and average runs per season |
| Team Analysis | win % ranking, toss conversion, home vs away, head-to-head (two team selectors), wins by season |
| Player Analysis | top 10 runs and wickets, strike rate vs average scatter, player card, Orange and Purple Cap winners, player trend by season |
| Match Insights | venue averages (with n), powerplay/middle/death run rates, batting first vs chasing, Player of the Match leaders, highest scores, winning margins |
| Advanced Insights | successful teams, highest scores, sixes and fours, best bowling, chasing, toss impact, venue trends, season heatmap |
| Data Explorer | browse, search and download the cleaned datasets |
| About and Methods | sources, formulas, assumptions, data-quality warnings |

Global season filter on every page, page-specific team/venue/player filters, **Reset all filters**, hover tooltips,
"data behind this chart" tables with **CSV download**, loading spinners and clear empty-data messages.

| | |
|---|---|
| ![Team](docs/screenshots/team.png) | ![Player](docs/screenshots/player.png) |

## 10. Project architecture
```
IPL-ANALYTICS/
├── app.py                      # Streamlit entry point: navigation + shared sidebar filters
├── run_pipeline.py             # cleaning pipeline + reports
├── pages/                      # one file per dashboard page
├── src/
│   ├── config.py               # paths, rules, theme
│   ├── data_loader.py          # read raw / cleaned data
│   ├── data_cleaning.py        # cleaning + validation (+ run_pipeline)
│   ├── quality_report.py       # data-quality report generator
│   ├── feature_engineering.py  # match features, home/away
│   ├── calculations.py         # batting, bowling, phase, team formulas
│   ├── team_analysis.py  player_analysis.py  match_analysis.py
│   ├── visualizations.py       # Plotly chart builders (dark theme)
│   ├── dashboard_utils.py      # Streamlit helpers: cache, filters, widgets
│   └── analysis_report.py      # analysis_summary.md generator
├── data/raw/                   # original CSVs (never modified)
├── data/processed/             # cleaned CSVs
├── notebooks/                  # 01 understanding, 02 cleaning, 03 EDA, 04 statistics (executed)
├── tests/                      # calculation, cleaning and dashboard tests
├── reports/                    # data_quality_report.md, analysis_summary.md
├── .streamlit/config.toml      # dark theme
└── requirements.txt
```
Design rule: calculations never plot, charts never calculate, and only `app.py`, `pages/` and
`dashboard_utils.py` import Streamlit.

## 11. Installation (Windows, VS Code)
```
cd IPL-ANALYTICS
python -m venv .venv
.venv\Scripts\activate            (PowerShell: .venv\Scripts\Activate.ps1)
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Select the `.venv` interpreter in VS Code (Ctrl+Shift+P -> Python: Select Interpreter).

## 12. Execution
1. Put `matches.csv` and `deliveries.csv` in `data/raw/` (already included in this package).
2. Run the preprocessing pipeline:
   ```
   python run_pipeline.py
   ```
   Expected output:
   ```
   IPL preprocessing pipeline
   ------------------------------------------------------------
   matches     rows:     577 ->     577 | columns: 18 -> 26
   deliveries  rows: 136,598 -> 136,598 | columns: 21 -> 41
   Validation  : 28 checks, 0 failed, 1 warnings
     [WARN] no innings has more than 120 legal deliveries: ... (165, 1) ...
   Raw files   : unchanged
   Saved       : data\processed\cleaned_matches.csv
                 data\processed\cleaned_deliveries.csv
                 reports\data_quality_report.md
                 reports\analysis_summary.md
   Done in 3.1s
   ```
3. Start the dashboard:
   ```
   streamlit run app.py
   ```
   Expected output (the browser opens automatically):
   ```
     You can now view your Streamlit app in your browser.

     Local URL: http://localhost:8501
     Network URL: http://192.168.x.x:8501
   ```
   If the cleaned files are missing, the dashboard runs the pipeline automatically on first start.
4. Run the tests: `python -m pytest` (56 tests).
5. Notebooks: open `notebooks/*.ipynb` in VS Code (already executed, outputs included).

**Troubleshooting**
| Problem | Fix |
|---|---|
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again |
| `'python' is not recognized` | reinstall Python with "Add to PATH", or use `py` |
| `ModuleNotFoundError: src` | run commands from the folder that contains `app.py` |
| `ModuleNotFoundError: pandas/streamlit` | the venv is not active, or `pip install -r requirements.txt` did not finish |
| `FileNotFoundError ... data/raw` | copy both CSV files into `data\raw\` |
| `st.navigation` / `st.Page` missing | upgrade: `pip install -U streamlit` (needs 1.36 or newer) |
| Port 8501 in use | `streamlit run app.py --server.port 8502` |
| Fonts look different offline | the theme loads Barlow from Google Fonts; offline it falls back to a system font |

## 13. Results and insights
Computed from the data (`reports/analysis_summary.md` has the full list):
- 577 matches, 175,372 runs and 6,707 wickets in regular innings; average first-innings score **159.1**
  (range by season 150.3 in 2009 to 165.3 in 2015).
- **Chennai Super Kings** has the best win percentage among established franchises (60.3%), then **Mumbai
  Indians** (57.1%); Mumbai Indians have the most wins (80).
- Top run scorer **V Kohli** (4,110); top wicket taker **SL Malinga** (143); highest score **CH Gayle 175\*** off 66
  balls; best bowling **Sohail Tanvir 6/14**; highest team total **RCB 263** (2013).
- Chasing teams won **55.1%** of matches decided in regular play (p = 0.017). The toss winner won only
  **50.7%** (p = 0.77): no measurable advantage from the toss alone. Home teams won 54.0% (p = 0.099, not
  conclusive at 5%).
- Scoring accelerates in the death overs: **9.68** runs per over vs 7.44 (powerplay) and 7.53 (middle overs).

## 14. Limitations
- Only seasons 2008-2016 are available; later seasons and the playoff stage are not identified in the data.
- No playing XIs: "matches played" counts matches where a player batted or bowled, so fielding-only
  appearances are missed.
- Franchise names are historical; no franchise-lineage merging (e.g. Deccan Chargers vs Sunrisers Hyderabad).
- Home/away is inferred, not recorded: 47 matches stay unclassified and 77 abroad matches are neutral.
- Fours and sixes are counted from the runs off the bat, which cannot separate boundaries from run fours.
- Statistical tests show association within this period; they do not prove cause.

## 15. Future scope
Add seasons after 2016; ball-by-ball win-probability models; player-vs-bowler matchups; playoff and venue-pitch
metadata; deployment to Streamlit Community Cloud; scheduled data refresh.

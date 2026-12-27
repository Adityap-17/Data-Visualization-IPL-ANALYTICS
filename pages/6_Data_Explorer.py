"""Page 6 - Data Explorer: browse and download the cleaned datasets."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import dashboard_utils as du  # noqa: E402

bundle = du.get_data()
du.page_header("Data explorer", "Browse the cleaned datasets behind the dashboard and download them as CSV.")

seasons = du.active_seasons(bundle)
DATASETS = ["Matches", "Deliveries (every ball)", "Batting innings", "Bowling innings", "Innings summary"]
choice = st.sidebar.selectbox("Dataset", DATASETS, key=du.wkey("explorer_dataset"))
teams = du.sidebar_multiselect("Teams", bundle.teams, "explorer_teams",
                               help="Rows involving these teams (batting or bowling side).")


def build_frame(name: str, seasons: tuple, teams: tuple) -> pd.DataFrame:
    """Filtered dataset. Deliveries come from the full cleaned file (super overs included)."""
    if name == "Matches":
        df = bundle.matches[bundle.matches["season"].isin(seasons)]
        return df[df["team1"].isin(teams) | df["team2"].isin(teams)] if teams else df
    if name == "Deliveries (every ball)":
        df = du.get_full_deliveries()
        df = df[df["season"].isin(seasons)]
        return df[df["batting_team"].isin(teams) | df["bowling_team"].isin(teams)] if teams else df
    if name == "Batting innings":
        df = bundle.bat[bundle.bat["season"].isin(seasons)]
        return df[df["team"].isin(teams)] if teams else df
    if name == "Bowling innings":
        df = bundle.bowl[bundle.bowl["season"].isin(seasons)]
        return df[df["team"].isin(teams)] if teams else df
    df = bundle.innings[bundle.innings["season"].isin(seasons)]
    return df[df["batting_team"].isin(teams) | df["bowling_team"].isin(teams)] if teams else df


@st.cache_data(show_spinner="Preparing CSV...")
def csv_bytes(name: str, seasons: tuple, teams: tuple) -> bytes:
    return build_frame(name, seasons, teams).to_csv(index=False).encode("utf-8")


frame = build_frame(choice, seasons, teams)
du.stop_if_empty(frame, "No rows for the current filters. Widen the season or team selection.")
du.filter_caption(seasons, bundle)
du.kpi_cards([("Rows", len(frame), "after filters"), ("Columns", frame.shape[1], choice, "cyan")])
st.write("")

columns = st.multiselect("Columns to show", list(frame.columns), default=list(frame.columns[:12]),
                         key=du.wkey("explorer_columns"))
search = st.text_input("Search text (any column shown)", key=du.wkey("explorer_search"))
view = frame[columns] if columns else frame
if search:
    mask = view.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
    view = view[mask]
    st.caption(f"{len(view):,} rows match '{search}'.")
if view.empty:
    st.info("No rows match the search.")
else:
    du.table(view.head(1000), height=480)
    if len(view) > 1000:
        st.caption(f"Showing the first 1,000 of {len(view):,} rows. The download contains all filtered rows "
                   "and all columns.")
st.download_button("Download filtered data as CSV", csv_bytes(choice, seasons, teams),
                   file_name=f"ipl_{choice.split()[0].lower()}_{seasons[0]}_{seasons[-1]}.csv",
                   mime="text/csv", key="dl_explorer")
du.note("Missing values are real gaps (for example no winner in a no-result match), not zeros. "
        "The deliveries dataset includes super overs; flag column: is_super_over.")

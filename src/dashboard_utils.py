"""Shared Streamlit helpers: cached data bundle, filters, theme CSS, widgets.

This is the only module (besides app.py and pages/) that imports Streamlit.
Analytical code lives in the other ``src`` modules and stays framework-free.
"""
from __future__ import annotations

import html
import inspect
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from . import config as cfg
from .calculations import (batting_innings, batting_summary, bowling_innings,
                           bowling_summary)
from .data_loader import load_clean_deliveries, load_clean_matches
from .feature_engineering import enrich_matches, innings_summary, regular_deliveries

T = cfg.THEME
RESET_COUNTER_KEY = "reset_count"

DATA_SOURCE_NOTE = (
    "Source: Kaggle IPL matches and deliveries datasets (seasons 2008-2016). "
    "Cleaned by this project's pipeline; super overs are excluded from innings statistics."
)


# --------------------------------------------------------------------------- #
# Version-tolerant widget helpers
# --------------------------------------------------------------------------- #
def _supports_stretch(fn) -> bool:
    param = inspect.signature(fn).parameters.get("width")
    return param is not None and ("Width" in str(param.annotation) or "stretch" in str(param.annotation))


_PLOT_STRETCH = _supports_stretch(st.plotly_chart)
_TABLE_STRETCH = _supports_stretch(st.dataframe)
_PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


def plot(fig, key: str | None = None) -> None:
    """Show a Plotly figure at full width."""
    if _PLOT_STRETCH:
        st.plotly_chart(fig, width="stretch", key=key, config=_PLOT_CONFIG)
    else:
        st.plotly_chart(fig, use_container_width=True, key=key, config=_PLOT_CONFIG)


def table(df: pd.DataFrame, height: int | None = None) -> None:
    """Show a DataFrame at full width with sensible rounding."""
    shown = df.copy()
    for col in shown.select_dtypes("float").columns:
        shown[col] = shown[col].round(2)
    kwargs = {"hide_index": True}
    if height:
        kwargs["height"] = height
    if _TABLE_STRETCH:
        st.dataframe(shown, width="stretch", **kwargs)
    else:
        st.dataframe(shown, use_container_width=True, **kwargs)


def csv_download(df: pd.DataFrame, filename: str, key: str, label: str = "Download CSV") -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=filename,
                       mime="text/csv", key=key)


def data_block(df: pd.DataFrame, title: str, filename: str, key: str) -> None:
    """Collapsible table of the data behind a chart, with a CSV download."""
    with st.expander(f"Data behind this chart: {title}"):
        if df.empty:
            st.info("No rows for the current filters.")
            return
        table(df, height=min(420, 38 + 35 * len(df)))
        csv_download(df, filename, key)


# --------------------------------------------------------------------------- #
# Theme and layout
# --------------------------------------------------------------------------- #
def inject_css() -> None:
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@600;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Barlow', 'Segoe UI', Roboto, sans-serif; }}
.stApp {{ background: radial-gradient(1200px 500px at 85% -10%, #1B2460 0%, {T['bg']} 60%); }}
section[data-testid="stSidebar"] {{ background: {T['panel']}; border-right: 1px solid {T['border']}; }}
.block-container {{ padding-top: 4.2rem; max-width: 1280px; }}
h1, h2, h3, h4 {{ font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif !important; letter-spacing: .2px; }}
h2, h3 {{ color: {T['text']}; margin-top: 1.4rem; }}
.page-title {{ font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif; font-weight: 700;
  font-size: 2.6rem; line-height: 1.05; color: {T['text']}; margin: 0; }}
.page-title::after {{ content: ''; display: block; width: 64px; height: 4px; margin-top: 10px;
  background: {T['orange']}; border-radius: 2px; }}
.page-sub {{ color: {T['muted']}; margin: 12px 0 22px 0; font-size: 1.05rem; max-width: 70ch; }}
.kpi {{ background: {T['panel']}; border: 1px solid {T['border']}; border-left: 4px solid {T['orange']};
  border-radius: 6px; padding: 14px 18px 12px 18px; height: 100%; }}
.kpi .label {{ color: {T['muted']}; font-size: .95rem; font-weight: 500; }}
.kpi .value {{ font-family: 'Barlow Condensed', 'Arial Narrow', sans-serif; font-weight: 700;
  font-size: 2.7rem; line-height: 1.1; color: {T['text']}; font-variant-numeric: tabular-nums; }}
.kpi .note {{ color: {T['muted']}; font-size: .85rem; }}
.kpi.gold {{ border-left-color: {T['gold']}; }} .kpi.cyan {{ border-left-color: {T['cyan']}; }}
.kpi.green {{ border-left-color: {T['green']}; }}
.note-box {{ background: {T['panel']}; border: 1px solid {T['border']}; border-radius: 6px;
  padding: 10px 14px; color: {T['muted']}; font-size: .92rem; margin: 6px 0 14px 0; }}
div[data-testid="stExpander"] {{ border: 1px solid {T['border']}; border-radius: 6px; background: {T['panel']}; }}
footer {{ visibility: hidden; }}
@media (max-width: 640px) {{ .page-title {{ font-size: 2rem; }} .kpi .value {{ font-size: 2.1rem; }} }}
</style>""", unsafe_allow_html=True)


def page_header(title: str, subtitle: str) -> None:
    inject_css()
    st.markdown(f"<div class='page-title'>{html.escape(title)}</div>"
                f"<div class='page-sub'>{html.escape(subtitle)}</div>", unsafe_allow_html=True)


def kpi_cards(items: list[tuple]) -> None:
    """Scoreboard-style tiles. Each item: (label, value, note, accent)."""
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        label, value, note = item[0], item[1], item[2] if len(item) > 2 else ""
        accent = item[3] if len(item) > 3 else ""
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            value = f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
        col.markdown(f"<div class='kpi {accent}'><div class='label'>{html.escape(str(label))}</div>"
                     f"<div class='value'>{html.escape(str(value))}</div>"
                     f"<div class='note'>{html.escape(str(note))}</div></div>",
                     unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f"<div class='note-box'>{html.escape(text)}</div>", unsafe_allow_html=True)


def format_value(value, digits: int = 2, suffix: str = "") -> str:
    """Show unavailable values as 'n/a', never as zero."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "n/a"
    if isinstance(value, str):
        return value + suffix
    return f"{value:,.{digits}f}{suffix}"


# --------------------------------------------------------------------------- #
# Data bundle (loaded once, shared read-only across pages and sessions)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DataBundle:
    matches: pd.DataFrame      # cleaned matches + innings scores + host info
    deliveries: pd.DataFrame   # regular-innings deliveries (no super overs), slim columns
    innings: pd.DataFrame      # one row per regular innings
    bat: pd.DataFrame          # batting innings (one row per batter per innings)
    bowl: pd.DataFrame         # bowling innings
    seasons: list
    teams: list
    venues: list
    players: list


_DELIVERY_COLUMNS = [
    "match_id", "season", "inning", "over", "ball", "phase", "batting_team", "bowling_team",
    "batter", "non_striker", "bowler", "batsman_runs", "total_runs", "bowler_runs_conceded",
    "is_legal_delivery", "batter_faced", "is_batter_out", "is_bowler_wicket",
    "player_dismissed", "dismissal_kind", "is_super_over",
]


def ensure_clean_data() -> None:
    """Run the preprocessing pipeline automatically if cleaned files are missing."""
    if cfg.CLEAN_MATCHES.exists() and cfg.CLEAN_DELIVERIES.exists():
        return
    if not (cfg.RAW_MATCHES.exists() and cfg.RAW_DELIVERIES.exists()):
        st.error("Dataset files not found. Put `matches.csv` and `deliveries.csv` in "
                 "`data/raw/`, then run `python run_pipeline.py`.")
        st.stop()
    from .analysis_report import write_analysis_summary
    from .data_cleaning import run_pipeline
    with st.spinner("First run: cleaning the raw datasets (about 10 seconds)..."):
        run_pipeline()
        write_analysis_summary()


@st.cache_resource(show_spinner="Loading IPL data...")
def get_data() -> DataBundle:
    ensure_clean_data()
    matches_clean = load_clean_matches()
    deliveries_clean = load_clean_deliveries()
    matches = enrich_matches(matches_clean, deliveries_clean)
    reg = regular_deliveries(deliveries_clean)[_DELIVERY_COLUMNS].reset_index(drop=True)
    bat, bowl = batting_innings(reg), bowling_innings(reg)
    return DataBundle(
        matches=matches, deliveries=reg, innings=innings_summary(deliveries_clean),
        bat=bat, bowl=bowl,
        seasons=sorted(matches["season"].unique().tolist()),
        teams=sorted(set(matches["team1"]) | set(matches["team2"])),
        venues=sorted(matches["venue"].unique().tolist()),
        players=sorted(set(bat["player"]) | set(bowl["player"])))


@st.cache_resource(show_spinner="Loading full ball-by-ball data...")
def get_full_deliveries() -> pd.DataFrame:
    ensure_clean_data()
    return load_clean_deliveries()


# --------------------------------------------------------------------------- #
# Filters
# --------------------------------------------------------------------------- #
def wkey(name: str) -> str:
    """Widget key for a filter. It changes after a reset, which recreates the widget
    at its default value (deleting session state alone does not clear a browser widget)."""
    return f"flt_{name}_{st.session_state.get(RESET_COUNTER_KEY, 0)}"


def render_global_sidebar(bundle: DataBundle) -> None:
    """Sidebar controls shown on every page (called once from app.py)."""
    st.sidebar.markdown("### Filters")
    st.sidebar.multiselect("Seasons", options=bundle.seasons, default=bundle.seasons,
                           key=wkey("seasons"),
                           help="Applies to every page. Clear it to see nothing; reset to see all.")
    st.sidebar.button("Reset all filters", on_click=reset_filters, key="reset_filters_btn")
    st.sidebar.markdown("---")


def reset_filters() -> None:
    """Button callback: bump the counter so every filter widget starts again from its default."""
    st.session_state[RESET_COUNTER_KEY] = st.session_state.get(RESET_COUNTER_KEY, 0) + 1


def render_data_source_sidebar() -> None:
    st.sidebar.caption(DATA_SOURCE_NOTE)


def active_seasons(bundle: DataBundle) -> tuple:
    """Seasons chosen in the global filter (all seasons when none is stored yet)."""
    selected = st.session_state.get(wkey("seasons"), bundle.seasons)
    if not selected:
        st.warning("No season selected. Choose at least one season in the sidebar filter, "
                   "or press 'Reset all filters'.")
        st.stop()
    return tuple(sorted(selected))


def sidebar_multiselect(label: str, options: list, key: str, help: str | None = None) -> tuple:
    chosen = st.sidebar.multiselect(label, options=options, default=[], key=wkey(key), help=help)
    return tuple(chosen)


def filter_matches(bundle: DataBundle, seasons: tuple, teams: tuple = (), venues: tuple = ()) -> pd.DataFrame:
    m = bundle.matches
    mask = m["season"].isin(seasons)
    if teams:
        mask &= m["team1"].isin(teams) | m["team2"].isin(teams)
    if venues:
        mask &= m["venue"].isin(venues)
    return m[mask]


def filter_innings(bundle: DataBundle, match_ids) -> pd.DataFrame:
    return bundle.innings[bundle.innings["match_id"].isin(match_ids)]


def stop_if_empty(df: pd.DataFrame, message: str = "No matches meet the current filters. "
                  "Widen the season, team or venue selection.") -> None:
    if df.empty:
        st.info(message)
        st.stop()


def filter_caption(seasons: tuple, bundle: DataBundle, extra: str = "") -> None:
    span = (f"all {len(seasons)} seasons ({seasons[0]}-{seasons[-1]})" if len(seasons) == len(bundle.seasons)
            else f"seasons: {', '.join(str(s) for s in seasons)}")
    st.caption(f"Showing {span}. {extra}".strip())


# --------------------------------------------------------------------------- #
# Cached player tables (keyed by filter values, not by large DataFrames)
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def batting_table(seasons: tuple, teams: tuple = ()) -> pd.DataFrame:
    bi = get_data().bat
    mask = bi["season"].isin(seasons)
    if teams:
        mask &= bi["team"].isin(teams)
    return batting_summary(bi[mask])


@st.cache_data(show_spinner=False)
def bowling_table(seasons: tuple, teams: tuple = ()) -> pd.DataFrame:
    bw = get_data().bowl
    mask = bw["season"].isin(seasons)
    if teams:
        mask &= bw["team"].isin(teams)
    return bowling_summary(bw[mask])


def player_innings(bundle: DataBundle, seasons: tuple, teams: tuple = ()) -> tuple:
    """Filtered batting and bowling innings tables."""
    bi, bw = bundle.bat, bundle.bowl
    bi = bi[bi["season"].isin(seasons) & (bi["team"].isin(teams) if teams else True)]
    bw = bw[bw["season"].isin(seasons) & (bw["team"].isin(teams) if teams else True)]
    return bi, bw

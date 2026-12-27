"""Plotly chart builders. They only draw: every number is computed elsewhere.

All functions return a ``plotly.graph_objects.Figure`` styled with the shared
dark theme. Titles and axis labels are always set explicitly.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import config as cfg

T = cfg.THEME
FONT = "Barlow, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
SEQUENCE = [T["orange"], T["cyan"], T["gold"], T["green"], "#A78BFA", "#F472B6",
            "#60A5FA", "#FB7185", "#2DD4BF", "#FBBF24"]


def style(fig: go.Figure, title: str | None = None, height: int = 420,
          legend: bool = True) -> go.Figure:
    """Apply the shared dark theme."""
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=18, color=T["text"])) if title else None,
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=T["text"], size=13),
        margin=dict(l=10, r=20, t=55 if title else 20, b=10),
        colorway=SEQUENCE, showlegend=legend,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=T["muted"])),
        hoverlabel=dict(bgcolor=T["panel_alt"], bordercolor=T["border"],
                        font=dict(family=FONT, color=T["text"])),
    )
    grid = dict(gridcolor=T["border"], zerolinecolor=T["border"], linecolor=T["border"],
                tickfont=dict(color=T["muted"]), title_font=dict(color=T["muted"]))
    fig.update_xaxes(**grid)
    fig.update_yaxes(**grid)
    return fig


def empty_figure(message: str = "No data for the current filters") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=16, color=T["muted"]))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, height=280, legend=False)


def _team_map(df: pd.DataFrame, column: str | None):
    if column and column in df and set(df[column].dropna()) <= set(cfg.TEAM_COLORS):
        return cfg.TEAM_COLORS
    return None


# --------------------------------------------------------------------------- #
# Generic builders
# --------------------------------------------------------------------------- #
def line_chart(df: pd.DataFrame, x: str, y: str, title: str, x_label: str, y_label: str,
               color: str | None = None, height: int = 380, hover: dict | None = None) -> go.Figure:
    if df.empty:
        return empty_figure()
    fig = px.line(df, x=x, y=y, color=color, markers=True, hover_data=hover,
                  color_discrete_map=_team_map(df, color), color_discrete_sequence=SEQUENCE)
    fig.update_traces(line=dict(width=3), marker=dict(size=8))
    if color is None:
        fig.update_traces(line_color=T["orange"], marker_color=T["orange"])
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label)
    fig.update_xaxes(dtick=1 if pd.api.types.is_integer_dtype(df[x]) else None)
    return style(fig, title, height, legend=color is not None)


def bar_chart(df: pd.DataFrame, x: str, y: str, title: str, x_label: str, y_label: str,
              color: str | None = None, barmode: str = "group", height: int = 380,
              text: str | None = None, hover: dict | None = None,
              color_map: dict | None = None) -> go.Figure:
    if df.empty:
        return empty_figure()
    fig = px.bar(df, x=x, y=y, color=color, barmode=barmode, text=text, hover_data=hover,
                 color_discrete_map=color_map or _team_map(df, color),
                 color_discrete_sequence=SEQUENCE)
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label)
    if text:
        fig.update_traces(textposition="outside", cliponaxis=False)
    if color is None:
        fig.update_traces(marker_color=T["orange"])
    return style(fig, title, height, legend=color is not None)


def hbar_chart(df: pd.DataFrame, x: str, y: str, title: str, x_label: str, y_label: str,
               color: str | None = None, height: int | None = None, text: str | None = None,
               hover: dict | None = None, color_map: dict | None = None,
               single_color: str | None = None) -> go.Figure:
    """Horizontal ranking chart; the largest value is drawn at the top."""
    if df.empty:
        return empty_figure()
    data = df.sort_values(x, ascending=True)
    fig = px.bar(data, x=x, y=y, orientation="h", color=color, text=text, hover_data=hover,
                 color_discrete_map=color_map or _team_map(data, color or y),
                 color_discrete_sequence=SEQUENCE)
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label,
                      yaxis=dict(categoryorder="array", categoryarray=list(data[y])))
    if text:
        fig.update_traces(textposition="outside", cliponaxis=False)
        # Headroom so labels on the longest bars are not cut off at the plot edge.
        fig.update_xaxes(range=[0, float(data[x].max()) * 1.28])
    if color is None and single_color is None:
        fig.update_traces(marker_color=T["orange"])
    elif single_color:
        fig.update_traces(marker_color=single_color)
    # A legend would only repeat the axis labels when colour is just the category itself.
    return style(fig, title, height or max(320, 34 * len(data) + 110),
                 legend=color is not None and color != y)


def scatter_chart(df: pd.DataFrame, x: str, y: str, title: str, x_label: str, y_label: str,
                  hover_name: str, hover: dict, size: str | None = None,
                  height: int = 480) -> go.Figure:
    if df.empty:
        return empty_figure()
    fig = px.scatter(df, x=x, y=y, size=size, hover_name=hover_name, hover_data=hover,
                     size_max=22, opacity=0.85)
    fig.update_traces(marker=dict(color=T["orange"], line=dict(width=1, color=T["bg"])))
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label)
    return style(fig, title, height, legend=False)


def donut_chart(labels: list, values: list, title: str, colors: list | None = None) -> go.Figure:
    if not sum(values):
        return empty_figure()
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.55, sort=False,
                           marker=dict(colors=colors or [T["orange"], T["cyan"]],
                                       line=dict(color=T["bg"], width=3)),
                           textinfo="label+percent", textfont=dict(size=14)))
    return style(fig, title, 360, legend=False)


def histogram_chart(values: pd.Series, title: str, x_label: str, nbins: int = 20) -> go.Figure:
    if values.empty:
        return empty_figure()
    fig = px.histogram(values, nbins=nbins)
    fig.update_traces(marker_color=T["orange"], marker_line=dict(color=T["bg"], width=1))
    fig.update_layout(xaxis_title=x_label, yaxis_title="Number of matches", bargap=0.05)
    return style(fig, title, 340, legend=False)


def heatmap_chart(matrix: pd.DataFrame, title: str, x_label: str, y_label: str,
                  value_label: str = "Win %") -> go.Figure:
    if matrix.empty:
        return empty_figure()
    fig = go.Figure(go.Heatmap(
        z=matrix.values, x=[str(c) for c in matrix.columns], y=list(matrix.index),
        colorscale=[[0, T["panel"]], [0.5, "#7C3AED"], [1, T["orange"]]],
        colorbar=dict(title=value_label, tickfont=dict(color=T["muted"])),
        hovertemplate="%{y}<br>Season %{x}<br>" + value_label + ": %{z:.1f}<extra></extra>",
        xgap=2, ygap=2))
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label)
    return style(fig, title, max(360, 34 * len(matrix) + 120), legend=False)


# --------------------------------------------------------------------------- #
# Chart-specific builders
# --------------------------------------------------------------------------- #
def win_percentage_chart(summary: pd.DataFrame) -> go.Figure:
    df = summary.copy()
    df["label"] = df["win_pct"].round(1).astype(str) + "%"
    return hbar_chart(df, "win_pct", "team", "Win percentage by team", "Win percentage (%)",
                      "Team", color="team", text="label",
                      hover={"played": True, "won": True, "win_pct": ":.1f", "team": False})


def toss_conversion_chart(by_team: pd.DataFrame) -> go.Figure:
    df = by_team.copy()
    df["label"] = df["conversion_pct"].round(1).astype(str) + "%"
    fig = hbar_chart(df, "conversion_pct", "team", "Toss win to match win conversion",
                     "Matches won after winning the toss (%)", "Team", color="team", text="label",
                     hover={"tosses_won": True, "won_after_toss": True, "conversion_pct": ":.1f",
                            "team": False})
    fig.add_vline(x=50, line_dash="dot", line_color=T["muted"])
    return fig


def home_away_chart(summary: pd.DataFrame) -> go.Figure:
    if summary.empty:
        return empty_figure()
    order = (summary[summary["location"] == "Home"].sort_values("win_pct", ascending=False)["team"].tolist()
             + [t for t in summary["team"].unique()
                if t not in set(summary[summary["location"] == "Home"]["team"])])
    fig = px.bar(summary, x="team", y="win_pct", color="location", barmode="group",
                 category_orders={"team": order},
                 color_discrete_map={"Home": T["orange"], "Away": T["cyan"]},
                 hover_data={"played": True, "won": True, "win_pct": ":.1f"})
    fig.update_layout(xaxis_title="Team", yaxis_title="Win percentage (%)", legend_title="")
    fig.update_xaxes(tickangle=-35)
    return style(fig, "Home vs away win percentage", 440)


def phase_chart(phases: pd.DataFrame, metric: str = "run_rate") -> go.Figure:
    labels = {"run_rate": "Run rate (runs per over)", "runs": "Total runs",
              "legal_balls": "Legal balls"}
    df = phases.copy()
    df["phase"] = df["phase"].astype(str)
    df["label"] = df[metric].round(2 if metric == "run_rate" else 0).astype(str)
    fig = px.bar(df, x="phase", y=metric, text="label",
                 hover_data={"runs": ":,", "legal_balls": ":,", "run_rate": ":.2f", "label": False},
                 color="phase", color_discrete_map={"Powerplay": T["cyan"], "Middle": T["gold"],
                                                    "Death": T["orange"]})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title="Phase of the innings", yaxis_title=labels[metric])
    return style(fig, f"{labels[metric]} by phase", 380, legend=False)


def venue_chart(venues: pd.DataFrame, top_n: int = 15) -> go.Figure:
    df = venues.head(top_n).copy()
    df["label"] = df["avg_first_innings"].round(1).astype(str) + "  (n=" + df["matches"].astype(str) + ")"
    return hbar_chart(df, "avg_first_innings", "venue", "Average first-innings score by venue",
                      "Average first-innings score (runs)", "Venue", text="label",
                      hover={"matches": True, "avg_first_innings": ":.1f",
                             "avg_second_innings": ":.1f", "label": False}, single_color=T["orange"])

"""Load raw and cleaned IPL datasets.

This module is framework-agnostic (no Streamlit). The dashboard wraps these
functions in its own cache.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import config as cfg


def _require(path: Path, hint: str) -> Path:
    if not Path(path).exists():
        raise FileNotFoundError(f"File not found: {path}\n{hint}")
    return Path(path)


# --------------------------------------------------------------------------- #
# Raw data (never modified)
# --------------------------------------------------------------------------- #
def read_raw_matches(path: Path = cfg.RAW_MATCHES) -> pd.DataFrame:
    path = _require(path, "Place matches.csv in data/raw/.")
    return pd.read_csv(path)


def read_raw_deliveries(path: Path = cfg.RAW_DELIVERIES) -> pd.DataFrame:
    path = _require(path, "Place deliveries.csv in data/raw/.")
    return pd.read_csv(path, low_memory=False)


# --------------------------------------------------------------------------- #
# Cleaned data
# --------------------------------------------------------------------------- #
_PIPELINE_HINT = "Run the preprocessing pipeline first:  python run_pipeline.py"


def load_clean_matches(path: Path = cfg.CLEAN_MATCHES) -> pd.DataFrame:
    """Cleaned matches with dtypes restored (dates, booleans)."""
    path = _require(path, _PIPELINE_HINT)
    df = pd.read_csv(path, parse_dates=cfg.MATCH_DATE_COLUMNS)
    for col in cfg.MATCH_BOOL_COLUMNS:
        df[col] = df[col].astype(bool)
    for col in cfg.MATCH_NULLABLE_BOOL_COLUMNS:
        # Missing means "not applicable" (no-result match), not False.
        df[col] = df[col].astype("boolean")
    return df


def load_clean_deliveries(path: Path = cfg.CLEAN_DELIVERIES) -> pd.DataFrame:
    """Cleaned deliveries with dtypes restored (dates, booleans)."""
    path = _require(path, _PIPELINE_HINT)
    df = pd.read_csv(path, parse_dates=cfg.DELIVERY_DATE_COLUMNS, low_memory=False)
    for col in cfg.DELIVERY_BOOL_COLUMNS:
        df[col] = df[col].astype(bool)
    return df

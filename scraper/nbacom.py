"""
Small helper for NBA.com's stats API (stats.nba.com/stats/<endpoint>).

Same rules as nba_shooting.py: browser-like headers, a few retries, and it
often refuses cloud servers (GitHub Actions), so callers keep a cache and fall
back to it. Columns are always looked up by NAME, so if NBA.com renames one
the error says exactly which column is missing.
"""

from __future__ import annotations

import time

import pandas as pd
import requests

from nba_shooting import HEADERS

BASE = "https://stats.nba.com/stats/"


def get(endpoint: str, params: dict, tries: int = 3) -> dict:
    last_err = None
    for attempt in range(tries):
        try:
            r = requests.get(BASE + endpoint, params=params, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as err:  # noqa: BLE001
            last_err = err
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"NBA.com {endpoint} failed: {last_err}")


def frame(payload: dict, index: int = 0) -> pd.DataFrame:
    """resultSets[index] -> DataFrame with NBA.com's column names."""
    rs = payload.get("resultSets") or payload.get("resultSet")
    if isinstance(rs, dict):
        rs = [rs]
    s = rs[index]
    return pd.DataFrame(s["rowSet"], columns=s["headers"])


def need(df: pd.DataFrame, cols: list[str], what: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"NBA.com {what}: expected column(s) {missing} not found. Got: {list(df.columns)[:25]}")

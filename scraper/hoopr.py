"""
hoopR / sportsdataverse NBA data (ESPN box scores, schedules, play-by-play).

Free parquet files on GitHub, updated daily by the sportsdataverse project:
https://github.com/sportsdataverse/sportsdataverse-data/releases

Used by quadrants.py (who played each game) and excitement.py (win probability and
how exciting each game was). Files are cached in data/hoopr/ (not committed to git);
a fresh copy is downloaded when the cached one is older than a few hours.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "hoopr"
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
FILES = {
    "player_box": ("espn_nba_player_boxscores", "player_box_{y}.parquet"),
    "team_box": ("espn_nba_team_boxscores", "team_box_{y}.parquet"),
    "schedule": ("espn_nba_schedules", "nba_schedule_{y}.parquet"),
    "pbp": ("espn_nba_pbp", "play_by_play_{y}.parquet"),
}

# ESPN spells a couple of team names differently from Basketball-Reference
TEAM_ALIASES = {"LA Clippers": "Los Angeles Clippers"}


def path_for(kind: str, season: int) -> Path:
    return CACHE / FILES[kind][1].format(y=season)


def load(kind: str, season: int, offline: bool = False, max_age_hours: float = 4.0,
         columns: list[str] | None = None) -> pd.DataFrame | None:
    """Return the parquet for one season (season = the year it ends, e.g. 2027 for 2026-27).
    Downloads it when the cache is missing or stale; falls back to the cache if the download fails."""
    tag, _ = FILES[kind]
    path = path_for(kind, season)
    stale = (not path.exists()) or (time.time() - path.stat().st_mtime > max_age_hours * 3600)
    if stale and not offline:
        try:
            r = requests.get(f"{BASE}/{tag}/{path.name}", timeout=180)
            r.raise_for_status()
            CACHE.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.replace(path)
        except Exception as err:  # noqa: BLE001
            print(f"hoopR: could not download {path.name} ({err}); using cache if present")
    if not path.exists():
        return None
    return pd.read_parquet(path, columns=columns)


def team_name(espn_display_name: str) -> str:
    return TEAM_ALIASES.get(espn_display_name, espn_display_name)

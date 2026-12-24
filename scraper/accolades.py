"""
Recent All-Stars and All-NBA picks, for the Schedule's star list ("proven stars").

Sources (Basketball-Reference, about 5 requests, refreshed every 30 days):
    awards/all_league.html        every All-NBA team, one page
    allstar/NBA_<year>.html       each All-Star Game (players listed in the box scores,
                                  including injured selections listed as did-not-play)

Saved to data/accolades.csv so a failed download just reuses the last good copy.
WINDOW = the last 4 completed seasons (2022-23 .. 2025-26 for the 2026-27 season).
"""

from __future__ import annotations

import io
import re
import time
from pathlib import Path

import pandas as pd
import requests

from espn import norm_name

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "accolades.csv"
WINDOW = 4
MAX_AGE_DAYS = 30
UA = {"User-Agent": "Mozilla/5.0 (TheClinik stats project)"}
PLAYER_LINK = re.compile(r'href="/players/[a-z]/[a-z0-9]+\.html"[^>]*>([^<]+)</a>')


def _get(url: str) -> str:
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    return r.content.decode("utf-8", errors="replace").replace("<!--", "").replace("-->", "")


def fetch_all_nba(seasons: list[int]) -> list[dict]:
    html = _get("https://www.basketball-reference.com/awards/all_league.html")
    t = pd.read_html(io.StringIO(html), attrs={"id": "awards_all_league"})[0]
    if isinstance(t.columns, pd.MultiIndex):
        t.columns = t.columns.get_level_values(-1)
    out = []
    for _, row in t.iterrows():
        season = str(row.iloc[0])
        m = re.match(r"(\d{4})-(\d{2})", season)
        if not m or str(row.iloc[1]) != "NBA":
            continue
        end = int(m.group(1)) + 1
        if end not in seasons:
            continue
        team = str(row.iloc[2])                      # 1st / 2nd / 3rd
        for cell in row.iloc[3:]:
            if isinstance(cell, str) and cell.strip():
                name = re.sub(r"\s+[CFG]$", "", cell.strip())   # "Nikola Jokić C" -> "Nikola Jokić"
                out.append({"player": name, "reason": f"All-NBA {team} Team {end}", "season": end})
    return out


def fetch_all_star(year: int) -> list[dict]:
    html = _get(f"https://www.basketball-reference.com/allstar/NBA_{year}.html")
    names = sorted(set(PLAYER_LINK.findall(html)))
    return [{"player": n, "reason": f"All-Star {year}", "season": year} for n in names]


def load(current_season: int, offline: bool = False) -> pd.DataFrame:
    """Columns: player, key, reason, season. Newest accolade first per player."""
    fresh = CACHE.exists() and time.time() - CACHE.stat().st_mtime < MAX_AGE_DAYS * 86400
    if not fresh and not offline:
        seasons = list(range(current_season - WINDOW, current_season))
        rows = []
        try:
            rows += fetch_all_nba(seasons)
            for y in seasons:
                time.sleep(4)                         # Basketball-Reference: under 20 requests a minute
                rows += fetch_all_star(y)
            df = pd.DataFrame(rows)
            if len(df) > 40:                          # sanity check before replacing the cache
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                df.to_csv(CACHE, index=False)
                print(f"Accolades: {df['player'].nunique()} recent All-Stars / All-NBA players")
        except Exception as err:  # noqa: BLE001
            print(f"Accolades: download failed ({err}); using the saved list")
    if not CACHE.exists():
        return pd.DataFrame(columns=["player", "key", "reason", "season"])
    df = pd.read_csv(CACHE)
    df["key"] = df["player"].map(norm_name)
    # All-NBA outranks All-Star in the same season when picking the label to show
    df["rank"] = df["reason"].str.startswith("All-NBA").astype(int)
    df = df.sort_values(["season", "rank"], ascending=False).drop_duplicates("key")
    return df[["player", "key", "reason", "season"]]

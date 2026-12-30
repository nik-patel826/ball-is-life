"""
Play types (Synergy) from NBA.com: points per possession by how the
possession was used.

    https://stats.nba.com/stats/synergyplaytypes
        PlayerOrTeam = T (teams) or P (players)
        TypeGrouping = offensive, or defensive (what opponents scored)
        PlayType     = Transition, Isolation, PRBallHandler, ...

Teams get both sides (20 calls). Players get offense only (10 calls).
Everything here is already "per possession":
    PPP        points per possession of that type
    frequency  share of all possessions that were this type (POSS_PCT)

Cached in data/playtypes_team_cache.csv and data/playtypes_player_cache.csv;
when NBA.com can't be reached the last good pull is used.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import nbacom
from nba_shooting import TEAM_NAME_BY_ID, season_string

ROOT = Path(__file__).resolve().parent.parent
TEAM_CACHE = ROOT / "data" / "playtypes_team_cache.csv"
PLAYER_CACHE = ROOT / "data" / "playtypes_player_cache.csv"

# (our key, NBA.com PlayType, label on the site)
PLAYTYPES = [
    ("tr", "Transition", "Transition"),
    ("iso", "Isolation", "Isolation"),
    ("pnrbh", "PRBallHandler", "P&R Ball Handler"),
    ("pnrrm", "PRRollman", "P&R Roll Man"),
    ("post", "Postup", "Post-Up"),
    ("spot", "Spotup", "Spot-Up"),
    ("hand", "Handoff", "Handoff"),
    ("cut", "Cut", "Cut"),
    ("offscr", "OffScreen", "Off Screen"),
    ("putback", "OffRebound", "Putbacks"),
]

PLAYER_MIN_POSS = 25        # a player needs 25+ possessions of a type to be graded on it
TEAM_MIN_GAMES = 8          # a team needs 8 games' worth of a play type (league avg per game x 8) to be graded on it


def _params(season: str, playtype: str, who: str, grouping: str) -> dict:
    return {"LeagueID": "00", "PerMode": "Totals", "PlayType": playtype, "PlayerOrTeam": who,
            "SeasonType": "Regular Season", "SeasonYear": season, "TypeGrouping": grouping}


def fetch_team(season_end_year: int) -> pd.DataFrame:
    """One row per team: off_<k> (PPP), off_<k>_freq (%), def_<k>, def_<k>_freq."""
    season = season_string(season_end_year)
    out = None
    for key, nba_type, _ in PLAYTYPES:
        for side, grouping in (("off", "offensive"), ("def", "defensive")):
            df = nbacom.frame(nbacom.get("synergyplaytypes", _params(season, nba_type, "T", grouping)))
            nbacom.need(df, ["TEAM_ID", "PPP", "POSS_PCT"], f"team {nba_type} {grouping}")
            ppp = pd.to_numeric(df["PPP"])
            if {"POSS", "GP"} <= set(df.columns):
                # Minimum depends on the play type: 8 games' worth at the league's average rate for it
                # (post-ups are rarer than spot-ups, so they need fewer trips). Too few -> no grade yet;
                # the gray frequency box still shows.
                poss = pd.to_numeric(df["POSS"]).fillna(0)
                per_game = poss.sum() / max(pd.to_numeric(df["GP"]).fillna(0).sum(), 1)
                ppp = ppp.where(poss >= TEAM_MIN_GAMES * per_game)
            df = pd.DataFrame({
                "Team": df["TEAM_ID"].astype(int).map(TEAM_NAME_BY_ID),
                f"{side}_{key}": ppp,
                f"{side}_{key}_freq": pd.to_numeric(df["POSS_PCT"]) * 100,
            }).dropna(subset=["Team"])
            out = df if out is None else out.merge(df, on="Team", how="outer")
            time.sleep(0.8)
    return out


def fetch_player(season_end_year: int) -> pd.DataFrame:
    """One row per player: pid, Player, off_<k>, off_<k>_freq, off_<k>_poss (offense only)."""
    season = season_string(season_end_year)
    out = None
    for key, nba_type, _ in PLAYTYPES:
        df = nbacom.frame(nbacom.get("synergyplaytypes", _params(season, nba_type, "P", "offensive")))
        nbacom.need(df, ["PLAYER_ID", "PLAYER_NAME", "PPP", "POSS_PCT", "POSS"], f"player {nba_type}")
        # A traded player can appear once per team: keep his biggest sample
        df = df.sort_values("POSS", ascending=False).drop_duplicates("PLAYER_ID")
        df = pd.DataFrame({
            "pid": df["PLAYER_ID"].astype(int), "Player": df["PLAYER_NAME"],
            f"off_{key}": pd.to_numeric(df["PPP"]),
            f"off_{key}_freq": pd.to_numeric(df["POSS_PCT"]) * 100,
            f"off_{key}_poss": pd.to_numeric(df["POSS"]),
        })
        out = df if out is None else out.merge(df, on=["pid", "Player"], how="outer")
        time.sleep(0.8)
    return out


def _cached(fetch, cache: Path, season: int, offline: bool, what: str):
    if not offline:
        try:
            df = fetch(season)
            df["pulled"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            cache.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(cache, index=False)
            print(f"{what}: pulled {len(df)} rows from NBA.com")
            return df, ""
        except Exception as err:  # noqa: BLE001
            print(f"{what}: NBA.com request failed ({err}); trying cache")
    if cache.exists():
        df = pd.read_csv(cache)
        pulled = df["pulled"].iloc[0] if "pulled" in df else "an earlier run"
        print(f"{what}: using cache from {pulled}")
        return df, f"Play type numbers are from {pulled} (NBA.com couldn't be reached on the latest update)."
    print(f"{what}: no data available")
    return None, ""


def load_team(season: int, offline: bool):
    return _cached(fetch_team, TEAM_CACHE, season, offline, "Team play types")


def load_player(season: int, offline: bool):
    return _cached(fetch_player, PLAYER_CACHE, season, offline, "Player play types")

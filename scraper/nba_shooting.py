"""
Team shooting by zone from NBA.com's stats API.

The pages
    https://www.nba.com/stats/teams/shooting?DistanceRange=By+Zone
    https://www.nba.com/stats/teams/opponent-shooting?DistanceRange=By+Zone
don't contain the numbers in their HTML: the browser fetches them afterwards
from this JSON endpoint. We call that endpoint directly, the same way the page does:

    https://stats.nba.com/stats/leaguedashteamshotlocations
        MeasureType=Base      -> the team's own shooting
        MeasureType=Opponent  -> what opponents shot against the team

NBA.com is picky: it wants browser-like headers, and it often refuses or hangs
on requests from cloud servers (GitHub Actions included). From a home
connection it works fine. If a request fails, scrape_stats.py falls back to
the last successful pull saved in data/shooting_cache.csv.
"""

from __future__ import annotations

import time

import pandas as pd
import requests

from teams import TEAMS

API_URL = "https://stats.nba.com/stats/leaguedashteamshotlocations"

# Browser-like headers, matched to the nba_api package (v1.12, Dec 2026). NBA.com now
# stalls requests that send the old "x-nba-stats-origin"/"x-nba-stats-token"/"Origin"
# headers, which shows up as "Read timed out". If timeouts come back, compare these
# with the latest nba_api: nba_api/stats/library/http.py (STATS_HEADERS).
HEADERS = {
    "Host": "stats.nba.com",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
    "Referer": "https://www.nba.com/",
    "Pragma": "no-cache",
    "Cache-Control": "no-cache",
    "Sec-Ch-Ua": '"Not:A-Brand";v="99", "Google Chrome";v="145", "Chromium";v="145"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Fetch-Dest": "empty",
}

# Zones we keep: (short key, NBA.com zone name). "Corner 3" is NBA.com's own
# combined Left + Right Corner 3 column. Backcourt heaves are left out.
ZONES = [
    ("ra", "Restricted Area"),
    ("paint", "In The Paint (Non-RA)"),
    ("mid", "Mid-Range"),
    ("corner3", "Corner 3"),
    ("atb3", "Above the Break 3"),
]

TEAM_NAME_BY_ID = {team_id: name for name, (_, team_id) in TEAMS.items()}


def season_string(season_end_year: int) -> str:
    """2027 -> '2026-27' (NBA.com's format)."""
    return f"{season_end_year - 1}-{str(season_end_year)[-2:]}"


def _params(season: str, measure: str) -> dict:
    # NBA.com requires every filter to be present, even when it's blank.
    return {
        "Conference": "", "DateFrom": "", "DateTo": "", "DistanceRange": "By Zone",
        "Division": "", "GameScope": "", "GameSegment": "", "ISTRound": "",
        "LastNGames": "0", "LeagueID": "00", "Location": "", "MeasureType": measure,
        "Month": "0", "OpponentTeamID": "0", "Outcome": "", "PORound": "0",
        "PaceAdjust": "N", "PerMode": "Totals", "Period": "0", "PlayerExperience": "",
        "PlayerPosition": "", "PlusMinus": "N", "Rank": "N", "Season": season,   # season totals (see below)
        "SeasonSegment": "", "SeasonType": "Regular Season", "ShotClockRange": "",
        "StarterBench": "", "TeamID": "0", "VsConference": "", "VsDivision": "",
    }


# Why totals: NBA.com's own PerMode=Per100Possessions is broken on this endpoint (checked
# 2026-12-30). It returned 94.2 restricted-area attempts per 100 for Houston when the real
# number was 27.0 (841 attempts / 3,115 possessions). So we pull season totals and divide by
# each team's possessions ourselves.
TEAM_STATS_URL = "https://stats.nba.com/stats/leaguedashteamstats"


def fetch_possessions(season: str) -> dict[int, float]:
    """Team ID -> season possessions (NBA.com Advanced, totals)."""
    params = {
        "Conference": "", "DateFrom": "", "DateTo": "", "Division": "", "GameScope": "", "GameSegment": "",
        "Height": "", "ISTRound": "", "LastNGames": "0", "LeagueID": "00", "Location": "",
        "MeasureType": "Advanced", "Month": "0", "OpponentTeamID": "0", "Outcome": "", "PORound": "0",
        "PaceAdjust": "N", "PerMode": "Totals", "Period": "0", "PlayerExperience": "", "PlayerPosition": "",
        "PlusMinus": "N", "Rank": "N", "Season": season, "SeasonSegment": "", "SeasonType": "Regular Season",
        "ShotClockRange": "", "StarterBench": "", "TeamID": "0", "TwoWay": "0", "VsConference": "",
        "VsDivision": "",
    }
    payload = _get_json(season, "", url=TEAM_STATS_URL, params=params)
    rs = payload["resultSets"][0]
    i_id, i_poss = rs["headers"].index("TEAM_ID"), rs["headers"].index("POSS")
    return {int(r[i_id]): float(r[i_poss]) for r in rs["rowSet"]}


def _get_json(season: str, measure: str, tries: int = 3, url: str = API_URL, params: dict | None = None) -> dict:
    last_err = None
    for attempt in range(tries):
        try:
            r = requests.get(url, params=params or _params(season, measure), headers=HEADERS, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as err:  # noqa: BLE001 - retry on anything, report the last error
            last_err = err
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"NBA.com stats API failed for MeasureType={measure}: {last_err}")


def parse_shot_locations(payload: dict, possessions: dict[int, float] | None = None) -> pd.DataFrame:
    """Turn the API's JSON into one row per team: <zone>_fgm, <zone>_fga, <zone>_pct.

    The response looks like:
      resultSets.headers[0].columnNames -> zone names  ("Restricted Area", ...)
      resultSets.headers[0].columnsToSkip -> 2 (TEAM_ID, TEAM_NAME come first)
      resultSets.headers[1].columnNames -> TEAM_ID, TEAM_NAME, FGM, FGA, FG_PCT, FGM, ...
      resultSets.rowSet -> one list per team
    Each zone owns 3 columns in order: FGM, FGA, FG%.
    """
    rs = payload["resultSets"]
    if isinstance(rs, list):  # some NBA endpoints wrap it in a list
        rs = rs[0]
    zone_names = rs["headers"][0]["columnNames"]
    skip = rs["headers"][0].get("columnsToSkip", 2)

    rows = []
    for raw in rs["rowSet"]:
        team_id = int(raw[0])
        row = {"Team": TEAM_NAME_BY_ID.get(team_id, raw[1])}
        per100 = 100 / possessions[team_id] if possessions else 1.0   # totals -> per 100 possessions
        for key, zone in ZONES:
            i = skip + 3 * zone_names.index(zone)
            fgm, fga, pct = raw[i] * per100, raw[i + 1] * per100, raw[i + 2]
            row[f"{key}_fgm"] = fgm
            row[f"{key}_fga"] = fga
            row[f"{key}_pct"] = pct
        rows.append(row)
    return pd.DataFrame(rows)


def fetch_shooting(season_end_year: int) -> pd.DataFrame:
    """Both sides of the floor, merged: off_<zone>_* and def_<zone>_* columns."""
    season = season_string(season_end_year)
    poss = fetch_possessions(season)      # opponents use about the same number of possessions
    time.sleep(1)  # be polite between calls
    off = parse_shot_locations(_get_json(season, "Base"), poss).add_prefix("off_")
    time.sleep(1)
    opp = parse_shot_locations(_get_json(season, "Opponent"), poss).add_prefix("def_")
    off = off.rename(columns={"off_Team": "Team"})
    opp = opp.rename(columns={"def_Team": "Team"})
    return off.merge(opp, on="Team")

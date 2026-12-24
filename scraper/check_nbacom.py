"""
Quick check: can this computer reach NBA.com's stats site? Takes about 10 seconds.
    python scraper/check_nbacom.py
"""
import time

import requests

from nba_shooting import HEADERS

URL = "https://stats.nba.com/stats/leaguedashteamstats"
PARAMS = {"Season": "2026-27", "SeasonType": "Regular Season", "MeasureType": "Base", "PerMode": "PerGame",
          "LeagueID": "00", "LastNGames": 0, "Month": 0, "OpponentTeamID": 0, "PaceAdjust": "N",
          "Period": 0, "PlusMinus": "N", "Rank": "N", "DateFrom": "", "DateTo": "", "GameScope": "",
          "GameSegment": "", "Location": "", "Outcome": "", "PORound": 0, "PlayerExperience": "",
          "PlayerPosition": "", "SeasonSegment": "", "ShotClockRange": "", "StarterBench": "",
          "TeamID": 0, "TwoWay": 0, "VsConference": "", "VsDivision": "", "Conference": "", "Division": ""}

start = time.time()
try:
    r = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=30)
    r.raise_for_status()
    rows = r.json()["resultSets"][0]["rowSet"]
    print(f"OK: NBA.com answered in {time.time() - start:.1f}s with {len(rows)} teams. Shooting, play types and passing should work.")
except Exception as err:  # noqa: BLE001
    print(f"NOT OK after {time.time() - start:.0f}s: {err}")
    print("Try again in a few minutes; if it keeps failing, paste this message to Claude.")

"""
Schedule, spreads and injuries from ESPN's public JSON (no key needed).

    Scoreboard (games for one date):
        https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD
    Odds for one game (used when the scoreboard doesn't include them):
        https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds
    League-wide injury report:
        https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries
    Team roster (player headshots):
        https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/roster

These are the same feeds ESPN's own site uses. They're unofficial, so every
field is read defensively: if ESPN renames something, a game just shows
without a spread instead of the whole run failing. This is the one file to
touch if that happens.

Spreads usually appear about a day before tip-off, so games later in the
week will often show "Line not posted yet".
"""

from __future__ import annotations

import re
import time
import unicodedata
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from teams import canonical

ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (TheClinik stats project)"}
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
ODDS = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{id}/competitions/{id}/odds"
INJURIES = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
ROSTER = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/roster"


def _get(url: str, params: dict | None = None) -> dict:
    r = requests.get(url, params=params, headers=UA, timeout=20)
    r.raise_for_status()
    return r.json()


def norm_name(s: str) -> str:
    """'Nikola Jokić' -> 'nikola jokic' (so ESPN and B-Ref spellings match)."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z ]", "", s.lower().replace("-", " "))
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


# --------------------------------------------------------------------------- odds
def _parse_odds(o: dict, home_abbr: str, away_abbr: str) -> dict | None:
    """Turn an ESPN odds object into {'home_spread': -5.5, 'total': 231.5, 'text': 'CLE -5.5'}."""
    if not o:
        return None
    spread = o.get("spread")
    details = (o.get("details") or "").strip()
    total = o.get("overUnder")
    home_spread = None
    if details.upper() in ("EVEN", "PK", "PICK"):
        home_spread = 0.0
    else:
        m = re.match(r"([A-Z]{2,4})\s*([+-]?\d+(?:\.\d+)?)", details)
        if m:
            fav, line = m.group(1), float(m.group(2))
            home_spread = line if fav == home_abbr else -line if fav == away_abbr else None
    if home_spread is None and spread is not None:
        # ESPN's "spread" is from the home team's side
        try:
            home_spread = float(spread)
        except (TypeError, ValueError):
            pass
    if home_spread is None:
        return None
    return {"home_spread": home_spread, "total": total, "provider": (o.get("provider") or {}).get("name")}


def fetch_odds(event_id: str, home_abbr: str, away_abbr: str) -> dict | None:
    try:
        items = _get(ODDS.format(id=event_id)).get("items") or []
    except Exception:  # noqa: BLE001
        return None
    for it in items:
        parsed = _parse_odds(it, home_abbr, away_abbr)
        if parsed:
            return parsed
    return None


# --------------------------------------------------------------------------- tv
def parse_broadcasts(comp: dict) -> dict:
    """ESPN's broadcasts -> {'national': ['NBA TV'], 'home': ['KJZZ-TV'], 'away': ['MNMT'], 'league_pass': True}"""
    tv = {"national": [], "home": [], "away": [], "league_pass": False}
    for b in comp.get("broadcasts") or []:
        market = (b.get("market") or "").lower()
        for name in b.get("names") or []:
            if "league pass" in name.lower():
                tv["league_pass"] = True
            elif market in tv and name not in tv[market]:
                tv[market].append(name)
    return tv


# --------------------------------------------------------------------------- games
def parse_scoreboard(payload: dict) -> list[dict]:
    games = []
    for ev in payload.get("events", []):
        try:
            comp = ev["competitions"][0]
            sides = {c["homeAway"]: c for c in comp["competitors"]}
            home, away = sides["home"], sides["away"]
        except (KeyError, IndexError):
            continue
        tip = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ET)
        notes = " · ".join(n.get("headline", "") for n in comp.get("notes", []) if n.get("headline"))
        status = ((ev.get("status") or {}).get("type") or {})
        h_abbr, a_abbr = home["team"].get("abbreviation", ""), away["team"].get("abbreviation", "")
        odds = None
        for o in comp.get("odds") or []:
            odds = _parse_odds(o, h_abbr, a_abbr)
            if odds:
                break
        games.append({
            "tv": parse_broadcasts(comp),
            "id": str(ev.get("id")),
            "date_et": tip.date().isoformat(),
            "time_et": tip.strftime("%I:%M %p ET").lstrip("0"),
            "tip_iso": tip.isoformat(),
            "home": canonical(home["team"].get("displayName", "")),
            "away": canonical(away["team"].get("displayName", "")),
            "espn_abbr": {"home": h_abbr, "away": a_abbr},
            "espn_team_id": {"home": str(home["team"].get("id", "")), "away": str(away["team"].get("id", ""))},
            "neutral": bool(comp.get("neutralSite")),
            "notes": notes,
            "state": status.get("state", "pre"),        # pre / in / post
            "status_text": status.get("shortDetail", ""),
            "odds": odds,
        })
    return games


def fetch_games(start: date, days: int = 8, odds_window_days: int = 3) -> list[dict]:
    """All games from `start` (an ET date) through the next `days` days."""
    games = []
    for i in range(days):
        d = start + timedelta(days=i)
        try:
            payload = _get(SCOREBOARD, {"dates": d.strftime("%Y%m%d")})
        except Exception as err:  # noqa: BLE001
            print(f"  ESPN scoreboard failed for {d}: {err}")
            continue
        day_games = [g for g in parse_scoreboard(payload) if g["date_et"] == d.isoformat()]
        # Lines are rarely posted more than a day or two out; only ask for those
        for g in day_games:
            if g["odds"] is None and i <= odds_window_days and g["state"] == "pre":
                g["odds"] = fetch_odds(g["id"], g["espn_abbr"]["home"], g["espn_abbr"]["away"])
                time.sleep(0.3)
        games.extend(day_games)
        time.sleep(0.5)
    return games


# --------------------------------------------------------------------------- injuries
def parse_injuries(payload: dict) -> dict[str, dict[str, str]]:
    """-> {team name: {normalized player name: status}} e.g. {'Denver Nuggets': {'nikola jokic': 'Out'}}"""
    out: dict[str, dict[str, str]] = {}
    for team in payload.get("injuries", []):
        tname = canonical(team.get("displayName") or (team.get("team") or {}).get("displayName", ""))
        for inj in team.get("injuries", []):
            ath = inj.get("athlete") or {}
            name = ath.get("displayName") or ath.get("fullName")
            if name:
                out.setdefault(tname, {})[norm_name(name)] = inj.get("status") or (inj.get("type") or {}).get("description", "")
    return out


def fetch_injuries() -> dict[str, dict[str, str]]:
    try:
        return parse_injuries(_get(INJURIES))
    except Exception as err:  # noqa: BLE001
        print(f"  ESPN injuries failed: {err}")
        return {}


# --------------------------------------------------------------------------- headshots
def parse_roster(payload: dict) -> dict[str, str]:
    """-> {normalized player name: headshot URL} for one team."""
    athletes = payload.get("athletes", [])
    # Some sports group the roster ({"items": [...]}); NBA is usually a flat list
    flat = []
    for a in athletes:
        flat.extend(a.get("items", [a]) if isinstance(a, dict) and "items" in a else [a])
    out = {}
    for a in flat:
        name = a.get("displayName") or a.get("fullName")
        href = (a.get("headshot") or {}).get("href")
        if name:                                   # every rostered player (the roster also says who's on the team)
            out[norm_name(name)] = href or ""
            DISPLAY_NAMES[norm_name(name)] = name
    return out


DISPLAY_NAMES: dict[str, str] = {}    # player key -> ESPN display name (for players with no games yet)


def fetch_headshots(team_ids: dict[str, str]) -> dict[str, dict[str, str]]:
    """team_ids: {team name: ESPN team id} -> {team name: {normalized player: headshot URL}}."""
    out = {}
    for team, tid in team_ids.items():
        if not tid:
            continue
        try:
            out[team] = parse_roster(_get(ROSTER.format(team_id=tid)))
        except Exception as err:  # noqa: BLE001
            print(f"  ESPN roster failed for {team}: {err}")
        time.sleep(0.3)
    return out


def nba_api_headshot(player_name: str) -> str | None:
    """Backup: NBA.com headshot via the nba_api package's bundled player list (if installed).
    That list can lag behind for rookies, which is why ESPN rosters come first."""
    try:
        from nba_api.stats.static import players
    except ImportError:
        return None
    key = norm_name(player_name)
    for p in players.get_active_players():
        if norm_name(p["full_name"]) == key:
            return f"https://cdn.nba.com/headshots/nba/latest/260x190/{p['id']}.png"
    return None

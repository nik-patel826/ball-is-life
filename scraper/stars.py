"""
Who counts as a "star": players who produce at least STAR_SHARE of their
team's production on the nights they play.

Production uses PER from Basketball-Reference's advanced table:

    player production per game  = PER x minutes per game
    team production per game    = sum over the team of (PER x minutes) / team games
    share                       = player per game / team per game

Using "per game he plays" means an injured star still counts as a star.
His absences are handled by the injury report, not by shrinking his share.

Why 15%: on 2026-27 data (Dec 15), 15% gives 29 of 30 teams between 1 and 4
stars and no team 5+ (10 teams with 1, 11 with 2, 6 with 3, 2 with 4).
The 76ers land on four: Maxey, Embiid, Brown and LeBron, with Edgecombe just
under at about 13%. Run `python scraper/stars.py` to see the current
distribution and test other thresholds.

DARKO would be the better metric, but darko.app only offers a download button
(no data URL to fetch), so PER is used.
"""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

from espn import norm_name
from teams import BREF_ABBR, NAME_BY_ABBR

STAR_SHARE = 0.15
MIN_GAMES = 5          # ignore players with tiny samples


def fetch_advanced(season: int) -> pd.DataFrame:
    url = f"https://www.basketball-reference.com/leagues/NBA_{season}_advanced.html"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (TheClinik stats project)"}, timeout=30)
    r.raise_for_status()
    t = pd.read_html(io.StringIO(r.content.decode("utf-8", errors="replace").replace("<!--", "").replace("-->", "")), attrs={"id": "advanced"})[0]
    if isinstance(t.columns, pd.MultiIndex):
        t.columns = t.columns.get_level_values(-1)
    team_col = "Team" if "Team" in t.columns else "Tm"
    t = t[t["Player"].notna() & (t["Player"] != "Player") & (t["Player"] != "League Average")]
    t = t.rename(columns={team_col: "Team"})
    # Extra columns are used by the Players pages and team Impact (players.py)
    keep = [c for c in ["Player", "Team", "Pos", "Age", "G", "MP", "PER", "USG%", "AST%", "OBPM", "DBPM", "OWS", "DWS"]
            if c in t.columns]
    t = t[keep].copy()
    for c in [c for c in keep if c not in ("Player", "Team", "Pos")]:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    return t.dropna(subset=["G", "MP", "PER"])


def find_stars(adv: pd.DataFrame, share: float = STAR_SHARE) -> pd.DataFrame:
    """One row per star: team (our name), player, share of team production."""
    d = adv[~adv["Team"].astype(str).str.contains("TM|TOT")].copy()       # per-team rows only
    # A traded player keeps only his latest team (B-Ref lists teams in order)
    d = d.groupby("Player", sort=False).tail(1)
    d["Team"] = d["Team"].map(lambda a: NAME_BY_ABBR.get(BREF_ABBR.get(a, a)))
    d = d.dropna(subset=["Team"])
    team_games = d.groupby("Team")["G"].max()
    team_pm = (d["PER"] * d["MP"]).groupby(d["Team"]).sum() / team_games
    d = d[d["G"] >= MIN_GAMES]
    d["share"] = (d["PER"] * d["MP"] / d["G"]) / d["Team"].map(team_pm)
    stars = d[d["share"] >= share].sort_values(["Team", "share"], ascending=[True, False])
    stars = stars.assign(key=stars["Player"].map(norm_name))
    return stars[["Team", "Player", "key", "share", "PER"]]


# ---------------------------------------------------------------------------
# The Schedule's star list (revised 2026-12-23, user feedback): three ways in
#   1. Top producer   15%+ of team production per game played (5+ games) AND BPM >= 0
#   2. Proven star    All-Star in the last 2 seasons or All-NBA in the last 3 (accolades.py), on the
#                     team's current ESPN roster, even if he's been out all season
#   3. Rising star    age 23 or younger, 10%+ of team production (5+ games) AND BPM >= 0
#   (BPM is adjusted for team quality, so 'stars' on bad teams have to actually be good)
#   Superstar = All-NBA in the last two seasons. A team with nobody gets its top producer.
# plus data/star_overrides.csv to always add or never show anyone. Max 5 per team.
RISING_AGE = 23
RISING_SHARE = 0.10
MAX_PER_TEAM = 4
MIN_BPM = 0.0            # producers and rising stars must be above-average players (BPM adjusts for team quality)
ALL_STAR_YEARS = 2       # proven = All-Star in the last 2 seasons ...
ALL_NBA_YEARS = 3        # ... or All-NBA in the last 3
OVERRIDES = Path(__file__).resolve().parent.parent / "data" / "star_overrides.csv"


def production_shares(adv: pd.DataFrame) -> pd.DataFrame:
    d = adv[~adv["Team"].astype(str).str.contains("TM|TOT")].copy()
    d = d.groupby("Player", sort=False).tail(1)
    d["Team"] = d["Team"].map(lambda a: NAME_BY_ABBR.get(BREF_ABBR.get(a, a)))
    d = d.dropna(subset=["Team"])
    team_games = d.groupby("Team")["G"].max()
    team_pm = (d["PER"] * d["MP"]).groupby(d["Team"]).sum() / team_games
    d["share"] = (d["PER"] * d["MP"] / d["G"]) / d["Team"].map(team_pm)
    d["key"] = d["Player"].map(norm_name)
    d["BPM"] = (d["OBPM"] + d["DBPM"]) if {"OBPM", "DBPM"} <= set(d.columns) else 0.0
    return d


def load_overrides() -> pd.DataFrame:
    if not OVERRIDES.exists():
        return pd.DataFrame(columns=["player", "team", "action", "note"])
    o = pd.read_csv(OVERRIDES, comment="#").fillna("")
    o["key"] = o["player"].map(norm_name)
    return o


def star_list(adv: pd.DataFrame | None, accolades: pd.DataFrame, rosters: dict[str, dict[str, str]],
              display: dict[str, str] | None = None) -> pd.DataFrame:
    """rosters: {team: {player key: headshot}} from ESPN (who is on each team right now).
    Returns Team, Player, key, share (None if no games), tier, why."""
    display = display or {}
    rows: dict[tuple[str, str], dict] = {}
    d = production_shares(adv) if adv is not None else pd.DataFrame(columns=["Team", "Player", "key", "share", "G", "Age"])
    roster_team = {k: t for t, ks in rosters.items() for k in ks}           # current team, if ESPN knows it
    share_of = dict(zip(d["key"], d["share"]))
    games_of = dict(zip(d["key"], d["G"]))
    bref_team = dict(zip(d["key"], d["Team"]))
    name_of = dict(zip(d["key"], d["Player"]))

    def add(key, tier, why):
        team = roster_team.get(key) or bref_team.get(key)
        if not team:
            return
        cur = rows.get((team, key))
        if cur and tier == "rising":
            return                                  # already listed for a bigger reason
        if cur and cur["order"] <= TIER_ORDER[tier]:
            cur["why"] = cur["why"] if why in cur["why"] else f"{cur['why']} · {why}"
            return
        sh = share_of.get(key)
        rows[(team, key)] = {"Team": team, "Player": name_of.get(key) or display.get(key) or key.title(),
                             "key": key, "share": None if sh is None or sh != sh else float(sh),
                             "tier": tier, "why": why if not cur else f"{why} · {cur['why']}",
                             "order": TIER_ORDER[tier]}

    for r in d.itertuples():
        if r.G >= MIN_GAMES and r.share >= STAR_SHARE and r.BPM >= MIN_BPM:
            add(r.key, "producer", f"{r.share:.0%} of team production")
    latest = int(accolades["season"].max()) if len(accolades) else 0
    for r in accolades.itertuples():
        all_nba = str(r.reason).startswith("All-NBA")
        if int(r.season) < latest - ((ALL_NBA_YEARS if all_nba else ALL_STAR_YEARS) - 1):
            continue                                # an older honor has expired
        # All-NBA in the last two seasons = superstar (counts most in the Stars bar)
        superstar = all_nba and int(r.season) >= latest - 1
        add(r.key, "superstar" if superstar else "proven", r.reason)
    for r in d.itertuples():
        age = getattr(r, "Age", float("nan"))
        if (r.G >= MIN_GAMES and age == age and age <= RISING_AGE and r.share >= RISING_SHARE
                and r.BPM >= MIN_BPM):
            add(r.key, "rising", f"Rising star, age {int(age)}")

    o = load_overrides()
    for r in o.itertuples():
        if str(r.action).strip().lower() == "hide":
            for k in [k for k in rows if k[1] == r.key and (not r.team or k[0] == r.team)]:
                rows.pop(k)
        elif str(r.action).strip().lower() == "add":
            if r.team:
                roster_team.setdefault(r.key, r.team)
            add(r.key, "pick", r.note or "Nik's pick")

    # Every team gets at least one: its top producer (5+ games), even under 15%
    have = {t for t, _ in rows}
    best = d[d["G"] >= MIN_GAMES].sort_values("share", ascending=False).drop_duplicates("Team")
    for r in best.itertuples():
        if r.Team not in have:
            add(r.key, "top", f"Team's top producer ({r.share:.0%})")

    out = pd.DataFrame(rows.values())
    if out.empty:
        return pd.DataFrame(columns=["Team", "Player", "key", "share", "tier", "why"])
    out["sort_share"] = out["share"].fillna(1.0)          # proven stars with no games stay near the top
    out = out.sort_values(["Team", "order", "sort_share"], ascending=[True, True, False])
    out = out.groupby("Team").head(MAX_PER_TEAM)
    return out[["Team", "Player", "key", "share", "tier", "why"]]


TIER_ORDER = {"pick": 0, "superstar": 1, "proven": 2, "producer": 3, "rising": 4, "top": 5}
# Stars bar (build_schedule.stars_component): how much each kind of star is worth
STAR_POINTS = {"superstar": 3.0, "proven": 2.0, "producer": 1.5, "pick": 1.5, "rising": 1.0, "top": 1.0}
STAR_PEAK = {"superstar": 100, "proven": 80, "producer": 60, "pick": 60, "rising": 50, "top": 35}


def report(adv: pd.DataFrame) -> None:
    teams = sorted(set(NAME_BY_ABBR.values()))
    for x in (0.13, 0.14, 0.15, 0.16, 0.17):
        n = find_stars(adv, x).groupby("Team").size().reindex(teams, fill_value=0)
        print(f"X={x:.0%}: 0 stars {int((n == 0).sum()):2d} | 1-4 stars {int(n.between(1, 4).sum()):2d} | "
              f"5+ {int((n >= 5).sum())} | spread {n.value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    # python scraper/stars.py  -> every team's star list and why (rosters from Basketball-Reference only)
    import scrape_stats
    import accolades
    season = scrape_stats.current_season()
    adv = fetch_advanced(season)
    lst = star_list(adv, accolades.load(season), {})
    for team, g in lst.groupby("Team"):
        print(f"{team}: " + "; ".join(f"{p} [{w}]" for p, w in zip(g.Player, g.why)))

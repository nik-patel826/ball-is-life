"""
Scrape team stats from Basketball-Reference and write the data the website reads.

Usage
-----
    python scraper/scrape_stats.py                 # current season, live scrape
    python scraper/scrape_stats.py --season 2026   # a past season (2025-26)
    python scraper/scrape_stats.py --season 2027 --csv data/snapshot_2027_2026-11-29.csv   # offline

Output
------
    site/data/team_stats.json   - clean data, handy for anything else you build
    site/data/team_stats.js     - same data as `window.TEAM_STATS = {...}` so
                                  site/index.html works by double-clicking it

Sources
-------
    Newbie + Four Factors : Basketball-Reference, one page (NBA_<season>.html)
    Historic grades     : past seasons saved by scraper/history.py (no requests here)
    Shooting            : NBA.com stats API, two calls (team + opponent, by zone)
                          see nba_shooting.py. If NBA.com can't be reached, the last
                          successful pull in data/shooting_cache.csv is used instead.
    Playtypes (teams)   : NBA.com play types, offense + defense (playtypes.py, cached)
    Impact (teams)      : Basketball-Reference player advanced stats, summed by team
    Players pages       : Basketball-Reference advanced + per-100 tables, NBA.com passing
                          and player play types (players.py) -> site/data/player_stats.js
"""

from __future__ import annotations

import argparse
import io
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from grading import GRADE_COLORS, GRADE_TEXT_COLORS, GRADES, HISTORIC_STYLE, grade_index, grade_scale, percentile, role_tier
from contenders import RULE_TEXT as CONTENDER_RULES, contender_flags
from history import LONG_WINDOW, MIN_GAMES, SHORT_WINDOW, TOP_SHARE, History
from metrics import TABLES
from summaries import summarize
from nba_shooting import fetch_shooting
import playtypes as pt_mod
import players as pl_mod
import quadrants as quad_mod
import sources
from stars import fetch_advanced
from teams import TEAMS, logo_url
from images import first_local
import hoopr

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "site" / "data"
SHOOTING_CACHE = ROOT / "data" / "shooting_cache.csv"

# The standard columns every data source is turned into before grading.
# (Percentages from Basketball-Reference are kept on their own scale here:
#  eFG as a fraction like .535, TOV/ORB/DRB as 0-100.)
STANDARD_COLS = [
    "Team", "W", "L", "ORtg", "DRtg", "NRtg",
    "eFG", "TOV", "ORB", "opp_eFG", "opp_TOV", "DRB",
    "FGA", "FTA", "opp_FGA", "opp_FTA",
]


def current_season() -> int:
    """Basketball-Reference names seasons by the year they END (2026-27 -> 2027)."""
    today = date.today()
    return today.year + 1 if today.month >= 10 else today.year


# --------------------------------------------------------------------------- scraping
def _read_table(html: str, ids: list[str]) -> pd.DataFrame:
    """Read the first table matching any of `ids` (B-Ref renames tables now and then)."""
    for table_id in ids:
        try:
            return pd.read_html(io.StringIO(html), attrs={"id": table_id})[0]
        except ValueError:
            continue
    raise ValueError(f"None of these tables were found on the page: {ids}")


def _clean_teams(df: pd.DataFrame, team_col) -> pd.DataFrame:
    df = df[df[team_col].notna()]
    df = df[~df[team_col].astype(str).str.contains("League Average|^Team$", regex=True)]
    df = df.copy()
    df[team_col] = df[team_col].astype(str).str.replace("*", "", regex=False).str.strip()
    return df


def scrape(season: int) -> pd.DataFrame:
    url = f"https://www.basketball-reference.com/leagues/NBA_{season}.html"
    from bref import get_html
    # B-Ref hides some tables inside HTML comments; un-comment them so pandas can see them.
    html = get_html(url).replace("<!--", "").replace("-->", "")

    # --- Advanced table: W, L, ratings and both sides of the Four Factors ---------------
    adv = _read_table(html, ["advanced-team", "misc_stats"])
    names = [c[-1] if isinstance(c, tuple) else c for c in adv.columns]  # bottom header row

    def col(name: str, nth: int = 0) -> pd.Series:
        """nth=0 -> first column with this name (Offense), nth=1 -> second (Defense)."""
        idx = [i for i, n in enumerate(names) if n == name][nth]
        return adv.iloc[:, idx]

    a = pd.DataFrame({
        "Team": col("Team"), "W": col("W"), "L": col("L"),
        "ORtg": col("ORtg"), "DRtg": col("DRtg"), "NRtg": col("NRtg"),
        "eFG": col("eFG%", 0), "TOV": col("TOV%", 0), "ORB": col("ORB%"),
        "opp_eFG": col("eFG%", 1), "opp_TOV": col("TOV%", 1), "DRB": col("DRB%"),
        "Pace": col("Pace") if "Pace" in names else float("nan"),
    })
    a = _clean_teams(a, "Team")

    # --- Season totals, for free throw ATTEMPT rate (FTA / FGA) --------------------------
    def totals(ids: list[str], prefix: str) -> pd.DataFrame:
        t = _read_table(html, ids)
        if isinstance(t.columns, pd.MultiIndex):
            t.columns = t.columns.get_level_values(-1)
        t = _clean_teams(t, "Team")[["Team", "FGA", "FTA"]]
        return t.rename(columns={"FGA": prefix + "FGA", "FTA": prefix + "FTA"})

    team_tot = totals(["totals-team", "team-stats-base"], "")
    opp_tot = totals(["totals-opponent", "opponent-stats-base"], "opp_")

    return a.merge(team_tot, on="Team").merge(opp_tot, on="Team")[STANDARD_COLS]


def load_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path)[STANDARD_COLS]


# --------------------------------------------------------------------------- grading
def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Turn the raw columns into the exact numbers each metric displays."""
    df = df.copy()
    for c in STANDARD_COLS[1:]:
        df[c] = pd.to_numeric(df[c])
    out = pd.DataFrame({"Team": df["Team"], "W": df["W"].astype(int), "L": df["L"].astype(int)})
    # Newbie
    out["ortg"] = df["ORtg"]
    out["drtg"] = df["DRtg"]
    out["nrtg"] = df["NRtg"]
    # Four Factors: offense
    out["off_efg"] = df["eFG"] * 100
    out["off_tov"] = df["TOV"]
    out["off_fta"] = df["FTA"] / df["FGA"]
    out["off_oreb"] = df["ORB"]
    # Four Factors: defense (what opponents did against this team)
    out["def_efg"] = df["opp_eFG"] * 100
    out["def_tov"] = df["opp_TOV"]
    out["def_fta"] = df["opp_FTA"] / df["opp_FGA"]
    out["def_oreb"] = 100 - df["DRB"]          # opponent offensive rebound % = 100 - our DRB%
    # Both ends: shooting margin, the best Four Factors predictor of a Finals team
    out["efg_margin"] = out["off_efg"] - out["def_efg"]
    return out


def shooting_values(shooting: pd.DataFrame) -> pd.DataFrame:
    """NBA.com zone shooting -> display numbers (FG% turned from 0.641 into 64.1)."""
    sh = shooting.drop(columns=["pulled"], errors="ignore").copy()
    for c in [c for c in sh.columns if c.endswith("_pct")]:
        sh[c[: -len("_pct")]] = pd.to_numeric(sh.pop(c)) * 100   # off_ra_pct -> off_ra
    return sh


def add_shooting(df: pd.DataFrame, shooting: pd.DataFrame | None) -> pd.DataFrame:
    """Attach NBA.com zone shooting to the Basketball-Reference rows."""
    if shooting is None or shooting.empty:
        return df
    return df.merge(shooting_values(shooting), on="Team", how="left")


def load_shooting(season: int, offline: bool) -> tuple[pd.DataFrame | None, str]:
    """Live pull from NBA.com, falling back to the cache. Returns (data, note)."""
    if not offline:
        try:
            sh = fetch_shooting(season)
            sh["pulled"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            SHOOTING_CACHE.parent.mkdir(parents=True, exist_ok=True)
            sh.to_csv(SHOOTING_CACHE, index=False)
            print(f"Shooting: pulled {len(sh)} teams from NBA.com")
            return sh, ""
        except Exception as err:  # noqa: BLE001
            print(f"Shooting: NBA.com request failed ({err}); trying cache")
    if SHOOTING_CACHE.exists():
        sh = pd.read_csv(SHOOTING_CACHE)
        pulled = sh["pulled"].iloc[0] if "pulled" in sh else "an earlier run"
        print(f"Shooting: using cache from {pulled}")
        return sh, f"Shooting numbers are from {pulled} (NBA.com couldn't be reached on the latest update)."
    print("Shooting: no data available; the Shooting table will show a notice")
    return None, ""


def espn_logos(season: int, offline: bool) -> dict[str, str]:
    """Team name -> ESPN logo address, from the hoopR team box scores (backup for NBA.com logos)."""
    try:
        tb = hoopr.load("team_box", season, offline, columns=["team_display_name", "team_logo"])
        return {hoopr.team_name(n): u for n, u in zip(tb["team_display_name"], tb["team_logo"]) if u}
    except Exception:  # noqa: BLE001
        return {}


ESPN_LOGOS: dict[str, str] = {}
# Team play-type points-per-trip columns (the ones allowed to be blank when a sample is too small)
PLAYTYPE_KEYS = {m["key"] for t in TABLES if t["key"] == "playtypes" for m in t["metrics"] if m.get("part") == "ppp"}


def build_payload(df: pd.DataFrame, season: int, source: str,
                  shooting: pd.DataFrame | None = None, shooting_note: str = "",
                  history: History | None = None,
                  playtypes: pd.DataFrame | None = None, playtypes_note: str = "",
                  quadrants: pd.DataFrame | None = None) -> dict:
    df = add_shooting(add_derived(df), shooting)
    for extra in (playtypes, quadrants):       # Levels 4 and 5, when their data is available
        if extra is not None and len(extra):
            df = df.merge(extra.drop(columns=["pulled"], errors="ignore"), on="Team", how="left")
    history = history or History(season)

    # A table is "available" only if every one of its columns has data. Exception: a team play type's
    # points-per-trip box can be blank on purpose (too few trips to grade yet, see playtypes.py), as
    # long as most teams have one.
    def has_data(m: dict) -> bool:
        if m["key"] not in df:
            return False
        col = df[m["key"]]
        if m.get("part") == "ppp" and m.get("pair") and str(m["key"]).startswith(("off_", "def_")) \
                and m["key"] in PLAYTYPE_KEYS:
            return col.notna().sum() >= len(df) // 2
        return col.notna().all()
    available = {t["key"]: all(has_data(m) for m in t["metrics"]) for t in TABLES}
    all_metrics = [m for t in TABLES if available[t["key"]] for m in t["metrics"]]

    def pct_of(m: dict) -> pd.Series:       # percentiles among teams that have a number
        col = df[m["key"]]
        out = pd.Series(float("nan"), index=df.index)
        ok = col.notna()
        out[ok] = percentile(col[ok], m["higher_better"]).values
        return out
    pct_cols = {m["key"] + "__pct": pct_of(m) for m in all_metrics}
    df = pd.concat([df, pd.DataFrame(pct_cols, index=df.index)], axis=1)

    # Four Factors contender check (badge + hover checklist), see contenders.py
    flags = contender_flags(df, available)

    teams = []
    for _, row in df.iterrows():
        abbr, team_id = TEAMS.get(row["Team"], (row["Team"][:3].upper(), None))
        stats = {}
        for m in all_metrics:
            if pd.isna(row[m["key"]]):          # too few trips to grade yet: the site shows "Too few"
                stats[m["key"]] = None
                continue
            value = float(row[m["key"]])
            pct = float(row[m["key"] + "__pct"])
            gi = grade_index(pct)
            display = m["fmt"].format(value)
            if m.get("signed") and value > 0:
                display = "+" + display
            if m.get("display_col"):   # e.g. a quadrant record "4-2", graded on its wins or losses
                display = str(row[m["display_col"]])
            sub = None
            if m.get("sub"):   # small second line, e.g. makes/attempts under a FG%
                sub = m.get("sub_fmt", "{:.1f}/{:.1f}").format(*(float(row[c]) for c in m["sub"]))
            cell = {
                "sub": sub,
                "value": round(value, 4),
                "display": display,
                "percentile": round(pct * 100, 1),
                "grade": GRADES[gi],
                "color": GRADE_COLORS[gi],
                "text": GRADE_TEXT_COLORS[gi],
            }
            if m.get("role"):          # "how much / how often" stats: neutral tier, never graded
                label, bg, fg = role_tier(pct)
                cell.update(grade=label, color=bg, text=fg, role_tier=True)
                stats[m["key"]] = cell
                continue
            # Historic tiers (A+++, A++, F-, F--) replace the normal grade when earned.
            # Era-adjusted: compare to this season's league average.
            adj_now = value - df[m["key"]].mean()
            games = int(row["W"]) + int(row["L"])
            hist = history.judge(m["key"], m["higher_better"], adj_now, games)
            if hist:
                style = HISTORIC_STYLE[hist["tier"]]
                cell.update(grade=hist["tier"], color=style["color"], text=style["text"],
                            ring=style.get("ring"), historic=hist)
            stats[m["key"]] = cell
        teams.append({
            "team": row["Team"],
            "abbr": abbr,
            # Saved into site/img/logos (images.py); NBA.com first, ESPN as backup
            "logo": first_local([logo_url(team_id) if team_id else None, ESPN_LOGOS.get(row["Team"])],
                                "logos", abbr),
            "w": int(row["W"]),
            "l": int(row["L"]),
            "stats": stats,
            # Plain-English one-liners shown when hovering the team name
            "summary": {t["key"]: (row["q_summary"] if t["key"] == "quadrants" and "q_summary" in row
                                   else summarize(t, stats))
                        for t in TABLES if available[t["key"]]},
            "contender": flags.get(row["Team"]),
        })

    public_keys = ("key", "label", "sublabel", "group", "definition", "formula", "higher_better",
                   "pair", "pair_label", "side", "part", "sub_label", "role", "short",
                   "part_tag", "box_name")

    def historic_marks(m: dict) -> dict | None:
        """Cutoffs for the header hover, written in the stat's own units vs league average."""
        c = history.cutoffs(m["key"], m["higher_better"])
        if not c:
            return None
        sign = 1 if m["higher_better"] else -1
        unit_fmt = m["fmt"].replace("%", "")       # "+3.1" rather than "+3.1%" (it's a gap, not a rate)
        def show(score):
            v = score * sign
            return ("+" if v > 0 else "") + unit_fmt.format(v)
        return {t: show(c[t]) for t in ("A+++", "A++", "F-", "F--")}
    return {
        "season": f"{season - 1}-{str(season)[-2:]}",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": source,
        "tables": [
            {
                "key": t["key"],
                "label": t["label"],
                "level": t.get("level"),
                "next": t.get("next", ""),
                "blurb": t["blurb"],
                "default_sort": t["default_sort"],
                "available": available[t["key"]],
                "source": t.get("source", "Basketball-Reference"),
                "note": {"shooting": shooting_note, "playtypes": playtypes_note}.get(t["key"], ""),
                "layout": t.get("layout"),
                "pair_hint": t.get("pair_hint", ""),
                "metrics": [{**{k: m.get(k) for k in public_keys}, "historic_marks": historic_marks(m)}
                            for m in t["metrics"]],
            }
            for t in TABLES
        ],
        "grade_scale": grade_scale(),
        "contender_rules": CONTENDER_RULES,
        "historic": {
            "enabled": history.available,
            "min_games": MIN_GAMES,
            "short_window": SHORT_WINDOW,
            "long_window": LONG_WINDOW,
            "share": TOP_SHARE,
        },
        "teams": teams,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--season", type=int, default=current_season(), help="Season END year, e.g. 2027 for 2026-27")
    parser.add_argument("--csv", help="Build from a saved CSV instead of scraping (see STANDARD_COLS)")
    args = parser.parse_args()

    team_note = ""
    if args.csv:
        df, source = load_csv(args.csv), f"Basketball-Reference (snapshot: {Path(args.csv).name})"
    else:
        df, team_note = sources.team_table(args.season, scrape)
        source = ("ESPN box scores via hoopR (Basketball-Reference unavailable)" if "ESPN" in team_note
                  else f"https://www.basketball-reference.com/leagues/NBA_{args.season}.html")

    offline = bool(args.csv)
    ESPN_LOGOS.update(espn_logos(args.season, offline))
    shooting, shooting_note = load_shooting(args.season, offline=offline)
    team_pt, team_pt_note = pt_mod.load_team(args.season, offline)
    history = History(args.season)
    if not history.available:
        print("Historic grades: no history on file yet. Run `python scraper/history.py` once to enable them.")

    # Player data (Basketball-Reference) feeds both team Impact and the Players pages
    adv = per_poss = None
    player_note = ""
    if not offline:
        time.sleep(3)                            # spacing between Basketball-Reference requests
        adv, per_poss, player_note = sources.player_tables(args.season, fetch_advanced, pl_mod.fetch_per_poss)
    # Senior Résumé (quadrants): last season's BPM covers players with few minutes this year
    adv_prev = None
    if adv is not None and not offline:
        time.sleep(4)
        adv_prev = sources.advanced_only(args.season - 1, fetch_advanced)
    try:
        has_bpm = adv is not None and "OBPM" in adv and adv["OBPM"].notna().any()
        quads, quads_note = quad_mod.build(args.season, df, adv if has_bpm else None,
                                           adv_prev if has_bpm else None, offline=offline)
    except Exception as err:  # noqa: BLE001
        quads, quads_note = None, ""
        print(f"Quadrants: failed ({err})")
    if quads is not None:
        print(f"Quadrants: {quads_note}")

    payload = build_payload(df, args.season, source, shooting, shooting_note, history,
                            team_pt, team_pt_note, quads)
    for t in payload["tables"]:
        if t["key"] == "quadrants":
            t["note"] = quads_note
        elif team_note and t["key"] in ("newbie", "four_factors"):
            t["note"] = (team_note + " " + (t.get("note") or "")).strip()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2)
    (OUT_DIR / "team_stats.json").write_text(text)
    (OUT_DIR / "team_stats.js").write_text(
        f"// Generated by scraper/scrape_stats.py - do not edit by hand\nwindow.TEAM_STATS = {text};\n"
    )
    print(f"Wrote {len(payload['teams'])} teams for {payload['season']} -> {OUT_DIR}")

    # ---- Players pages ----
    if adv is not None and per_poss is not None:
        passing = pl_mod.load_passing(args.season, offline)
        player_pt, player_pt_note = pt_mod.load_player(args.season, offline)
        pace = float(df["Pace"].mean()) if "Pace" in df else None
        time.sleep(4)                            # spacing between Basketball-Reference requests
        per_game = sources.per_game(args.season, pl_mod.fetch_per_game)
        frame = pl_mod.build_player_frame(adv, per_poss, passing, player_pt, league_pace=pace, per_game=per_game)
        ppayload = pl_mod.build_player_payload(frame, args.season,
                                               ["Basketball-Reference", "NBA.com stats"], player_pt_note)
    else:
        ppayload = {"season": payload["season"], "updated": payload["updated"], "rows": [],
                    "qualifier": "", "source": "", "tables": [
                        {**{k: t[k] for k in ("key", "label", "level", "blurb", "default_sort")},
                         "next": t.get("next", ""), "available": False, "layout": t.get("layout"),
                         "pair_hint": t.get("pair_hint", ""), "note": "",
                         "source": "Basketball-Reference + NBA.com stats",
                         "metrics": [{k: m.get(k) for k in ("key", "label", "definition", "formula",
                                                           "higher_better", "role", "pair", "pair_label", "side",
                                                           "part", "plain", "group")}
                                     for m in t["metrics"]]}
                        for t in pl_mod.PLAYER_TABLES]}
    # A table whose stats are all missing today (e.g. BPM on a backup day) is shown as unavailable
    for t in ppayload.get("tables", []):
        keys = [m["key"] for m in t.get("metrics", []) if not m.get("role")]
        if t.get("available") and ppayload.get("rows") and keys and not any(
                (r.get("stats") or {}).get(k) for r in ppayload["rows"] for k in keys):
            t["available"] = False
    if player_note:
        for t in ppayload.get("tables", []):
            t["note"] = (player_note + " " + (t.get("note") or "")).strip()
    # Safety net: never replace a good player file with an empty one (a failed download
    # would otherwise publish "0 players"). Keep yesterday's file and say so.
    old = OUT_DIR / "player_stats.json"
    if not ppayload["rows"] and old.exists() and not args.csv:
        try:
            kept = len(json.loads(old.read_text()).get("rows", []))
        except Exception:  # noqa: BLE001
            kept = 0
        if kept:
            print(f"!! Players: no player data this run; KEPT the previous file ({kept} players). "
                  "Fix the error above and run again before pushing.")
            return
    ptext = json.dumps(ppayload, indent=2)
    (OUT_DIR / "player_stats.json").write_text(ptext)
    (OUT_DIR / "player_stats.js").write_text(
        f"// Generated by scraper/scrape_stats.py - do not edit by hand\nwindow.PLAYER_STATS = {ptext};\n")
    print(f"Wrote {len(ppayload['rows'])} qualified players -> {OUT_DIR / 'player_stats.js'}")


if __name__ == "__main__":
    main()

"""
Players track + team Impact.

Sources
-------
    Basketball-Reference  NBA_<season>_advanced.html   USG%, AST%, PER, OBPM/DBPM, OWS/DWS
                          NBA_<season>_per_poss.html   FGA, FTA, TOV, AST, PTS per 100 possessions
    NBA.com               leaguedashptstats (Passing)  assist points created (a pass to a 3 = 3)
                          synergyplaytypes             player play types (see playtypes.py)

Everything is per 100 possessions or per possession, never per game.

Who is graded: rotation players, at least MIN_GAMES games and MIN_MPG minutes per
game. Grades are percentiles among those players only.

Ball Flow       = (FGA + 0.44*FTA + TOV + AST) per 100 team possessions while on floor
Points per Touch = (PTS + assist points created) / (FGA + 0.44*FTA + TOV + AST)
"""

from __future__ import annotations

import io
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from images import local_image
from bref import find_table, get_html
import requests

import nbacom
from espn import norm_name
from grading import GRADE_COLORS, GRADE_TEXT_COLORS, GRADES, grade_index, percentile, role_tier
from metrics import PLAYER_TABLES
from nba_shooting import season_string
from teams import BREF_ABBR, NAME_BY_ABBR, TEAMS

ROOT = Path(__file__).resolve().parent.parent
PASSING_CACHE = ROOT / "data" / "passing_cache.csv"

MIN_GAMES = 10
MIN_MPG = 15.0
FALLBACK_PTS_PER_AST = 2.35        # only used if NBA.com passing data is unavailable


# --------------------------------------------------------------------------- fetching
def fetch_per_poss(season: int) -> pd.DataFrame:
    url = f"https://www.basketball-reference.com/leagues/NBA_{season}_per_poss.html"
    t = find_table(get_html(url), ["per_poss", "per_poss_stats"],
                   ["Player", "FGA", "FTA", "TOV", "AST", "PTS"])
    t = t.loc[:, ~t.columns.duplicated()]
    team_col = "Team" if "Team" in t.columns else "Tm"
    t = t[t["Player"].notna() & (t["Player"] != "Player") & (t["Player"] != "League Average")]
    t = t.rename(columns={team_col: "Team"})[["Player", "Team", "FGA", "FTA", "TOV", "AST", "PTS"]].copy()
    for c in ("FGA", "FTA", "TOV", "AST", "PTS"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    return t.dropna()


def fetch_passing(season_end_year: int) -> pd.DataFrame:
    params = {
        "College": "", "Conference": "", "Country": "", "DateFrom": "", "DateTo": "", "Division": "",
        "DraftPick": "", "DraftYear": "", "GameScope": "", "Height": "", "LastNGames": "0", "LeagueID": "00",
        "Location": "", "Month": "0", "OpponentTeamID": "0", "Outcome": "", "PORound": "0", "PerMode": "Totals",
        "PlayerExperience": "", "PlayerOrTeam": "Player", "PlayerPosition": "", "PtMeasureType": "Passing",
        "Season": season_string(season_end_year), "SeasonSegment": "", "SeasonType": "Regular Season",
        "StarterBench": "", "TeamID": "0", "VsConference": "", "VsDivision": "", "Weight": "",
    }
    df = nbacom.frame(nbacom.get("leaguedashptstats", params))
    apc = "AST_POINTS_CREATED" if "AST_POINTS_CREATED" in df.columns else "AST_PTS_CREATED"
    nbacom.need(df, ["PLAYER_ID", "PLAYER_NAME", "AST", apc], "passing")
    return pd.DataFrame({"pid": df["PLAYER_ID"].astype(int), "Player": df["PLAYER_NAME"],
                         "nba_ast": pd.to_numeric(df["AST"]), "ast_pts": pd.to_numeric(df[apc])})


def load_passing(season: int, offline: bool) -> pd.DataFrame | None:
    if not offline:
        try:
            df = fetch_passing(season)
            df["pulled"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            PASSING_CACHE.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(PASSING_CACHE, index=False)
            print(f"Passing: pulled {len(df)} players from NBA.com")
            return df
        except Exception as err:  # noqa: BLE001
            print(f"Passing: NBA.com request failed ({err}); trying cache")
    if PASSING_CACHE.exists():
        print("Passing: using cache")
        return pd.read_csv(PASSING_CACHE)
    print(f"Passing: unavailable; Points per Touch uses {FALLBACK_PTS_PER_AST} points per assist")
    return None


BOX_COLS = {"PTS": "bs_pts", "TRB": "bs_reb", "AST": "bs_ast", "STL": "bs_stl", "BLK": "bs_blk", "TOV": "bs_tov",
            "PF": "bs_pf", "FG": "bs_fgm", "FGA": "bs_fga", "3P": "bs_3pm", "3PA": "bs_3pa", "FT": "bs_ftm", "FTA": "bs_fta"}


def fetch_per_game(season: int) -> pd.DataFrame:
    """Basketball-Reference per-game table -> Player, Team, bs_* columns (per game)."""
    url = f"https://www.basketball-reference.com/leagues/NBA_{season}_per_game.html"
    t = find_table(get_html(url), ["per_game_stats", "per_game"], ["Player", "PTS", "TRB", "AST", "FGA"])
    t = t.loc[:, ~t.columns.duplicated()]
    team_col = "Team" if "Team" in t.columns else "Tm"
    t = t[t["Player"].notna() & (t["Player"] != "Player") & (t["Player"] != "League Average")]
    t = t.rename(columns={team_col: "Team"})
    keep = [c for c in BOX_COLS if c in t.columns]
    out = t[["Player", "Team"] + keep].rename(columns=BOX_COLS).copy()
    for c in out.columns[2:]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out.dropna(subset=["bs_pts"])


def add_box_percentages(df: pd.DataFrame) -> pd.DataFrame:
    """FG%, 3P%, FT% from per-game makes and attempts (blank when he hasn't taken any)."""
    for pct, made, att in (("bs_fg_pct", "bs_fgm", "bs_fga"), ("bs_3p_pct", "bs_3pm", "bs_3pa"),
                           ("bs_ft_pct", "bs_ftm", "bs_fta")):
        if made in df and att in df:
            df[pct] = 100 * df[made] / df[att].where(df[att] > 0)
    return df


# --------------------------------------------------------------------------- shaping
def _one_row_per_player(df: pd.DataFrame) -> pd.DataFrame:
    """Traded players: season stats from the combined (2TM/3TM/TOT) row, team = most recent team."""
    df = df.copy()
    df["is_total"] = df["Team"].astype(str).str.contains("TM|TOT")
    latest = df[~df["is_total"]].groupby("Player", sort=False)["Team"].last()
    stats = df.sort_values("is_total", ascending=False).drop_duplicates("Player")
    stats = stats.drop(columns=["Team", "is_total"]).merge(latest.rename("Team"), on="Player", how="left")
    stats["Team"] = stats["Team"].map(lambda a: NAME_BY_ABBR.get(BREF_ABBR.get(a, a)))
    return stats.dropna(subset=["Team"])


def build_player_frame(adv: pd.DataFrame, per_poss: pd.DataFrame, passing: pd.DataFrame | None,
                       playtypes: pd.DataFrame | None, league_pace: float | None = None,
                       per_game: pd.DataFrame | None = None) -> pd.DataFrame:
    a = _one_row_per_player(adv)
    p = _one_row_per_player(per_poss).drop(columns=["Team"])
    df = a.merge(p, on="Player", how="left")
    df["mpg"] = df["MP"] / df["G"]
    df["key"] = df["Player"].map(norm_name)

    # Box Score (Level 1): per game, matched by name (accent- and suffix-blind)
    if per_game is not None and len(per_game):
        pg = per_game.copy()
        if "Team" in pg.columns and pg["Team"].astype(str).str.contains("TM|TOT").any():
            pg = _one_row_per_player(pg)                 # B-Ref: traded players' combined row
        pg = pg.assign(key=pg["Player"].map(norm_name)).drop(columns=["Player", "Team"], errors="ignore")
        df = df.merge(add_box_percentages(pg).drop_duplicates("key"), on="key", how="left")

    # Points created per assist: exact from NBA.com tracking when we have it
    if passing is not None and len(passing):
        pas = passing.assign(key=passing["Player"].map(norm_name)).drop_duplicates("key")
        df = df.merge(pas[["key", "pid", "nba_ast", "ast_pts"]], on="key", how="left")
        league_rate = pas["ast_pts"].sum() / max(pas["nba_ast"].sum(), 1)
        df["pts_per_ast"] = (df["ast_pts"] / df["nba_ast"]).where(df["nba_ast"] > 0).fillna(league_rate)
    else:
        df["pid"] = pd.NA
        df["pts_per_ast"] = FALLBACK_PTS_PER_AST

    touches = df["FGA"] + 0.44 * df["FTA"] + df["TOV"] + df["AST"]
    df["ball_flow"] = touches                     # per 100 team possessions = a percentage
    df["ppt"] = (df["PTS"] + df["AST"] * df["pts_per_ast"]) / touches.where(touches > 0)
    df["usg"] = df["USG%"]
    df["ast"] = df["AST%"]
    df["per"] = df["PER"]

    # Impact (Level 3): BPM is already per 100 possessions; Win Shares are converted to
    # per 100 possessions played, using the league's pace (about 100 possessions a game)
    pace = league_pace if league_pace and league_pace == league_pace else 100.0
    poss = df["MP"] * pace / 48
    df["p_obpm"] = df["OBPM"]
    df["p_dbpm"] = df["DBPM"]
    df["p_ows"] = df["OWS"] / poss.where(poss > 0) * 100
    df["p_dws"] = df["DWS"] / poss.where(poss > 0) * 100

    if playtypes is not None and len(playtypes):
        pt = playtypes.drop(columns=["pulled"], errors="ignore")
        pt = pt.assign(key=pt["Player"].map(norm_name)).drop(columns=["Player"]).drop_duplicates("key")
        if "pid" in df.columns:
            pt = pt.rename(columns={"pid": "pt_pid"})
        df = df.merge(pt, on="key", how="left")
        if "pt_pid" in df.columns:
            df["pid"] = df["pid"].fillna(df["pt_pid"])
    return df


def team_impact(adv: pd.DataFrame, games: dict[str, int]) -> pd.DataFrame:
    """Team-level OBPM/DBPM (minutes-weighted, x5) and OWS/DWS per 82 games, from per-team rows."""
    d = adv[~adv["Team"].astype(str).str.contains("TM|TOT")].copy()
    d["Team"] = d["Team"].map(lambda a: NAME_BY_ABBR.get(BREF_ABBR.get(a, a)))
    d = d.dropna(subset=["Team"])
    g = d.groupby("Team")
    out = pd.DataFrame({
        "off_bpm": 5 * g.apply(lambda x: (x["OBPM"] * x["MP"]).sum() / x["MP"].sum()),
        "def_bpm": 5 * g.apply(lambda x: (x["DBPM"] * x["MP"]).sum() / x["MP"].sum()),
        "off_ws": g["OWS"].sum(),
        "def_ws": g["DWS"].sum(),
    }).reset_index()
    gp = out["Team"].map(games).astype(float)
    out["off_ws"] = out["off_ws"] * 82 / gp
    out["def_ws"] = out["def_ws"] * 82 / gp
    return out


# --------------------------------------------------------------------------- grading + payload
def _band(grade: str) -> str:
    return {"A": "elite", "B": "good", "C": "average", "D": "below-average", "F": "poor"}[grade[0]]


def summarize_player(table: dict, stats: dict) -> str:
    if table["key"] == "creators":
        flow = stats["ball_flow"]["grade"]                     # role tier, e.g. "Heavy"
        role = {"Heavy": "The offense runs through him", "High": "A big part of the offense",
                "Moderate": "A regular part of the offense", "Light": "A smaller role on offense",
                "Minimal": "Doesn't finish many plays"}[flow]
        eff = _band(stats["ppt"]["grade"])
        if flow in ("Heavy", "High"):
            joiner = " and it works" if eff in ("elite", "good") else ", but it's not producing much" \
                if eff in ("below-average", "poor") else ""
        else:
            joiner = ""
        text = f"{role}{joiner}. {eff.capitalize()} Points per Touch ({stats['ppt']['display']})."
        if stats["ast"]["grade"] in ("Heavy", "High") and stats["usg"]["grade"] in ("Moderate", "Light", "Minimal"):
            text += " Pass-first guy. His assists do more of the work than his shots."
        return text
    if table["key"] == "box_score":
        pts, reb, ast = (stats.get(k) for k in ("bs_pts", "bs_reb", "bs_ast"))
        if not (pts and reb and ast):
            return ""
        text = f"{pts['display']} points, {reb['display']} rebounds and {ast['display']} assists a game."
        graded = {k: v for k, v in stats.items() if v}
        if graded:
            best = max(graded, key=lambda k: graded[k]["percentile"])
            label = {m["key"]: m["plain"] for m in table["metrics"]}[best]
            text += f" Best at {label} ({graded[best]['grade']})."
        return text
    if table["key"] == "player_impact":
        o, d = stats.get("p_obpm"), stats.get("p_dbpm")
        if not o or not d:
            return "Box Plus-Minus is out today. It'll be back with the next update."
        band_o, band_d = _band(o["grade"]), _band(d["grade"])
        if band_o in ("elite", "good") and band_d in ("elite", "good"):
            lead = "Helps on both ends"
        elif o["percentile"] >= d["percentile"]:
            lead = "Offense-first"
        else:
            lead = "Defense-first"
        return (f"{lead}. {band_o.capitalize()} on offense ({o['display']} BPM), {band_d} on defense "
                f"({d['display']} BPM), going by the box score.")
    metric = {m["key"]: m for m in table["metrics"]}
    ppp = {k: v for k, v in stats.items() if v and k in metric and not metric[k].get("role")}
    freq = {k: v for k, v in stats.items() if v and k in metric and metric[k].get("role")}
    if not ppp:
        return "Hasn't run any play type enough to grade yet."
    best = max(ppp, key=lambda k: ppp[k]["percentile"])
    most = max(freq, key=lambda k: freq[k]["value"]) if freq else None
    text = f"Best at {metric[best]['pair_label']} ({ppp[best]['grade']}, {ppp[best]['display']} points per trip)."
    if most:
        text += f" Runs {metric[most]['pair_label']} the most ({freq[most]['display']} of his plays)."
    return text


def build_player_payload(df: pd.DataFrame, season: int, sources: list[str], note: str = "") -> dict:
    q = df[(df["G"] >= MIN_GAMES) & (df["mpg"] >= MIN_MPG)].copy()
    tables_out, rows = [], []
    available = {}
    for t in PLAYER_TABLES:
        cols = [m["key"] for m in t["metrics"]]
        available[t["key"]] = all(c in q.columns for c in cols) and len(q) > 0
    # Percentiles among qualified players; play types also need the possession minimum
    for t in PLAYER_TABLES:
        if not available[t["key"]]:
            continue
        for m in t["metrics"]:
            col = q[m["key"]].astype(float)
            if m.get("poss_col"):                   # player play type: needs 25+ possessions
                col = col.where(q[m["poss_col"]].fillna(0) >= 25)
            if m.get("min_col") and m["min_col"] in q:   # e.g. 3P% needs 1+ attempt a game
                col = col.where(q[m["min_col"]].fillna(0) >= m["min_val"])
            ok = col.notna()
            q[m["key"] + "__pct"] = pd.Series(dtype=float)
            q.loc[ok, m["key"] + "__pct"] = percentile(col[ok], m["higher_better"]).values

    for _, r in q.iterrows():
        abbr = TEAMS[r["Team"]][0]
        stats_by_table = {}
        all_stats = {}
        for t in PLAYER_TABLES:
            if not available[t["key"]]:
                continue
            st = {}
            for m in t["metrics"]:
                pct = r.get(m["key"] + "__pct")
                if pct is None or pd.isna(pct):
                    st[m["key"]] = None
                    continue
                v = float(r[m["key"]])
                gi = grade_index(float(pct))
                sub, sub_value = None, None
                if m.get("sub"):
                    vals = [r.get(c) for c in m["sub"]]
                    if all(x is not None and not pd.isna(x) for x in vals):
                        sub_value = float(vals[0])
                        sub = m.get("sub_fmt", "{}").format(*[float(x) for x in vals])
                cell = {"value": round(v, 4), "display": m["fmt"].format(v), "sub": sub,
                        "sub_value": sub_value, "percentile": round(float(pct) * 100, 1),
                        "grade": GRADES[gi], "color": GRADE_COLORS[gi], "text": GRADE_TEXT_COLORS[gi]}
                if m.get("role"):                   # neutral role tier instead of a letter grade
                    label, bg, fg = role_tier(float(pct))
                    cell.update(grade=label, color=bg, text=fg, role_tier=True)
                st[m["key"]] = cell
            stats_by_table[t["key"]] = st
            all_stats.update(st)
        pid = r.get("pid")
        rows.append({
            "team": r["Player"],                     # the row's display name ("team" so the page code is shared)
            "player_team": r["Team"], "abbr": abbr,
            "logo": (local_image(f"https://cdn.nba.com/headshots/nba/latest/260x190/{int(pid)}.png",
                                 "players", f"nba{int(pid)}")
                     if pid is not None and not pd.isna(pid) else None),
            "meta": f"{abbr} · {r['mpg']:.1f} min",
            "stats": all_stats,
            "summary": {t["key"]: summarize_player(t, stats_by_table[t["key"]])
                        for t in PLAYER_TABLES if available[t["key"]]},
        })

    public = ("key", "label", "sublabel", "group", "definition", "formula", "higher_better",
              "role", "pair", "pair_label", "side", "part", "sub_label", "short")
    for t in PLAYER_TABLES:
        mets = []
        for m in t["metrics"]:
            d = {k: m.get(k) for k in public}
            if "{avg}" in (d["definition"] or "") and m["key"] in q:
                d["definition"] = d["definition"].replace("{avg}", m["fmt"].format(q[m["key"]].mean()))
            mets.append(d)
        tables_out.append({
            "key": t["key"], "label": t["label"], "level": t["level"], "next": t.get("next", ""),
            "blurb": t["blurb"], "default_sort": t["default_sort"], "available": available[t["key"]],
            "layout": t.get("layout"), "pair_hint": t.get("pair_hint", ""),
            "source": "Basketball-Reference + NBA.com stats",
            "note": note if t["key"] == "player_playtypes" else "", "metrics": mets,
        })
    return {
        "season": f"{season - 1}-{str(season)[-2:]}",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": " + ".join(sources),
        "qualifier": f"{MIN_GAMES}+ games and {MIN_MPG:.0f}+ minutes per game",
        "tables": tables_out,
        "rows": rows,
    }

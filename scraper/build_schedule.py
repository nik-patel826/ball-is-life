"""
Build the Schedule page's data: games for today + the next 7 days (Eastern time),
with spreads, a watchability score and offense-vs-defense matchups.

Run AFTER scrape_stats.py (it reads site/data/team_stats.json for grades):
    python scraper/scrape_stats.py
    python scraper/build_schedule.py

Output: site/data/schedule.json and site/data/schedule.js (window.SCHEDULE)

Levels on the page
------------------
1. Games      time (ET), matchup, records, spread, total, NBA Cup tag
2. Watchability (0-10) = rank of (25% Excitement + 35% Quality + 30% Stars + 10% Stakes)
              Excitement is learned from 13,000+ past games (watch_model.py), refit nightly
3. Matchups   play type battles in raw points per 100 possessions (frequency x PPP):
              top 3 showdowns (strength vs strength) and mismatches (one side
              should win easily). Falls back to Four Factors if play type data is missing.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

from espn import ET, fetch_games, fetch_headshots, fetch_injuries, nba_api_headshot
from stars import STAR_SHARE, STAR_PEAK, STAR_POINTS, fetch_advanced, star_list
import accolades
from teams import CONFERENCE
from images import first_local
import hoopr

HOOPR_SHOTS: dict[str, str] = {}   # player name key -> ESPN headshot address (backup, from hoopR box scores)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"

DAYS = 8                     # today + 7
from watch_model import SITE_WEIGHTS as WEIGHTS, LiveModel   # 60/15/15/10 (decided 12/23)
HOME_EDGE = 1.5              # points, used only to estimate a margin when no spread is posted
PLAY_PROB = {"out": 0.0, "doubtful": 0.25, "questionable": 0.5, "day-to-day": 0.75, "probable": 0.9}


# --------------------------------------------------------------------------- helpers
# Five even tiers (user decision 2026-12-23). The score is a RANK: where this game's blend
# lands among every game since 2015-16, out of 10, so each 2-point tier holds ~20% of games.
TIERS = [(8.0, "Primetime"), (6.0, "Worth it"), (4.0, "Background"), (2.0, "Skip"), (0.0, "Why?")]


PRIMETIME_MIN_QUALITY = 50.0  # Quality bar (0-100) below 5/10 -> can't be Primetime, whatever the spread
SUPERSTAR_FLOOR = 4.0        # an All-NBA (last 2 seasons) player expected to play -> at least Background
SUPERSTAR_FLOOR_BOTH = 6.0   # one on each side -> at least Worth it


def label(score: float) -> str:
    """score is on the 0-10 scale shown on the site."""
    return next(name for cut, name in TIERS if score >= cut)


def play_prob(status: str | None) -> float:
    if not status:
        return 1.0
    return PLAY_PROB.get(status.strip().lower(), 1.0)


def team_quality(team: dict, win_pct_rank: dict[str, float] | None = None) -> float:
    """0-100: half Net Rating percentile, half win-loss record percentile (revised 12/23:
    the old average of every stat's grade squeezed a 6-14 team and a 16-5 team together)."""
    net = team["stats"]["nrtg"]["percentile"]
    rec = (win_pct_rank or {}).get(team["team"], net)
    return (net + rec) / 2


def record_percentiles(teams: dict) -> dict[str, float]:
    """Each team's win % as a league percentile (0 = worst record, 100 = best; ties share)."""
    wp = {n: t["w"] / max(t["w"] + t["l"], 1) for n, t in teams.items()}
    vals = sorted(wp.values())
    k = max(len(vals) - 1, 1)
    return {n: 100 * (sum(v < x for v in vals) + (sum(v == x for v in vals) - 1) / 2) / k for n, x in wp.items()}


def seeds(teams: dict) -> dict[str, int]:
    """Conference seed (1-15) by win %, Net Rating as tiebreak."""
    out = {}
    for conf in ("East", "West"):
        ts = [t for t in teams.values() if CONFERENCE.get(t["team"]) == conf]
        ts.sort(key=lambda t: (t["w"] / max(t["w"] + t["l"], 1), t["stats"]["nrtg"]["value"]), reverse=True)
        out.update({t["team"]: i + 1 for i, t in enumerate(ts)})
    return out


# --------------------------------------------------------------------------- components
def excitement(margin: float) -> float:
    """v1: closer expected games tend to swing more. Pick'em = 100, 5 pts ~ 57, 10 pts ~ 33."""
    return 100 * math.exp(-abs(margin) / 9)


def quality(qh: float, qa: float) -> float:
    """Good vs good > good vs bad > bad vs bad: average of the mean and the weaker team."""
    return ((qh + qa) / 2 + min(qh, qa)) / 2


def stars_component(stars: list[dict]) -> float:
    """60% the best star playing (a superstar alone is worth tuning in for: Wemby vs anyone)
    + 40% depth (diminishing returns on star points). Each star counts by his chance to play."""
    if not stars:
        return 0.0
    best = max(STAR_PEAK.get(s["tier"], 50) * s["prob"] for s in stars)
    pts = sum(STAR_POINTS.get(s["tier"], 1.0) * s["prob"] for s in stars)
    return 0.6 * best + 0.4 * 100 * (1 - math.exp(-pts / 5))


def stakes(game: dict, seed: dict, progress: float) -> tuple[float, str]:
    notes = game.get("notes", "")
    low = notes.lower()
    if "play-in" in low:
        return 100.0, "Play-In"
    if "cup" in low:
        knockout = any(k in low for k in ("quarterfinal", "semifinal", "championship", "final"))
        return (100.0 if knockout else 70.0), notes
    def closeness(team):
        s = seed.get(team, 8)
        d = min(abs(s - 6.5), abs(s - 10.5))       # distance from the 6/7 and 10/11 lines
        return max(0.0, min(1.0, 1 - (d - 0.5) / 4))
    c = (closeness(game["home"]) + closeness(game["away"])) / 2
    same_conf = CONFERENCE.get(game["home"]) == CONFERENCE.get(game["away"])
    val = min(100.0, 100 * progress ** 2 * c * (1.25 if same_conf else 1.0))
    why = "Standings race" if val >= 40 else ""
    return val, why


# --------------------------------------------------------------------------- matchups
# Level 3 lines up each offense against the other team's defense, one stat at a time, in
# every stat family on the Statistics page. Every battle is scored on league percentiles
# (0 = worst, 1 = best for that side), so families compare fairly in the mixed "Top" view.
PLAYTYPES = [("tr", "Transition"), ("iso", "Isolation"), ("pnrbh", "P&R Ball Handler"),
             ("pnrrm", "P&R Roll Man"), ("post", "Post-Up"), ("spot", "Spot-Up"), ("hand", "Handoff"),
             ("cut", "Cut"), ("offscr", "Off Screen"), ("putback", "Putbacks")]
ZONES = [("ra", "Restricted Area"), ("paint", "Paint (Non-RA)"), ("mid", "Mid-Range"),
         ("corner3", "Corner 3"), ("atb3", "Above Break 3")]
# (key, label, offense verb, defense verb, offense higher is better)
FACTOR_ROWS = [("efg", "Shooting (eFG%)", "shoots", "allows", True),
               ("tov", "Turnovers (TOV%)", "turns it over on", "forces", False),
               ("fta", "Free throws (FTA rate)", "draws", "allows", True),
               ("oreb", "Off. rebounding (OREB%)", "grabs", "allows", True)]
FAMILIES = [("four_factors", "Four Factors"), ("shooting", "Shooting"), ("playtypes", "Playtypes")]
SHOWDOWN_MIN = 0.6     # both sides in the league's top 40%
MISMATCH_GAP = 0.4     # sides 40+ percentile points apart
FAMILY_CAP = 2         # the mixed Top view takes at most 2 battles from one family
MIN_PTS100 = 3.0       # play types worth almost nothing to either team are skipped
TOP_N = 3


def ordinal(k: int) -> str:
    return f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}"


def rank_words(value: float, league: list[float], higher_first: bool, words=("most", "fewest")) -> tuple[int, str]:
    """Rank in the league (1 = first in the given order) and words like '3rd most' or 'league low'.
    words = (word for the top of the list, word for the bottom)."""
    order = sorted(league, reverse=higher_first)
    r, n = order.index(value) + 1, len(order)
    hi, lo = words
    if r == 1:
        return r, f"league {'high' if hi == 'most' else hi}"
    if r == n:
        return r, f"league {'low' if lo == 'fewest' else lo}"
    # "13th worst of 30", so it's clear what the rank is out of
    return r, (f"{ordinal(r)} {hi} of {n}" if r <= n / 2 else f"{ordinal(n + 1 - r)} {lo} of {n}")


def good_pct(value: float, league: list[float], higher_better: bool) -> float:
    """League percentile where 1 = best for this side (not just the biggest number)."""
    order = sorted(league, reverse=higher_better)
    n = len(order)
    return (n - (order.index(value) + 1)) / (n - 1) if n > 1 else 0.5


def pts100(team: dict, side: str, key: str) -> float | None:
    """Points per 100 possessions from one play type = frequency (%) x PPP."""
    f, p = team["stats"].get(f"{side}_{key}_freq"), team["stats"].get(f"{side}_{key}")
    if not f or not p or f.get("value") is None or p.get("value") is None:
        return None
    return f["value"] * p["value"]


def stat_value(team: dict, key: str) -> float | None:
    c = team["stats"].get(key)
    return None if not c or c.get("value") is None else c["value"]


def _side(team, verb, value, display, words, pct):
    from grading import GRADE_COLORS, GRADE_TEXT_COLORS, grade_index
    i = grade_index(pct)
    return {"team": team["team"], "abbr": team["abbr"], "verb": verb, "val": display,
            "words": words, "color": GRADE_COLORS[i], "text": GRADE_TEXT_COLORS[i]}


def _battles(stat_list, home, away, teams):
    """stat_list: dicts with off/def value getters, labels and directions. Returns raw battle rows."""
    rows = []
    for st in stat_list:
        league_off = [v for t in teams.values() if (v := st["get_off"](t)) is not None]
        league_def = [v for t in teams.values() if (v := st["get_def"](t)) is not None]
        if len(league_off) < 2 or len(league_def) < 2:
            return []                          # family not loaded
        for off, de in ((home, away), (away, home)):
            o, d = st["get_off"](off), st["get_def"](de)
            if o is None or d is None or not st.get("keep", lambda o, d: True)(o, d):
                continue
            o_pct = good_pct(o, league_off, st["off_hb"])
            d_pct = good_pct(d, league_def, not st["off_hb"] if st.get("def_flip") else st["def_hb"])
            _, o_words = rank_words(o, league_off, *st["words_off"])
            _, d_words = rank_words(d, league_def, *st["words_def"])
            rows.append({
                "family": st["family"], "stat": st["key"], "label": st["label"], "unit": st["unit"],
                "off": _side(off, st["off_verb"], o, st["fmt"](o), o_words, o_pct),
                "def": _side(de, st["def_verb"], d, st["fmt"](d), d_words, d_pct),
                "o_pct": o_pct, "d_pct": d_pct, "size": st.get("size", lambda o, d: 1.0)(o, d),
            })
    return rows


def family_stats(family: str) -> list[dict]:
    """How to read each family's numbers. Ranks for rate stats read 'best/worst';
    play type points read 'most/fewest' (more points is good on offense, bad on defense)."""
    best = lambda hb: (hb, ("best", "worst"))
    if family == "four_factors":
        out = []
        for key, label, ov, dv, hb in FACTOR_ROWS:
            # Defense: opponent eFG/FTA/OREB lower is better; forcing turnovers higher is better
            def_hb = not hb if key != "tov" else True
            out.append({"family": family, "key": key, "label": label, "unit": "",
                        "get_off": (lambda t, k=key: stat_value(t, f"off_{k}")),
                        "get_def": (lambda t, k=key: stat_value(t, f"def_{k}")),
                        "off_hb": hb, "def_hb": def_hb, "off_verb": ov, "def_verb": dv,
                        "words_off": best(hb), "words_def": best(def_hb),
                        "fmt": (lambda v, k=key: f"{v:.3f}" if k == "fta" else f"{v:.1f}%")})
        return out
    if family == "shooting":
        return [{"family": family, "key": z, "label": f"{lab} FG%", "unit": "",
                 "get_off": (lambda t, k=z: stat_value(t, f"off_{k}")),
                 "get_def": (lambda t, k=z: stat_value(t, f"def_{k}")),
                 "off_hb": True, "def_hb": False, "off_verb": "hits", "def_verb": "allows",
                 "words_off": best(True), "words_def": best(False),
                 "fmt": lambda v: f"{v:.1f}%"} for z, lab in ZONES]
    if family == "playtypes":
        return [{"family": family, "key": k, "label": lab, "unit": "pts/100",
                 "get_off": (lambda t, k=k: pts100(t, "off", k)),
                 "get_def": (lambda t, k=k: pts100(t, "def", k)),
                 "off_hb": True, "def_hb": False, "off_verb": "scores", "def_verb": "allows",
                 "words_off": (True, ("most", "fewest")), "words_def": (True, ("most", "fewest")),
                 "fmt": lambda v: f"{v:.1f}",
                 "keep": lambda o, d: max(o, d) >= MIN_PTS100,
                 "size": lambda o, d: (o + d) / 2} for k, lab in PLAYTYPES]
    return []


def _pick(rows, weighted: bool, cap: int | None):
    """Top showdowns and mismatches from battle rows.
    Showdown: both sides strong (each >= SHOWDOWN_MIN); score = the weaker side's percentile.
    Mismatch: sides far apart (gap >= MISMATCH_GAP); score = the gap.
    weighted: Playtypes view only, favor play types with more points at stake.
    cap: mixed Top view only, at most `cap` battles per family in each list."""
    biggest = max((r["size"] for r in rows), default=1) or 1
    w = (lambda r: 0.5 + 0.5 * r["size"] / biggest) if weighted else (lambda r: 1.0)
    w_mis = (lambda r: r["size"]) if weighted else (lambda r: 1.0)

    def take(cands, score):
        chosen, per_fam = [], {}
        for r in sorted(cands, key=lambda r: (score(r), r["o_pct"] + r["d_pct"]), reverse=True):
            if cap and per_fam.get(r["family"], 0) >= cap:
                continue
            # eFG% and the zone FG% battles tell the same story: show one of them per offense
            if cap and any(c["off"]["team"] == r["off"]["team"] and
                           {c["family"], r["family"]} == {"four_factors", "shooting"} and
                           "efg" in (c["stat"], r["stat"]) for c in chosen):
                continue
            chosen.append(r)
            per_fam[r["family"]] = per_fam.get(r["family"], 0) + 1
            if len(chosen) == TOP_N:
                break
        return chosen

    show = take([r for r in rows if min(r["o_pct"], r["d_pct"]) >= SHOWDOWN_MIN],
                lambda r: min(r["o_pct"], r["d_pct"]) * w(r))
    used = {(r["off"]["team"], r["family"], r["stat"]) for r in show}
    mism = take([r for r in rows if abs(r["o_pct"] - r["d_pct"]) >= MISMATCH_GAP
                 and (r["off"]["team"], r["family"], r["stat"]) not in used],
                lambda r: abs(r["o_pct"] - r["d_pct"]) * w_mis(r))
    clean = lambda r, edge=False: {**{k: v for k, v in r.items() if k not in ("o_pct", "d_pct", "size")},
                                   **({"edge": r["off"]["abbr"] if r["o_pct"] > r["d_pct"] else r["def"]["abbr"]}
                                      if edge else {})}
    return [clean(r) for r in show], [clean(r, True) for r in mism]


def headline(home: dict, away: dict, teams: dict) -> list[dict]:
    """Team-wide line on every card: each offense (Off Rtg) vs the other defense (Def Rtg)."""
    from grading import GRADE_COLORS, GRADE_TEXT_COLORS, grade_index
    lo = [t["stats"]["ortg"]["value"] for t in teams.values()]
    ld = [t["stats"]["drtg"]["value"] for t in teams.values()]
    out = []
    for off, de in ((away, home), (home, away)):
        o, d = off["stats"]["ortg"]["value"], de["stats"]["drtg"]["value"]
        po, pd_ = good_pct(o, lo, True), good_pct(d, ld, False)
        out.append({
            "off": {"abbr": off["abbr"], "val": f"{o:.1f}", "words": rank_words(o, lo, True, ("best", "worst"))[1],
                    "color": GRADE_COLORS[grade_index(po)], "text": GRADE_TEXT_COLORS[grade_index(po)]},
            "def": {"abbr": de["abbr"], "val": f"{d:.1f}", "words": rank_words(d, ld, False, ("best", "worst"))[1],
                    "color": GRADE_COLORS[grade_index(pd_)], "text": GRADE_TEXT_COLORS[grade_index(pd_)]},
        })
    return out


def matchups(home: dict, away: dict, teams: dict) -> dict:
    """Headline + one view per loaded stat family + the mixed Top view."""
    views, all_rows = [], []
    for fam, label in FAMILIES:
        rows = _battles(family_stats(fam), home, away, teams)
        if not rows:
            continue
        all_rows += rows
        show, mism = _pick(rows, weighted=(fam == "playtypes"), cap=None)
        views.append({"key": fam, "label": label, "showdowns": show, "mismatches": mism})
    if views:
        show, mism = _pick(all_rows, weighted=False, cap=FAMILY_CAP)
        views.insert(0, {"key": "top", "label": "Top", "showdowns": show, "mismatches": mism})
    return {"headline": headline(home, away, teams), "views": views}


# --------------------------------------------------------------------------- ranking
class ScoreRanker:
    """Turns a game's 0-100 blend into its rank out of 10.

    Starts from the blend of every past game (rebuilt from history in watch_model.py, with
    an approximate Stars bar), then switches to the site's own scored games once 300+ have
    been saved (data/models/live_blends.csv, last 365 days), so it calibrates itself."""
    PATH = ROOT / "data" / "models" / "live_blends.csv"

    def __init__(self):
        import pandas as pd
        self.pd = pd
        self.live = pd.read_csv(self.PATH) if self.PATH.exists() else pd.DataFrame(columns=["id", "date", "blend"])
        self.new = []
        hist = (ROOT / "data" / "models" / "history_blends.npy")
        import numpy as np
        self.np = np
        self.hist = np.sort(np.load(hist)) if hist.exists() else None

    def reference(self):
        if len(self.live) >= 300:
            return self.np.sort(self.live["blend"].to_numpy(dtype=float))
        return self.hist

    def score(self, blend: float, game_id: str, date: str) -> float:
        self.new.append({"id": str(game_id), "date": date, "blend": round(blend, 3)})
        ref = self.reference()
        if ref is None or not len(ref):
            return round(blend / 10, 1)
        return round(10 * self.np.searchsorted(ref, blend, side="right") / len(ref), 1)

    def save(self):
        df = self.pd.concat([self.live.assign(id=self.live["id"].astype(str)), self.pd.DataFrame(self.new)])
        df = df.drop_duplicates("id", keep="last")
        cutoff = (datetime.now(ET).date().toordinal() - 365)
        df = df[self.pd.to_datetime(df["date"]).map(lambda x: x.toordinal()) >= cutoff]
        self.PATH.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(self.PATH, index=False)


# --------------------------------------------------------------------------- build
def build(games: list[dict], stats: dict, injuries: dict, stars_df, headshots: dict | None = None) -> dict:
    headshots = headshots or {}
    teams = {t["team"]: t for t in stats["teams"]}
    seed = seeds(teams)
    gp = [t["w"] + t["l"] for t in teams.values()]
    progress = min(1.0, (sum(gp) / len(gp)) / 82) if gp else 0.0
    rec_pct = record_percentiles(teams)
    quality_by_team = {n: team_quality(t, rec_pct) for n, t in teams.items()}
    live = LiveModel()
    ranker = ScoreRanker()

    def net_pct(t):   # the same quality signal the model was trained on (Net Rating percentile)
        n = t["w"] + t["l"]
        return t["stats"]["nrtg"]["percentile"] * n / (n + 10) + 50 * 10 / (n + 10)

    out = []
    for g in games:
        h, a = teams.get(g["home"]), teams.get(g["away"])
        if not h or not a:
            continue
        # ---- Level 1
        odds = g.get("odds")
        if odds:
            hs = odds["home_spread"]
            # Shown from the favorite's side, e.g. "CLE -5.5"
            spread_text = "Even" if hs == 0 else f"{h['abbr']} {hs:g}" if hs < 0 else f"{a['abbr']} -{hs:g}"
            margin, margin_src = -hs, "spread"
        else:
            spread_text = None
            margin = h["stats"]["nrtg"]["value"] - a["stats"]["nrtg"]["value"] + (0 if g["neutral"] else HOME_EDGE)
            margin_src = "Net Rating"

        # ---- Level 2
        def team_stars(t):
            rows = stars_df[stars_df["Team"] == t["team"]] if stars_df is not None else []
            inj = injuries.get(t["team"], {})
            shots = headshots.get(t["team"], {})
            res = []
            for r in (rows.itertuples() if len(rows) else []):
                status = inj.get(r.key)
                res.append({"name": r.Player, "why": r.why, "tier": r.tier,
                            "share": None if r.share is None or r.share != r.share else round(float(r.share) * 100, 1),
                            "status": status or "Active", "prob": play_prob(status),
                            # Saved into site/img/players; ESPN roster photo, then hoopR's, then NBA.com
                            "headshot": first_local([shots.get(r.key), HOOPR_SHOTS.get(r.key),
                                                     nba_api_headshot(r.Player)], "players", r.key)})
            return res
        hs_, as_ = team_stars(h), team_stars(a)
        n_avail = sum(s["prob"] for s in hs_ + as_)
        st_val, st_why = stakes(g, seed, progress)
        # Components are computed 0-100, then shown on a 0-10 scale (one decimal)
        raw = {
            "excitement": live.excitement_bar(margin, quality(net_pct(h), net_pct(a)), n_avail),
            "quality": quality(quality_by_team[h["team"]], quality_by_team[a["team"]]),
            "stars": stars_component(hs_ + as_),
            "stakes": st_val,
        }
        comp = {k: round(v / 10, 1) for k, v in raw.items()}
        blend = sum(raw[k] * w for k, w in WEIGHTS.items())
        score = ranker.score(blend, g["id"], g["date_et"])
        rank = score                               # before the Primetime cap / superstar bump
        capped = False
        # Superstar floor (user decision 12/23): people tune in for these players whatever the spread
        sup_h = [x for x in hs_ if x.get("tier") == "superstar" and x["prob"] >= 0.5]
        sup_a = [x for x in as_ if x.get("tier") == "superstar" and x["prob"] >= 0.5]
        boost = ""
        floor = SUPERSTAR_FLOOR_BOTH if (sup_h and sup_a) else SUPERSTAR_FLOOR if (sup_h or sup_a) else 0.0
        # Primetime needs two decent teams: a weak Quality bar caps the game at Worth it
        if score >= TIERS[0][0] and raw["quality"] < PRIMETIME_MIN_QUALITY:
            score = round(TIERS[0][0] - 0.1, 1)
            capped = True
        if floor and score < floor:
            score = floor
            names = [x["name"].split(" ")[-1] for x in (sup_a + sup_h)]
            boost = " & ".join(names) + " playing"

        out.append({
            "id": g["id"], "date": g["date_et"], "time": g["time_et"], "tip": g["tip_iso"],
            "state": g["state"], "status": g["status_text"], "neutral": g["neutral"], "notes": g["notes"],
            "home": {"team": h["team"], "abbr": h["abbr"], "logo": h["logo"], "w": h["w"], "l": h["l"],
                     "seed": seed.get(h["team"]), "conf": CONFERENCE.get(h["team"]), "stars": hs_},
            "away": {"team": a["team"], "abbr": a["abbr"], "logo": a["logo"], "w": a["w"], "l": a["l"],
                     "seed": seed.get(a["team"]), "conf": CONFERENCE.get(a["team"]), "stars": as_},
            "tv": g.get("tv") or {},
            "spread": spread_text, "total": (odds or {}).get("total"),
            "margin": round(margin, 1) or 0.0, "margin_source": margin_src,
            "watch": {"score": score, "label": label(score), "components": comp, "stakes_why": st_why,
                      "boost": boost, "blend": round(blend / 10, 1), "rank": rank, "capped": capped},
            "matchups": matchups(h, a, teams),
        })
    ranker.save()
    out.sort(key=lambda x: x["tip"])
    return {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "built_for_et": datetime.now(ET).date().isoformat(),
        "available": True,
        "weights": WEIGHTS,
        "star_share": STAR_SHARE,
        "season_progress": round(progress, 3),
        "games": out,
    }


def write(payload: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2)
    (DATA / "schedule.json").write_text(text)
    (DATA / "schedule.js").write_text(
        f"// Generated by scraper/build_schedule.py - do not edit by hand\nwindow.SCHEDULE = {text};\n")


def main() -> None:
    import scrape_stats
    stats = json.loads((DATA / "team_stats.json").read_text())
    today = datetime.now(ET).date()
    print(f"Schedule: {today} + {DAYS - 1} days")
    games = fetch_games(today, DAYS)
    injuries = fetch_injuries()
    team_ids = {}
    for g in games:
        team_ids[g["home"]] = g["espn_team_id"]["home"]
        team_ids[g["away"]] = g["espn_team_id"]["away"]
    headshots = fetch_headshots(team_ids)
    try:
        from espn import norm_name
        pb = hoopr.load("player_box", scrape_stats.current_season(),
                        columns=["athlete_display_name", "athlete_headshot_href"])
        HOOPR_SHOTS.update({norm_name(n): u for n, u in zip(pb["athlete_display_name"], pb["athlete_headshot_href"]) if u})
    except Exception as err:  # noqa: BLE001
        print(f"  hoopR headshots unavailable ({err})")
    season = scrape_stats.current_season()
    import sources                       # B-Ref -> saved copy -> hoopR box scores
    adv = sources.advanced_only(season, fetch_advanced)
    from espn import DISPLAY_NAMES
    stars_df = star_list(adv, accolades.load(season), headshots, DISPLAY_NAMES)
    counts = stars_df.groupby("tier").size().to_dict() if len(stars_df) else {}
    print(f"Stars: {len(stars_df)} on teams playing this week {counts}")
    payload = build(games, stats, injuries, stars_df, headshots)
    write(payload)
    print(f"Wrote {len(payload['games'])} games -> {DATA / 'schedule.js'}")


if __name__ == "__main__":
    main()

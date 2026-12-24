"""
How exciting was each game? A win probability model plus a few big individual nights.

1. Win probability (WP): the home team's chance of winning at any moment, from
       margin           home score minus away score
       time left        fraction of regulation left (overtime counts as a little)
       pregame spread   the home team's expected margin (ESPN/DraftKings line)
   Logistic regression on features from a "random walk" view of a game:
   margin / sqrt(time left) and spread x sqrt(time left), plus raw margin and spread. Fitted on ~10 seasons
   of ESPN play-by-play (hoopR) and checked on a season it never saw (calibration below).

2. Realized excitement = sum of every swing in win probability during the game (the
   "excitement index"). A wire-to-wire blowout barely moves; a back-and-forth finish
   piles up swings. Turned into 0-10 by percentile against every game since 2015-16.

3. Big individual nights add a small bonus (decided 12/23, "should count at least a little"):
       40-49 points +0.5    50+ points +1.0    triple-double +0.4
       near quadruple-double (three 10s and an 8+) +1.0    5x5 (5+ in all five) +1.0
   capped at +1.5 per game and 10 overall.

Run directly to (re)fit everything and write data/models/:
    python scraper/excitement.py             # seasons 2016 .. last season, then the current one
Outputs
    data/models/wp_model.json        WP coefficients + calibration table
    data/models/game_excitement.csv  one row per game: swings, bonus, 0-10 score, feats text
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import hoopr

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "data" / "models"
FIRST_SEASON = 2016
PBP_COLS = ["game_id", "season", "season_type", "game_date", "home_score", "away_score", "period_number",
            "clock_minutes", "clock_seconds", "home_team_spread", "game_spread_available"]


# --------------------------------------------------------------------------- play-by-play
def plays(season: int, offline: bool = False) -> pd.DataFrame | None:
    """One row per play with time left, home margin, home spread, and the final result."""
    p = hoopr.load("pbp", season, offline, columns=PBP_COLS)
    if p is None or p.empty:
        return None
    p = p[p["season_type"].isin([2, 3])].copy()
    clock = p["clock_minutes"].astype(float) * 60 + p["clock_seconds"].astype(float)
    per = p["period_number"].astype(int)
    secs = np.where(per <= 4, (4 - per) * 720 + clock, clock)       # overtime: only its own clock
    p["frac"] = np.clip(secs / 2880.0, 0, 1)
    p["margin"] = p["home_score"].astype(float) - p["away_score"].astype(float)
    p["spread"] = pd.to_numeric(p["home_team_spread"], errors="coerce")
    p.loc[~p["game_spread_available"].fillna(False).astype(bool), "spread"] = np.nan
    final = p.groupby("game_id")["margin"].transform("last")
    p["home_win"] = (final > 0).astype(int)
    p["finished"] = p.groupby("game_id")["frac"].transform("min") <= 0.0001
    return p[["game_id", "season", "season_type", "game_date", "frac", "margin", "spread", "home_win", "finished"]]


def features(frac, margin, spread) -> np.ndarray:
    f = np.asarray(frac, dtype=float)
    spread = np.nan_to_num(np.asarray(spread, dtype=float), nan=0.0)
    m = np.asarray(margin, dtype=float)
    return np.column_stack([m / np.sqrt(f + 0.005), spread * np.sqrt(f), m, spread])


class WinProb:
    def __init__(self, coef: list[float], intercept: float):
        self.coef, self.intercept = np.asarray(coef), float(intercept)

    def __call__(self, frac, margin, spread) -> np.ndarray:
        z = features(frac, margin, spread) @ self.coef + self.intercept
        return 1 / (1 + np.exp(-z))

    @classmethod
    def load(cls, path: Path = MODELS / "wp_model.json") -> "WinProb":
        d = json.loads(path.read_text())
        return cls(d["coef"], d["intercept"])


def fit_wp(train: pd.DataFrame, test: pd.DataFrame) -> tuple[WinProb, dict]:
    from sklearn.linear_model import LogisticRegression
    t = train[train["finished"] & train["spread"].notna()]
    t = t.sample(min(len(t), 2_500_000), random_state=0)
    lr = LogisticRegression(C=1e4, max_iter=500).fit(features(t["frac"], t["margin"], t["spread"]), t["home_win"])
    wp = WinProb(lr.coef_[0].tolist(), float(lr.intercept_[0]))

    ev = test[test["finished"] & test["spread"].notna()]
    pred = wp(ev["frac"], ev["margin"], ev["spread"])
    bins = np.clip((pred * 10).astype(int), 0, 9)
    calib = [{"bin": f"{b * 10}-{b * 10 + 10}%", "predicted": round(float(pred[bins == b].mean()), 3),
              "actual": round(float(ev["home_win"].values[bins == b].mean()), 3), "plays": int((bins == b).sum())}
             for b in range(10) if (bins == b).any()]
    brier = float(np.mean((pred - ev["home_win"].values) ** 2))
    # Same check for the final 5 minutes only, where excitement lives
    late = ev["frac"].values <= 300 / 2880
    brier_late = float(np.mean((pred[late] - ev["home_win"].values[late]) ** 2))
    pre = ev.groupby("game_id").first()
    pre_acc = float(((wp(np.ones(len(pre)), np.zeros(len(pre)), pre["spread"]) > 0.5) == pre["home_win"]).mean())
    report = {"test_plays": int(len(ev)), "brier": round(brier, 4), "brier_last5min": round(brier_late, 4),
              "pregame_pick_accuracy": round(pre_acc, 3), "calibration": calib}
    return wp, report


# --------------------------------------------------------------------------- excitement
def game_swings(p: pd.DataFrame, wp: WinProb) -> pd.DataFrame:
    """Sum of |change in home WP| per game, starting from the pregame WP and ending at 0 or 1."""
    p = p[p["finished"]].copy()
    p["wp"] = wp(p["frac"], p["margin"], p["spread"])
    first = p.groupby("game_id").head(1).copy()
    first["wp"] = wp(np.ones(len(first)), np.zeros(len(first)), first["spread"])
    first["order"] = -1
    p["order"] = p.groupby("game_id").cumcount()
    last = p.groupby("game_id").tail(1).copy()
    last["wp"] = last["home_win"].astype(float)
    last["order"] = 10 ** 6
    seq = pd.concat([first, p, last]).sort_values(["game_id", "order"])
    seq["d"] = seq.groupby("game_id")["wp"].diff().abs()
    late = seq["frac"] <= 300 / 2880
    g = seq.groupby("game_id").agg(season=("season", "first"), season_type=("season_type", "first"),
                                   game_date=("game_date", "first"), swings=("d", "sum"),
                                   final_margin=("margin", "last"), spread=("spread", "first"))
    g["late_swings"] = seq[late].groupby("game_id")["d"].sum()
    g["late_swings"] = g["late_swings"].fillna(0.0)
    return g.reset_index()


def big_nights(season: int, offline: bool = False) -> pd.DataFrame:
    """Per game: bonus points and a short text like 'Jokic triple-double; Booker 52 pts'."""
    cols = ["game_id", "athlete_display_name", "team_abbreviation", "points", "rebounds", "assists",
            "steals", "blocks", "minutes"]
    pb = hoopr.load("player_box", season, offline, columns=cols)
    if pb is None or pb.empty:
        return pd.DataFrame(columns=["game_id", "bonus", "feats"])
    stats = pb[["points", "rebounds", "assists", "steals", "blocks"]].apply(pd.to_numeric, errors="coerce").fillna(0)
    tens = (stats >= 10).sum(axis=1)
    eights = (stats >= 8).sum(axis=1)
    fives = (stats >= 5).sum(axis=1)
    pts = stats["points"]
    rows = []
    for i in np.flatnonzero(((pts >= 40) | (tens >= 3) | (fives == 5)).to_numpy()):
        r = pb.iloc[i]
        last = str(r["athlete_display_name"]).split(" ")[-1]
        b, txt = 0.0, []
        if tens.iloc[i] >= 3 and eights.iloc[i] >= 4 and tens.iloc[i] < 4:
            b += 1.0; txt.append(f"{last} near quadruple-double")
        elif tens.iloc[i] >= 4:
            b += 1.5; txt.append(f"{last} quadruple-double")
        elif tens.iloc[i] >= 3:
            b += 0.4; txt.append(f"{last} triple-double")
        if fives.iloc[i] == 5:
            b += 1.0; txt.append(f"{last} 5x5")
        if pts.iloc[i] >= 50:
            b += 1.0; txt.append(f"{last} {int(pts.iloc[i])} pts")
        elif pts.iloc[i] >= 40:
            b += 0.5; txt.append(f"{last} {int(pts.iloc[i])} pts")
        rows.append({"game_id": r["game_id"], "bonus": b, "feats": ", ".join(txt)})
    if not rows:
        return pd.DataFrame(columns=["game_id", "bonus", "feats"])
    f = pd.DataFrame(rows).groupby("game_id").agg(bonus=("bonus", "sum"), feats=("feats", "; ".join)).reset_index()
    f["bonus"] = f["bonus"].clip(upper=1.5)
    return f


def score_games(g: pd.DataFrame, reference: np.ndarray) -> pd.DataFrame:
    """0-10 realized excitement: percentile of swings against the reference games, plus bonus."""
    ref = np.sort(reference)
    g = g.copy()
    g["swing_score"] = 10 * np.searchsorted(ref, g["swings"].values, side="right") / len(ref)
    g["bonus"] = g["bonus"].fillna(0.0)
    g["feats"] = g["feats"].fillna("")
    g["excitement"] = np.minimum(10.0, g["swing_score"] + g["bonus"]).round(2)
    return g


def build_all(current: int, offline: bool = False, refit_wp: bool = True) -> tuple[pd.DataFrame, dict]:
    MODELS.mkdir(parents=True, exist_ok=True)
    seasons = list(range(FIRST_SEASON, current + 1))
    allp = {s: plays(s, offline) for s in seasons}
    allp = {s: p for s, p in allp.items() if p is not None}
    if refit_wp or not (MODELS / "wp_model.json").exists():
        test_season = current - 1
        train = pd.concat([p for s, p in allp.items() if s < test_season])
        wp, report = fit_wp(train, allp[test_season])
        (MODELS / "wp_model.json").write_text(json.dumps(
            {"coef": wp.coef.tolist(), "intercept": wp.intercept,
             "features": ["margin / sqrt(frac_left + 0.005)", "home_spread * sqrt(frac_left)", "margin", "home_spread"],
             "trained_on": f"{FIRST_SEASON}-{test_season - 1}", "tested_on": test_season, **report}, indent=2))
    else:
        wp, report = WinProb.load(), json.loads((MODELS / "wp_model.json").read_text())
    games = []
    for s, p in allp.items():
        g = game_swings(p, wp).merge(big_nights(s, offline), on="game_id", how="left")
        games.append(g)
    games = pd.concat(games, ignore_index=True)
    reference = games.loc[(games["season"] < current) & (games["season_type"] == 2), "swings"].to_numpy()
    if len(reference) < 1000:
        reference = games["swings"].to_numpy()
    games = score_games(games, reference)
    np.save(MODELS / "swing_reference.npy", np.sort(reference))
    games.to_csv(MODELS / "game_excitement.csv", index=False)
    return games, report


if __name__ == "__main__":
    import argparse
    from scrape_stats import current_season
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=current_season())
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    g, rep = build_all(a.season, a.offline)
    print(json.dumps({k: v for k, v in rep.items() if k != "calibration"}, indent=2))
    for c in rep["calibration"]:
        print(f"  {c['bin']:>8s}  predicted {c['predicted']:.3f}  actual {c['actual']:.3f}  ({c['plays']:,} plays)")
    print(f"{len(g):,} games scored")

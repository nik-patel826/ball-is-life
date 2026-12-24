"""
Watchability that learns (Schedule Level 2).

The four bars stay the same (Excitement, Quality, Stars, Stakes, each 0-100), but
their WEIGHTS, and how quickly Excitement falls off as the spread grows, are learned
from history: which mix of pregame information best predicted how exciting games
actually turned out (excitement.py: win-probability swings + big individual nights).

For every past game, the four bars are rebuilt from what was known BEFORE tipoff:
    Excitement  100 x exp(-|spread| / k)              spread from ESPN; k is learned
    Quality     ((avg + weaker) / 2) of the two teams' Net Rating percentiles
                (season to date, shrunk toward average early in the season)
    Stars       100 x (1 - exp(-stars playing / 3)); a star makes 15%+ of his team's
                production (Game Score) in the games he plays
    Stakes      playoffs and Play-In 100, NBA Cup knockout 100, Cup group 70,
                otherwise late-season standings races (same rule as the live page)

Fit: non-negative least squares (weights can't go negative, so every bar can only add)
on seasons 2015-16 .. two seasons ago, tested on last season + this season so far.
The nightly refresh refits with every finished game, so the weights keep learning.

    python scraper/watch_model.py            writes data/models/watch_model.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

import hoopr
from excitement import FIRST_SEASON, MODELS

V1 = {"excitement": 0.45, "quality": 0.25, "stars": 0.20, "stakes": 0.10, "k": 9.0}
# What the site shows (decided 12/23): the Excitement bar is the learned drama model; the
# overall score still steers casual fans toward good teams and stars.
# Revised twice on 12/23: stars count more, then good teams count more than a close spread
SITE_WEIGHTS = {"excitement": 0.25, "quality": 0.35, "stars": 0.30, "stakes": 0.10}
PARTS = ["excitement", "quality", "stars", "stakes"]
STAR_SHARE = 0.15
SHRINK_GAMES = 10          # early-season Net Ratings are pulled toward 0 by n / (n + 10)


def _gmsc(pb: pd.DataFrame) -> pd.Series:
    n = lambda c: pd.to_numeric(pb[c], errors="coerce").fillna(0)   # noqa: E731
    return (n("points") + 0.4 * n("field_goals_made") - 0.7 * n("field_goals_attempted")
            - 0.4 * (n("free_throws_attempted") - n("free_throws_made")) + 0.7 * n("offensive_rebounds")
            + 0.3 * n("defensive_rebounds") + n("steals") + 0.7 * n("assists") + 0.7 * n("blocks")
            - 0.4 * n("fouls") - n("turnovers"))


def season_features(season: int, offline: bool = False) -> pd.DataFrame | None:
    """One row per game (home perspective) with the four bars built from pregame info."""
    tb = hoopr.load("team_box", season, offline)
    pb = hoopr.load("player_box", season, offline)
    sc = hoopr.load("schedule", season, offline)
    if tb is None or pb is None or tb.empty:
        return None
    tb = tb[tb["season_type"].isin([2, 3])].copy()
    num = lambda c: pd.to_numeric(tb[c], errors="coerce")       # noqa: E731
    tb["poss"] = num("field_goals_attempted") - num("offensive_rebounds") + num("total_turnovers") \
        + 0.44 * num("free_throws_attempted")
    tb["pm100"] = (num("team_score") - num("opponent_team_score")) / tb["poss"] * 100
    tb["win"] = (num("team_score") > num("opponent_team_score")).astype(int)
    tb = tb.sort_values(["game_date", "game_id"])
    g = tb.groupby("team_id")
    tb["n_prior"] = g.cumcount()
    tb["net_prior"] = (g["pm100"].cumsum() - tb["pm100"]) / tb["n_prior"].where(tb["n_prior"] > 0)
    tb["net_prior"] = tb["net_prior"].fillna(0) * tb["n_prior"] / (tb["n_prior"] + SHRINK_GAMES)
    tb["w_prior"] = g["win"].cumsum() - tb["win"]

    # Net Rating percentile among teams as of each date (latest value per team before that day)
    latest = {}
    pct_rows = []
    for d, day in tb.groupby("game_date", sort=True):
        vals = np.array(list(latest.values())) if latest else np.array([0.0])
        for r in day.itertuples():
            pct_rows.append((r.game_id, r.team_id, 100 * (np.sum(vals < r.net_prior) + 0.5 * np.sum(vals == r.net_prior)) / len(vals)))
        for r in day.itertuples():
            latest[r.team_id] = r.net_prior   # each team's latest pregame value
    pct = pd.DataFrame(pct_rows, columns=["game_id", "team_id", "q_pct"])
    tb = tb.merge(pct, on=["game_id", "team_id"], how="left")

    # Stars: share of team Game Score per game played, from prior games only
    pb = pb[pb["season_type"].isin([2, 3])].copy()
    pb["min"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0)
    pb = pb[pb["min"] > 0].copy()
    pb["gs"] = _gmsc(pb)
    pb = pb.sort_values(["game_date", "game_id"])
    gp = pb.groupby(["team_id", "athlete_id"])
    pb["p_gs"] = gp["gs"].cumsum() - pb["gs"]
    pb["p_n"] = gp.cumcount()
    team_gs = pb.groupby(["game_id", "team_id"])["gs"].sum().rename("tgs").reset_index()
    team_gs = team_gs.merge(tb[["game_id", "team_id", "game_date", "n_prior"]], on=["game_id", "team_id"])
    team_gs = team_gs.sort_values("game_date")
    team_gs["t_prior"] = team_gs.groupby("team_id")["tgs"].cumsum() - team_gs["tgs"]
    pb = pb.merge(team_gs[["game_id", "team_id", "t_prior", "n_prior"]], on=["game_id", "team_id"], how="left")
    share = (pb["p_gs"] / pb["p_n"].where(pb["p_n"] >= 5)) / (pb["t_prior"] / pb["n_prior"].where(pb["n_prior"] > 0))
    pb["star"] = (share >= STAR_SHARE).astype(int)
    stars = pb.groupby(["game_id", "team_id"])["star"].sum().rename("stars").reset_index()
    tb = tb.merge(stars, on=["game_id", "team_id"], how="left").fillna({"stars": 0})

    # Pair home with away
    h = tb[tb["team_home_away"] == "home"]
    a = tb[tb["team_home_away"] == "away"][["game_id", "q_pct", "stars", "w_prior", "n_prior", "team_id"]]
    gm = h.merge(a, on="game_id", suffixes=("_h", "_a"))

    # Spread and notes from the schedule / play-by-play spread is on the game; use schedule odds if present
    notes = {}
    if sc is not None:
        for r in sc.itertuples():
            notes[int(r.id)] = (str(getattr(r, "notes_headline", "") or ""))
    spread = hoopr.load("pbp", season, offline, columns=["game_id", "home_team_spread", "game_spread_available"])
    sp = spread.groupby("game_id").first()
    sp = sp["home_team_spread"].where(sp["game_spread_available"].fillna(False).astype(bool))
    gm["spread"] = gm["game_id"].map(sp)
    gm["notes"] = gm["game_id"].astype(int).map(notes).fillna("")

    # Stakes (mirrors build_schedule.stakes, with standings from prior games)
    games_per_team = 82
    progress = np.clip(((gm["n_prior_h"] + gm["n_prior_a"]) / 2) / games_per_team, 0, 1)
    wpct_h = gm["w_prior_h"] / gm["n_prior_h"].clip(lower=1)
    wpct_a = gm["w_prior_a"] / gm["n_prior_a"].clip(lower=1)
    # Closeness to a playoff line, approximated by win% near .500-.560 (the 6/7 and 10/11 seeds)
    close = lambda w: np.clip(1 - (np.minimum(np.abs(w - 0.56), np.abs(w - 0.47)) - 0.02) / 0.12, 0, 1)  # noqa: E731
    stakes = 100 * progress ** 2 * (close(wpct_h) + close(wpct_a)) / 2
    low = gm["notes"].str.lower()
    cup = low.str.contains("cup")
    ko = low.str.contains("quarterfinal|semifinal|championship|final")
    stakes = np.where(gm["season_type"] == 3, 100.0, stakes)
    stakes = np.where(low.str.contains("play-in"), 100.0, stakes)
    stakes = np.where(cup & ko, 100.0, np.where(cup, np.maximum(stakes, 70.0), stakes))
    gm["stakes"] = np.minimum(100.0, stakes)

    gm["quality"] = ((gm["q_pct_h"] + gm["q_pct_a"]) / 2 + np.minimum(gm["q_pct_h"], gm["q_pct_a"])) / 2
    gm["stars_n"] = gm["stars_h"] + gm["stars_a"]
    gm["stars"] = 100 * (1 - np.exp(-gm["stars_n"] / 3))
    gm["early"] = (gm["n_prior_h"] < 5) | (gm["n_prior_a"] < 5)
    return gm[["game_id", "season", "season_type", "game_date", "spread", "quality", "stars", "stars_n",
               "stakes", "early"]].assign(season=season)


def excitement_bar(spread, k: float) -> np.ndarray:
    """Straight line: pick'em = 100, falling to 0 at a spread of k (tested 12/23: a straight line
    beat the v1 curve 100 x exp(-|spread| / 9))."""
    a = np.abs(np.nan_to_num(np.asarray(spread, dtype=float), nan=6.0))
    return 100 * np.clip(1 - a / k, 0, 1)


def design(d: pd.DataFrame, k: float) -> np.ndarray:
    return np.column_stack([excitement_bar(d["spread"], k), d["quality"], d["stars"], d["stakes"]]) / 10


def fit(train: pd.DataFrame) -> dict:
    """Grid over k; NNLS for weights (on 0-10 bars) plus an intercept."""
    best = None
    y = train["excitement"].to_numpy()
    for k in np.arange(10, 40.5, 0.5):
        X = np.column_stack([design(train, k), np.ones(len(train))])
        # intercept may be any sign: split it into + and - columns for NNLS
        Xs = np.column_stack([X, -np.ones(len(train))])
        coef, _ = nnls(Xs, y)
        resid = y - Xs @ coef
        sse = float(resid @ resid)
        if best is None or sse < best[0]:
            best = (sse, float(k), coef)
    _, k, coef = best
    w = coef[:4]
    return {"k": k, "beta": {p: float(b) for p, b in zip(PARTS, w)}, "intercept": float(coef[4] - coef[5])}


def predict(d: pd.DataFrame, m: dict) -> np.ndarray:
    return design(d, m["k"]) @ np.array([m["beta"][p] for p in PARTS]) + m["intercept"]


def v1_score(d: pd.DataFrame) -> np.ndarray:
    v1_exc = 100 * np.exp(-np.abs(np.nan_to_num(d["spread"].to_numpy(dtype=float), nan=6.0)) / V1["k"])
    X = np.column_stack([v1_exc, d["quality"], d["stars"], d["stakes"]]) / 10
    return X @ np.array([V1[p] for p in PARTS])


def r2(y, p) -> float:
    return float(1 - np.sum((y - p) ** 2) / np.sum((y - np.mean(y)) ** 2))


def evaluate(test: pd.DataFrame, m: dict) -> dict:
    y = test["excitement"].to_numpy()
    p_new = predict(test, m)
    v1 = v1_score(test)
    # v1 is on its own scale: give it its best linear rescale so the comparison is fair
    a, b = np.polyfit(v1, y, 1)
    top = lambda p: float(y[p >= np.quantile(p, 0.8)].mean())          # noqa: E731
    bottom = lambda p: float(y[p <= np.quantile(p, 0.2)].mean())       # noqa: E731
    return {"games": int(len(test)),
            "corr_new": round(float(np.corrcoef(p_new, y)[0, 1]), 3),
            "corr_v1": round(float(np.corrcoef(v1, y)[0, 1]), 3),
            "r2_new": round(r2(y, p_new), 3), "r2_v1_rescaled": round(r2(y, a * v1 + b), 3),
            "top20_actual_new": round(top(p_new), 2), "top20_actual_v1": round(top(v1), 2),
            "bottom20_actual_new": round(bottom(p_new), 2), "bottom20_actual_v1": round(bottom(v1), 2)}


def _finish(df: pd.DataFrame, current: int) -> dict:
    df = df.assign(game_date=df["game_date"].astype(str).str[:10])
    df = df[~df["early"].astype(bool)]
    train = df[df["season"] <= current - 2]
    test = df[df["season"] >= current - 1]
    m = fit(train)
    report = evaluate(test, m)
    final = fit(df)                       # refit on everything: keeps learning as games finish
    preds = np.sort(predict(df, final))
    contrib = design(df, final["k"]) * np.array([final["beta"][p] for p in PARTS])
    share = contrib.mean(axis=0) / max(contrib.mean(axis=0).sum(), 1e-9)
    out = {**final,
           "learned_share": {p: round(float(x), 3) for p, x in zip(PARTS, share)},
           "site_weights": SITE_WEIGHTS,
           "percentiles": [round(float(np.quantile(preds, q / 100)), 3) for q in range(101)],
           "trained_games": int(len(df)), "through": str(df["game_date"].max())[:10],
           "holdout": {"trained_on": f"{FIRST_SEASON}-{current - 2}", "tested_on": f"{current - 1}-{current}",
                       "fit_on_train": m, **report},
           "v1": V1}
    (MODELS / "watch_model.json").write_text(json.dumps(out, indent=2))
    # Blend of every past game with the site's weights, for ranking new games (build_schedule.ScoreRanker).
    # Stars here is approximate (history only has a star count): best star + depth, like the live bar.
    exc = np.clip(np.searchsorted(np.array(out["percentiles"]), predict(df, final), side="right") - 1, 0, 100)
    n = df["stars_n"].to_numpy(dtype=float)
    stars = 0.6 * np.where(n >= 1, 70, 35) + 0.4 * 100 * (1 - np.exp(-n * 1.5 / 5))
    blend = (SITE_WEIGHTS["excitement"] * exc + SITE_WEIGHTS["quality"] * df["quality"].to_numpy()
             + SITE_WEIGHTS["stars"] * stars + SITE_WEIGHTS["stakes"] * df["stakes"].to_numpy())
    np.save(MODELS / "history_blends.npy", np.sort(blend))
    return out


def build(current: int, offline: bool = False) -> dict:
    """Full rebuild from every season (run after `python scraper/excitement.py`)."""
    games = pd.read_csv(MODELS / "game_excitement.csv")
    feats = [f for s in range(FIRST_SEASON, current + 1) if (f := season_features(s, offline)) is not None]
    df = pd.concat(feats).merge(games[["game_id", "excitement"]], on="game_id")
    df.to_csv(MODELS / "watch_training.csv", index=False)
    return _finish(df, current)


def refresh(current: int, offline: bool = False) -> dict | None:
    """Nightly: score this season's finished games, add them to the saved history, refit.
    Only this season's files are downloaded; older seasons live in data/models/*.csv."""
    import excitement as ex
    try:
        p = ex.plays(current, offline)
        if p is None:
            return None
        wp = ex.WinProb.load()
        ref = np.load(MODELS / "swing_reference.npy")
        g = ex.game_swings(p, wp).merge(ex.big_nights(current, offline), on="game_id", how="left")
        g = ex.score_games(g, ref)
        g["game_date"] = g["game_date"].astype(str).str[:10]
        old = pd.read_csv(MODELS / "game_excitement.csv")
        games = pd.concat([old[old["season"] < current], g], ignore_index=True)
        games.to_csv(MODELS / "game_excitement.csv", index=False)

        f = season_features(current, offline)
        hist = pd.read_csv(MODELS / "watch_training.csv")
        hist = hist[hist["season"] < current]
        if f is not None:
            f = f.merge(g[["game_id", "excitement"]], on="game_id")
            hist = pd.concat([hist, f], ignore_index=True)
        hist.to_csv(MODELS / "watch_training.csv", index=False)
        return _finish(hist, current)
    except Exception as err:  # noqa: BLE001
        print(f"Watch model: refresh failed ({err}); keeping the saved model")
        return None


# --------------------------------------------------------------------------- live use
class LiveModel:
    """Used by build_schedule.py for upcoming games."""
    def __init__(self, path: Path = MODELS / "watch_model.json"):
        self.m = json.loads(path.read_text()) if path.exists() else None

    def excitement_bar(self, spread: float, quality: float, stars_playing: float) -> float:
        """0-100: where this game's predicted excitement ranks among every past game."""
        if not self.m:
            return 100 * math.exp(-abs(spread) / V1["k"])
        b = self.m["beta"]
        stars_bar = 100 * (1 - math.exp(-stars_playing / 3))
        pred = (b["excitement"] * float(excitement_bar([spread], self.m["k"])[0]) / 10
                + b["quality"] * quality / 10 + b["stars"] * stars_bar / 10 + self.m["intercept"])
        pct = np.searchsorted(np.array(self.m["percentiles"]), pred, side="right") - 1
        return float(np.clip(pct, 0, 100))


if __name__ == "__main__":
    import argparse
    from scrape_stats import current_season
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=current_season())
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--full", action="store_true", help="rebuild from every season (slow, downloads ~400 MB)")
    a = ap.parse_args()
    if a.full:
        import excitement as ex
        ex.build_all(a.season, a.offline)
        out = build(a.season, a.offline)
    else:
        out = refresh(a.season, a.offline)
        if out is None:
            raise SystemExit(0)
    print(json.dumps({k: v for k, v in out.items() if k != "percentiles"}, indent=2))

"""
Historic grades: A+++, A++, F-, F--.

    A+++  top 3% of all team-seasons over the past 20 completed seasons
    A++   top 3% over the past 10 completed seasons
    F-    bottom 3% over the past 10 completed seasons
    F--   bottom 3% over the past 20 completed seasons

Era adjustment
--------------
The league changes: scoring efficiency, three-point volume, free throws and
offensive rebounding have all moved a lot in 20 years. So every number is
compared to the league average *of its own season*:

    adjusted = team value - average of all teams that season

A 2026-27 offense that is +7.0 above this year's league average is compared
to 2008-09 offenses by how far above *their* league average they were.

Exactly how "top 3%" is decided
-------------------------------
10 seasons = 300 team-seasons -> the 9 best (3% of 300, rounded up)
20 seasons = 600 team-seasons -> the 18 best
A team earns A++ if its adjusted number is at least as good as the 9th best of
the last 10 seasons. A+++ also requires clearing the 20-year 18th-best mark
(and the 10-year mark, so A+++ is never easier than A++). Same idea in reverse
for F- / F--.

Minimum games
-------------
Small samples swing to extremes, so historic grades only unlock once a team
has played MIN_GAMES games. Before that, the normal F..A+ scale is used.

Data
----
History never changes, so it's pulled once and saved:
    data/history/bbref_team_seasons.csv      (Newbie + Four Factors)
    data/history/shooting_team_seasons.csv   (Shooting, from NBA.com)

Run once now, then once a year after the Finals to add the finished season:
    python scraper/history.py
Re-running only fetches seasons that are missing, so it's safe to run anytime.
"""

from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
HISTORY_DIR = ROOT / "data" / "history"
BBREF_FILE = HISTORY_DIR / "bbref_team_seasons.csv"
SHOOTING_FILE = HISTORY_DIR / "shooting_team_seasons.csv"

TOP_SHARE = 0.03      # "top 3%"
SHORT_WINDOW = 10     # seasons for A++ / F-
LONG_WINDOW = 20      # seasons for A+++ / F--
MIN_GAMES = 20        # games a team must play before historic grades unlock


def season_label(end_year: int) -> str:
    return f"{end_year - 1}-{str(end_year)[-2:]}"


# --------------------------------------------------------------------------- backfill
def _append(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


def _seasons_in(path: Path) -> set[int]:
    return set(pd.read_csv(path, usecols=["season"])["season"]) if path.exists() else set()


def backfill(current_season: int, years: int = LONG_WINDOW, skip_shooting: bool = False) -> None:
    """Fetch every missing completed season in the window and append it to the CSVs."""
    import scrape_stats as ss                     # imported here to avoid a circular import
    from nba_shooting import fetch_shooting

    wanted = range(current_season - years, current_season)
    have_bbref, have_shoot = _seasons_in(BBREF_FILE), _seasons_in(SHOOTING_FILE)

    for yr in wanted:
        if yr not in have_bbref:
            try:
                d = ss.add_derived(ss.scrape(yr))
                d.insert(0, "season", yr)
                _append(BBREF_FILE, d)
                print(f"  {season_label(yr)} Basketball-Reference: {len(d)} teams")
            except Exception as err:  # noqa: BLE001
                print(f"  {season_label(yr)} Basketball-Reference FAILED: {err}")
            time.sleep(4)  # B-Ref asks for <20 requests/minute

        if not skip_shooting and yr not in have_shoot:
            try:
                d = ss.shooting_values(fetch_shooting(yr))
                d.insert(0, "season", yr)
                _append(SHOOTING_FILE, d)
                print(f"  {season_label(yr)} NBA.com shooting: {len(d)} teams")
            except Exception as err:  # noqa: BLE001
                print(f"  {season_label(yr)} NBA.com shooting FAILED: {err}")
            time.sleep(2)


# --------------------------------------------------------------------------- judging
class History:
    """Loads the saved seasons and decides historic tiers for the current season."""

    def __init__(self, current_season: int):
        self.current = current_season
        frames = [pd.read_csv(p) for p in (BBREF_FILE, SHOOTING_FILE) if p.exists()]
        if frames:
            long = pd.concat(
                [f.drop(columns=["W", "L"], errors="ignore")
                  .melt(id_vars=["season", "Team"], var_name="metric", value_name="value") for f in frames]
            )
            long = long.dropna(subset=["value"])
            long = long[~long["metric"].str.endswith(("_fgm", "_fga"))]
            # Era adjustment: subtract that season's league average for that metric
            long["adj"] = long["value"] - long.groupby(["season", "metric"])["value"].transform("mean")
            self.data = long
        else:
            self.data = pd.DataFrame(columns=["season", "Team", "metric", "value", "adj"])
        self._cache: dict = {}

    @property
    def available(self) -> bool:
        return not self.data.empty

    def _window(self, metric: str, years: int) -> pd.Series | None:
        """Adjusted values for the last `years` completed seasons, or None if any are missing."""
        seasons = set(range(self.current - years, self.current))
        d = self.data[(self.data["metric"] == metric) & (self.data["season"].isin(seasons))]
        if set(d["season"]) != seasons:
            return None
        return d["adj"].reset_index(drop=True)

    def cutoffs(self, metric: str, higher_better: bool) -> dict | None:
        """Adjusted-value marks for each tier (in the metric's own direction)."""
        key = (metric, higher_better)
        if key in self._cache:
            return self._cache[key]
        sign = 1 if higher_better else -1          # work in "bigger = better" space
        out = {}
        for years, top_tier, bottom_tier in ((SHORT_WINDOW, "A++", "F-"), (LONG_WINDOW, "A+++", "F--")):
            w = self._window(metric, years)
            if w is None:
                out = None
                break
            scores = (w * sign).sort_values(ascending=False).reset_index(drop=True)
            k = math.ceil(TOP_SHARE * len(scores))
            out[top_tier] = scores.iloc[k - 1]                 # k-th best
            out[bottom_tier] = scores.iloc[len(scores) - k]    # k-th worst
            out[f"n{years}"], out[f"k{years}"] = len(scores), k
            out[f"scores{years}"] = scores
        if out:
            # A+++ is never easier than A++, and F-- never easier than F-
            out["A+++"] = max(out["A+++"], out["A++"])
            out["F--"] = min(out["F--"], out["F-"])
        self._cache[key] = out
        return out

    def judge(self, metric: str, higher_better: bool, adj_now: float, games: int) -> dict | None:
        """Return the historic tier for one team's number, or None for the normal scale."""
        if games < MIN_GAMES:
            return None
        c = self.cutoffs(metric, higher_better)
        if not c:
            return None
        score = adj_now if higher_better else -adj_now
        if score >= c["A+++"]:
            tier, years = "A+++", LONG_WINDOW
        elif score >= c["A++"]:
            tier, years = "A++", SHORT_WINDOW
        elif score <= c["F--"]:
            tier, years = "F--", LONG_WINDOW
        elif score <= c["F-"]:
            tier, years = "F-", SHORT_WINDOW
        else:
            return None
        scores = c[f"scores{years}"]
        best_side = tier.startswith("A")
        rank = int((scores > score).sum()) + 1 if best_side else int((scores < score).sum()) + 1
        return {
            "tier": tier,
            "adj": round(float(adj_now), 3),
            "rank": rank,
            "of": int(c[f"n{years}"]),
            "side": "best" if best_side else "worst",
            "span": f"{season_label(self.current - years)} to {season_label(self.current - 1)}",
        }


def main() -> None:
    import scrape_stats as ss
    parser = argparse.ArgumentParser(description="Backfill past seasons for historic grades.")
    parser.add_argument("--season", type=int, default=ss.current_season(),
                        help="Current season END year; the 20 seasons before it are fetched")
    parser.add_argument("--skip-shooting", action="store_true", help="Only fetch Basketball-Reference")
    args = parser.parse_args()
    print(f"Backfilling {season_label(args.season - LONG_WINDOW)} through {season_label(args.season - 1)}…")
    backfill(args.season, skip_shooting=args.skip_shooting)
    h = History(args.season)
    have = sorted(h.data["season"].unique()) if h.available else []
    print(f"Done. Seasons on file: {len(have)}. Missing seasons are retried next run.")


if __name__ == "__main__":
    main()

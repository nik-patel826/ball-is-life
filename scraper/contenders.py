"""
Contender trophy for the Statistics page. Each table has its own rule, built only
from the stats that table shows, so readers can see why a team earned it.

Both rules come from a 20-season study (2006-07 to 2025-26: 600 team-seasons,
40 Finals teams, 20 champions). Details: project note four-factors-finals-research.md.

NEWBIE (Off Rtg, Def Rtg, Net Rtg)
    Top 8 in Net Rtg                         all 20 champions, 35 of 40 finalists
    ... and top 17 at BOTH ends              all 20 champions, 32 of 40 finalists,
                                             about 7 teams a season
    No champion was worse than 8th in Net Rtg or worse than 17th at either end
    (closest calls: 2022 Warriors, offense 17th; 2023 Nuggets, defense 14th).

FOUR FACTORS (eFG%, shooting margin, ...)
    Top 10 in shooting margin                all 20 champions, 37 of 40 finalists
    ... and top 10 in offense eFG%           19 of 20 champions, 36 of 40 finalists,
                                             about 7 or 8 teams a season
    Bonus line (not required): top 14 in defense eFG% allowed (every champion).

The trophy only unlocks after MIN_GAMES games, like historic grades, because
early-season ranks swing a lot.
"""

from __future__ import annotations

import pandas as pd

from history import MIN_GAMES

# table -> list of (column, label, higher is better, rank needed, required for the trophy)
RULES = {
    "newbie": [
        ("nrtg", "Overall (Net Rtg)", True, 8, True),
        ("ortg", "Scoring (Off Rtg)", True, 17, True),
        ("drtg", "Stopping (Def Rtg)", False, 17, True),
    ],
    "four_factors": [
        ("efg_margin", "Shooting margin", True, 10, True),
        ("off_efg", "Offense eFG%", True, 10, True),
        ("def_efg", "Defense eFG% allowed", False, 14, False),
    ],
}

RULE_TEXT = {
    "newbie": ("Top 8 in Net Rating and top 17 on both offense and defense. Every champion from 2007 to 2026 "
               "checked these boxes, and so did 32 of 40 Finals teams. About 7 teams do in a given year, so it's "
               "a pattern from past champs, not a prediction."),
    "four_factors": ("Top 10 in both Shooting Margin and offensive eFG%. 19 of the last 20 champs and 36 of the "
                     "last 40 Finals teams checked these boxes. About 7 or 8 teams do in a given year, so it's a "
                     "pattern from past champs, not a prediction."),
}


def _ordinal(k: int) -> str:
    return f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}"


def _check_table(df: pd.DataFrame, rule: list) -> dict[str, dict]:
    ranks = {col: df[col].rank(ascending=not hb, method="min").astype(int) for col, _, hb, *_ in rule}
    out = {}
    for i, row in df.iterrows():
        games = int(row["W"]) + int(row["L"])
        checks = [{"label": label, "rank": int(ranks[col][i]), "need": need,
                   "pass": int(ranks[col][i]) <= need, "core": core}
                  for col, label, _hb, need, core in rule]
        unlocked = games >= MIN_GAMES
        badge = unlocked and all(c["pass"] for c in checks if c["core"])
        if unlocked:
            lines = ["Contender check:" + (" ✓ looks like past champs" if badge else "")]
            lines += [f"{'✓' if c['pass'] else '✗'} {c['label']}: {_ordinal(c['rank'])} "
                      f"(top {c['need']} needed{'' if c['core'] else ', bonus'})" for c in checks]
        else:
            lines = [f"The contender check shows up after {MIN_GAMES} games ({games} played so far)."]
        out[row["Team"]] = {"badge": badge, "unlocked": unlocked, "games": games,
                            "checks": checks, "text": "\n".join(lines)}
    return out


def contender_flags(df: pd.DataFrame, available: dict[str, bool]) -> dict[str, dict]:
    """Team name -> {table key -> {badge, unlocked, games, checks, text}} for tables with data."""
    out: dict[str, dict] = {t: {} for t in df["Team"]}
    for table, rule in RULES.items():
        if not available.get(table):
            continue
        for team, flag in _check_table(df, rule).items():
            out[team][table] = flag
    return out

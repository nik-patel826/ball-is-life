"""
One-sentence, plain-English summaries of a team, one per table.
Shown when you hover a team's name, so the table itself stays compact.

Examples
    Newbie          "Elite defense, good offense. Overall: one of the league's best teams."
    Four Factors  "Offense: best at offensive rebounding (A+), weakest at shooting (D+).
                   Defense: best at forcing turnovers (A), weakest at defending without fouling (F)."
    Shooting      "Shoots best at the Restricted Area (A), worst from Corner 3 (D).
                   Defends Mid-Range best (B+), Above Break 3 worst (C-)."
"""

from __future__ import annotations

from grading import GRADES

# Worst -> best, including the historic tiers
ORDER = ["F--", "F-"] + GRADES + ["A++", "A+++"]


def band(grade: str) -> str:
    if grade in ("A++", "A+++"):
        return "historically great"
    if grade in ("F-", "F--"):
        return "historically bad"
    return {"A": "elite", "B": "good", "C": "average", "D": "below-average", "F": "poor"}[grade[0]]


OVERALL = {
    "historically great": "one of the best teams we've seen in a decade",
    "elite": "one of the best teams in the league",
    "good": "a solid team",
    "average": "right in the middle of the pack",
    "below-average": "below average",
    "poor": "one of the worst teams in the league",
    "historically bad": "one of the worst teams we've seen in a decade",
}


def _strength(cell: dict) -> tuple:
    # Sort by grade first (so historic tiers count), then by percentile to break ties
    return ORDER.index(cell["grade"]), cell["percentile"]


def _best_worst(metrics: list[dict], stats: dict) -> tuple[dict, dict]:
    ranked = sorted(metrics, key=lambda m: _strength(stats[m["key"]]))
    return ranked[-1], ranked[0]


def _side(metrics, stats, best_tpl, worst_tpl, even_tpl) -> str:
    best, worst = _best_worst(metrics, stats)
    gb, gw = stats[best["key"]]["grade"], stats[worst["key"]]["grade"]
    if gb == gw:
        return even_tpl.format(grade=gb)
    return (best_tpl.format(name=best["plain"], grade=gb) + ", "
            + worst_tpl.format(name=worst["plain"], grade=gw))


def summarize(table: dict, stats: dict) -> str:
    # Neutral "how often" tiers (e.g. play type frequency) aren't grades, so leave them out
    # Play types with too few trips to grade (blank) are skipped too
    metrics = [m for m in table["metrics"] if not m.get("role") and stats.get(m["key"])]
    if table["key"] == "newbie":
        off, de, net = (band(stats[k]["grade"]) for k in ("ortg", "drtg", "nrtg"))
        ends = f"{off.capitalize()} on both ends" if off == de else f"{off.capitalize()} offense, {de} defense"
        return f"{ends}. Overall, {OVERALL[net]}."

    off_m = [m for m in metrics if m.get("group") == "Offense"]
    def_m = [m for m in metrics if m.get("group") == "Defense"]

    if table["key"] == "shooting":
        o = _side(off_m, stats, "Shoots it best from the {name} ({grade})", "worst from the {name} ({grade})",
                  "Shoots it about the same from everywhere ({grade})")
        d = _side(def_m, stats, "Guards the {name} best ({grade})", "the {name} worst ({grade})",
                  "Guards every spot about the same ({grade})")
        return f"{o}. {d}."

    o = _side(off_m, stats, "On offense, best at {name} ({grade})", "weakest at {name} ({grade})",
              "On offense, pretty even across the board ({grade})")
    d = _side(def_m, stats, "On defense, best at {name} ({grade})", "weakest at {name} ({grade})",
              "On defense, pretty even across the board ({grade})")
    return f"{o}. {d}."

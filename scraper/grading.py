"""
Grading + color logic for Ball Is Life.

Everything about "what grade / what color does this number get" lives here,
in Python, so the website only has to *display* what we decide.

How a grade is assigned
-----------------------
1. Rank every team on the stat (best team = highest percentile).
   For stats where lower is better (Defensive Rating) we flip the direction.
2. Convert rank to a percentile from 0.0 (worst) to 1.0 (best):
       pct = (rank - 1) / (n_teams - 1)
3. Split 0..1 into 13 equal-width buckets, one per grade:
       F, D-, D, D+, C-, C, C+, B-, B, B+, A-, A, A+
   With 30 teams that's roughly 2-3 teams per grade.

How a color is assigned
-----------------------
Each of the 13 grades gets a fixed color along a red -> blue rainbow
(ROYGB): F = red ... A+ = blue. Because the color is tied to the *grade* (not the raw
number), flipping the site between "Raw" and "Grades" keeps every cell's color.
"""

from __future__ import annotations

import pandas as pd

# Worst -> best
GRADES = ["F", "D-", "D", "D+", "C-", "C", "C+", "B-", "B", "B+", "A-", "A", "A+"]

# Anchor colors, worst (red) -> best (blue).
# Swap or add to this list to change the whole site's palette;
# the 13 grade colors are blended evenly across however many anchors there are.
COLOR_ANCHORS = [
    "#e53935",  # Red
    "#fb8c00",  # Orange
    "#fdd835",  # Yellow
    "#43a047",  # Green
    "#1e6fd9",  # Blue
]


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(c):02x}" for c in rgb)


def _build_grade_colors() -> list[str]:
    """Stretch the anchors across 13 grades by blending neighbors.

    With 5 anchors, grade i sits at position i * 4/12 along the scale, so
    F, C-, C+ ... land exactly on an anchor and the grades between are blends.
    """
    anchors = [_hex_to_rgb(c) for c in COLOR_ANCHORS]
    steps = len(GRADES) - 1
    colors = []
    for i in range(len(GRADES)):
        pos = i * (len(anchors) - 1) / steps
        lo = int(pos)
        hi = min(lo + 1, len(anchors) - 1)
        t = pos - lo
        blended = tuple(a + (b - a) * t for a, b in zip(anchors[lo], anchors[hi]))
        colors.append(_rgb_to_hex(blended))
    return colors


def _text_color(bg_hex: str) -> str:
    """Pick black or white text, whichever reads better on the background."""
    r, g, b = (c / 255 for c in _hex_to_rgb(bg_hex))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    luminance = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#111111" if luminance > 0.25 else "#ffffff"


GRADE_COLORS = _build_grade_colors()
GRADE_TEXT_COLORS = [_text_color(c) for c in GRADE_COLORS]


# Historic tiers sit beyond the normal scale. They are awarded by history.py
# (top/bottom 3% of the last 10 or 20 seasons, era-adjusted), not by percentile.
HISTORIC_STYLE = {
    "A+++": {"color": "#0b2463", "text": "#ffffff", "ring": "#f5c542",
             "about": "Top 3% of the last 20 seasons"},
    "A++":  {"color": "#123f9c", "text": "#ffffff",
             "about": "Top 3% of the last 10 seasons"},
    "F-":   {"color": "#9e1418", "text": "#ffffff",
             "about": "Bottom 3% of the last 10 seasons"},
    "F--":  {"color": "#3d0909", "text": "#ffffff", "ring": "#ff6b5e",
             "about": "Bottom 3% of the last 20 seasons"},
}


# Neutral tiers for "how much / how often" stats (Ball Flow, USG%, AST%, play type
# frequency). These are NOT grades: more isn't automatically better.
ROLE_TIERS = [  # (lower percentile bound, label, background, text)
    (0.80, "Heavy", "#e4e7ee", "#111111"),
    (0.60, "High", "#b9bfcc", "#111111"),
    (0.40, "Moderate", "#8c93a3", "#111111"),
    (0.20, "Light", "#5f6676", "#ffffff"),
    (0.00, "Minimal", "#3a3f4b", "#dddddd"),
]


def role_tier(pct: float) -> tuple[str, str, str]:
    """0..1 percentile -> (label, background, text color)."""
    for lo, label, bg, fg in ROLE_TIERS:
        if pct >= lo:
            return label, bg, fg
    return ROLE_TIERS[-1][1:]


def percentile(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """0.0 = worst team, 1.0 = best team. Ties share the average rank."""
    ranks = values.rank(ascending=higher_is_better, method="average")  # 1 = worst
    n = len(values)
    return (ranks - 1) / (n - 1) if n > 1 else ranks * 0 + 1.0


def grade_index(pct: float) -> int:
    """Map a 0..1 percentile to an index into GRADES (13 equal buckets)."""
    return min(int(pct * len(GRADES)), len(GRADES) - 1)


def grade_scale() -> list[dict]:
    """The legend the website draws, worst to best: F--, F-, F ... A+, A++, A+++."""
    n = len(GRADES)
    def hist(tier):
        s = HISTORIC_STYLE[tier]
        return {"grade": tier, "color": s["color"], "text": s["text"], "ring": s.get("ring"),
                "historic": True, "about": s["about"]}
    return [hist("F--"), hist("F-")] + [
        {
            "grade": g,
            "color": GRADE_COLORS[i],
            "text": GRADE_TEXT_COLORS[i],
            "pct_from": round(i / n * 100),
            "pct_to": round((i + 1) / n * 100),
        }
        for i, g in enumerate(GRADES)
    ] + [hist("A++"), hist("A+++")]

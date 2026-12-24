"""
Every table and stat on the Statistics page, defined in one place.

To add a stat: add a dict to a table's "metrics" list (and compute its column
in scrape_stats.add_derived). The website picks up the column, the sort, the
grade, and the hover definition automatically.

Fields
------
key            column name produced by add_derived()
label          column header text
group          optional header above a set of columns ("Offense" / "Defense")
higher_better  True if a bigger number is good. Controls percentile direction.
fmt            Python format string for the "Raw Data" view
signed         show a leading "+" for positive numbers
sublabel       optional small second line under the header (e.g. the technical name)
plain          plain-English name used in the hover summaries ("offensive rebounding")
definition     plain-English hover text
formula        hover formula (None if not needed)
"""

POSS = "Possessions ≈ FGA + 0.44 × FTA − OREB + TOV"

NEWBIE = {
    "key": "newbie",
    "label": "Newbie Ratings",
    "level": 1,
    "next": "Want to know where a team's shots come from and which ones go in? Sophomore Shooting splits "
            "every shot by court zone.",
    "blurb": "The big picture: how well each team scores, how well it stops the other team, and the gap between them.",
    "default_sort": "nrtg",
    "metrics": [
        {
            "key": "ortg", "label": "Scoring", "sublabel": "Off Rtg", "plain": "offense", "higher_better": True, "fmt": "{:.1f}",
            "definition": "How well a team scores: points per 100 possessions (trips down the floor). "
                          "Counting per 100 trips instead of per game keeps fast and slow teams fair.",
            "formula": f"100 × Points ÷ Possessions\n{POSS}",
        },
        {
            "key": "drtg", "label": "Stopping", "sublabel": "Def Rtg", "plain": "defense", "higher_better": False, "fmt": "{:.1f}",
            "definition": "How well a team stops opponents: points allowed per 100 opponent possessions. "
                          "Lower is better.",
            "formula": "100 × Opponent Points ÷ Opponent Possessions",
        },
        {
            "key": "nrtg", "label": "Overall", "sublabel": "Net Rtg", "plain": "overall", "higher_better": True, "fmt": "{:.1f}", "signed": True,
            "definition": "Scoring minus Stopping: how many points per 100 possessions a team outscores "
                          "opponents by. The best single number for how good a team is.",
            "formula": "Off Rtg − Def Rtg",
        },
    ],
}

FOUR_FACTORS = {
    "key": "four_factors",
    "label": "JV Four Factors",
    "level": 3,
    "next": "Want to know which records are real? Senior Résumé grades every win and loss by how hard the "
            "game was, including who was hurt.",
    "blurb": "Dean Oliver's Four Factors: the four things that decide most games. "
             "Shooting, protecting the ball, getting to the line, and second chances, on both ends of the floor.",
    "default_sort": "off_efg",
    "metrics": [
        # ---- Offense ----
        {
            "key": "off_efg", "plain": "shooting", "group": "Offense", "label": "eFG%", "higher_better": True, "fmt": "{:.1f}%",
            "definition": "Effective Field Goal %: shooting accuracy that gives extra credit for threes, "
                          "since a made three is worth 1.5× a made two.",
            "formula": "(FGM + 0.5 × 3PM) ÷ FGA",
        },
        {
            "key": "off_tov", "plain": "protecting the ball", "group": "Offense", "label": "TOV%", "higher_better": False, "fmt": "{:.1f}%",
            "definition": "Turnover %: share of this team's possessions that end in a turnover. "
                          "Lower is better.",
            "formula": "TOV ÷ (FGA + 0.44 × FTA + TOV)",
        },
        {
            "key": "off_fta", "plain": "getting to the line", "group": "Offense", "label": "FTA Rate", "higher_better": True, "fmt": "{:.3f}",
            "definition": "Free Throw Attempt Rate: how often a team gets to the line, "
                          "measured as free throw attempts per field goal attempt.",
            "formula": "FTA ÷ FGA",
        },
        {
            "key": "off_oreb", "plain": "offensive rebounding", "group": "Offense", "label": "OREB%", "higher_better": True, "fmt": "{:.1f}%",
            "definition": "Offensive Rebound %: share of this team's missed shots that it grabs back "
                          "for a second chance.",
            "formula": "OREB ÷ (OREB + Opponent DREB)",
        },
        # ---- Defense (what opponents did against this team) ----
        {
            "key": "def_efg", "plain": "contesting shots", "group": "Defense", "label": "Opp eFG%", "higher_better": False, "fmt": "{:.1f}%",
            "definition": "Opponent Effective Field Goal %: how well opponents shoot against this team. "
                          "Lower is better.",
            "formula": "(Opp FGM + 0.5 × Opp 3PM) ÷ Opp FGA",
        },
        {
            "key": "def_tov", "plain": "forcing turnovers", "group": "Defense", "label": "Opp TOV%", "higher_better": True, "fmt": "{:.1f}%",
            "definition": "Opponent Turnover %: share of opponent possessions this defense turns into "
                          "a turnover. Higher is better: this is the one defensive stat where "
                          "a bigger number is good.",
            "formula": "Opp TOV ÷ (Opp FGA + 0.44 × Opp FTA + Opp TOV)",
        },
        {
            "key": "def_fta", "plain": "defending without fouling", "group": "Defense", "label": "Opp FTA Rate", "higher_better": False, "fmt": "{:.3f}",
            "definition": "Opponent Free Throw Attempt Rate: how often this team sends opponents to the line. "
                          "Lower is better.",
            "formula": "Opp FTA ÷ Opp FGA",
        },
        {
            "key": "def_oreb", "plain": "defensive rebounding", "group": "Defense", "label": "Opp OREB%", "higher_better": False, "fmt": "{:.1f}%",
            "definition": "Opponent Offensive Rebound %: share of opponents' misses they grab back. "
                          "Lower is better (it's the flip side of this team's defensive rebounding).",
            "formula": "Opp OREB ÷ (Opp OREB + DREB)  =  100% − DREB%",
        },
        # ---- Both ends: the best single predictor of a Finals team ----
        {
            "key": "efg_margin", "plain": "shooting margin", "group": "Both ends", "label": "Shooting Margin",
            "higher_better": True, "fmt": "{:.1f}", "signed": True,
            "definition": "How much better this team shoots than its opponents do against it: its eFG% minus "
                          "opponents' eFG%. The best single Four Factors predictor of a Finals team: "
                          "all 20 champions from 2007 to 2026 were top 10, and the league leader made "
                          "the Finals 11 times in 20 years.",
            "formula": "eFG% − Opp eFG%",
        },
    ],
}

ZONE_INFO = [
    # (key, column label, what the zone is)
    ("ra", "Restricted Area",
     "The 4-foot half-circle right under the rim: layups, dunks, putbacks."),
    ("paint", "Paint (Non-RA)",
     "Inside the painted lane but outside the restricted area: floaters, hooks, short jumpers."),
    ("mid", "Mid-Range",
     "Any 2-point shot outside the paint."),
    ("corner3", "Corner 3",
     "Threes from either corner. The shortest three on the floor (22 ft)."),
    ("atb3", "Above Break 3",
     "Every other three, taken from the arc above the corners (23.75 ft)."),
]


def _zone_pair(side: str, key: str, label: str, about: str) -> list[dict]:
    """Two stacked boxes per zone, like Playtypes: attempts per 100 possessions on top
    (gray volume tier, ranked against the other 29 teams in this same zone, not graded),
    FG% below (graded)."""
    off = side == "off"
    pair = f"{side}_{key}"
    whose = "the team" if off else "opponents"
    fga = {
        "key": f"{side}_{key}_fga", "pair": pair, "pair_label": label, "part": "freq", "side": side,
        "part_tag": "FGA", "box_name": "Top box · attempts per 100 possessions",
        "group": "Offense" if off else "Defense",
        "label": f"{label} attempts" if off else f"Opp {label} attempts",
        "plain": f"{label} attempts", "higher_better": True, "role": True, "fmt": "{:.1f}",
        "definition": (f"Shots {whose} take{'s' if off else ''} from this zone per 100 possessions. {about} "
                       "Shown as a volume tier (Heavy, High, Moderate, Light, Minimal) compared with the other "
                       "29 teams in this same zone, not a grade: shooting more from a spot isn't automatically better."),
        "formula": "FGA from this zone ÷ possessions × 100",
    }
    pct = {
        "key": pair, "pair": pair, "pair_label": label, "part": "ppp", "side": side,
        "part_tag": "FG%", "box_name": "Bottom box · FG%",
        "group": "Offense" if off else "Defense",
        "label": label if off else f"Opp {label}",
        "plain": label,
        "higher_better": off,          # opponents shooting well is bad, so defense is inverted
        "fmt": "{:.1f}%",
        "definition": (f"{'' if off else 'Opponent '}FG% in this zone. {about}"
                       + ("" if off else " Lower is better.")),
        "short": f"{'' if off else 'Opponent '}FG% in this zone." + ("" if off else " Lower is better."),
        "formula": "FG% = FGM ÷ FGA",
    }
    return [fga, pct]


SHOOTING = {
    "key": "shooting",
    "label": "Sophomore Shooting",
    "level": 2,
    "next": "Want to know why a team scores or stops people? JV Four Factors breaks every possession into "
            "shooting, turnovers, rebounds and free throws.",
    "blurb": "Where shots come from and how often they go in, by court zone, for each team and for its opponents. "
             "Each column has two boxes: the top is attempts per 100 possessions (a gray volume tier, compared "
             "with the other 29 teams in that zone, not a grade), the bottom is FG% (graded). "
             "Offense comes first; scroll right for defense.",
    "default_sort": "off_ra",
    "source": "NBA.com stats (shooting & opponent shooting, by zone)",
    "layout": "pairs",
    "pair_hint": "Each column: top = attempts per 100, bottom = FG%",
    "metrics": ([m for z in ZONE_INFO for m in _zone_pair("off", *z)]
                + [m for z in ZONE_INFO for m in _zone_pair("def", *z)]),
}

# ---------------------------------------------------------------------------
# Level 4 (teams): Playtypes. Offense and defense share one column per play
# type ("pairs" layout): top box = this team's offense, bottom box = what
# opponents score against it.
# ---------------------------------------------------------------------------
PLAYTYPE_INFO = {
    "tr": "Scoring before the defense is set: fast breaks and early offense.",
    "iso": "One player attacks his defender one-on-one while the others clear out.",
    "pnrbh": "Pick-and-roll possessions finished by the ball handler (shot, foul or turnover).",
    "pnrrm": "Pick-and-roll possessions finished by the screener rolling or popping.",
    "post": "Player backs down or faces up near the block.",
    "spot": "Catch-and-shoot or one-dribble plays, usually off kick-outs.",
    "hand": "A dribble handoff from a teammate.",
    "cut": "Scoring off a cut to the basket without the ball.",
    "offscr": "Shooters coming off screens away from the ball.",
    "putback": "Scoring right after an offensive rebound.",
}
PLAYTYPE_LABELS = [("tr", "Transition"), ("iso", "Isolation"), ("pnrbh", "P&R Ball Handler"),
                   ("pnrrm", "P&R Roll Man"), ("post", "Post-Up"), ("spot", "Spot-Up"),
                   ("hand", "Handoff"), ("cut", "Cut"), ("offscr", "Off Screen"), ("putback", "Putbacks")]


def _playtype_pair(side: str, key: str, label: str, player: bool = False) -> list[dict]:
    """Two stacked boxes per play type: frequency on top (gray usage tier, not graded),
    points per possession below (graded)."""
    off = side == "off"
    group = None if player else ("Offense" if off else "Defense")
    pair = f"{side}_{key}"
    whose = "his" if player else ("the team's" if off else "opponents'")
    freq = {
        "key": f"{side}_{key}_freq", "pair": pair, "pair_label": label, "part": "freq", "side": side,
        "group": group, "label": f"{label} frequency" if off or player else f"Opp {label} frequency",
        "plain": f"{label.lower()} frequency", "higher_better": True, "role": True, "fmt": "{:.1f}%",
        "definition": (f"How often {label.lower()} plays happen: share of {whose} possessions. "
                       f"{PLAYTYPE_INFO[key]} Shown as a usage tier (Heavy, High, Moderate, Light, Minimal), "
                       "not a grade: running more of something isn't automatically better."),
        "formula": "possessions of this type ÷ all possessions",
    }
    ppp = {
        "key": pair, "pair": pair, "pair_label": label, "part": "ppp", "side": side,
        "group": group, "label": label if off or player else f"Opp {label}",
        "plain": label if off else f"defending {label}",
        "higher_better": off, "fmt": "{:.2f}",
        "definition": (f"Points per possession on {label.lower()} plays"
                       + ("" if off else " scored by opponents against this team. Lower is better")
                       + "." + (" Graded only with 25+ possessions of this type." if player else "")),
        "formula": "PPP = points ÷ possessions of this type",
    }
    if player:
        freq["poss_col"] = ppp["poss_col"] = f"off_{key}_poss"
    return [freq, ppp]


PLAYTYPES = {
    "key": "playtypes",
    "label": "Professional Playtypes",
    "level": 5,
    "layout": "pairs",
    "pair_hint": "Each column: top = how often, bottom = points per possession",
    "next": "",
    "blurb": "How teams score, and what they give up, by play type. Each column has two boxes: the top shows how "
             "often the play happens (a gray usage tier, not a grade), the bottom is points per possession (graded). "
             "Offense comes first; scroll right for defense.",
    "default_sort": "off_tr",
    "source": "NBA.com stats (play types)",
    # All offense columns first, then all defense columns to the right (the table scrolls sideways)
    "metrics": ([m for k, lbl in PLAYTYPE_LABELS for m in _playtype_pair("off", k, lbl)]
                + [m for k, lbl in PLAYTYPE_LABELS for m in _playtype_pair("def", k, lbl)]),
}

# ---------------------------------------------------------------------------
# Level 4 (teams): Senior Résumé. The NBA version of college basketball's
# quadrants: every game is scored by how hard it was (opponent strength tonight,
# who was missing on both sides, and where it was played). Built by quadrants.py.
# ---------------------------------------------------------------------------
QUADRANTS = {
    "key": "quadrants",
    "label": "Senior Résumé",
    "level": 4,
    "next": "Want to know HOW teams score, not just how well? Professional Playtypes breaks every possession "
            "into transition, pick-and-roll, isolation and more.",
    "blurb": "Every game rated by how hard it was, like college basketball's quadrants: Q1 is the hardest games, "
             "Q4 the easiest. Difficulty counts the opponent's real strength that night (who was missing), your "
             "own missing players, and home or away. Wins Above Average ranks the résumé.",
    "default_sort": "waa",
    "source": "Basketball-Reference (ratings, BPM) and ESPN box scores via hoopR (who played)",
    "metrics": [
        {"key": "waa", "label": "Wins Above Avg", "sublabel": "WAA", "plain": "wins above average",
         "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "How many more wins this team has than an average team would have with the same schedule. "
                       "Each win earns 1 minus the chance an average team would have won that game; each loss "
                       "costs that chance. Beating a good team on the road is worth almost a full win; losing to "
                       "a bad team at home costs almost a full win.",
         "formula": "Σ (win − P(average team wins)),  P = Φ(−Difficulty ÷ 12)"},
        {"key": "q1", "label": "Q1", "sublabel": "hardest", "plain": "Q1 wins", "display_col": "q1_rec",
         "higher_better": True, "fmt": "{:.0f}",
         "definition": "Record in the hardest games: an average team would expect to lose by 6+ points per 100 "
                       "possessions. Graded by Q1 wins.",
         "formula": "Difficulty ≥ +6"},
        {"key": "q2", "label": "Q2", "sublabel": "tough", "plain": "Q2 wins", "display_col": "q2_rec",
         "higher_better": True, "fmt": "{:.0f}",
         "definition": "Record in tough games: an average team would expect to lose by up to 6. Graded by Q2 wins.",
         "formula": "0 ≤ Difficulty < +6"},
        {"key": "q3", "label": "Q3", "sublabel": "winnable", "plain": "Q3 losses", "display_col": "q3_rec",
         "higher_better": False, "fmt": "{:.0f}",
         "definition": "Record in winnable games: an average team would expect to win by up to 6. Graded by Q3 "
                       "losses (fewer is better).",
         "formula": "−6 ≤ Difficulty < 0"},
        {"key": "q4", "label": "Q4", "sublabel": "easiest", "plain": "Q4 losses", "display_col": "q4_rec",
         "higher_better": False, "fmt": "{:.0f}",
         "definition": "Record in the easiest games: an average team would expect to win by 6+. These are the "
                       "\"bad losses.\" Graded by Q4 losses (fewer is better).",
         "formula": "Difficulty < −6"},
        {"key": "fs_net", "label": "Full-Strength", "sublabel": "Net Rtg", "plain": "full-strength net rating",
         "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "Net Rating if the team's regular rotation had played every game: the season Net Rating "
                       "plus the value of the games its players have missed. A team that has been without its "
                       "star for weeks is better than its record says.",
         "formula": "Net Rtg + Σ (player impact × share of games missed)"},
    ],
}

# ---------------------------------------------------------------------------
# (Formerly team Level 5) Impact. Box Plus-Minus and Win Shares, split into offense
# and defense, built from every player's Basketball-Reference line.
# ---------------------------------------------------------------------------
IMPACT = {
    "key": "impact",
    "label": "Impact",
    "level": 5,
    "layout": "pairs",
    "pair_hint": "Each column: top = offense, bottom = defense",
    "next": "",
    "blurb": "The heavy-formula stats: Box Plus-Minus (points per 100 possessions above an average team) and "
             "Win Shares (wins created), each split into offense (top box) and defense (bottom box).",
    "default_sort": "off_bpm",
    "metrics": [
        {"key": "off_bpm", "pair": "bpm", "pair_label": "Box Plus-Minus", "side": "off", "group": "Offense",
         "label": "Off BPM", "plain": "offensive box plus-minus", "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "Offensive Box Plus-Minus, added up across the roster (weighted by minutes): how many points "
                       "per 100 possessions the team's players add on offense compared with an average team.",
         "formula": "Team OBPM = 5 × Σ(player OBPM × minutes) ÷ Σ minutes"},
        {"key": "def_bpm", "pair": "bpm", "pair_label": "Box Plus-Minus", "side": "def", "group": "Defense",
         "label": "Def BPM", "plain": "defensive box plus-minus", "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "Defensive Box Plus-Minus, added up across the roster (weighted by minutes). Positive = "
                       "better than an average defense. Box-score defense is the least reliable stat on the site.",
         "formula": "Team DBPM = 5 × Σ(player DBPM × minutes) ÷ Σ minutes"},
        {"key": "off_ws", "pair": "ws", "pair_label": "Win Shares (per 82)", "side": "off", "group": "Offense",
         "label": "Off Win Shares", "plain": "offensive win shares", "higher_better": True, "fmt": "{:.1f}",
         "definition": "Offensive Win Shares: wins credited to the team's offense, scaled to an 82-game season.",
         "formula": "Σ player OWS × 82 ÷ games played"},
        {"key": "def_ws", "pair": "ws", "pair_label": "Win Shares (per 82)", "side": "def", "group": "Defense",
         "label": "Def Win Shares", "plain": "defensive win shares", "higher_better": True, "fmt": "{:.1f}",
         "definition": "Defensive Win Shares: wins credited to the team's defense, scaled to an 82-game season.",
         "formula": "Σ player DWS × 82 ÷ games played"},
    ],
}

TABLES = [NEWBIE, SHOOTING, FOUR_FACTORS, QUADRANTS, PLAYTYPES]

# ---------------------------------------------------------------------------
# Players track. Grades are percentiles among qualified rotation players.
# "role": True marks stats where a high grade means a BIGGER ROLE, not better.
# ---------------------------------------------------------------------------
CREATORS = {
    "key": "creators",
    "label": "Creators",
    "level": 1,
    "next": "Want to see what a player does best with the ball? Playtypes grades him on every way a possession can end.",
    "blurb": "How much of the offense flows through a player, and how much it produces. Ball Flow counts every "
             "trip that ends with him: a shot, a trip to the line, a turnover, or a pass to a made basket. "
             "Points per Touch is what those trips are worth.",
    "default_sort": "ball_flow",
    "metrics": [
        {"key": "ball_flow", "label": "Ball Flow", "plain": "ball flow", "higher_better": True, "role": True, "fmt": "{:.1f}%",
         "definition": "Share of his team's possessions (while he's on the floor) that end with him: his shot, his "
                       "trip to the line, his turnover, or his assist. Usage rate plus the passes that usage misses. "
                       "Average among rotation players this season: {avg}. Shown as a role size (Heavy, High, Moderate, Light, Minimal), not a grade: "
                       "a bigger share isn't automatically better.",
         "formula": "(FGA + 0.44 × FTA + TOV + AST) per 100 team possessions"},
        {"key": "ppt", "label": "Points per Touch", "plain": "points per touch", "higher_better": True, "fmt": "{:.2f}",
         "definition": "Points produced on the trips that end with him: his own points plus the points his assists "
                       "create (a pass to a three counts as 3). Average among rotation players this season: {avg}.",
         "formula": "(PTS + assist points created) ÷ (FGA + 0.44 × FTA + TOV + AST)"},
        {"key": "usg", "label": "USG%", "plain": "usage", "higher_better": True, "role": True, "fmt": "{:.1f}%",
         "definition": "Usage rate: share of team possessions he finishes with a shot, free throws or a turnover while on the floor. "
                       "Shown as a role size (Heavy, High, Moderate, Light, Minimal), not a grade.",
         "formula": "(FGA + 0.44 × FTA + TOV) ÷ team possessions while on floor"},
        {"key": "ast", "label": "AST%", "plain": "playmaking", "higher_better": True, "role": True, "fmt": "{:.1f}%",
         "definition": "Assist percentage: share of teammates' made shots he assisted while on the floor. "
                       "Shown as a role size (Heavy, High, Moderate, Light, Minimal), not a grade.",
         "formula": "AST ÷ (teammate FGM while on floor)"},
        {"key": "per", "label": "PER", "plain": "PER", "higher_better": True, "fmt": "{:.1f}",
         "definition": "Player Efficiency Rating: John Hollinger's all-in-one per-minute rating. League average is 15.",
         "formula": "Box-score totals weighted, adjusted for pace, scaled to league average 15"},
    ],
}

PLAYER_PLAYTYPES = {
    "key": "player_playtypes",
    "label": "Playtypes",
    "level": 2,
    "next": "Want one number for each side of the ball? Impact rolls a player's whole box score into offense "
            "and defense value.",
    "layout": "pairs",
    "pair_hint": "Each column: top = how often, bottom = points per possession",
    "blurb": "How each player gets his offense, by play type. Top box: how often he runs it (a gray usage tier, "
             "not a grade). Bottom box: points per possession (graded). A play type needs 25+ possessions to show.",
    "default_sort": "off_pnrbh",
    "metrics": [m for k, lbl in PLAYTYPE_LABELS for m in _playtype_pair("off", k, lbl, player=True)],
}

# Level 3 (players): Impact. Box Plus-Minus and Win Shares from Basketball-Reference,
# split into offense (top box) and defense (bottom box). Win Shares are converted to
# per 100 possessions (the site's rule) using the league's pace.
PLAYER_IMPACT = {
    "key": "player_impact",
    "label": "Impact",
    "level": 3,
    "next": "",
    "blurb": "The all-in-one numbers: Box Plus-Minus (points per 100 possessions a player adds compared with an "
             "average player) and Win Shares (wins he creates), each split into offense and defense.",
    "default_sort": "p_obpm",
    "metrics": [
        {"key": "p_obpm", "group": "Offense",
         "label": "Off BPM", "plain": "offensive box plus-minus", "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "Offensive Box Plus-Minus: points per 100 possessions a player adds on offense compared with "
                       "an average player, estimated from his box score. 0 is average; +5 is All-NBA level.",
         "formula": "Basketball-Reference OBPM (box-score regression)"},
        {"key": "p_ows", "group": "Offense",
         "label": "Off WS/100", "plain": "offensive win shares", "higher_better": True, "fmt": "{:.3f}",
         "definition": "Offensive Win Shares per 100 possessions he plays: wins created by his offense. 0.100 "
                       "per 100 is very good; the best players are above 0.150.",
         "formula": "OWS ÷ (minutes × league pace ÷ 48) × 100"},
        {"key": "p_dbpm", "group": "Defense",
         "label": "Def BPM", "plain": "defensive box plus-minus", "higher_better": True, "fmt": "{:.1f}", "signed": True,
         "definition": "Defensive Box Plus-Minus: points per 100 possessions saved on defense compared with an "
                       "average player. Box-score defense is the least reliable stat on the site: steals, blocks "
                       "and rebounds miss most of what good defenders do.",
         "formula": "Basketball-Reference DBPM (box-score regression)"},
        {"key": "p_dws", "group": "Defense",
         "label": "Def WS/100", "plain": "defensive win shares", "higher_better": True, "fmt": "{:.3f}",
         "definition": "Defensive Win Shares per 100 possessions he plays: wins created by his defense.",
         "formula": "DWS ÷ (minutes × league pace ÷ 48) × 100"},
    ],
}

PLAYER_TABLES = [CREATORS, PLAYER_PLAYTYPES, PLAYER_IMPACT]

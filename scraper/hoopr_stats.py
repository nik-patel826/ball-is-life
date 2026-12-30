"""
Backup source: team and player stats computed from ESPN box scores (hoopR), used when
Basketball-Reference is down or changes its pages. Same formulas B-Ref publishes, so the
numbers land within rounding of theirs (checked against a B-Ref snapshot; see __main__).

    team_table(season)   -> the Newbie / Four Factors columns (STANDARD_COLS + Pace)
    player_tables(season) -> (advanced-like frame, per-100 frame) for the Creators page:
                            G, MP, PER, USG%, AST% and FGA/FTA/TOV/AST/PTS per 100 possessions.
                            BPM and Win Shares are NOT computed here (B-Ref's own, via the saved copy).

Possessions (per game) = B-Ref's formula: FGA + 0.4 FTA - 1.07 x OREB% x (FGA - FGM) + TOV, averaged with the opponent's.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import hoopr

TEAM_NUM = ["team_score", "field_goals_made", "field_goals_attempted", "three_point_field_goals_made",
            "free_throws_made", "free_throws_attempted", "offensive_rebounds", "defensive_rebounds",
            "total_turnovers", "total_rebounds", "assists", "steals", "blocks", "fouls"]


def _team_games(season: int, offline: bool = False) -> pd.DataFrame | None:
    tb = hoopr.load("team_box", season, offline)
    if tb is None or tb.empty:
        return None
    tb = tb[(tb["season_type"] == 2) & tb["team_score"].notna()].copy()
    tb["team"] = tb["team_display_name"].map(hoopr.team_name)
    cols = [c for c in TEAM_NUM if c in tb.columns]
    for c in cols:
        tb[c] = pd.to_numeric(tb[c], errors="coerce").fillna(0)
    opp = tb[["game_id", "team"] + cols].rename(columns={c: "opp_" + c for c in cols + ["team"]})
    g = tb.merge(opp, on="game_id")
    g = g[g["team"] != g["opp_team"]]
    # Basketball-Reference's possession formula (credits offensive rebounds on misses)
    def side(p):
        fga, fta, fgm = g[p + "field_goals_attempted"], g[p + "free_throws_attempted"], g[p + "field_goals_made"]
        orb, tov = g[p + "offensive_rebounds"], g[p + "total_turnovers"]
        o_drb = g[("opp_" if p == "" else "") + "defensive_rebounds"]
        return fga + 0.4 * fta - 1.07 * (orb / (orb + o_drb)) * (fga - fgm) + tov
    g["poss"] = 0.5 * (side("") + side("opp_"))
    g["win"] = (g["team_score"] > g["opp_team_score"]).astype(int)
    return g


def team_table(season: int, offline: bool = False, before: str | None = None) -> pd.DataFrame | None:
    g = _team_games(season, offline)
    if g is None or g.empty:
        return None
    if before:
        g = g[pd.to_datetime(g["game_date"]) < pd.Timestamp(before)]
    s = g.groupby("team").sum(numeric_only=True)
    n = g.groupby("team").size()
    out = pd.DataFrame({
        "Team": s.index,
        "W": s["win"].astype(int).values,
        "L": (n - s["win"]).astype(int).values,
        "ORtg": (100 * s["team_score"] / s["poss"]).round(2).values,
        "DRtg": (100 * s["opp_team_score"] / s["poss"]).round(2).values,
        "eFG": ((s["field_goals_made"] + 0.5 * s["three_point_field_goals_made"]) / s["field_goals_attempted"]).round(3).values,
        "TOV": (100 * s["total_turnovers"] / (s["field_goals_attempted"] + 0.44 * s["free_throws_attempted"] + s["total_turnovers"])).round(1).values,
        "ORB": (100 * s["offensive_rebounds"] / (s["offensive_rebounds"] + s["opp_defensive_rebounds"])).round(1).values,
        "opp_eFG": ((s["opp_field_goals_made"] + 0.5 * s["opp_three_point_field_goals_made"]) / s["opp_field_goals_attempted"]).round(3).values,
        "opp_TOV": (100 * s["opp_total_turnovers"] / (s["opp_field_goals_attempted"] + 0.44 * s["opp_free_throws_attempted"] + s["opp_total_turnovers"])).round(1).values,
        "DRB": (100 * s["defensive_rebounds"] / (s["defensive_rebounds"] + s["opp_offensive_rebounds"])).round(1).values,
        "FGA": s["field_goals_attempted"].astype(int).values,
        "FTA": s["free_throws_attempted"].astype(int).values,
        "opp_FGA": s["opp_field_goals_attempted"].astype(int).values,
        "opp_FTA": s["opp_free_throws_attempted"].astype(int).values,
        "Pace": (s["poss"] / n).round(1).values,
    })
    out["NRtg"] = (out["ORtg"] - out["DRtg"]).round(2)
    return out.sort_values("NRtg", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------- players
P_NUM = {"minutes": "MP", "points": "PTS", "field_goals_made": "FGM", "field_goals_attempted": "FGA",
         "three_point_field_goals_made": "3PM", "free_throws_made": "FTM", "free_throws_attempted": "FTA",
         "offensive_rebounds": "ORB", "defensive_rebounds": "DRB", "rebounds": "TRB", "assists": "AST",
         "steals": "STL", "blocks": "BLK", "turnovers": "TOV", "fouls": "PF"}


def player_tables(season: int, offline: bool = False) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Advanced-like and per-100 frames in the same shape the B-Ref fetchers return
    (Player, Team = B-Ref abbreviation, ...). Team totals come from the same box scores."""
    from teams import TEAMS
    pb = hoopr.load("player_box", season, offline)
    g = _team_games(season, offline)
    if pb is None or g is None:
        return None
    pb = pb[pb["season_type"] == 2].copy()
    for src in P_NUM:
        pb[src] = pd.to_numeric(pb.get(src), errors="coerce").fillna(0)
    pb = pb[pb["minutes"] > 0]
    pb["team"] = pb["team_display_name"].map(hoopr.team_name)

    # Player season totals with each team (latest team last, like B-Ref)
    pb = pb.sort_values("game_date")
    agg = {src: "sum" for src in P_NUM}
    p = pb.groupby(["athlete_id", "team"]).agg(**{P_NUM[k]: (k, v) for k, v in agg.items()},
                                                G=("game_id", "nunique"),
                                                Player=("athlete_display_name", "last"),
                                                last=("game_date", "max")).reset_index()

    # Team totals (for the player's team) and league constants
    t = g.groupby("team").sum(numeric_only=True)
    tg = g.groupby("team").size()
    t_min = pb.groupby("team")["minutes"].sum()            # team player-minutes (≈ 240 x games)
    lg = g.sum(numeric_only=True)

    def T(col):
        return p["team"].map(t[col])

    team_mp = p["team"].map(t_min)
    poss_on = p["MP"] / (team_mp / 5) * T("poss")           # team possessions while on the floor
    p["poss_on"] = poss_on
    # USG% and AST% (B-Ref's published formulas)
    tfga, tfta, ttov, tfgm = T("field_goals_attempted"), T("free_throws_attempted"), T("total_turnovers"), T("field_goals_made")
    p["USG%"] = 100 * (p["FGA"] + 0.44 * p["FTA"] + p["TOV"]) * (team_mp / 5) / (p["MP"] * (tfga + 0.44 * tfta + ttov))
    p["AST%"] = 100 * p["AST"] / (((p["MP"] / (team_mp / 5)) * tfgm) - p["FGM"])

    # PER (Hollinger), league-adjusted to average 15
    lg_ast, lg_fg, lg_ft = lg["assists"], lg["field_goals_made"], lg["free_throws_made"]
    lg_pts, lg_fga, lg_orb, lg_tov = lg["team_score"], lg["field_goals_attempted"], lg["offensive_rebounds"], lg["total_turnovers"]
    lg_fta, lg_trb, lg_pf = lg["free_throws_attempted"], lg["total_rebounds"], lg["fouls"]
    factor = (2 / 3) - (0.5 * (lg_ast / lg_fg)) / (2 * (lg_fg / lg_ft))
    vop = lg_pts / (lg_fga - lg_orb + lg_tov + 0.44 * lg_fta)
    drbp = (lg_trb - lg_orb) / lg_trb
    team_ast_fg = T("assists") / tfgm
    uper = (1 / p["MP"]) * (
        p["3PM"] + (2 / 3) * p["AST"] + (2 - factor * team_ast_fg) * p["FGM"]
        + p["FTM"] * 0.5 * (1 + (1 - team_ast_fg) + (2 / 3) * team_ast_fg)
        - vop * p["TOV"] - vop * drbp * (p["FGA"] - p["FGM"])
        - vop * 0.44 * (0.44 + 0.56 * drbp) * (p["FTA"] - p["FTM"])
        + vop * (1 - drbp) * (p["TRB"] - p["ORB"]) + vop * drbp * p["ORB"]
        + vop * p["STL"] + vop * drbp * p["BLK"]
        - p["PF"] * ((lg_ft / lg_pf) - 0.44 * (lg_fta / lg_pf) * vop))
    lg_pace = lg["poss"] / len(g)                           # per team-game
    pace_adj = lg_pace / T("poss").div(p["team"].map(tg))
    aper = uper * pace_adj
    lg_aper = (aper * p["MP"]).sum() / p["MP"].sum()
    p["PER"] = aper * 15 / lg_aper

    p["Team"] = p["team"].map({name: v[0] for name, v in TEAMS.items()}).fillna(p["team"])
    adv = p[["Player", "Team", "G", "MP", "PER", "USG%", "AST%"]].copy()
    for c in ("Age", "Pos", "OBPM", "DBPM", "OWS", "DWS"):
        adv[c] = np.nan
    pp = p[["Player", "Team"]].copy()
    for c in ("FGA", "FTA", "TOV", "AST", "PTS"):
        pp[c] = 100 * p[c] / p["poss_on"]
    return adv.replace([np.inf, -np.inf], np.nan), pp.replace([np.inf, -np.inf], np.nan)


if __name__ == "__main__":
    # Check against the B-Ref snapshot of 2026-11-29 (games before that date)
    from pathlib import Path
    snap = pd.read_csv(Path(__file__).resolve().parent.parent / "data" / "snapshot_2027_2026-11-29.csv")
    mine = team_table(2027, offline=True, before="2026-11-29")
    m = snap.merge(mine, on="Team", suffixes=("_bref", "_hoopr"))
    print(f"{len(m)} teams matched")
    for c in ["W", "ORtg", "DRtg", "NRtg", "eFG", "TOV", "ORB", "opp_eFG", "opp_TOV", "DRB", "FGA", "FTA"]:
        d = (m[c + "_hoopr"] - m[c + "_bref"]).abs()
        r = np.corrcoef(m[c + "_hoopr"], m[c + "_bref"])[0, 1]
        print(f"  {c:8s} mean |diff| {d.mean():.3f}   max {d.max():.3f}   corr {r:.4f}")


def per_game(season: int, offline: bool = False) -> pd.DataFrame | None:
    """Per-game box score averages from ESPN player box scores (all teams combined)."""
    from players import BOX_COLS
    pb = hoopr.load("player_box", season, offline)
    if pb is None or pb.empty:
        return None
    pb = pb[pb["season_type"] == 2].copy()
    src = {"points": "PTS", "rebounds": "TRB", "assists": "AST", "steals": "STL", "blocks": "BLK",
           "turnovers": "TOV", "fouls": "PF", "field_goals_made": "FG", "field_goals_attempted": "FGA",
           "three_point_field_goals_made": "3P", "three_point_field_goals_attempted": "3PA",
           "free_throws_made": "FT", "free_throws_attempted": "FTA"}
    for c in list(src) + ["minutes"]:
        pb[c] = pd.to_numeric(pb.get(c), errors="coerce").fillna(0)
    pb = pb[pb["minutes"] > 0]
    g = pb.groupby("athlete_id")
    out = g[list(src)].sum().div(g["game_id"].nunique(), axis=0).rename(columns=src)
    out["Player"] = g["athlete_display_name"].last()
    return out.rename(columns=BOX_COLS).reset_index(drop=True)

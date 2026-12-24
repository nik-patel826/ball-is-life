"""
Senior Résumé (team Level 4): the NBA version of college basketball's quadrants.

Every game gets a Difficulty score in points per 100 possessions: the margin a
league-average team (at its usual health) would expect to LOSE by in that game.

    Difficulty = OppStrength(tonight) + OwnOutRel + Venue

  OppStrength  opponent's full-strength Net Rtg minus the impact of its players who
               sat out tonight, re-centered so the league average is 0
  OwnOutRel    impact of YOUR players who sat out tonight, minus your usual amount
               (a star out all season is already "normal"; a surprise absence counts)
  Venue        +HCA on the road, -HCA at home, 0 at neutral sites; HCA = this season's
               league home margin per 100 possessions

  Player impact     = max(0, BPM + 2) x MPG / 48, rotation players (15+ MPG) only.
                      BPM from Basketball-Reference; under 250 minutes this season ->
                      last season's BPM when we have it.
  Full-strength Net = Net Rtg + sum(impact x share of team games the player missed)

  Quadrants: Q1 >= +6, Q2 0 to +6, Q3 -6 to 0, Q4 < -6 (about a quarter of games each)
  WAA (wins above average) = sum(win - P(average team wins)),  P = Phi(-Difficulty / 12)

Every absence counts the same: injury, rest, suspension. A player is "on the roster"
from his first to his last game for a team, so trades are handled.
Decisions behind all of this: project note decisions.md, "Quadrant system".
"""

from __future__ import annotations

import math

import pandas as pd

import hoopr
from espn import norm_name

ROTATION_MPG = 15.0
LOW_MINUTES = 250
CUTS = (6.0, 0.0, -6.0)          # Q1 / Q2 / Q3 lower bounds
SPREAD_SD = 12.0                 # per-100 margin spread for the win chance


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def quadrant(d: float) -> int:
    return 1 if d >= CUTS[0] else 2 if d >= CUTS[1] else 3 if d >= CUTS[2] else 4


def _bpm_lookup(adv: pd.DataFrame | None, adv_prev: pd.DataFrame | None) -> dict[str, float]:
    """Player name key -> BPM to use (this season; last season for low-minute players)."""
    out: dict[str, float] = {}
    prev = {}
    if adv_prev is not None and len(adv_prev):
        p = adv_prev.assign(key=adv_prev["Player"].map(norm_name))
        p = p.sort_values("MP", ascending=False).drop_duplicates("key")
        prev = dict(zip(p["key"], p["OBPM"] + p["DBPM"]))
    if adv is not None and len(adv):
        a = adv.assign(key=adv["Player"].map(norm_name))
        a = a.sort_values("MP", ascending=False).drop_duplicates("key")
        for k, mp, bpm in zip(a["key"], a["MP"], a["OBPM"] + a["DBPM"]):
            out[k] = prev.get(k, bpm) if mp < LOW_MINUTES else bpm
    for k, v in prev.items():
        out.setdefault(k, v)
    return out


def _box_proxy(pb: pd.DataFrame) -> dict:
    """Fallback when Basketball-Reference is unreachable: a BPM-like number from the box score.
    Game Score per 36 minutes, scaled so minute-weighted average is 0 and the spread matches BPM (~3)."""
    g = pb[pb["min"] > 0]
    n = lambda c: pd.to_numeric(g[c], errors="coerce").fillna(0)   # noqa: E731
    gmsc = (n("points") + 0.4 * n("field_goals_made") - 0.7 * n("field_goals_attempted")
            - 0.4 * (n("free_throws_attempted") - n("free_throws_made")) + 0.7 * n("offensive_rebounds")
            + 0.3 * n("defensive_rebounds") + n("steals") + 0.7 * n("assists") + 0.7 * n("blocks")
            - 0.4 * n("fouls") - n("turnovers"))
    t = pd.DataFrame({"pid": g["athlete_id"], "gs": gmsc, "min": g["min"]}).groupby("pid").sum()
    t = t[t["min"] >= 100]
    per36 = t["gs"] / t["min"] * 36
    mean = (per36 * t["min"]).sum() / t["min"].sum()
    sd = per36.std() or 1.0
    return ((per36 - mean) / sd * 3.0).to_dict()


def build(season: int, teams: pd.DataFrame, adv: pd.DataFrame | None, adv_prev: pd.DataFrame | None,
          offline: bool = False) -> tuple[pd.DataFrame | None, str]:
    """Returns (per-team frame keyed by 'Team', note). teams needs Team, W, L, NRtg."""
    pb = hoopr.load("player_box", season, offline)
    tb = hoopr.load("team_box", season, offline)
    sc = hoopr.load("schedule", season, offline)
    if pb is None or tb is None or not len(tb):
        return None, "Box scores (hoopR) not available"
    pb = pb[pb["season_type"] == 2].copy()                    # regular season (NBA Cup included)
    tb = tb[tb["season_type"] == 2].copy()
    pb["team"] = pb["team_display_name"].map(hoopr.team_name)
    tb["team"] = tb["team_display_name"].map(hoopr.team_name)
    tb["opp"] = tb["opponent_team_display_name"].map(hoopr.team_name)
    pb["min"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0)
    played = pb["min"] > 0

    # ---- Rotation players and their impact (per team; a traded player counts for each team) ----
    order = tb[["game_id", "game_date"]].drop_duplicates().sort_values("game_date")
    gnum = {g: i for i, g in enumerate(order["game_id"])}
    pb["gi"] = pb["game_id"].map(gnum)
    tb["gi"] = tb["game_id"].map(gnum)
    team_games = tb.groupby("team")["gi"].apply(lambda s: sorted(s)).to_dict()

    bpm = _bpm_lookup(adv, adv_prev)
    proxy = _box_proxy(pb) if not bpm else {}
    rows = []
    for (team, pid), g in pb.groupby(["team", "athlete_id"]):
        gp = g[g["min"] > 0]
        if gp.empty:
            continue
        first, last = g["gi"].min(), g["gi"].max()
        span = [x for x in team_games.get(team, []) if first <= x <= last]
        mpg = gp["min"].sum() / len(gp)
        if mpg < ROTATION_MPG:
            continue
        name = g["athlete_display_name"].iloc[0]
        b = bpm.get(norm_name(name), proxy.get(pid, 0.0))
        impact = max(0.0, b + 2.0) * mpg / 48
        played_set = set(gp["gi"])
        missed = [x for x in span if x not in played_set]
        rows.append({"team": team, "pid": pid, "name": name, "impact": impact, "missed": missed,
                     "games_team": len(team_games.get(team, []))})
    players = pd.DataFrame(rows)
    if players.empty:
        return None, "Not enough games yet"

    # Out-impact per team-game, and who was out
    out_imp: dict[tuple[str, int], float] = {}
    out_who: dict[tuple[str, int], list[tuple[float, str]]] = {}
    for r in players.itertuples():
        for x in r.missed:
            out_imp[(r.team, x)] = out_imp.get((r.team, x), 0.0) + r.impact
            out_who.setdefault((r.team, x), []).append((r.impact, r.name))

    # ---- Team strength ----
    net = dict(zip(teams["Team"], teams["NRtg"].astype(float)))
    # Teams missing from Basketball-Reference fall back to per-100 margin from the box scores
    num = lambda c: pd.to_numeric(tb[c], errors="coerce")       # noqa: E731
    # Standard possession estimate: FGA - ORB + TOV + 0.44 x FTA
    tb["poss"] = (num("field_goals_attempted") - num("offensive_rebounds") + num("total_turnovers")
                  + 0.44 * num("free_throws_attempted"))
    margin = tb.assign(m=(tb["team_score"] - tb["opponent_team_score"]) / tb["poss"].where(tb["poss"] > 0) * 100)
    for t, m in margin.groupby("team")["m"].mean().items():
        net.setdefault(t, float(m))
    fs = {t: net[t] + sum(r.impact * len(r.missed) / max(r.games_team, 1)
                          for r in players[players["team"] == t].itertuples())
          for t in net}

    # ---- Venue: this season's home margin per 100 possessions ----
    neutral = set()
    if sc is not None and "neutral_site" in sc:
        neutral = set(sc.loc[sc["neutral_site"] == True, "id"].astype(str))   # noqa: E712
    tb["neutral"] = tb["game_id"].astype(str).isin(neutral)
    home = tb[(tb["team_home_away"] == "home") & ~tb["neutral"]]
    hca = float(((home["team_score"] - home["opponent_team_score"]) /
                 home["poss"].where(home["poss"] > 0) * 100).mean()) if len(home) else 1.5
    if not hca == hca:
        hca = 1.5

    # ---- Score every team-game ----
    tb = tb[tb["team_score"].notna() & tb["opponent_team_score"].notna()].copy()
    tb["opp_raw"] = [fs.get(o, 0.0) - out_imp.get((o, gi), 0.0) for o, gi in zip(tb["opp"], tb["gi"])]
    tb["opp_strength"] = tb["opp_raw"] - tb["opp_raw"].mean()
    tb["own_out"] = [out_imp.get((t, gi), 0.0) for t, gi in zip(tb["team"], tb["gi"])]
    tb["own_out_rel"] = tb["own_out"] - tb.groupby("team")["own_out"].transform("mean")
    tb["venue"] = [0.0 if n else (-hca if ha == "home" else hca) for n, ha in zip(tb["neutral"], tb["team_home_away"])]
    tb["difficulty"] = tb["opp_strength"] + tb["own_out_rel"] + tb["venue"]
    tb["q"] = tb["difficulty"].map(quadrant)
    tb["win"] = (tb["team_score"] > tb["opponent_team_score"]).astype(int)
    tb["p_avg"] = [_phi(-d / SPREAD_SD) for d in tb["difficulty"]]
    tb["waa"] = tb["win"] - tb["p_avg"]

    def missing_note(team: str, gi: int) -> str:
        who = sorted(out_who.get((team, gi), []), reverse=True)
        return who[0][1] if who and who[0][0] >= 1.5 else ""      # name only a real difference-maker

    def game_text(r) -> str:
        where = "vs" if r.team_home_away == "home" and not r.neutral else "@" if not r.neutral else "vs"
        opp_abbr = r.opponent_team_abbreviation
        bits = [f"{where} {opp_abbr} (Q{r.q})"]
        opp_out = missing_note(r.opp, r.gi)
        own_out = missing_note(r.team, r.gi)
        if opp_out:
            bits.append(f"{opp_out} out for {opp_abbr}")
        if own_out:
            bits.append(f"without {own_out}")
        return ", ".join(bits).rstrip(".")

    out = []
    for team, g in tb.groupby("team"):
        rec = {}
        for q in (1, 2, 3, 4):
            gq = g[g["q"] == q]
            w, l = int(gq["win"].sum()), int(len(gq) - gq["win"].sum())
            rec[q] = (w, l)
        wins, losses = g[g["win"] == 1], g[g["win"] == 0]
        best = wins.loc[wins["difficulty"].idxmax()] if len(wins) else None
        worst = losses.loc[losses["difficulty"].idxmin()] if len(losses) else None
        parts = []
        if best is not None:
            parts.append(f"Best win: {game_text(best)}.")
        if worst is not None:
            parts.append(f"Worst loss: {game_text(worst)}.")
        out.append({
            "Team": team,
            "waa": round(float(g["waa"].sum()), 2),
            "q1": rec[1][0], "q2": rec[2][0], "q3": rec[3][1], "q4": rec[4][1],
            "q1_rec": f"{rec[1][0]}-{rec[1][1]}", "q2_rec": f"{rec[2][0]}-{rec[2][1]}",
            "q3_rec": f"{rec[3][0]}-{rec[3][1]}", "q4_rec": f"{rec[4][0]}-{rec[4][1]}",
            "fs_net": round(float(fs.get(team, net.get(team, 0.0))), 2),
            "q_summary": " ".join(parts) or "No games yet.",
        })
    frame = pd.DataFrame(out)
    print(f"Quadrants: home edge {hca:+.1f} per 100; Q1-Q4 share "
          + " / ".join(f"{v:.0%}" for v in tb["q"].value_counts(normalize=True).sort_index()))
    note = (f"Through {pd.to_datetime(tb['game_date']).max():%b %-d} ({len(tb) // 2} games)"
            + ("" if bpm else " · player values estimated from box scores today"))
    return frame, note

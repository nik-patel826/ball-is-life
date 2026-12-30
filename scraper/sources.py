"""
Where each Basketball-Reference table comes from today, with fallbacks (added 2026-12-27,
after B-Ref was down on a launch-week morning).

    Team ratings + Four Factors:  B-Ref  ->  hoopR box scores (same formulas)  ->  saved B-Ref copy
    Player tables (advanced + per 100, used together):
                                  B-Ref  ->  saved B-Ref copy (keeps BPM / Win Shares)
                                         ->  hoopR box scores (PER, USG%, AST%, per 100; no BPM / WS)

Every good B-Ref pull is saved to data/cache/. Each function returns (data, note); the note
is "" on a normal day and a short plain sentence for the site when a fallback was used.
"""

from __future__ import annotations

import time

import pandas as pd

from bref import load_copy, save_copy


def team_table(season: int, scrape_fn) -> tuple[pd.DataFrame, str]:
    try:
        df = scrape_fn(season)
        save_copy(f"bref_league_{season}", df)
        return df, ""
    except Exception as err:  # noqa: BLE001
        print(f"Teams: Basketball-Reference failed ({err})")
    try:
        import hoopr_stats
        df = hoopr_stats.team_table(season)
        if df is not None and len(df) >= 30:
            print("Teams: computed from ESPN box scores (hoopR) instead")
            return df, "Basketball-Reference was unavailable, so today's ratings were computed from ESPN box scores (same formulas)."
    except Exception as err:  # noqa: BLE001
        print(f"Teams: hoopR fallback failed ({err})")
    saved = load_copy(f"bref_league_{season}")
    if saved:
        print(f"Teams: using the saved Basketball-Reference copy from {saved[1]}")
        return saved[0], f"Ratings as of {saved[1]} (Basketball-Reference was unavailable today)."
    raise RuntimeError("No team data: Basketball-Reference, hoopR and the saved copy all failed")


def player_tables(season: int, fetch_adv, fetch_pp, need_per_poss: bool = True):
    """-> (advanced, per_poss or None, note). advanced/per_poss are B-Ref-shaped frames."""
    try:
        adv = fetch_adv(season)
        save_copy(f"bref_advanced_{season}", adv)
        pp = None
        if need_per_poss:
            time.sleep(4)                              # B-Ref: under 20 requests a minute
            pp = fetch_pp(season)
            save_copy(f"bref_per_poss_{season}", pp)
        return adv, pp, ""
    except Exception as err:  # noqa: BLE001
        print(f"Players: Basketball-Reference failed ({err})")
    a, p = load_copy(f"bref_advanced_{season}"), load_copy(f"bref_per_poss_{season}")
    if a and (p or not need_per_poss):
        print(f"Players: using the saved Basketball-Reference copy from {a[1]}")
        return a[0], (p[0] if p else None), f"Player stats as of {a[1]} (Basketball-Reference was unavailable today)."
    try:
        import hoopr_stats
        got = hoopr_stats.player_tables(season)
        if got:
            print("Players: computed from ESPN box scores (hoopR); BPM and Win Shares unavailable today")
            return got[0], got[1], ("Basketball-Reference was unavailable, so today's player stats were computed "
                                    "from ESPN box scores. BPM and Win Shares will be back on the next update.")
    except Exception as err:  # noqa: BLE001
        print(f"Players: hoopR fallback failed ({err})")
    return None, None, ""


def advanced_only(season: int, fetch_adv) -> pd.DataFrame | None:
    """For build_schedule's star lists and last season's BPM: B-Ref -> saved copy -> hoopR."""
    adv, _, _ = player_tables(season, fetch_adv, None, need_per_poss=False)
    return adv


def per_game(season: int, fetch_pg) -> pd.DataFrame | None:
    """Box Score (players Level 1): B-Ref per game -> saved copy -> ESPN box scores (hoopR)."""
    try:
        df = fetch_pg(season)
        save_copy(f"bref_per_game_{season}", df)
        return df
    except Exception as err:  # noqa: BLE001
        print(f"Box Score: Basketball-Reference failed ({err})")
    saved = load_copy(f"bref_per_game_{season}")
    if saved:
        print(f"Box Score: using the saved Basketball-Reference copy from {saved[1]}")
        return saved[0]
    try:
        import hoopr_stats
        df = hoopr_stats.per_game(season)
        if df is not None and len(df):
            print("Box Score: computed from ESPN box scores (hoopR) instead")
            return df
    except Exception as err:  # noqa: BLE001
        print(f"Box Score: hoopR fallback failed ({err})")
    return None

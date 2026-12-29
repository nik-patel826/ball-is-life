"""
Find a Basketball-Reference table even if the site renames it.

B-Ref sometimes changes a table's HTML id (Dec 2026: the player tables stopped matching
id="advanced" / id="per_poss"). So: try the known ids first, then fall back to the first
table on the page that has all the columns we need. Comment-wrapped tables are unwrapped first.
"""

from __future__ import annotations

import io
import re
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
# Plain browser headers. B-Ref started sending table-less pages to our old "stats project"
# User-Agent on some pages (Dec 27, 2026), the same kind of issue NBA.com had.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.basketball-reference.com/",
}


def get_html(url: str) -> str:
    """Fetch a B-Ref page as text (UTF-8). One polite retry if it comes back without tables."""
    for attempt in range(2):
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        html = r.content.decode("utf-8", errors="replace")
        if "<table" in html:
            return html
        time.sleep(6)
    # Keep a copy so we can see what B-Ref sent instead
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9]+", "_", url.split("/")[-1])[:60]
    (logs / f"bref_{name}").write_text(html)
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    print(f"  B-Ref sent a page with no tables for {url}: title {title.group(1).strip()[:90] if title else '(none)'!r}; "
          f"saved to logs/bref_{name}")
    return html


def _flat(t: pd.DataFrame) -> pd.DataFrame:
    if isinstance(t.columns, pd.MultiIndex):
        t = t.copy()
        t.columns = t.columns.get_level_values(-1)
    return t


def find_table(html: str, ids: list[str], needed: list[str]) -> pd.DataFrame:
    html = html.replace("<!--", "").replace("-->", "")
    for tid in ids:
        try:
            return _flat(pd.read_html(io.StringIO(html), attrs={"id": tid}, flavor="lxml")[0])
        except ValueError:
            continue
    try:
        tables = pd.read_html(io.StringIO(html), flavor="lxml")
    except ValueError:
        tables = []
    for t in tables:
        t = _flat(t)
        if all(c in t.columns for c in needed):
            return t
    found = re.findall(r'<table[^>]*\bid="([^"]+)"', html)
    raise ValueError(f"no table with columns {needed} (page {len(html):,} chars; table ids: {found[:12]})")


# --------------------------------------------------------------------------- saved copies
# After every good pull, the parsed table is saved to data/cache/. If B-Ref fails later,
# the scrapers fall back to hoopR box scores or to this copy (see sources.py).
CACHE = ROOT / "data" / "cache"


def save_copy(name: str, df: pd.DataFrame) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    df.to_csv(CACHE / f"{name}.csv", index=False)


def load_copy(name: str) -> tuple[pd.DataFrame, str] | None:
    """(table, 'Dec 26') or None."""
    f = CACHE / f"{name}.csv"
    if not f.exists():
        return None
    import datetime as _dt
    when = _dt.datetime.fromtimestamp(f.stat().st_mtime).strftime("%b %-d")
    return pd.read_csv(f), when

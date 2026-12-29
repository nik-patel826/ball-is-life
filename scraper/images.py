"""
Team logos and player headshots, saved into the site itself (site/img/logos, site/img/players).

Why: pages then never depend on NBA.com / ESPN image servers being up or allowing
"hotlinking", and the images also show in previews that block outside images.

    local_image(url, "logos", "BOS")  ->  "img/logos/BOS.svg"   (downloaded once, reused)

If a download fails, the original web address is returned, so the browser can still try it,
and the page's fallback (team abbreviation / player initials) covers anything that won't load.
Headshots are refreshed every 30 days (players change teams, photos get updated).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import requests

SITE = Path(__file__).resolve().parent.parent / "site"
MAX_AGE_DAYS = {"logos": 365, "players": 30}
HEADERS = {"User-Agent": "Mozilla/5.0 (TheClinik stats project)", "Referer": "https://www.nba.com/"}
_failed: set[str] = set()          # don't retry a dead address within one run


def _ext(url: str, content_type: str) -> str:
    if "svg" in content_type or url.lower().split("?")[0].endswith(".svg"):
        return ".svg"
    if "png" in content_type or url.lower().split("?")[0].endswith(".png"):
        return ".png"
    return ".jpg"


def local_image(url: str | None, folder: str, name: str, quiet: bool = False) -> str | None:
    """Return a site-relative path to a saved copy of url (downloading it if needed)."""
    if not url:
        return None
    if not url.startswith("http"):
        return url                                     # already local
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", str(name))
    out_dir = SITE / "img" / folder
    existing = [p for p in out_dir.glob(safe + ".*")] if out_dir.exists() else []
    max_age = MAX_AGE_DAYS.get(folder, 30) * 86400
    if existing and time.time() - existing[0].stat().st_mtime < max_age:
        return f"img/{folder}/{existing[0].name}"
    if url in _failed:
        return f"img/{folder}/{existing[0].name}" if existing else url
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
        ctype = r.headers.get("content-type", "")
        if not ctype.startswith("image") or len(r.content) < 200:
            raise ValueError(f"not an image ({ctype}, {len(r.content)} bytes)")
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in existing:
            old.unlink(missing_ok=True)
        path = out_dir / (safe + _ext(url, ctype))
        path.write_bytes(r.content)
        return f"img/{folder}/{path.name}"
    except Exception as err:  # noqa: BLE001
        _failed.add(url)
        if not quiet:
            print(f"  image: could not save {folder}/{safe} ({type(err).__name__}); using the web address")
        return f"img/{folder}/{existing[0].name}" if existing else url


def first_local(urls: list[str | None], folder: str, name: str) -> str | None:
    """Try several addresses in order; return the first one saved locally (or the first address)."""
    urls = [u for u in urls if u]
    for u in urls:
        got = local_image(u, folder, name, quiet=True)
        if got and not got.startswith("http"):
            return got
    if urls:
        print(f"  image: could not save {folder}/{name}; using the web address")
    return urls[0] if urls else None

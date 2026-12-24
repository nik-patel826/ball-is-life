# The Clinik 🏀

*by Nikunj Patel ([@numberswithnik](https://x.com/numberswithnik))*

An NBA stats site for fans of every level. Raw numbers for the stat heads, letter grades and colors for everyone else.

## Pages
- **Schedule** (`site/schedule.html`): today's games, or the next day with games, plus a date strip covering the next 7 days. All times are Eastern. Games are laid out two per row, or one per row on narrow screens. Each card has a scoreboard-style header showing the away and home teams, the spread and, on Level 2, the watchability score. It has three levels:
  1. **Games**: tip-off time, matchup, records, the spread and over/under, and NBA Cup or neutral-site tags.
  2. **Watchability**: a 0–10 score made of 60% Excitement, 15% Quality, 15% Stars and 10% Stakes. Excitement is learned from every game since 2015-16 (win-probability swings plus big individual nights) and relearns nightly; see `scraper/excitement.py` and `scraper/watch_model.py`. Each game is labeled Must watch (7.5+), Worth it (6.0+), Background (4.5+) or Skip. Each component is also shown out of 10.
  3. **Matchups**: a team-wide Off Rtg vs Def Rtg line, then the top 3 **showdowns** (strength vs strength) and top 3 **mismatches** (one side should win easily, with an "Edge"). Chips switch between **Top** (the best battles across Four Factors, Shooting and Playtypes, at most 2 per family) and each family on its own.
- **Welcome** (`site/index.html`), top to bottom: The Clinik title, "by Nikunj Patel", the origin blurb, the two big icon cards, the Glossary link, and the small Numbers with Nik logo (opens the Linktree). Two icon cards with just a title, no description (a spreadsheet for Statistics, a calendar for Schedule) light up purple on hover; click anywhere on a card to go. The origin-of-the-name paragraph is plain HTML, so you can edit or delete it there.
- **Colors**: purple is the site color. `--brand` / `--accent` (#a020f0) for every highlight: active nav, tabs, level numbers, toggles, chips, date strip, sort arrows, bars, the "k" in Clinik, the homepage court lines and card hover. `--brand-text` (#bc5cff), a lighter tint, for purple *text* (bylines, handle, watermark, arrows, links) so it stays readable on dark. Orange `--ball` (#ff7a1a) is kept only for the basketball itself (the level figure's ball and the header dot). All of these live at the top of `styles.css`.
- **Logo** (Numbers with Nik, from the Fiverr artist; originals in `brand/`): the home page ends with a small full logo (headshot + "NUMBERS WITH NIK") in the artist's original colors on a white panel with a purple ring, under the Glossary link. Every other page has the round headshot in the header's top-right corner, like the profile picture, and it's the browser-tab icon. **Clicking the logo or the headshot opens https://linktr.ee/numberswithnik.** There's no separate X link. Site files live in `site/img/`: `numberswithnik-logo.svg` (artist's colors, padding trimmed), `headshot.svg`, `favicon.svg`.
- **Glossary** (`site/glossary.html` + `glossary-page.js`): every stat on the site in one searchable page, with filter chips (The basics, Teams, Players, Schedule). Each entry has a plain definition, the formula, "See it" links that open the exact table or level (`statistics.html#teams/four_factors`, `schedule.html#matchups`), and Nik's TikTok on it. Stat entries are built from the same data files as the tables, so definitions never drift; the site-wide ideas (possessions, grades, historic grades, gray tiers, the contender trophy, spread, watchability, showdowns...) are written in `CONCEPTS` at the top of `glossary-page.js`.
- **My team** (`site/myteam.js`): a "★ Pick your team" menu on Statistics and Schedule, remembered in the browser. Statistics highlights that team's row (or its players' rows) with a purple edge and a "Find in table ↓" link; Schedule outlines its games with a "★ Your team" tag, stars the days it plays, and shows a "Next: Sat 12/20 @ BOS" link.
- **Phones and touch screens**: explanations open with a tap as a sheet along the bottom of the screen (tap outside or × to close); on a computer they open on hover as before (`site/tips.js`, shared by Statistics and Schedule; this also fixed the Schedule headshot explanations, which never showed before). Instructions say "Tap" or "Hover" to match the device. Level tabs scroll sideways, the team column stays pinned, Newbie fits a phone without scrolling, wider tables show a "Swipe the table sideways" hint, and Schedule matchup rows stack. Checked at 360px, 390px and 1280px.
- **Level figure** (`site/figure.js`): a purple player silhouette in the top-right of Statistics and Schedule that levels up with the page: dribble (Level 1), gather, layup, elevate, dunk (top level). Pages with fewer levels spread across the poses (Schedule: dribble, layup, dunk; Players: dribble, dunk). The poses are simple stroke drawings; to tweak one, edit its points in `POSES`.
- **Statistics**, with a **Teams / Players** switch. Each track has its own levels.
  - **Teams 4 · Playtypes:** play types: transition, isolation, pick-and-roll ball handler and roll man, post-up, spot-up, handoff, cut, off screen, putbacks.
    - Each column has two boxes. The top is **how often** the play happens, shown as a gray usage tier (Heavy, High, Moderate, Light, Minimal) and not graded. The bottom is **points per possession**, graded.
    - Offense columns come first and defense columns are to the right, with the defense side showing how often opponents run each play and what they score. The table scrolls sideways with team names pinned.
  - **Teams 5 · Impact:** Box Plus-Minus and Win Shares, split into offense (top) and defense (bottom), built from every player's Basketball-Reference line.
  - **Players 1 · Creators:** Ball Flow, Points per Touch, USG%, AST% and PER, for rotation players (10+ games and 15+ minutes per game). You can filter by team or search a name.
    - **Ball Flow** = (FGA + 0.44·FTA + TOV + AST) per 100 team possessions. It's usage plus the assists that usage misses.
    - **Points per Touch** = (PTS + assist points created) ÷ the same trips. Assist points come from NBA.com passing tracking, so a pass to a three counts as 3.
    - Ball Flow, USG% and AST% are **not graded**. They show a neutral gray role tier (Heavy, High, Moderate, Light, Minimal by percentile), because a bigger share of the offense isn't automatically better and can be stat padding. Points per Touch and PER keep letter grades.
  - **Players 2 · Playtypes:** for each play type, how often he runs it (gray usage tier on top) and points per possession (graded, bottom). A play type shows only once the player has 25+ possessions of it; below that the boxes are gray dashes.
  - Everything is per 100 possessions or per possession, never per game.
- Team levels 1–3 in detail:
  - **Newbie** (Level 1): Scoring, Stopping and Overall (Offensive, Defensive and Net Rating). W-L sits next to each team name. It includes a "A Quickstart Guide to Newbie Metrics" panel covering possessions and tempo, with Thunder and Kings case studies.
  - **Four Factors** (Level 2): eFG%, TOV%, FTA Rate and OREB%, for offense and for defense (8 columns). It includes a "A Quickstart Guide to Four Factors Metrics" panel with a 2025-26 Pistons case study. Explainers are plain HTML `<details>` blocks in `site/statistics.html`, one per table, matched by `data-table`.
  - **Contender trophy** (`scraper/contenders.py`, from a 20-season study of Finals teams). A purple trophy next to the team name on **Newbie** and **Four Factors**; each table has its own rule, built only from the stats it shows. It unlocks after 20 games, like historic grades. Hovering a team adds a ✓/✗ checklist, and each table's Quickstart Guide has a "contender trophy" section explaining it.
    - **Newbie**: top 8 in Net Rtg and top 17 in both Off Rtg and Def Rtg (all 20 champions 2007–2026, 32 of 40 Finals teams; about 7 teams a season).
    - **Four Factors**: top 10 in both Shooting Margin and offense eFG% (19 of 20 champions, 36 of 40 Finals teams; about 7 or 8 a season). Bonus checklist line: top 14 in defense eFG% allowed.
    - To change a rule, edit `RULES` in `contenders.py` (and the matching `RULE_TEXT` and guide wording).
  - **Shooting Margin** (Four Factors): a ninth, graded column under "Both ends", eFG% − Opp eFG%. The best single Four Factors predictor of a Finals team.
  - **Shooting** (Level 3): by court zone (Restricted Area, Paint (Non-RA), Mid-Range, Corner 3, Above the Break 3), offense first, then opponents to the right. Same layout as Playtypes: each column has two boxes.
    - Top: **attempts per 100 possessions**, a gray volume tier (Heavy, High, Moderate, Light, Minimal) ranked against the other 29 teams in that same zone, so mid-range still spreads from Heavy to Minimal even though every team takes few of them. Not graded.
    - Bottom: **FG%**, graded. Clicking a column sorts by FG% first, then by attempts.

  Tables are numbered as levels, and a "next level" link under each table moves readers on. Every table opens in **Grades** mode. Hovering a team name shows a one-line plain-English summary for that table (built in `scraper/summaries.py`).

  Every box is color-coded red → blue and graded F → A+ by league percentile. Historic seasons earn extra grades beyond the scale (A++, A+++, F-, F--). A **Raw Data / Grades** toggle swaps numbers for letters while colors stay put. Click any column to sort; hover it for the definition and formula.

## How it fits together

```
 NBA.com stats API ───────┐  (Shooting)
 Basketball-Reference ──► scraper/scrape_stats.py ──► site/data/team_stats.js ──► site/index.html
      (one request)        (pandas: clean, rank,        (plain data file)          (app.js draws the
                            grade, color)                                           table; no math)
```

| File | Language | What it does |
|---|---|---|
| `scraper/scrape_stats.py` | Python | Downloads the league page (ratings, Four Factors, totals), computes percentiles/grades, writes the data files |
| `scraper/metrics.py` | Python | **Every table and stat**: label, better direction, format, hover definition and formula |
| `scraper/grading.py` | Python | **All grading rules and colors.** Change the scale or palette here |
| `scraper/nba_shooting.py` | Python | Calls NBA.com's stats API for team + opponent shooting by zone |
| `scraper/history.py` | Python | Saves the past 20 seasons once, then awards historic grades (A++/A+++/F-/F--) |
| `scraper/summaries.py` | Python | One-line team summaries shown when hovering a team name |
| `scraper/build_schedule.py` | Python | Builds the Schedule page data: games, watchability, matchups |
| `scraper/espn.py` | Python | ESPN schedule, spreads and injury report |
| `scraper/stars.py` | Python | Finds each team's stars (15%+ of team production by PER) |
| `site/schedule.html` + `site/schedule.js` | HTML/JS | Schedule page |
| `site/data/videos.js` + `site/glossary.js` | JS | Nik's TikToks for each table / level, and the code that lists them |
| `scraper/players.py` | Python | Players pages (Creators, Playtypes) and team Impact |
| `scraper/playtypes.py` | Python | NBA.com play types for teams (offense + defense) and players |
| `scraper/nbacom.py` | Python | Shared NBA.com stats API helper (headers, retries, column checks) |
| `scraper/teams.py` | Python | Team abbreviations + NBA.com ids (used for logo URLs) |
| `scraper/images.py` | Python | Saves team logos (`site/img/logos/`, kept a year) and player headshots (`site/img/players/`, refreshed every 30 days) into the site, so pages never depend on NBA.com/ESPN image servers. Falls back to the web address, then to the abbreviation/initials badge |
| `site/index.html` | HTML | Welcome / title page |
| `site/statistics.html` | HTML | Statistics page skeleton: header, toggle, explainers, empty table |
| `site/styles.css` | CSS | Look and feel |
| `site/app.js` | JavaScript | Fills the table, handles the toggle and sorting (~100 lines, commented) |
| `.github/workflows/update-stats.yml` | YAML | Optional: re-scrape daily and publish free on GitHub Pages |

The design choice: **Python does the thinking, JavaScript only displays.** That keeps the front end small enough to read top to bottom.

## Run it locally

```bash
pip install -r requirements.txt
python scraper/history.py               # ONE TIME: save the past 20 seasons (~5 min)
python scraper/scrape_stats.py          # scrape the current season
open site/index.html                    # or just double-click it (welcome page → Statistics)
```

No internet / testing? Build from the saved snapshot:
```bash
python scraper/scrape_stats.py --season 2027 --csv data/snapshot_2027_2026-11-29.csv
```

## Adding a stat
1. Compute its column in `add_derived()` in `scrape_stats.py`.
2. Add an entry to a table in `metrics.py`.

The column, sorting, grade, colors and hover text all appear automatically. No JavaScript changes needed.

## Grading rules
1. Rank all 30 teams on the stat. Direction comes from `higher_better` in `metrics.py`:
   - Lower is better: Def Rtg, Off TOV%, Opp eFG%, Opp FTA Rate, Opp OREB%, every Opp zone FG%
   (historic grades use the same directions)
   - Higher is better: everything else, **including Opp TOV%** (forcing turnovers is good)
2. Percentile = (rank − 1) / 29, so 0% is the worst team and 100% the best.
3. Split 0–100% into 13 equal buckets: F, D-, D, D+, C-, C, C+, B-, B, B+, A-, A, A+.
4. Each grade has a fixed color on a red → orange → yellow → green → blue scale (F = red … A+ = blue).

## "Nik explains it" (TikTok glossary)
Under each Statistics table and each Schedule level is a list of Nik's TikToks on those stats. They're grouped as **Start here**, **The stats, explained** and **See it in action**. When a column has a video, its hover card says so.
- The videos are listed in `site/data/videos.js`. To add one, copy a line and change the `id` (the number at the end of the TikTok URL), the `title`, and the `sections` and `metrics` it belongs to.
- Videos tagged `advanced` (Per 36, PPP, usage, PIE, PER, Game Score, TS%) are ready for the future Advanced table.
- `glossary.js` draws the lists.

## How the Schedule numbers work
**Data**
- **Schedule, spreads and injuries** come from ESPN's public JSON, with no key needed (`espn.py`).
  - Spreads usually appear about a day before tip-off. Until then the game shows "Line not posted yet", and Excitement uses an estimate from Net Ratings instead.
  - The GitHub job runs three times a day (about 6am, 2pm and 5:45pm ET) so spreads and injury news stay fresh.

**Watchability components**
- **Excitement (v1)** is based on how close the game should be: 10 for a pick'em, about 5.7 for a 5-point spread, about 3.3 for 10. Your excitement-index model (total win-probability movement) needs past play-by-play to train, so this simple version stands in until that's connected.
- **Quality** averages each team's percentile across every stat on the Statistics page, then combines the two teams as (average + weaker team) ÷ 2. Good vs good scores highest.
- **Stars**
  - A star is a player with at least **15%** of his team's production on nights he plays, where production = PER × minutes.
  - At 15%, 29 of 30 teams have 1–4 stars and none have 5+. For example, the 76ers get Maxey, Embiid, Brown and LeBron, with Edgecombe just under the line.
  - Players listed as Out count 0, Doubtful 25%, Questionable 50% and Day-To-Day 75%.
  - Run `python scraper/stars.py` to see every team's stars and compare other thresholds.
  - Stars appear as **headshots** from ESPN's team rosters, or NBA.com via the `nba_api` package as a backup if it's installed. A headshot in color with a green ring means available. Grayscale means questionable, day-to-day or doubtful. A blacked-out silhouette with a red ring means out. Hovering a headshot shows the player's name, status and share of team production. Players with no photo show their initials, styled the same way.
  - DARKO would be better, but darko.app has no data URL to fetch.
- **Stakes**: NBA Cup knockout games and Play-In games score 10, and Cup group games score 7. Otherwise, the score rises for teams near the 6th and 10th seed lines, weighted by how late in the season it is.

**Matchups**
- Every card opens with a **team-wide line**: each offense's Off Rtg against the other team's Def Rtg, with league ranks.
- Below that, each offense faces the other defense stat by stat, in every stat family that loaded:
  - **Four Factors**: eFG%, TOV%, FTA rate, OREB% against the matching defensive stat (forcing turnovers is good for a defense; everything else, lower allowed is better).
  - **Shooting**: FG% by zone against the FG% the defense allows in that zone.
  - **Playtypes**: points per 100 possessions (frequency × PPP) scored vs allowed. Play types worth under 3 points per 100 to both sides are skipped.
- Every battle is scored on league **percentiles** (1 = best for that side), so the families compare fairly.
  - A **showdown** needs both sides in the top 40% and ranks by the weaker side.
  - A **mismatch** needs a gap of 40+ percentile points and ranks by the gap, with an "Edge" team.
- Chips above the games pick the view for every card:
  - **Top** (default) mixes all families on pure percentiles, takes at most **2 per family**, and shows only one of eFG% and a zone FG% battle for the same offense, since they tell the same story.
  - **Four Factors / Shooting / Playtypes** show that family's own top 3. The Playtypes view also weights by points at stake, so spot-ups outrank post-ups.
  - A family that didn't load (NBA.com blocked, no cache) simply has no chip.
- Settings live at the top of the matchups section in `build_schedule.py`: `SHOWDOWN_MIN`, `MISMATCH_GAP`, `FAMILY_CAP`, `MIN_PTS100`, `TOP_N`.

## Historic grades
Beyond the normal F to A+ scale, a stat can earn a **historic** grade:

| Grade | Meaning |
|---|---|
| **A+++** | Top 3% of all team-seasons over the last 20 completed seasons (best 18 of 600) |
| **A++** | Top 3% over the last 10 completed seasons (best 9 of 300) |
| **F-** | Bottom 3% over the last 10 completed seasons |
| **F--** | Bottom 3% over the last 20 completed seasons |

- **Era-adjusted.** Every season is compared to *its own* league average, so a +7 Off Rtg gap in 2026-27 is measured against +7 gaps from 2008-09, not against raw 2008-09 numbers.
- **20-game minimum.** Historic grades unlock once a team has played 20 games, so hot or cold starts don't count. The normal scale applies before that.
- A historic grade replaces whatever regular grade the team had, even if it isn't #1 in the league that year.
- A+++ is never easier to earn than A++ (and F-- never easier than F-).
- Hover a column header to see that stat's historic marks. Hover a historic box to see where the team would rank all-time, like "4th best of 300 team-seasons".

**How the data works:** past seasons never change, so `history.py` saves them once to `data/history/`. The nightly run only compares today's numbers to those files and makes **no extra requests**.
- **Once a year (after the Finals):** run `python scraper/history.py` again to add the finished season.
- It only fetches seasons that are missing, so it's safe to re-run anytime. A failed season is simply retried next time.
- Run it on your own computer. NBA.com (shooting history) usually blocks GitHub's servers.
- Until history is on file, the site works normally without historic grades.

Settings (window sizes, the 3%, the 20-game minimum) are at the top of `scraper/history.py`.

## Put it online (free, GitHub Pages)

### One-time setup on your computer (do this first)
GitHub's servers are usually blocked by NBA.com, so the scheduled refresh can't fetch Shooting, Playtypes or player passing data. It falls back to the cache files in `data/`, which only your computer can refresh.
1. `pip install -r requirements.txt`
2. `python scraper/history.py` — one-time backfill for the historic grades (A++/A+++). Takes a while (it is polite to Basketball-Reference).
3. `python scraper/scrape_stats.py` — live stats; also writes the NBA.com caches.
4. `python scraper/build_schedule.py` — this week's games.
5. Open `site/index.html` in a browser and click around.

### Put it on GitHub
1. Make a free GitHub account and **turn on two-factor authentication** (Settings → Password and authentication). Whoever controls the account controls the site.
2. Create a new **public** repository (e.g. `the-clinik`) and upload this whole folder, including `.github/`, `data/` and `site/`. (GitHub Desktop is the easiest way if you don't use git.)
3. Repo **Settings → Pages → Source: "GitHub Actions"**.
4. **Actions** tab → "Update stats, schedule & deploy" → **Run workflow** (Option A). With Option B, run "Deploy site" instead. When it's green, the site is live at `https://<your-username>.github.io/the-clinik/`.
5. After that it refreshes itself at ~6am, 2pm and 5:45pm ET. If a run fails (say a source is down), the last good version stays up and GitHub emails you.

### Keep it fresh
- With **Option A** (GitHub does the scraping): re-run `python scraper/scrape_stats.py` on your computer about **once a week** and push the updated `data/` folder, so the NBA.com tables (Shooting, Playtypes, player passing) don't go stale. Each table shows the date of its data.
- With **Option B** (the spare Mac, below) this happens automatically.

### Option B: if the stats sites block GitHub, run the refresh on a spare Mac
The Mac runs the scrapers at ~6:17am, 2:17pm and 5:47pm and pushes the new data; GitHub's **Deploy site** workflow (`deploy.yml`) publishes it. Because it runs from a home internet connection, NBA.com works too, so Shooting, Playtypes and passing stay fresh with no weekly manual run.

**Set up the Mac (once)**
1. **Keep it awake:** plug it in, leave the lid open (closing it puts a laptop to sleep), and in System Settings → Battery → Options turn on **"Prevent automatic sleeping on power adapter when the display is off."** The screen can turn off. Set the time zone to Eastern (General → Date & Time).
2. **Install tools** in Terminal:
   - Homebrew (copy the one-line installer from https://brew.sh)
   - `brew install python@3.12 gh`
   - `gh auth login` (choose GitHub.com → HTTPS → log in with browser), then `gh auth setup-git`
3. **Get the project** into your home folder (not Desktop or Documents, which macOS blocks for background jobs): `gh repo clone <your-username>/the-clinik ~/the-clinik`
4. **Install the schedule:** `cd ~/the-clinik && zsh mac/install.sh`
5. **Test it now:** `launchctl kickstart gui/$(id -u)/com.numberswithnik.clinik`, wait a few minutes, then check `logs/update-<today>.log` and the green **Deploy site** run in your repo's Actions tab.
6. **Turn off GitHub's own scraping** so the two don't overlap: Actions tab → "Update stats, schedule & deploy" → "…" → **Disable workflow**. (Leave "Deploy site" on.)

**Good to know**
- Missed a time because the Mac was asleep or off? macOS runs it as soon as the Mac wakes up.
- After a restart (e.g. a macOS update), the schedule resumes once you log in to the Mac.
- Logs are kept for 30 days in `logs/`. To stop the schedule: `zsh mac/uninstall.sh`.
- Running `zsh mac/run_update.sh` by hand does a refresh right away.
- Your everyday laptop isn't involved at all.

### Optional: your own address (e.g. theclinik.com)
1. Buy a domain from any registrar (Cloudflare, Porkbun, Namecheap; about $10–15 a year).
2. **Verify the domain on GitHub first** (your profile Settings → Pages → Add a domain). This stops anyone else from claiming it.
3. Repo Settings → Pages → **Custom domain** → enter it → Save.
4. At your registrar, add DNS records: four **A** records for the bare domain pointing to `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`, and a **CNAME** for `www` pointing to `<your-username>.github.io`. Don't use wildcard records.
5. Back in Pages settings, tick **Enforce HTTPS** (can take up to a day to become available).
6. Update the link in your Linktree.

## Where the Shooting numbers come from
The NBA.com pages ([shooting](https://www.nba.com/stats/teams/shooting?DistanceRange=By+Zone), [opponent shooting](https://www.nba.com/stats/teams/opponent-shooting?DistanceRange=By+Zone)) load their table with JavaScript from a JSON endpoint, `stats.nba.com/stats/leaguedashteamshotlocations`. `nba_shooting.py` calls that endpoint directly, once with `MeasureType=Base` (team) and once with `MeasureType=Opponent`. You can see the same request in your browser: open the page, press F12, go to the Network tab and filter for `shotlocations`.

The same applies to **play types** (`data/playtypes_team_cache.csv`, `data/playtypes_player_cache.csv`) and **passing** (`data/passing_cache.csv`). Each one falls back to its cache, and when only cached numbers are available the table shows a note with their date.

**Heads-up:** NBA.com often blocks requests from cloud servers, including GitHub Actions. From your own computer it works. To keep the site from breaking:
- Every successful pull is saved to `data/shooting_cache.csv`.
- If NBA.com can't be reached, the site uses the cache and shows a note with its date.
- If there's no cache yet, the Shooting tab shows a "not loaded yet" message. The other tables still work.

If the daily GitHub job keeps failing on Shooting, run the scraper on your computer and push. The cache will carry the job until your next run.

## Look and feel
- The font is Times New Roman throughout. Times or the device's default serif is used if it isn't installed.
- Every page has a small "The Clinik · by Nikunj Patel" watermark in the bottom-right corner (`.watermark` in `styles.css`).
- To turn on the Schedule page: create `site/schedule.html`, then on the welcome page change the Schedule `<div class="door disabled">` into `<a class="door" href="schedule.html">`. In the Statistics header, swap `<span class="soon">` for a link.

## Notes
- Logos are loaded from NBA.com's public CDN; if one fails, a text badge shows instead.
- FTA Rate is computed from season totals as FTA ÷ FGA (free throw *attempts*). Basketball-Reference's own table shows FT ÷ FGA (makes) instead.
- Basketball-Reference asks scrapers to keep it under 20 requests/minute. This makes one per run.

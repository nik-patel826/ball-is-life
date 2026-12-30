// ---------------------------------------------------------------------------
// The Clinik — Glossary page (glossary.html)
//
// Every stat on the site in one searchable list. Stat entries are built from the
// same data files the tables use (data/team_stats.js, data/player_stats.js), so
// definitions never drift. The ideas that aren't a single column (grades,
// possessions, the trophy, Schedule terms) are written out in CONCEPTS below.
//
// Each entry links to where it lives ("See it" opens that table/level) and to

// ---------------------------------------------------------------------------

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const TEAMS = window.TEAM_STATS || { tables: [] };
const PLAYERS = window.PLAYER_STATS || { tables: [] };

// ---- Hand-written entries -----------------------------------------------------
// where: [label, link]
const CONCEPTS = [
  { cat: "basics", title: "Possession", aka: "per 100 possessions, tempo",
    text: "One trip down the floor. It ends with a shot, a turnover or free throws. Every stat here is per 100 trips (or per trip), never per game, so a fast team doesn't look better just because it gets more trips.",
    where: [["Teams · Level 1 Newbie Ratings", "statistics.html#teams/newbie"]] },
  { cat: "basics", title: "Grades (A+ to F)", aka: "letter grades, percentile",
    text: "Where a team or player ranks against the rest of the league this season, split into 13 steps. The top 8% or so get an A+, the bottom 8% get an F, and C- or better is passing. Every table starts on Grades. Flip to Raw Data if you want the actual numbers." },
  { cat: "basics", title: "Historic grades (A++, A+++, F-, F--)", aka: "all-time, era-adjusted",
    text: "Teams only. A++ or F- means top or bottom 3% of every team in the last 10 seasons, and A+++ or F-- means the same over the last 20. Each season is compared to its own league average, so different eras are fair. They show up after 20 games." },
  { cat: "basics", title: "Gray tiers (Heavy to Minimal)", aka: "how much, how often, volume, usage",
    text: "Some stats are about how much, not how good. How often a team runs a play, how many shots it takes from a spot, how much of the offense a guy handles. Doing more of something doesn't make you better at it, so these get a gray tier instead of a grade: Heavy (top 20%), High, Moderate, Light, Minimal (bottom 20%)." },
  { cat: "basics", title: "Contender trophy", aka: "champion profile, title contender",
    text: "The purple trophy on Newbie Ratings and JV Four Factors means a team looks like past champions (2006-07 to 2025-26). On Newbie Ratings that's top 8 in Net Rating and top 17 on both ends, which every champ in that stretch hit. On JV Four Factors it's top 10 in both Shooting Margin and eFG%, which 19 of 20 champs and 36 of 40 Finals teams hit. It's a pattern from past champs, not a prediction, and it shows up after 20 games. The full study is under How it's built.",
    where: [["Teams · Level 1 Newbie Ratings", "statistics.html#teams/newbie"], ["Teams · Level 3 JV Four Factors", "statistics.html#teams/four_factors"]] },
  { cat: "basics", title: "Quadrants (Q1 to Q4)", aka: "résumé, strength of schedule, quality wins, bad losses",
    text: "Borrowed from college basketball. Every game gets sorted by how hard it was, based on how good the opponent really was that night (minus whoever sat), who your team was missing, and home or road. Q1 games are ones an average team would expect to lose by 6+ per 100 trips. Q4 games are ones it would expect to win by 6+. Q1 and Q2 are graded on wins, Q3 and Q4 on losses. A Q4 loss is a bad loss. The full formula is under How it's built.",
    where: [["Teams · Level 4 Senior Résumé", "statistics.html#teams/quadrants"]] },
  { cat: "basics", title: "Qualified players", aka: "minimums",
    text: "Player tables only count guys with 10+ games and 15+ minutes a game, so a few lucky minutes can't top the list. A play type needs 25+ trips before it shows up for a player." ,
    where: [["Players · Level 1 Box Score", "statistics.html#players/box_score"]] },

  { cat: "schedule", title: "Spread", aka: "point spread, line, favorite",
    text: "How many points the favorite is expected to win by. \"BOS -4.5\" means Boston should win by 4 or 5. It's on Level 1 Games, from ESPN. Books usually post lines a day or two before tip, so games further out say \"Line comes closer to tip.\"",
    where: [["Schedule · Level 1 Games", "schedule.html#games"]] },
  { cat: "schedule", title: "O/U (over/under)", aka: "total",
    text: "How many total points both teams are expected to score. A higher number usually means a faster, higher-scoring game.",
    where: [["Schedule · Level 1 Games", "schedule.html#games"]] },
  { cat: "schedule", title: "Watchability", aka: "0-10 score, must watch",
    text: "How worth watching a game is, out of 10. It mixes Excitement (how close it should be, 25%), Quality (are both teams actually good, half Net Rating and half record, 35%), Stars (who's playing tonight after the injury report, 30%) and Stakes (NBA Cup, Play-In, playoff races, 10%). The score is a rank against every game since 2015-16, so each tier holds about a fifth of games: 8+ Primetime, 6+ Worth it, 4+ Background, 2+ Skip, under 2 Why? A superstar (All-NBA in the last two seasons) playing bumps a game to at least Background, and one on each side bumps it to at least Worth it. Primetime needs two decent teams, so if Quality is under 5 the game tops out at Worth it. What's learned and what's my call is under How it's built.",
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "schedule", title: "Excitement", aka: "win probability, drama, close game, WPA",
    text: "How dramatic a game should be. We went back through every game since 2015-16 and measured how much each team's chance of winning swung back and forth. A blowout barely moves, a back-and-forth finish swings a ton. There's a small bonus for 40-point games, triple-doubles, near quadruple-doubles and 5x5s. Then we figured out which pregame clues predict that best, and the spread does most of the work. The closer the line, the more drama. It keeps learning every night. The full model and how well it tests is under How it's built.",
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "schedule", title: "Stars (Schedule)", aka: "headshots, injury report, rising star, all-star",
    text: "There are three ways onto a team's star list: guys carrying their team (15%+ of its production and above average by Box Plus-Minus), proven stars (an All-Star in the last two seasons or All-NBA in the last three, shown even when hurt so you know he's out), and young guys who are already good (23 or younger, 10%+ of production, above average). Every team gets at least its top producer, and up to four. The ring around each photo is his status: green is playing, yellow is day-to-day or questionable, red is doubtful or out.",
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "schedule", title: "Showdown", aka: "strength vs strength",
    text: "Strength vs strength. One team's offense and the other team's defense are both top 40% in the league at the same thing, like the best three-point shooting team against the best three-point defense.",
    where: [["Schedule · Level 3 Matchups", "schedule.html#matchups"]] },
  { cat: "schedule", title: "Mismatch", aka: "edge",
    text: "One side is way better than the other at something (40+ percentile points apart). The \"Edge\" tag shows who should win that battle.",
    where: [["Schedule · Level 3 Matchups", "schedule.html#matchups"]] },

  // ---- How it's built (methods). Shown in their own color so they read differently from the terms.
  { cat: "methods", title: "How Watchability is calculated", aka: "watchability formula, weights, method, superstar floor, primetime",
    paras: [
      "Every game gets four bars, each 0 to 10:",
      "• Excitement: how dramatic it should be, from the spread (see the next entry). This part is learned.",
      "• Quality: are both teams actually good? Half each team's Net Rating rank, half its record rank.",
      "• Stars: 60% the best star who's playing, 40% how many stars are playing. Each star counts by his chance to play after the injury report.",
      "• Stakes: playoffs, Play-In and NBA Cup knockouts are 10, Cup group games 7, and late-season standings races in between.",
      "What the model learned vs. what I decided: when I let a model pick the weights to predict how dramatic games actually got, it put about 98% on Excitement and almost nothing on Quality or Stakes. A close game is dramatic no matter who's playing. But worth watching isn't only drama. A close game between two lottery teams isn't must-see TV. So the weights are my call: Excitement 25%, Quality 35%, Stars 30%, Stakes 10%. Stars got bumped up because people tune in for players.",
      "Two more rules of mine: one superstar playing (All-NBA in the last two seasons) lifts a game to at least 4 (Background), and one on each side lifts it to at least 6 (Worth it). Primetime needs two decent teams, so if Quality is under 5 the game tops out at 7.9.",
      "The final score is not the weighted average of the bars. It's a rank: the blend gets compared with every game since 2015-16, so a 7.0 means it beats 70% of them. That's why the weighted bars and the score don't match. Hover the score on any game to see its rank. Tiers: 8+ Primetime, 6+ Worth it, 4+ Background, 2+ Skip, under 2 Why?",
    ],
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "methods", title: "How Excitement is calculated (win probability and WPA)", aka: "excitement model, win probability, WPA, win probability added, excitement index, logistic regression, method",
    paras: [
      "Step 1, win probability. A model that gives the home team's chance of winning at any moment from the score margin, the time left and the pregame spread (a logistic regression). It learned from ESPN play-by-play for 2015-16 through 2024-25 and was tested on 2025-26, about 639,000 plays it never saw. It's well calibrated: when it said a team had a 70-80% chance, that team won 73% of the time. Before tip, it picks the winner 69% of the time.",
      "Step 2, how exciting a game actually was. Every play moves the win probability a little. That change is the play's WPA (win probability added). Add up the size of every change, in both directions, and you get the game's excitement. A wire-to-wire blowout barely moves. A back-and-forth finish piles up swings. Big individual nights add a small bonus: 40+ points +0.5, 50+ points +1, a triple-double +0.4, a near quadruple-double or a 5x5 +1 (capped at +1.5).",
      "Step 3, predicting it before tip. The model learned how fast excitement drops as the spread gets bigger. On 1,596 games it never saw, its prediction lined up with real excitement much better than my first hand-set version did (correlation 0.42 vs 0.32). That's a real signal, but a lot of drama is still unpredictable, which is why games surprise us.",
      "It refits after every night of games, so it keeps learning.",
    ],
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "methods", title: "How the Contender trophy is calculated", aka: "contender rules, champion profile, base rate, method",
    paras: [
      "I looked at 20 seasons (2006-07 to 2025-26): 600 team-seasons, 40 Finals teams and 20 champions.",
      "Newbie Ratings rule: top 8 in Net Rating and top 17 in both Off and Def Rating. All 20 champions passed, and 32 of 40 Finals teams. The closest calls were the 2022 Warriors (17th on offense) and the 2023 Nuggets (14th on defense).",
      "JV Four Factors rule: top 10 in Shooting Margin and top 10 in eFG% on offense. 19 of 20 champions and 36 of 40 Finals teams passed.",
      "How to read it: about 7 teams pass each season and only one wins, so a trophy means you look like a champ, not that you'll be one. Historically that's roughly a 1-in-7 shot. Teams without it almost never win the title. It turns on after 20 games because early ranks swing a lot.",
    ],
    where: [["Teams · Level 1 Newbie Ratings", "statistics.html#teams/newbie"], ["Teams · Level 3 JV Four Factors", "statistics.html#teams/four_factors"]] },
  { cat: "methods", title: "How Quadrants are calculated", aka: "quadrant formula, difficulty, strength of schedule, WAA, wins above average, method",
    paras: [
      "Every game gets a Difficulty score: how many points per 100 trips a league-average team would expect to lose by in that exact game. It adds three things.",
      "• The opponent tonight: their full-strength Net Rating, minus the value of their players who sat out.",
      "• Your missing players: the value of your guys who sat out, beyond what's normal for your team. A star out all season is already baked in. A surprise absence counts.",
      "• Home or road: the league's home-court edge this season, added on the road and taken away at home.",
      "A player's value is his Box Plus-Minus (plus 2, never below 0) times his share of minutes, for rotation players (15+ minutes a game).",
      "Then the cutoffs: Q1 is +6 or harder, Q2 is 0 to +6, Q3 is -6 to 0, Q4 is easier than -6. Six points per 100 is roughly where games split into four even quarters.",
      "Wins Above Average (WAA) adds up each game: a win counts as 1 minus the chance an average team would have won it, and a loss subtracts that chance. Beating a great team on the road earns a lot. Losing to a bad team at home costs a lot. This is the site's strength-of-schedule view.",
    ],
    where: [["Teams · Level 4 Senior Résumé", "statistics.html#teams/quadrants"]] },
];

// ---- Stat entries built from the data ------------------------------------------
// Pair tables (two stacked boxes per column) get one entry per column, e.g.
// "Spot-Up" covers both its frequency and its PPP. Team and player versions of
// the same play type are merged into one entry.
const STAT_ENTRIES = new Map();   // shared, so team + player versions of a play type merge
function tableEntries(data, track) {
  const out = STAT_ENTRIES;
  for (const t of data.tables || []) {
    const where = [`${track === "teams" ? "Teams" : "Players"} · Level ${t.level} ${t.label}`, `statistics.html#${track}/${t.key}`];
    const add = (id, entry) => {
      const prev = out.get(id);
      if (prev) { if (!prev.where.some(w => w[0] === where[0])) prev.where.push(where); return; }
      out.set(id, { ...entry, where: [where] });
    };
    if (t.layout === "pairs" || t.metrics.some(m => m.pair)) {
      // One entry per column; use the offense side's boxes to explain it
      const byPair = {};
      t.metrics.forEach(m => { (byPair[m.pair] = byPair[m.pair] || []).push(m); });
      Object.values(byPair).forEach(ms => {
        if (ms[0].side === "def") return;                        // defense columns mirror offense
        const label = ms[0].pair_label;
        const parts = ms.map(m => `<p><b>${esc(partName(t, m))}:</b> ${esc(m.definition || "")}</p>`).join("");
        const defNote = t.metrics.some(m => m.side === "def" && m.pair_label === label)
          ? `<p class="fine">The Defense columns show the same thing for what opponents do against the team (lower is better for points allowed).</p>` : "";
        add(`${t.key.replace("player_", "")}:${label}`, {
          cat: track, title: label, aka: `${t.label} ${ms.map(m => m.label).join(" ")}`,
          html: parts + defNote, formula: ms.map(m => m.formula).filter(Boolean),
          metrics: t.metrics.filter(m => m.pair_label === label).map(m => m.key),
        });
      });
    } else {
      t.metrics.forEach(m => add(`${track}:${m.key}`, {
        cat: track, title: m.label + (m.group && t.key === "four_factors" ? ` (${m.group})` : ""), aka: `${m.plain || ""} ${m.sublabel || ""}`,
        html: `<p>${esc(m.definition || "")}</p>${m.role ? `<p class="fine">Shown as a gray tier, not a grade: it measures how much, not how good.</p>` : ""}`,
        formula: m.formula ? [m.formula] : [], metrics: [m.key],
      }));
    }
  }
}
function partName(t, m) {
  if (m.box_name) return m.box_name;
  if (m.part === "freq") return "Top box · how often";
  if (m.part === "ppp") return "Bottom box · points per possession";
  return m.side === "def" ? "Bottom box · defense" : "Top box · offense";
}

const ENTRIES = [
  ...CONCEPTS.map(c => ({ ...c, html: (c.paras || [c.text]).map(t => `<p>${esc(t)}</p>`).join(""), formula: [], where: c.where || [] })),
  ...(tableEntries(TEAMS, "teams"), tableEntries(PLAYERS, "players"), [...STAT_ENTRIES.values()]),
];
const CATS = [["all", "All"], ["basics", "The basics"], ["methods", "How it's built"], ["teams", "Teams"], ["players", "Players"], ["schedule", "Schedule"]];
const state = { cat: "all", q: "" };

// ---- Drawing --------------------------------------------------------------------
function card(e) {
  const m = e.cat === "methods";
  return `<article class="gterm${m ? " method" : ""}" id="${esc(slug(e))}">
    ${m ? `<span class="gtag">How it's built</span>` : ""}<h3>${esc(e.title)}</h3>
    ${e.html}
    ${e.formula.length ? `<div class="gformula">${e.formula.map(f => `<code>${esc(f)}</code>`).join("")}</div>` : ""}
    <div class="gmeta">
      ${e.where.map(([label, href]) => `<a class="gsee" href="${href}">See it: ${esc(label)} →</a>`).join("")}
    </div>
  </article>`;
}
const slug = e => e.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const norm = s => String(s).toLowerCase().replace(/[^a-z0-9%+]+/g, " ");

function draw() {
  const q = norm(state.q).trim();
  const hits = ENTRIES.filter(e => (state.cat === "all" || e.cat === state.cat) &&
    (!q || q.split(/\s+/).every(w => norm(`${e.title} ${e.aka || ""} ${e.html} ${e.where.map(w => w[0]).join(" ")}`).includes(w))));
  const sections = CATS.filter(([k]) => k !== "all").map(([k, label]) => {
    // Entries whose name matches the search come first
    const list = hits.filter(e => e.cat === k)
      .map((e, i) => [q && norm(e.title).includes(q) ? 0 : 1, i, e]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
    return list.length ? `<section class="gsec"><h2>${label} <small>${list.length}</small></h2>${list.map(card).join("")}</section>` : "";
  }).join("");
  $("gresults").innerHTML = sections || `<p class="empty-card">Nothing matches "${esc(state.q)}". Try a shorter word, like "shoot" or "turnover".</p>`;
  $("gcount").textContent = `${hits.length} of ${ENTRIES.length} terms`;
  document.querySelectorAll("#gcats button").forEach(b => b.classList.toggle("on", b.dataset.cat === state.cat));
}

$("gcats").innerHTML = CATS.map(([k, label]) => `<button type="button" data-cat="${k}">${label}</button>`).join("");
$("gcats").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { state.cat = b.dataset.cat; draw(); } });
$("gsearch").addEventListener("input", e => { state.q = e.target.value; draw(); });
draw();
// Links like glossary.html#how-quadrants-are-calculated jump to that entry and highlight it
if (location.hash) {
  const el = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (el) { el.classList.add("flash"); setTimeout(() => el.scrollIntoView({ block: "start" }), 60); }
}

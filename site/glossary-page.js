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
    text: "The purple trophy on Newbie Ratings and JV Four Factors means a team looks like past champions (2006-07 to 2025-26). On Newbie Ratings that's top 8 in Net Rating and top 17 on both ends, which every champ in that stretch hit. On JV Four Factors it's top 10 in both Shooting Margin and eFG%, which 19 of 20 champs and 36 of 40 Finals teams hit. It's a pattern from past champs, not a prediction, and it shows up after 20 games.",
    where: [["Teams · Level 1 Newbie Ratings", "statistics.html#teams/newbie"], ["Teams · Level 3 JV Four Factors", "statistics.html#teams/four_factors"]] },
  { cat: "basics", title: "Quadrants (Q1 to Q4)", aka: "résumé, strength of schedule, quality wins, bad losses",
    text: "Borrowed from college basketball. Every game gets sorted by how hard it was, based on how good the opponent really was that night (minus whoever sat), who your team was missing, and home or road. Q1 games are ones an average team would expect to lose by 6+ per 100 trips. Q4 games are ones it would expect to win by 6+. Q1 and Q2 are graded on wins, Q3 and Q4 on losses. A Q4 loss is a bad loss.",
    where: [["Teams · Level 4 Senior Résumé", "statistics.html#teams/quadrants"]] },
  { cat: "basics", title: "Qualified players", aka: "minimums",
    text: "Player tables only count guys with 10+ games and 15+ minutes a game, so a few lucky minutes can't top the list. A play type needs 25+ trips before it shows up for a player." ,
    where: [["Players · Level 1 Creators", "statistics.html#players/creators"]] },

  { cat: "schedule", title: "Spread", aka: "point spread, line, favorite",
    text: "How many points the favorite is expected to win by. \"BOS -4.5\" means Boston should win by 4 or 5. It's on Level 1 Games, from ESPN. Books usually post lines a day or two before tip, so games further out say \"Line comes closer to tip.\"",
    where: [["Schedule · Level 1 Games", "schedule.html#games"]] },
  { cat: "schedule", title: "O/U (over/under)", aka: "total",
    text: "How many total points both teams are expected to score. A higher number usually means a faster, higher-scoring game.",
    where: [["Schedule · Level 1 Games", "schedule.html#games"]] },
  { cat: "schedule", title: "Watchability", aka: "0-10 score, must watch",
    text: "How worth watching a game is, out of 10. It mixes Excitement (how close it should be, 25%), Quality (are both teams actually good, half Net Rating and half record, 35%), Stars (who's playing tonight after the injury report, 30%) and Stakes (NBA Cup, Play-In, playoff races, 10%). The score is a rank against every game since 2015-16, so each tier holds about a fifth of games: 8+ Primetime, 6+ Worth it, 4+ Background, 2+ Skip, under 2 Why? A superstar (All-NBA in the last two seasons) playing bumps a game to at least Background, and one on each side bumps it to at least Worth it. Primetime needs two decent teams, so if Quality is under 5 the game tops out at Worth it.",
    where: [["Schedule · Level 2 Watchability", "schedule.html#watch"]] },
  { cat: "schedule", title: "Excitement", aka: "win probability, drama, close game, WPA",
    text: "How dramatic a game should be. We went back through every game since 2015-16 and measured how much each team's chance of winning swung back and forth. A blowout barely moves, a back-and-forth finish swings a ton. There's a small bonus for 40-point games, triple-doubles, near quadruple-doubles and 5x5s. Then we figured out which pregame clues predict that best, and the spread does most of the work. The closer the line, the more drama. It keeps learning every night.",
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
  ...CONCEPTS.map(c => ({ ...c, html: `<p>${esc(c.text)}</p>`, formula: [], where: c.where || [] })),
  ...(tableEntries(TEAMS, "teams"), tableEntries(PLAYERS, "players"), [...STAT_ENTRIES.values()]),
];
const CATS = [["all", "All"], ["basics", "The basics"], ["teams", "Teams"], ["players", "Players"], ["schedule", "Schedule"]];
const state = { cat: "all", q: "" };

// ---- Drawing --------------------------------------------------------------------
function card(e) {
  return `<article class="gterm" id="${esc(slug(e))}">
    <h3>${esc(e.title)}</h3>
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

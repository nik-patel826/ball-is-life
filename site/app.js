// ---------------------------------------------------------------------------
// The Clinik — Statistics page
//
// All the math (percentiles, grades, colors) already happened in Python.
// This file only:
//   1. Switches between the Teams and Players tracks, each with its own levels
//   2. Draws the chosen table from window.TEAM_STATS or window.PLAYER_STATS
//   3. Switches each cell between Raw Data and its Grade (colors never change)
//   4. Sorts when you click a column header
//   5. Shows hover cards: stat definitions, team/player summaries, cell details
//
// Table layouts:
//   normal  one colored box per stat
//   pairs   one column per stat with two stacked boxes: offense on top,
//           defense on the bottom (Playtypes, Impact)
// ---------------------------------------------------------------------------

const DATA = { teams: window.TEAM_STATS, players: window.PLAYER_STATS };

// "State" = everything the user can change. Every redraw reads from here.
const state = {
  track: "teams",                     // "teams" or "players"
  table: DATA.teams.tables[0].key,    // which table is showing
  mode: "grade",                      // "grade" (default, friendlier) or "raw"
  sortKey: DATA.teams.tables[0].default_sort,
  sortDesc: true,                     // true = best first (or A→Z for names)
  teamFilter: "",                     // Players only: show one team
  search: "",                         // Players only: name search
};

const $ = id => document.getElementById(id);
const D = () => DATA[state.track];
const currentTable = () => D().tables.find(t => t.key === state.table);
const isPlayers = () => state.track === "players";
const rowsOf = d => d.rows || d.teams || [];

// Escape text before putting it inside HTML (good habit for scraped data)
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Times in the visitor's own time zone: "8:00 PM EST" in New York, "5:00 PM PST" in LA.
// Falls back to the Eastern text from the data if the browser can't read the time.
// "2026-12-30 14:50 UTC" -> "Dec 30, 9:50 AM EST"
function localStamp(s) {
  try {
    const m = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) UTC$/.exec(s || "");
    if (!m) return s || "";
    const d = new Date(`${m[1]}T${m[2]}:00Z`);
    return d.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" });
  } catch (e) { return s || ""; }
}

// ---- Static bits: meta line, legend ---------------------------------------
const T = DATA.teams;
function drawMeta() {
  const d = D();
  $("meta").textContent = isPlayers()
    ? `${d.season} season · updated ${localStamp(d.updated)}${d.qualifier ? ` · players with ${d.qualifier}` : ""}`
    : `${d.season} season · updated ${localStamp(d.updated)}`;
}

function drawSource(table) {
  if (isPlayers() || table.source !== "Basketball-Reference") { $("source").textContent = `Source: ${table.source}`; return; }
  $("source").innerHTML = T.source.startsWith("http")
    ? `Source: <a href="${esc(T.source)}" target="_blank" rel="noopener">Basketball-Reference</a>`
    : `Source: ${esc(T.source)}`;
}

// A coloured outline marks the rarest tiers (A+++ and F--)
const ring = c => c ? `;box-shadow:inset 0 0 0 2px ${c}` : "";
const H = T.historic;

$("legend").innerHTML = T.grade_scale
  .map(g => {
    const tip = g.historic
      ? `${g.grade}: ${g.about} (era-adjusted, teams only). Unlocks after ${H.min_games} games.`
      : `${g.grade}: ${g.pct_from}th–${g.pct_to}th percentile this season`;
    return `<span class="${g.historic ? "hist" : ""}" style="background:${g.color};color:${g.text}${ring(g.ring)}"
                  data-tip="${esc(tip)}">${g.grade}</span>`;
  })
  .join("");

function drawHint() {
  $("hint").textContent = isPlayers()
    ? "Every grade compares a guy to the other rotation players this season. Top 8% or so gets an A+, bottom 8% gets an F. " +
      "Ball Flow, USG%, AST% and how often he runs a play aren't graded. They're gray (Heavy down to Minimal) because " +
      "having the ball more doesn't automatically make you better. " +
      HOW.help("player")
    : "Every grade shows where a team ranks against the rest of the league this season. Top 8% or so gets an A+, bottom 8% gets an F. " +
      `The grades on the ends are historic. A++ or F- means top or bottom 3% of the last ${H.short_window} seasons, and ` +
      `A+++ or F-- means top or bottom 3% of the last ${H.long_window} (they show up after ${H.min_games} games). ` +
      `Gray boxes (Heavy down to Minimal) are about how often, not how good. ` +
      HOW.help("team");
}

// Instruction words that match the device: "Hover/click" with a mouse, "Tap" on phones (tips.js sets TOUCH)
const HOW = window.TOUCH
  ? { hover: "Tap", click: "tap",
      help: who => `Tap a ${who} for a quick summary. Tap a column name to sort by it and see what it means.` }
  : { hover: "Hover", click: "click",
      help: who => `Hover a ${who} for a quick summary, hover a column name for its definition, and click a column to sort.` };

// On phones the tab row scrolls sideways: keep the current tab in view
function showActiveTab(row) {
  const on = row.querySelector(".on");
  if (on && row.scrollWidth > row.clientWidth) row.scrollLeft = on.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
}

const ordinal = n => n + (["th", "st", "nd", "rd"][(n % 100 - 20) % 10] || ["th", "st", "nd", "rd"][n % 100] || "th");

function drawTabs() {
  $("table-tabs").innerHTML = D().tables
    .map(t => `<button type="button" role="tab" data-table="${t.key}">` +
              `${t.level ? `<span class="lvl">${t.level}</span>` : ""}${esc(t.label)}</button>`)
    .join("");
}

// Players: team filter dropdown
$("team-filter").innerHTML = `<option value="">All teams</option>` +
  [...T.teams].sort((a, b) => a.team.localeCompare(b.team))
    .map(t => `<option value="${esc(t.team)}">${esc(t.team)}</option>`).join("");

// ---- Columns ----------------------------------------------------------------
// For "pairs" tables, metrics come in offense/defense twins that share one column.
function columns(table) {
  if (table.layout !== "pairs") return table.metrics.map(m => ({ key: m.key, label: m.label, sublabel: m.sublabel, metrics: [m] }));
  const cols = [];
  table.metrics.forEach(m => {
    const c = cols.find(x => x.pair === m.pair);
    if (c) c.metrics.push(m);
    else cols.push({ pair: m.pair, key: m.key, label: m.pair_label || m.label, metrics: [m] });
  });
  return cols;
}

// ---- Table header -------------------------------------------------------------
function drawHeader() {
  const table = currentTable();
  const cols = columns(table);
  const hasGroups = table.metrics.some(m => m.group);

  // For two-box columns the arrow says which box is sorted: PPP / Freq, or O / D
  const arrow = col => {
    const m = col.metrics.find(x => x.key === state.sortKey);
    if (!m) return "";
    const which = col.metrics.length < 2 ? "" : m.part_tag ? m.part_tag + " " : m.part === "freq" ? "Freq " : m.part === "ppp" ? "PPP " : m.side === "def" ? "D" : "O";
    return `<span class="arrow">${which}${state.sortDesc ? "▼" : "▲"}</span>`;
  };
  const th = (col, extra = "") => {
    const sorted = col.metrics.some(m => m.key === state.sortKey);
    const pairHint = "";
    return `<th data-key="${col.key}" data-col="${col.pair || col.key}" class="${sorted ? "sorted" : ""}" tabindex="0" ${extra}>` +
      `${esc(col.label).replace(/\(([^)]*)\)/, '<span class="nw">($1)</span>')}${arrow(col)}${col.sublabel ? `<small class="sublabel">${esc(col.sublabel)}</small>` : ""}${pairHint}</th>`;
  };

  // Optional top row: "Offense" / "Defense" spanning their columns
  let groupRow = "";
  if (hasGroups) {
    const spans = [];
    cols.forEach(c => {
      const g = c.metrics[0].group;
      const last = spans[spans.length - 1];
      if (last && last.name === g) last.n++;
      else spans.push({ name: g, n: 1 });
    });
    groupRow = `<tr class="group-row"><th></th>${spans
      .map(s => `<th colspan="${s.n}" class="group">${esc(s.name || "")}</th>`).join("")}</tr>`;
  }

  const first = th({ key: "team", label: isPlayers() ? "Player" : "Team (W-L)", metrics: [{ key: "team" }],
                     sublabel: table.pair_hint || "" }, `data-metric="team"`);
  const statThs = cols.map(c => th(c, `data-metric="${c.metrics[0].key}"`)).join("");
  $("table-head").innerHTML = `${groupRow}<tr>${first}${statThs}</tr>`;
  const phl = $("pair-hint-line");   // phones show this note above the table instead of in the narrow first header
  if (phl) { phl.textContent = table.pair_hint || ""; phl.hidden = !table.pair_hint; }
}

// ---- Table body -------------------------------------------------------------
function filteredRows() {
  let rows = rowsOf(D());
  if (isPlayers()) {
    if (state.teamFilter) rows = rows.filter(r => r.player_team === state.teamFilter);
    if (state.search) {
      // Accent-blind: "jokic" finds "Jokić", "sengun" finds "Şengün"
      const plain = x => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
      const q = plain(state.search);
      rows = rows.filter(r => plain(r.team).includes(q));
    }
  }
  return rows;
}

function sortedRows() {
  const rows = [...filteredRows()];
  const key = state.sortKey;
  rows.sort((a, b) => {
    if (!currentTable().available && key !== "team") return 0;
    if (key === "team") {
      if (isPlayers()) {                                              // players: A→Z by name
        const diff = b.team.localeCompare(a.team);
        return state.sortDesc ? -diff : diff;
      }
      // teams: by record (win %), best first; more wins breaks ties (friends' feedback, 12/27)
      const wp = t => t.w / Math.max(t.w + t.l, 1);
      const diff = (wp(a) - wp(b)) || (a.w - b.w);
      return state.sortDesc ? -diff : diff;
    }
    const pa = a.stats[key]?.percentile, pb = b.stats[key]?.percentile;
    if (pa == null && pb == null) return 0;                           // ungraded cells always sink
    if (pa == null) return 1;
    if (pb == null) return -1;
    const diff = pa - pb;                                             // best first
    return state.sortDesc ? -diff : diff;
  });
  return rows;
}

// Small trophy for the contender badge (purple, see .contender in styles.css)
const TROPHY = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10v3a5 5 0 0 1-10 0V4z"/><path d="M7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3"/><path d="M12 12v4M8.5 20h7M10 16h4v4h-4z"/></svg>`;
// Tables that show the contender badge + hover checklist (Newbie and Four Factors)
const isContenderTable = () => !isPlayers() && ["newbie", "four_factors"].includes(state.table);

// "How it's built" entries in the glossary, linked from the table intro
const METHOD_LINKS = {
  newbie: ["How the Contender trophy works", "how-the-contender-trophy-is-calculated"],
  four_factors: ["How the Contender trophy works", "how-the-contender-trophy-is-calculated"],
  quadrants: ["How Quadrants are calculated", "how-quadrants-are-calculated"],
};

// Wide two-box team tables show the city on top and the nickname underneath, so every row looks the same
function teamNameHtml(t) {
  const isPairs = (D().tables.find(x => x.key === state.table) || {}).layout === "pairs";
  if (isPlayers() || !isPairs) return esc(t.team);
  const nick = /Trail Blazers$/.test(t.team) ? "Trail Blazers" : t.team.split(" ").pop();
  const city = t.team.slice(0, t.team.length - nick.length).trim();
  return `<span class="city">${esc(city)}</span><span class="nick">${esc(nick)}</span>`;
}

function nameCell(t, rank) {
  // Abbreviation badge shows until the logo / headshot loads (or forever, if it can't).
  const img = t.logo
    ? `<img src="${esc(t.logo)}" alt="" width="28" height="28" onload="this.classList.add('loaded')" onerror="this.remove()">`
    : "";
  // Hovering shows a plain-English summary for the table on screen
  const summary = (t.summary || {})[state.table];
  const head = isPlayers() ? `${t.team} (${t.meta})` : `${t.team} (${t.w}-${t.l})`;
  let tip = summary ? `${head}\n${summary}` : "";
  // Contender trophy + checklist: each table has its own rule (scraper/contenders.py)
  const cf = isContenderTable() ? (t.contender || {})[state.table] : null;
  if (cf) tip += `\n\n${cf.text}`;
  const rule = (D().contender_rules || {})[state.table] || "";
  const badge = cf?.badge
    ? `<span class="contender" data-tip="${esc(`Contender: looks like past champions.\n${rule}`)}">${TROPHY}</span>` : "";
  const after = isPlayers() ? `<span class="record">${esc(t.meta)}</span>` : `<span class="record">(${t.w}-${t.l})</span>`;
  return `<td><div class="team-cell"${tip ? ` data-tip="${esc(tip)}"` : ""}>
            <span class="rank">${rank}</span>
            <span class="logo${isPlayers() ? " face" : ""}">${img}<span class="badge">${esc(t.abbr)}</span>${cf?.badge ? `<span class="trophy-mini">${TROPHY}</span>` : ""}</span>
            <span class="team-name">${teamNameHtml(t)}</span>${badge}
            ${after}
          </div></td>`;
}

function statBox(t, m) {
  const s = t.stats[m.key];
  if (!s) {
    // Too small a sample to grade: say so in the box instead of a bare dash
    const fewTrips = /playtypes/.test(state.table) && m.part === "ppp";
    const fewShots = m.key === "bs_3p_pct" || m.key === "bs_ft_pct";
    const why = fewTrips ? (isPlayers() ? "Not enough possessions to grade yet (needs 25+)" : "Not enough possessions to grade yet (needs about 8 games' worth of this play type)")
      : fewShots ? "Not enough attempts to grade (needs 2+ per 100 possessions)" : "No data";
    return `<span class="stat empty-stat${fewTrips || fewShots ? " too-few" : ""}" data-tip="${esc(`${t.team} · ${m.label}\n${why}`)}">${fewTrips || fewShots ? "Too few" : "–"}</span>`;
  }
  // The color always comes from the grade, so it never changes with the toggle.
  const shown = state.mode === "raw" ? s.display : s.grade;
  const sub = s.sub ? `<small>${esc(s.sub)}</small>` : "";
  const subTip = s.sub ? ` (${s.sub} ${m.sub_label || ""})` : "";
  const who = isPlayers() ? "qualified players" : "the league";
  const side = m.side ? (m.side === "def" ? "Defense · " : "Offense · ") : (m.group ? m.group + " · " : "");
  let tip = s.role_tier
    ? `${t.team} · ${side}${m.label}\n${s.display} · ${s.grade} (${ordinal(Math.round(s.percentile))} percentile among ${who})\n(Shows how much, not how good: more isn't automatically better.)`
    : `${t.team} · ${side}${m.label}\n${s.display}${subTip} · grade ${s.grade} · better than ${s.percentile}% of ${who}`;
  if (s.historic) {
    const h = s.historic;
    const gap = (h.adj > 0 ? "+" : "") + h.adj.toFixed(Math.abs(h.adj) < 1 ? 3 : 1);
    tip += `\nHistoric: ${ordinal(h.rank)} ${h.side} of ${h.of} team-seasons, ${h.span} (${gap} vs league average)`;
  }
  return `<span class="stat${sub ? " has-sub" : ""}${s.historic ? " historic" : ""}"
            style="background:${s.color};color:${s.text}${ring(s.ring)}" data-tip="${esc(tip)}">${esc(shown)}${sub}</span>`;
}

function statCell(t, col) {
  if (col.metrics.length === 1) return `<td>${statBox(t, col.metrics[0])}</td>`;
  // Pairs: offense on top, defense below
  return `<td class="pair-cell"><div class="pair">${col.metrics.map(m => statBox(t, m)).join("")}</div></td>`;
}

function drawBody() {
  const table = currentTable();
  const cols = columns(table);
  if (!table.available) {
    // No data yet (e.g. the source couldn't be reached and nothing is cached)
    $("table-body").innerHTML = `<tr><td colspan="${cols.length + 1}" class="empty">
      ${esc(table.label)} is taking a quick break. It'll be back with the next daily update.</td></tr>`;
    return;
  }
  const rows = sortedRows();
  if (isPlayers()) {
    const total = D().rows.length;
    $("player-count").textContent = rows.length === total ? `Showing all ${total} players` : `Showing ${rows.length} of ${total} players`;
  }
  if (!rows.length) {
    $("table-body").innerHTML = `<tr><td colspan="${cols.length + 1}" class="empty">No players match that filter.</td></tr>`;
    return;
  }
  $("table-body").innerHTML = rows
    .map((t, i) => `<tr${isMine(t) ? ` class="mine" id="${i === rows.findIndex(isMine) ? "my-row" : ""}"` : ""}>` +
                   `${nameCell(t, i + 1)}${cols.map(c => statCell(t, c)).join("")}</tr>`)
    .join("");
  $("my-find").hidden = !rows.some(isMine);
  $("my-find").textContent = isPlayers() ? "Find my players ↓" : "Find in table ↓";
}

// ---- My team (myteam.js): highlight its row, or its players' rows ------------
function isMine(t) {
  if (!MyTeam.get()) return false;
  return isPlayers() ? (MyTeam.is(t.player_team) || t.abbr === MyTeam.abbr()) : MyTeam.is(t.team);
}
MyTeam.mount($("my-team"));
window.addEventListener("myteamchange", () => drawBody());
$("my-find").addEventListener("click", () => {
  const row = $("my-row");
  if (!row) return;
  row.scrollIntoView({ behavior: "smooth", block: "center" });
  row.classList.remove("flash"); void row.offsetWidth; row.classList.add("flash");
});

function render() {
  const table = currentTable();
  // Top-right player: dribbling at Level 1, dunking at the track's top level
  const levels = D().tables;
  levelFigure($("level-figure"), levels.indexOf(table) + 1, levels.length);
  drawMeta();
  drawHint();
  $("blurb").textContent = table.blurb;
  const ml = isPlayers() ? null : METHOD_LINKS[table.key];
  if (ml) $("blurb").insertAdjacentHTML("beforeend", ` <a class="method-link" href="glossary.html#${ml[1]}">${ml[0]} →</a>`);
  $("note").textContent = table.note || "";
  $("note").hidden = !table.note;
  $("player-filters").hidden = !isPlayers();
  $("legend").classList.toggle("no-hist", isPlayers());     // historic grades are teams-only
  // Show only the guide written for this table (see the <details> blocks in statistics.html)
  document.querySelectorAll(".explainer").forEach(d => { d.hidden = d.dataset.table !== state.table; });
  drawSource(table);
  document.querySelectorAll("#track-toggle button").forEach(b => b.classList.toggle("on", b.dataset.track === state.track));
  document.querySelectorAll("#table-tabs button").forEach(b => {
    const on = b.dataset.table === state.table;
    b.classList.toggle("on", on);
    b.setAttribute("aria-selected", on);
  });
  showActiveTab($("table-tabs"));
  $("stats-table").className = `table-${table.key}${table.layout === "pairs" ? " layout-pairs" : ""}${isPlayers() ? " players" : ""}`;
  drawHeader();
  drawBody();
  drawNext(table);
  drawSwipeHint();
}

// "Next level" pointer under the table, nudging readers through the levels
function drawNext(table) {
  const tables = D().tables;
  const i = tables.indexOf(table);
  const next = tables[i + 1];
  if (!table.next || !next) { $("next-level").hidden = true; return; }
  $("next-level").hidden = false;
  $("next-level").innerHTML = `<p>${esc(table.next)}</p>
    <button type="button" data-table="${next.key}">Level ${next.level}: ${esc(next.label)} →</button>`;
}

function switchTable(key) {
  state.table = key;
  state.sortKey = currentTable().default_sort;
  state.sortDesc = true;
  render();
}

function switchTrack(track) {
  if (track === state.track) return;
  state.track = track;
  drawTabs();
  switchTable(D().tables[0].key);
}

// ---- Interactions -------------------------------------------------------------
$("track-toggle").addEventListener("click", e => {
  const btn = e.target.closest("button");
  if (btn) switchTrack(btn.dataset.track);
});

$("next-level").addEventListener("click", e => {
  const btn = e.target.closest("button");
  if (!btn) return;
  switchTable(btn.dataset.table);
  $("table-tabs").scrollIntoView({ behavior: "smooth", block: "start" });
});

$("table-tabs").addEventListener("click", e => {
  const btn = e.target.closest("button");
  if (!btn || btn.dataset.table === state.table) return;
  switchTable(btn.dataset.table);
});

// Raw Data / Grades
$("mode-toggle").addEventListener("click", e => {
  const btn = e.target.closest("button");
  if (!btn) return;
  state.mode = btn.dataset.mode;
  document.querySelectorAll("#mode-toggle button").forEach(b => b.classList.toggle("on", b === btn));
  drawBody();
});

// Players: team filter + search
$("team-filter").addEventListener("change", e => { state.teamFilter = e.target.value; drawBody(); });
$("player-search").addEventListener("input", e => { state.search = e.target.value.trim(); drawBody(); });

// Click (or Enter) a header to sort.
// Single columns: click again to reverse. Pair columns: offense -> defense -> offense...
function sortBy(th) {
  const key = th.dataset.key;
  if (!key) return;
  const col = columns(currentTable()).find(c => (c.pair || c.key) === th.dataset.col);
  if (col && col.metrics.length > 1) {
    const i = col.metrics.findIndex(m => m.key === state.sortKey);
    // First click on a new column sorts by its graded box; later clicks cycle through the boxes
    const first = Math.max(0, col.metrics.findIndex(m => !m.role));
    state.sortKey = col.metrics[i === -1 ? first : (i + 1) % col.metrics.length].key;
    state.sortDesc = true;
  } else if (key === state.sortKey) state.sortDesc = !state.sortDesc;
  else { state.sortKey = key; state.sortDesc = true; }
  render();
}
$("table-head").addEventListener("click", e => { const th = e.target.closest("th[data-key]"); if (th) sortBy(th); });
$("table-head").addEventListener("keydown", e => {
  const th = e.target.closest("th[data-key]");
  if (th && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); sortBy(th); }
});

// ---- Tooltip -------------------------------------------------------------------
// Headers get a definition card; stat boxes and legend chips get a one-liner.

function oneMetricTip(m) {
  const dir = m.role ? "Not graded: Heavy · High · Moderate · Light · Minimal" : m.higher_better ? "Higher is better" : "Lower is better";
  const formula = m.formula ? `<code>${esc(m.formula)}</code>` : "";
  let marks = "";
  if (m.historic_marks) {
    const good = m.higher_better ? "≥" : "≤", bad = m.higher_better ? "≤" : "≥";
    const hm = m.historic_marks;
    // When the best (or worst) seasons of the last 20 all came in the last 10, the two marks are the
    // same number: anyone that good is both, so we show it once and say why.
    const top = hm["A+++"] === hm["A++"]
      ? `<b>A+++</b> ${good} ${esc(hm["A+++"])} <i>(same as A++: the best seasons of the last 20 all came in the last 10)</i>`
      : `<b>A+++</b> ${good} ${esc(hm["A+++"])} · <b>A++</b> ${good} ${esc(hm["A++"])}`;
    const bottom = hm["F--"] === hm["F-"]
      ? `<b>F--</b> ${bad} ${esc(hm["F--"])} <i>(same as F-: the worst seasons of the last 20 all came in the last 10)</i>`
      : `<b>F-</b> ${bad} ${esc(hm["F-"])} · <b>F--</b> ${bad} ${esc(hm["F--"])}`;
    marks = `<div class="marks"><span>Historic marks (vs league avg)</span>${top}<br>${bottom}</div>`;
  }
  return `<p>${esc(m.definition)}</p>${formula}<span class="dir ${m.higher_better ? "up" : "down"}">${dir}</span>${marks}`;
}

function metricTip(key) {
  if (key === "team") {
    return isPlayers()
      ? `<strong>Player</strong><p>Name, team and minutes per game. ${HOW.click[0].toUpperCase() + HOW.click.slice(1)} to sort A–Z. ${HOW.hover} a player for a quick summary.</p>`
      : `<strong>Team (W-L)</strong><p>Team and its record. ${HOW.click[0].toUpperCase() + HOW.click.slice(1)} to sort by record.</p>`;
  }
  const table = currentTable();
  const col = columns(table).find(c => c.metrics.some(m => m.key === key));
  let body;
  if (col.metrics.length > 1) {
    const boxName = m => m.box_name ? m.box_name : m.part === "freq" ? "Top box · how often" : m.part === "ppp" ? "Bottom box · points per possession"
                       : m.side === "def" ? "Bottom box · defense" : "Top box · offense";
    body = col.metrics.map((m, i) => `<div class="pair-def"><b>${boxName(m)}</b>${oneMetricTip(i > 0 && m.short ? { ...m, definition: m.short, formula: "" } : m)}</div>`).join("") +
           `<p class="small-note">Click to sort; click again to switch to the other box.</p>`;
  } else {
    body = oneMetricTip(col.metrics[0]);
  }
  const m0 = col.metrics[0];
  const title = col.metrics.length > 1 ? col.label : `${m0.group ? m0.group + " · " : ""}${m0.label}`;
  return `<strong>${esc(title)}</strong>${body}`;
}

// Explanation boxes are handled by tips.js (hover on desktop, tap on phones).
// Column headers get the rich definition box; everything else uses its data-tip text.
window.TIP_RENDER = t => (t.dataset.metric ? metricTip(t.dataset.metric) : null);

// "More stats →": a fade on the right edge plus a button, shown while columns are hidden off
// to the right; tapping it slides the table over. (The old text hint was easy to miss on phones.)
function drawSwipeHint() {
  const w = $("stats-table").parentElement;
  const more = w.scrollWidth > w.clientWidth + 2;
  const atEnd = w.scrollLeft + w.clientWidth >= w.scrollWidth - 4;
  $("swipe-hint").hidden = !more;
  $("more-cols").hidden = !more || atEnd;
  $("table-shell").classList.toggle("has-more", more && !atEnd);
}
window.addEventListener("resize", drawSwipeHint);
document.querySelector(".table-wrap").addEventListener("scroll", drawSwipeHint, { passive: true });
$("more-cols").addEventListener("click", () => {
  const w = document.querySelector(".table-wrap");
  w.scrollBy({ left: Math.max(160, w.clientWidth * 0.6), behavior: "smooth" });
});

// Explainer folds: open on desktop, folded on phones
function setFolds() {
  const wide = window.matchMedia("(min-width: 641px)").matches;
  document.querySelectorAll("details.fold").forEach(d => { if (wide) d.open = true; });
}
setFolds();

// Deep links (used by the glossary page): statistics.html#teams/four_factors, #players/creators
function applyHash() {
  const [track, table] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (!["teams", "players"].includes(track)) return false;
  state.track = track;
  const t = D().tables.find(x => x.key === table) || D().tables[0];
  state.table = t.key; state.sortKey = t.default_sort; state.sortDesc = true;
  return true;
}
window.addEventListener("hashchange", () => { if (applyHash()) { drawTabs(); render(); } });

applyHash();
drawTabs();
render();

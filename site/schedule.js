// ---------------------------------------------------------------------------
// The Clinik — Schedule page
//
// Everything is computed in Python (scraper/build_schedule.py). This file:
//   1. Picks the date to show: today (Eastern) if there are games, else the
//      next day that has games. The date strip covers today + 7 days.
//   2. Draws the games for the chosen level:
//        Level 1  Games         time, matchup, spread, total
//        Level 2  Watchability  0-100 score and its four parts
//        Level 3  Matchups      team-wide headline + showdowns/mismatches by stat family
// ---------------------------------------------------------------------------

const S = window.SCHEDULE || { available: false, games: [] };
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const LEVELS = [
  { key: "games", level: 1, label: "Games",
    blurb: "Every game for the day, with tip-off time (Eastern) and the betting spread: how many points the favorite is expected to win by.",
    next: "Which of these is actually worth watching? Watchability scores every game from 0 to 10." },
  { key: "watch", level: 2, label: "Watchability",
    blurb: "A 0–10 score for how worth watching each game is: 25% Excitement (how dramatic it should be), 35% Quality (are both teams good, by Net Rating and record?), 30% Stars (who's playing tonight) and 10% Stakes (standings or NBA Cup). The score is a rank: 8+ beats 80% of games since 2015-16. Primetime 8+, Worth it 6+, Background 4+, Skip 2+, and under 2: Why? A superstar playing lifts a game to at least Background (one on each side: Worth it). Primetime needs both teams to be decent.",
    next: "Want to know where each game will be won or lost? Matchups lines up each offense against the other team's defense." },
  { key: "matchups", level: 3, label: "Matchups",
    blurb: "Each offense against the other team's defense, stat by stat. A showdown is strength against strength. A mismatch is where one side should win the battle easily. Colors show how each number ranks in the league. Pick a stat family below, or see the top battles from all of them.",
    next: "" },
];

// Today's date in Eastern time, as YYYY-MM-DD
const todayET = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date());
const addDays = (iso, n) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const dates = Array.from({ length: 8 }, (_, i) => addDays(todayET, i));
const gamesOn = iso => S.games.filter(g => g.date === iso);

const state = {
  level: ["games", "watch", "matchups"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "games",   // deep links from the glossary
  date: dates.find(d => gamesOn(d).length) || dates[0],   // today, or the next day with games
  mview: "top",                                            // Level 3 view: top / four_factors / shooting / playtypes
};

// ---- Header bits ------------------------------------------------------------
$("meta").textContent = S.available
  ? `Today + the next 7 days · updated ${S.updated}`
  : "Schedule data isn't loaded yet.";

$("level-tabs").innerHTML = LEVELS
  .map(l => `<button type="button" role="tab" data-level="${l.key}"><span class="lvl">${l.level}</span>${l.label}</button>`)
  .join("");

function drawDates() {
  $("dates").innerHTML = dates.map(d => {
    const n = gamesOn(d).length;
    const dt = new Date(d + "T12:00:00Z");
    const top = d === todayET ? "Today" : dt.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
    const bottom = dt.toLocaleDateString("en-US", { month: "numeric", day: "numeric", timeZone: "UTC" });
    const mine = gamesOn(d).some(isMineGame);   // ★ marks days my team plays
    return `<button type="button" data-date="${d}" class="${d === state.date ? "on" : ""}${mine ? " has-mine" : ""}" ${n ? "" : "disabled"}
              title="${n ? `${n} game${n > 1 ? "s" : ""}${mine ? ", including your team" : ""}` : "No games"}">
              <b>${top}${mine ? ' <span class="star" aria-hidden="true">★</span>' : ""}</b><span>${bottom}</span><small>${n ? `${n} game${n > 1 ? "s" : ""}` : "—"}</small></button>`;
  }).join("");
}

// ---- My team (myteam.js) --------------------------------------------------------
const isMineGame = g => MyTeam.is(g.home.team) || MyTeam.is(g.away.team);
// "Next game" line beside the picker
function drawMyNext() {
  const el = $("my-next");
  const g = MyTeam.get() && dates.flatMap(gamesOn).find(isMineGame);
  el.hidden = !MyTeam.get();
  if (!MyTeam.get()) return;
  if (!g) { el.textContent = "No games in the next 7 days."; return; }
  const home = MyTeam.is(g.home.team), opp = home ? g.away : g.home;
  const day = g.date === todayET ? "Today" : new Date(g.date + "T12:00:00Z").toLocaleDateString("en-US", { weekday: "short", month: "numeric", day: "numeric", timeZone: "UTC" });
  el.innerHTML = `Next: <button type="button" data-goto="${g.date}">${esc(day)} ${home ? "vs" : "@"} ${esc(opp.abbr)}${g.time ? ` · ${esc(g.time)}` : ""}</button>`;
}

// ---- Shared pieces ------------------------------------------------------------
const logo = t => `<span class="logo"><img src="${esc(t.logo)}" alt="" onload="this.classList.add('loaded')" onerror="this.remove()"><span class="badge">${esc(t.abbr)}</span></span>`;
const tags = g => [
  g.notes ? `<span class="tag cup">${esc(g.notes)}</span>` : "",
  g.neutral ? `<span class="tag">Neutral site</span>` : "",
].join("");

const LABEL_COLORS = { "Primetime": ["#1e6fd9", "#fff"], "Worth it": ["#43a047", "#fff"], "Background": ["#fdd835", "#111"],
                       "Skip": ["#fb8c00", "#111"], "Why?": ["#b71c1c", "#fff"] };

// Scoreboard-style header shared by every level: away on top, home below, spread on the right.
// Level 2 adds the watchability score on the left.
function cardHead(g, withScore) {
  const team = (t, home) => `<div class="trow">${home ? `<span class="at">@</span>` : `<span class="at"></span>`}${logo(t)}
      <span class="nm">${esc(t.team)}</span><span class="abbr">${esc(t.abbr)}</span><span class="rec">${t.w}-${t.l}</span></div>`;
  const line = g.spread
    ? `<b>${esc(g.spread)}</b>${g.total ? `<small>O/U ${esc(g.total)}</small>` : ""}`
    : `<span class="muted noline">Line not<br>posted yet</span>`;
  let score = "";
  if (withScore) {
    const [bg, fg] = LABEL_COLORS[g.watch.label];
    score = `<div class="score" style="background:${bg};color:${fg}"><b>${g.watch.score.toFixed(1)}</b><span>${g.watch.label}</span></div>`;
  }
  return `<header class="ghead">${score}
      <div class="mu">${team(g.away, false)}${team(g.home, true)}</div>
      <div class="line">${line}</div>
    </header>
    <div class="gmeta"><span class="time">${esc(g.state === "pre" ? g.time : g.status || g.time)}</span>${tags(g)}</div>`;
}

// ---- Level 1: Games -------------------------------------------------------------
const gameCard = g => `<article class="game">${cardHead(g, false)}</article>`;

// ---- Level 2: Watchability --------------------------------------------------------
const COMP_INFO = {
  excitement: ["Excitement", "How dramatic the game should be, out of 10. Learned from 13,000+ past games: how often a game with this spread turned into a back-and-forth finish or a big individual night. Relearns every night."],
  quality: ["Quality", "How good both teams are: half Net Rating, half win-loss record, each ranked against the league. Good vs good scores highest."],
  stars: ["Stars", "Stars expected to play tonight, after the injury report. Stars = above-average top producers (15%+ of team production), recent All-Stars / All-NBA, and rising stars (23 or younger, 10%+, above average). The best star counts most."],
  stakes: ["Stakes", "NBA Cup games, Play-In, and late-season races near the 6th and 10th seeds."],
};

// Headshot styling by injury status: in color = active, grayscale = questionable / day-to-day / doubtful,
// blacked-out silhouette = out. Hover shows name, status and share of team production.
function statusClass(status) {
  const s = String(status || "").toLowerCase();
  if (s === "out") return "out";
  if (s && s !== "active") return "q";
  return "ok";
}
const initials = n => n.split(/\s+/).filter(w => /^[A-Za-zÀ-ž]/.test(w)).slice(0, 2).map(w => w[0]).join("");
function headshot(p, team) {
  // e.g. "Anthony Edwards · Out · All-NBA 2nd Team 2025" or "Stephon Castle · Available · Rising star, age 22 · 11% of production"
  const share = p.share == null ? "" : (p.why && p.why.includes("of team production") ? "" : ` · ${p.share}% of ${team} production`);
  const tip = `${p.name} · ${p.status === "Active" ? "Available" : p.status}${p.why ? ` · ${p.why}` : ""}${share}`;
  const img = p.headshot
    ? `<img src="${esc(p.headshot)}" alt="" loading="lazy" onerror="this.remove()">`
    : "";
  return `<span class="hs ${statusClass(p.status)}" data-tip="${esc(tip)}" tabindex="0" aria-label="${esc(tip)}">
            <span class="ini">${esc(initials(p.name))}</span>${img}</span>`;
}
function starRow(t) {
  const faces = t.stars.length ? t.stars.map(p => headshot(p, t.team)).join("") : `<span class="muted small">No stars listed</span>`;
  return `<div class="srow"><span class="sl">${esc(t.abbr)}</span>${faces}</div>`;
}

function watchCard(g) {
  const bars = Object.entries(g.watch.components).map(([k, v]) => `
      <div class="bar" title="${esc(COMP_INFO[k][1])}">
        <span class="bl">${COMP_INFO[k][0]}</span>
        <span class="track"><span style="width:${Math.max(2, v * 10)}%"></span></span>
        <span class="bv">${v.toFixed(1)}</span>
      </div>`).join("");
  return `<article class="game watch">
      ${cardHead(g, true)}
      <div class="stars-block"><h4>Stars</h4>${starRow(g.away)}${starRow(g.home)}</div>
      <div class="bars">${bars}</div>
      ${g.watch.boost ? `<p class="why">★ Superstar bump: ${esc(g.watch.boost)}</p>` : ""}
      ${g.watch.stakes_why ? `<p class="why">Stakes: ${esc(g.watch.stakes_why)}</p>` : ""}
    </article>`;
}

// ---- Level 3: Matchups --------------------------------------------------------------
// Python sends a team-wide headline (Off Rtg vs Def Rtg) plus one view per stat family
// and a mixed "Top" view. The chips above the games pick the view for every card.
const chip = (val, color, text) => `<span class="gchip" style="background:${color};color:${text}">${esc(val)}</span>`;
const side = s => `<span class="nw"><span class="who">${esc(s.abbr)} ${esc(s.verb)}</span>${chip(s.val, s.color, s.text)}<span class="rk">${esc(s.words)}</span></span>`;
function bRow(r, kind) {
  const edge = kind === "mis" ? `<span class="edge">Edge: ${esc(r.edge)}</span>` : "";
  const fam = state.mview === "top" ? `<span class="fam">${esc(FAMILY_NAMES[r.family] || "")}</span>` : "";
  return `<li><b class="pt">${esc(r.label)}${r.unit ? ` <small>${esc(r.unit)}</small>` : ""}${fam}</b>
      ${side(r.off)}<span class="vs">vs</span>${side(r.def)}${edge}</li>`;
}
const FAMILY_NAMES = { four_factors: "Four Factors", shooting: "Shooting", playtypes: "Playtypes" };
const VIEW_NOTES = {
  top: "The best battles from every stat family, ranked by league percentile so each family counts the same (at most 2 per family).",
  four_factors: "The Four Factors: shooting, turnovers, free throws and offensive rebounding.",
  shooting: "Field goal % by court zone: each offense against what the other defense allows there.",
  playtypes: "Points per 100 possessions from each play type (how often × how well), weighted toward play types with more points at stake.",
};
function headRow(h) {
  const s = (x, what) => `<span class="nw"><span class="who">${esc(x.abbr)} ${what}</span>${chip(x.val, x.color, x.text)}<span class="rk">${esc(x.words)}</span></span>`;
  return `<li>${s(h.off, "offense")}<span class="vs">vs</span>${s(h.def, "defense")}</li>`;
}
function matchCard(g) {
  const m = g.matchups;
  if (!m) return `<article class="game match">${cardHead(g, false)}<p class="muted">Matchup data isn't loaded yet.</p></article>`;
  const v = (m.views || []).find(x => x.key === state.mview) || (m.views || [])[0];
  const list = (rows, kind, empty) => rows.length ? `<ol>${rows.map(r => bRow(r, kind)).join("")}</ol>` : `<p class="muted small">${empty}</p>`;
  const head = `<div class="headline"><h4>Team-wide <small>points per 100 possessions</small></h4><ul>${m.headline.map(headRow).join("")}</ul></div>`;
  const body = v
    ? `<div class="mcols">
         <section><h4>Key showdowns</h4>${list(v.showdowns, "show", "No strength-on-strength battles in this one.")}</section>
         <section><h4>Key mismatches</h4>${list(v.mismatches, "mis", "No lopsided battles in this one.")}</section>
       </div>`
    : `<p class="muted small">No matchup stats loaded yet.</p>`;
  return `<article class="game match">${cardHead(g, false)}${head}${body}</article>`;
}
// Views that exist in today's data (a family missing from NBA.com simply has no chip)
function drawViews(games) {
  const bar = $("mviews");
  if (state.level !== "matchups") { bar.hidden = true; return; }
  const seen = [];
  games.forEach(g => (g.matchups?.views || []).forEach(v => { if (!seen.some(s => s.key === v.key)) seen.push(v); }));
  if (!seen.some(v => v.key === state.mview)) state.mview = seen[0]?.key || "top";
  bar.hidden = !seen.length;
  bar.innerHTML = seen.map(v => `<button type="button" data-view="${v.key}" class="${v.key === state.mview ? "on" : ""}">${esc(v.label)}</button>`).join("")
    + `<p class="vnote">${esc(VIEW_NOTES[state.mview] || "")}</p>`;
}

// ---- Render ---------------------------------------------------------------------------
function render() {
  const L = LEVELS.find(l => l.key === state.level);
  levelFigure($("level-figure"), L.level, LEVELS.length);   // top-right player levels up with the page
  document.querySelectorAll("#level-tabs button").forEach(b => b.classList.toggle("on", b.dataset.level === state.level));
  const row = $("level-tabs"), on = row.querySelector(".on");   // phones: keep the current tab in view
  if (on && row.scrollWidth > row.clientWidth) row.scrollLeft = on.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
  $("blurb").textContent = L.blurb;
  drawDates();
  drawMyNext();

  let games = gamesOn(state.date);
  drawViews(games);
  if (!S.available) {
    $("games").innerHTML = `<p class="empty-card">Games load when you run <code>python scraper/build_schedule.py</code> on your computer.</p>`;
  } else if (!games.length) {
    $("games").innerHTML = `<p class="empty-card">No games scheduled in the next 7 days.</p>`;
  } else {
    if (state.level === "watch") games = [...games].sort((a, b) => b.watch.score - a.watch.score);
    const draw = { games: gameCard, watch: watchCard, matchups: matchCard }[state.level];
    // My team's games get a purple outline and a "Your team" tag (myteam.js)
    $("games").innerHTML = games.map(g => {
      const html = draw(g);
      return isMineGame(g) ? html.replace('<article class="game', '<article class="game mine"') : html;
    }).join("");
  }


  const i = LEVELS.indexOf(L), next = LEVELS[i + 1];
  $("next-level").hidden = !(L.next && next);
  if (L.next && next) {
    $("next-level").innerHTML = `<p>${esc(L.next)}</p><button type="button" data-level="${next.key}">Level ${next.level}: ${next.label} →</button>`;
  }
}

MyTeam.mount($("my-team"));
window.addEventListener("myteamchange", () => render());
$("my-next").addEventListener("click", e => {
  const b = e.target.closest("button[data-goto]");
  if (b) { state.date = b.dataset.goto; render(); }
});
$("level-tabs").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { state.level = b.dataset.level; render(); } });
$("next-level").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  state.level = b.dataset.level; render();
  $("level-tabs").scrollIntoView({ behavior: "smooth", block: "start" });
});
$("mviews").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { state.mview = b.dataset.view; render(); } });
$("dates").addEventListener("click", e => { const b = e.target.closest("button:not([disabled])"); if (b) { state.date = b.dataset.date; render(); } });

render();

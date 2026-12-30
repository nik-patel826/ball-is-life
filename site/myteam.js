// ---------------------------------------------------------------------------
// The Clinik — "My team"
//
// A team picker on Statistics and Schedule. The choice is remembered in this
// browser (localStorage; if the browser blocks storage, it just lasts for the visit).
//
//   MyTeam.get()            -> "Boston Celtics" or ""
//   MyTeam.abbr()           -> "BOS" or ""
//   MyTeam.is(name)         -> true when name is the picked team
//   MyTeam.mount(selectEl)  -> fills a <select> and keeps it in sync
//   window event "myteamchange" fires when the pick changes (pages re-draw)
// ---------------------------------------------------------------------------

(function () {
  // Names match the data files (Basketball-Reference / ESPN full names)
  const TEAMS = [
    ["Atlanta Hawks", "ATL"], ["Boston Celtics", "BOS"], ["Brooklyn Nets", "BKN"],
    ["Charlotte Hornets", "CHA"], ["Chicago Bulls", "CHI"], ["Cleveland Cavaliers", "CLE"],
    ["Dallas Mavericks", "DAL"], ["Denver Nuggets", "DEN"], ["Detroit Pistons", "DET"],
    ["Golden State Warriors", "GSW"], ["Houston Rockets", "HOU"], ["Indiana Pacers", "IND"],
    ["Los Angeles Clippers", "LAC"], ["Los Angeles Lakers", "LAL"], ["Memphis Grizzlies", "MEM"],
    ["Miami Heat", "MIA"], ["Milwaukee Bucks", "MIL"], ["Minnesota Timberwolves", "MIN"],
    ["New Orleans Pelicans", "NOP"], ["New York Knicks", "NYK"], ["Oklahoma City Thunder", "OKC"],
    ["Orlando Magic", "ORL"], ["Philadelphia 76ers", "PHI"], ["Phoenix Suns", "PHX"],
    ["Portland Trail Blazers", "POR"], ["Sacramento Kings", "SAC"], ["San Antonio Spurs", "SAS"],
    ["Toronto Raptors", "TOR"], ["Utah Jazz", "UTA"], ["Washington Wizards", "WAS"],
  ];
  const KEY = "clinik-my-team";
  const ALIASES = { "LA Clippers": "Los Angeles Clippers" };   // NBA.com / ESPN spelling

  let team = "";
  try { team = localStorage.getItem(KEY) || ""; } catch (e) { /* storage blocked: pick lasts for this visit */ }
  if (!TEAMS.some(t => t[0] === team)) team = "";

  const norm = name => ALIASES[name] || name;
  const MyTeam = {
    teams: TEAMS,
    get: () => team,
    abbr: () => (TEAMS.find(t => t[0] === team) || [])[1] || "",
    is: name => !!team && norm(name) === team,
    set(name) {
      team = TEAMS.some(t => t[0] === name) ? name : "";
      try { team ? localStorage.setItem(KEY, team) : localStorage.removeItem(KEY); } catch (e) { /* ignore */ }
      document.querySelectorAll("select.my-team").forEach(s => { s.value = team; });
      window.dispatchEvent(new CustomEvent("myteamchange", { detail: team }));
    },
    mount(select) {
      if (!select) return;
      select.innerHTML = `<option value="">Highlight my team…</option>` +
        TEAMS.map(([n]) => `<option value="${n}">${n}</option>`).join("");
      select.value = team;
      select.addEventListener("change", () => MyTeam.set(select.value));
    },
  };
  window.MyTeam = MyTeam;
})();

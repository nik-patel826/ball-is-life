// ---------------------------------------------------------------------------
// Nik's TikToks, placed in the "Nik explains it" glossary under each table.
// Hand-edited: add a video by copying a line and changing it.
//
//   id        the number at the end of the TikTok URL
//   title     what the thumbnail says
//   sections  where it shows:  newbie, shooting, four_factors, quadrants, playtypes, creators, player_playtypes, player_impact
//             (teams), creators, player_playtypes (players), advanced (future),
//             schedule_games, schedule_watch, schedule_matchups
//   metrics   (optional) column keys it explains; those column headers get a
//             "Nik has a video on this" line in their hover card
//   group     "start" (basics, shown first), "explainer", or "action"
//             (the stat used on real teams)
//
// The "advanced" section is ready for the future Advanced table; until that
// table exists these videos only appear where they're also listed elsewhere.
// ---------------------------------------------------------------------------

window.VIDEOS = [
  // Listed first so it leads the Four Factors glossary
  { id: "7616860070176902431", title: "Four Factors Part 1: The Formulas", sections: ["four_factors"],
    metrics: ["off_efg", "off_tov", "off_fta", "off_oreb", "def_efg", "def_tov", "def_fta", "def_oreb"], group: "explainer" },

  // ---- Basketball Analytics series (2024) ----
  { id: "7335284590099139883", title: "Going back to the basics: series intro", sections: ["newbie"], group: "start" },
  { id: "7335606571856039211", title: "Basketball Analytics Part 1: Standings", sections: ["newbie", "schedule_watch"], group: "start" },
  { id: "7335973004545101102", title: "Basketball Analytics Part 2A: Player's Box Score", sections: ["newbie"], group: "start" },
  { id: "7335976904727596331", title: "Basketball Analytics Part 2B: Team Box Scores", sections: ["newbie"], group: "start" },
  { id: "7336338432588827947", title: "Basketball Analytics Part 3: Plus-Minus", sections: ["newbie", "advanced", "player_impact"], metrics: ["nrtg"], group: "explainer" },
  { id: "7336668735761075498", title: "Basketball Analytics Part 4: Pace", sections: ["newbie"], metrics: ["ortg", "drtg", "nrtg"], group: "explainer" },
  { id: "7337066172795637038", title: "Basketball Analytics Part 5: Rating", sections: ["newbie"], metrics: ["ortg", "drtg", "nrtg"], group: "explainer" },
  { id: "7337420894358277418", title: "Basketball Analytics Part 6: Per 48 and Per 36 Minutes", sections: ["advanced", "creators"], group: "explainer" },
  { id: "7338157909307591982", title: "Basketball Analytics Part 7: PPP (points per possession)", sections: ["advanced", "shooting", "playtypes", "player_playtypes"], group: "explainer" },
  { id: "7338529616837004586", title: "Basketball Analytics Part 8: Advanced Assists and Turnovers", sections: ["four_factors", "advanced", "creators"], metrics: ["off_tov", "def_tov", "ast"], group: "explainer" },
  { id: "7338908176265383211", title: "Basketball Analytics Part 9: Advanced Rebound Metrics", sections: ["four_factors", "advanced"], metrics: ["off_oreb", "def_oreb"], group: "explainer" },
  { id: "7339236106757590314", title: "Basketball Analytics Part 10: USG% (usage rate)", sections: ["advanced", "creators"], metrics: ["usg", "ball_flow"], group: "explainer" },
  { id: "7340062659624111406", title: "Basketball Analytics Part 11: eFG% and TS%", sections: ["four_factors", "advanced"], metrics: ["off_efg", "def_efg"], group: "explainer" },
  { id: "7340438565165452590", title: "Basketball Analytics Part 12: PIE", sections: ["advanced"], group: "explainer" },
  { id: "7340834442019228970", title: "Basketball Analytics Part 13: PER", sections: ["advanced", "schedule_watch", "creators"], metrics: ["per"], group: "explainer" },
  { id: "7342704395018112298", title: "Basketball Analytics Part 14: Game Score", sections: ["advanced"], group: "explainer" },
  { id: "7343027950792723758", title: "Basketball Analytics Part 15: Assisted vs Unassisted Shots", sections: ["shooting", "advanced"], group: "explainer" },
  { id: "7343395184597536046", title: "Basketball Analytics Part 16: Diff FG%", sections: ["shooting"],
    metrics: ["def_ra", "def_paint", "def_mid", "def_corner3", "def_atb3"], group: "explainer" },

  // ---- Four Factors series (college, 2026) ----
  { id: "7617152478273883422", title: "Four Factors Part 2: College Offense Leaders", sections: ["four_factors"], group: "action" },
  { id: "7617595395471936798", title: "Four Factors Part 3: College Defense Leaders", sections: ["four_factors"], group: "action" },
  { id: "7617983967953702175", title: "Four Factors Part 4: Collegiate Offense vs Defense", sections: ["four_factors", "schedule_matchups"], group: "action" },
  { id: "7618357650060791071", title: "Four Factors Part 5: College eFG vs Opportunities", sections: ["four_factors"], group: "action" },

  // ---- NBA Playoff Preview series (2026) ----
  { id: "7629848358332550431", title: "NBA Playoff Preview Part 1: Offensive Four Factors", sections: ["four_factors", "schedule_matchups"], group: "action" },
  { id: "7630206343655279902", title: "NBA Playoff Preview Part 2: Defensive Four Factors", sections: ["four_factors", "schedule_matchups"], group: "action" },
  { id: "7630484670949362975", title: "NBA Playoff Preview Part 3: Playtype Scoring", sections: ["shooting", "schedule_matchups", "playtypes", "player_playtypes"], group: "action" },
  { id: "7636142572922064158", title: "NBA Playoff Round 2 Preview", sections: ["schedule_matchups"], group: "action" },
  { id: "7646447662870400287", title: "Spurs vs Knicks Preview", sections: ["schedule_matchups"], group: "action" },
];

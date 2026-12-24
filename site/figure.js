// ---------------------------------------------------------------------------
// The Clinik — level figure (top-right of Statistics and Schedule)
//
// A player silhouette that "levels up" with the page: Level 1 dribbles,
// the top level dunks. Five poses, drawn as thick rounded strokes so they
// read as a silhouette. Purple player, orange ball.
//
//   levelFigure(element, level, totalLevels)
//
// Pages with fewer than 5 levels spread across the poses (3 levels: dribble,
// layup, dunk; 2 levels: dribble, dunk).
// ---------------------------------------------------------------------------

(function () {
  // Each pose: head [x, y], shoulder, hip, limbs as point lists, ball [x, y], optional rim.
  // viewBox is 120 x 140, ground at y = 132.
  const POSES = [
    { name: "Dribble",          // low and balanced, ball at the knee
      head: [70, 50], sh: [62, 62], hip: [50, 88],
      limbs: [[[50, 88], [40, 106], [32, 131]], [[50, 88], [66, 106], [76, 131]],
              [[62, 62], [72, 80], [80, 94]], [[62, 62], [50, 76], [42, 84]]],
      ball: [84, 108] },
    { name: "Gather",           // rising, ball tucked at the chest
      head: [64, 40], sh: [60, 52], hip: [54, 82],
      limbs: [[[54, 82], [44, 104], [36, 128]], [[54, 82], [70, 100], [68, 124]],
              [[60, 52], [72, 66], [80, 62]], [[60, 52], [66, 72], [78, 68]]],
      ball: [84, 62] },
    { name: "Layup",            // off one foot, ball reaching up
      head: [62, 36], sh: [58, 48], hip: [52, 76],
      limbs: [[[52, 76], [70, 80], [68, 102]], [[52, 76], [44, 100], [36, 120]],
              [[58, 48], [68, 32], [76, 16]], [[58, 48], [48, 62], [42, 72]]],
      ball: [80, 10] },
    { name: "Elevate",          // full extension, two hands up
      head: [60, 36], sh: [58, 48], hip: [56, 76],
      limbs: [[[56, 76], [68, 94], [56, 110]], [[56, 76], [48, 96], [38, 110]],
              [[58, 48], [62, 30], [68, 14]], [[58, 48], [70, 32], [76, 18]]],
      ball: [74, 8] },
    { name: "Dunk",             // through the rim
      head: [62, 46], sh: [62, 58], hip: [60, 86],
      limbs: [[[60, 86], [54, 106], [60, 126]], [[60, 86], [72, 102], [78, 120]],
              [[62, 58], [70, 42], [80, 30]], [[62, 58], [76, 44], [86, 32]]],
      ball: [86, 28], rim: true },
  ];

  const P = p => p.join(",");

  // Orange ball with basketball seams: one vertical, one horizontal, and two curved side seams
  function ball(x, y, r = 7.5) {
    const c = r * 0.12;   // the side seams bow toward the middle, like ")" and "("
    return `<g class="ball">
        <circle cx="${x}" cy="${y}" r="${r}"/>
        <g class="seams">
          <line x1="${x}" y1="${y - r}" x2="${x}" y2="${y + r}"/>
          <line x1="${x - r}" y1="${y}" x2="${x + r}" y2="${y}"/>
          <path d="M${x - r * 0.7} ${y - r * 0.71} Q${x - c} ${y} ${x - r * 0.7} ${y + r * 0.71}"/>
          <path d="M${x + r * 0.7} ${y - r * 0.71} Q${x + c} ${y} ${x + r * 0.7} ${y + r * 0.71}"/>
        </g>
      </g>`;
  }
  function svg(pose) {
    const limbs = pose.limbs.map(l => `<polyline points="${l.map(P).join(" ")}"/>`).join("");
    const rim = pose.rim
      ? `<g class="rim"><line x1="72" y1="22" x2="104" y2="22"/><line x1="104" y1="22" x2="104" y2="6"/>
           <path class="net" d="M74 22 L78 38 M82 22 L83 38 M90 22 L88 38 M98 22 L93 38 M77 30 L95 30"/></g>`
      : "";
    return `<svg viewBox="0 0 120 140" role="img" aria-label="${pose.name}">
      ${rim}
      <g class="body">
        <line class="torso" x1="${pose.sh[0]}" y1="${pose.sh[1]}" x2="${pose.hip[0]}" y2="${pose.hip[1]}"/>
        ${limbs}
        <circle class="head" cx="${pose.head[0]}" cy="${pose.head[1]}" r="8"/>
      </g>
      ${ball(pose.ball[0], pose.ball[1])}
      <line x1="16" y1="133" x2="104" y2="133" class="floor"/>
    </svg>`;
  }

  window.levelFigure = function (el, level, total) {
    if (!el) return;
    const i = total > 1 ? Math.round(((level - 1) / (total - 1)) * (POSES.length - 1)) : 0;
    const pose = POSES[Math.max(0, Math.min(POSES.length - 1, i))];
    if (el.dataset.pose === pose.name) return;
    el.dataset.pose = pose.name;
    el.innerHTML = svg(pose) + `<span class="lf-label">Level ${level} of ${total}</span>`;
    el.title = `Level ${level} of ${total} · ${pose.name}`;
    el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop");
  };
})();

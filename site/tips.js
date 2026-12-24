// ---------------------------------------------------------------------------
// The Clinik — explanations ("tips") for Statistics and Schedule
//
// Anything with data-tip="text" (or data-metric="key" on Statistics) gets an
// explanation box:
//   • Mouse (desktop): hover or keyboard-focus to show it, next to the element.
//   • Touch (phones/tablets): tap to show it as a sheet along the bottom of the
//     screen; tap anywhere else, the ×, or press Escape to close it.
//
// A page can supply its own renderer for richer boxes:
//   window.TIP_RENDER = target => "<html>" or null (fall back to data-tip text)
// Also exposes window.TOUCH (true on touch-first devices) and window.hideTip().
// ---------------------------------------------------------------------------

(function () {
  const TOUCH = window.matchMedia("(hover: none)").matches;
  window.TOUCH = TOUCH;
  document.documentElement.classList.toggle("touch", TOUCH);

  let box = document.getElementById("tooltip");
  if (!box) {
    box = document.createElement("div");
    box.id = "tooltip"; box.className = "tooltip"; box.setAttribute("role", "tooltip"); box.hidden = true;
    document.body.appendChild(box);
  }

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const targetOf = e => e.target.closest && e.target.closest("[data-metric], [data-tip]");
  let current = null;

  function show(target) {
    const custom = window.TIP_RENDER ? window.TIP_RENDER(target) : null;
    box.innerHTML = (custom || `<p>${esc(target.dataset.tip).replaceAll("\n", "<br>")}</p>`)
      + (TOUCH ? `<button type="button" class="tip-close" aria-label="Close">×</button>` : "");
    box.classList.toggle("wide", !!target.dataset.metric);
    box.classList.toggle("sheet", TOUCH);
    box.hidden = false;
    current = target;
    if (TOUCH) { box.scrollTop = 0; return; }     // the sheet is pinned to the bottom by CSS

    // Desktop: place below the element, kept inside the window
    const r = target.getBoundingClientRect();
    const tw = box.offsetWidth;
    const left = Math.min(Math.max(8, r.left + r.width / 2 - tw / 2), window.innerWidth - tw - 8);
    box.style.left = `${left + window.scrollX}px`;
    box.style.top = `${r.bottom + window.scrollY + 8}px`;
  }
  function hide() { box.hidden = true; current = null; }
  window.hideTip = hide;

  if (TOUCH) {
    // Tap to open; tap the same thing, outside, or × to close. Taps still do their
    // normal job too (a tapped column header both sorts and shows its definition).
    document.addEventListener("click", e => {
      if (e.target.closest(".tip-close")) { hide(); return; }
      if (box.contains(e.target)) return;
      const t = targetOf(e);
      if (t && t === current && !t.closest("th")) { hide(); return; }
      t ? show(t) : hide();
    });
  } else {
    document.addEventListener("mouseover", e => { const t = targetOf(e); t ? show(t) : hide(); });
    document.addEventListener("focusin", e => { const t = targetOf(e); t ? show(t) : hide(); });
    window.addEventListener("scroll", hide, { passive: true });
  }
  document.addEventListener("keydown", e => { if (e.key === "Escape") hide(); });
})();

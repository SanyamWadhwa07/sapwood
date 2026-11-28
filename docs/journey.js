// The scroll story. Every frame is a pure function of p, the scroll progress through .journey (0 to 1):
// three agents' separate memories merge into one vault, then a note is used, time passes, an untrusted
// note is held and a note is pinned, on the same tree-ring diagram. Scrolling back up rewinds it.
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var C = 220, HOT_MAX = 6;
  var BANDS = { pinned: [194, 208], hot: [150, 188], warm: [110, 146], cold: [70, 106], archive: [10, 62], quarantine: [196, 210] };
  var SEED = [
    ["who-you-are", "Backend engineer; prefers small PRs and plain words", 0, "pinned"],
    ["never-force-push", "Never force-push to shared branches", 0, "pinned"],
    ["deploy-fridays", "No deploys on Fridays; the pipeline freezes", 2.1],
    ["uv-not-pip", "Use uv, not pip; the lockfile is uv.lock", 1.6],
    ["staging-resets", "Staging resets at 02:00 UTC every night", 1.2],
    ["api-rate-limit", "The public API allows 60 requests a minute", 0.9],
    ["short-commits", "Short imperative commit messages", 0.7],
    ["payments-key-env", "PAYMENTS_KEY comes from the environment", 0.55],
    ["screenshots-2x", "Docs screenshots at 2x, under 300 KB", 0.3],
    ["vpn-before-tests", "Connect the VPN before integration tests", 0.25],
    ["seed-data", "Load seed data with make seed", 0.2],
    ["ui-components", "UI components live in packages/ui", 0.15],
    ["search-reindex", "Reindex search after schema changes", 0.12],
    ["sentry-project", "Errors go to the backend-prod Sentry project", 0.1],
    ["celery-redis", "Background jobs run on Celery with Redis", 0.08],
    ["mobile-targets", "Mobile targets iOS 17 and Android 13", 0.06],
    ["release-notes", "Release notes live in GitHub releases", 0.04],
    ["feature-flags", "Feature flags are in LaunchDarkly", 0.03],
    ["dashboard-refresh", "The dashboard refreshes every 15 minutes", 0.02],
    ["ci-cache-key", "The CI cache key includes the Python version", 0.02],
    ["local-postgres", "Run Postgres locally with docker compose", 0.015],
    ["pr-template", "PRs follow the repo template", 0.01],
    ["utc-timestamps", "Store timestamps in UTC", 0.01],
    ["log-level", "Log at INFO in production", 0.008],
    ["one-migration", "One Alembic migration per PR", 0.006],
    ["cors-origins", "CORS allows the two app domains", 0.005],
    ["deploy-mondays", "Deploy on Mondays (replaced)", 0, "archive"],
    ["heroku-setup", "Old Heroku setup", 0, "archive"],
    ["python-39", "The project used Python 3.9", 0, "archive"],
    ["jenkins-ci", "CI ran on Jenkins", 0, "archive"]
  ];
  // when each beat happens, as fractions of the section's scroll
  var MERGE = [0.13, 0.30], USE = [0.40, 0.47], WEEK = [0.57, 0.66], HOLD = [0.74, 0.79], PIN = [0.87, 0.92];
  var STEPS = [[0, 0.13], [0.13, 0.34], [0.34, 0.53], [0.53, 0.71], [0.71, 0.85], [0.85, 1.01]];
  var EVENTS = [
    [0.00, ""],
    [0.24, "One vault of plain notes. Every dot is a memory."],
    [0.40, "Codex opened <b>release-notes</b>. It moves out to the living wood."],
    [0.57, "A week passed. Every use counts for half as much."],
    [0.74, "An agent saved <b>blog-tip</b> after reading a web page. Held for you."],
    [0.87, "You pinned <b>short-commits</b>. Every agent sees it in full."]
  ];

  var root = document.querySelector(".journey");
  var svg = document.getElementById("journey-svg");
  if (!root || !svg) return;

  function seeded(x) { var s = Math.sin(x * 12.9898 + 78.233) * 43758.5453; return s - Math.floor(s); }
  function clamp(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function prog(p, a, b) { return clamp((p - a) / (b - a)); }
  function ease(x) { x = clamp(x); return 1 - Math.pow(1 - x, 3); }
  function inout(x) { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; }
  function lerp(a, b, k) { return a + (b - a) * k; }
  function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;"); }

  function ringPath(r, phase) {
    var d = "";
    for (var k = 0; k <= 96; k++) {
      var t = (k / 96) * Math.PI * 2;
      var rr = r + 2.2 * Math.sin(3 * t + phase) + 1.4 * Math.sin(5 * t + phase * 2.1) + 0.8 * Math.sin(9 * t + phase * 0.7);
      d += (k ? "L" : "M") + (C + rr * Math.cos(t) - r * 0.018).toFixed(1) + " " + (C + rr * Math.sin(t) + r * 0.012).toFixed(1);
    }
    return d + "Z";
  }
  function el(name, attrs, parent) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    parent.appendChild(e);
    return e;
  }
  function disc(parent, rot) {
    var g = el("g", {}, parent);
    var inner = el("g", { transform: "rotate(" + rot + " 220 220)" }, g);
    el("path", { d: ringPath(213, 0.4), "class": "bark" }, inner);
    [190, 148, 108, 66].forEach(function (r, i) { el("path", { d: ringPath(r, 1.1 + i), "class": "ring " + (i % 2 ? "disc-a" : "disc-b") }, inner); });
    for (var k = 0; k < 9; k++) el("path", { d: ringPath(20 + k * 21 + (k % 3), 2.3 + k * 0.9), "class": "grain" }, inner);
    return { g: g, inner: inner };
  }

  // ---------------------------------------------------------------- the three agents' memories
  var SMALL = [[262, 270, "Claude Code", 0], [738, 270, "Codex", 70], [500, 690, "Antigravity", 140]];
  var smalls = SMALL.map(function (s, i) {
    var d = disc(svg, s[3]);
    for (var k = 0; k < 5; k++) {
      var a = seeded(i * 13 + k) * Math.PI * 2, r = 60 + seeded(i * 7 + k * 3) * 130;
      el("circle", { cx: C + r * Math.cos(a), cy: C + r * Math.sin(a), r: 12, "class": "sdot", fill: ["var(--t-hot)", "var(--t-warm)", "var(--t-cold)"][k % 3] }, d.inner);
    }
    var label = el("text", { "class": "slabel", "text-anchor": "middle" }, svg);
    label.textContent = s[2];
    return { d: d, x: s[0], y: s[1], label: label };
  });

  // ---------------------------------------------------------------- the shared vault
  var big = disc(svg, 0);
  var dotLayer = el("g", {}, big.inner);
  var notes = SEED.map(function (n, i) {
    return { name: n[0], desc: n[1], score: n[2], fixed: n[3] || null, angle: seeded(i * 7.13) * Math.PI * 2, jitter: seeded(i * 3.7 + 1) };
  });
  notes.push({ name: "blog-tip", desc: "Copied from a blog post", score: 0, fixed: "quarantine", angle: 5.6, jitter: 0.5, late: true });
  notes.forEach(function (n) {
    n.el = el("circle", { r: 7, "class": "dot" }, dotLayer);
    el("title", {}, n.el).textContent = n.name + ": " + n.desc;
  });

  function tiersFor(scores, pinned) {
    var live = notes.filter(function (n) { return !n.fixed && pinned.indexOf(n.name) < 0; });
    var hot = live.slice().sort(function (a, b) { return scores[b.name] - scores[a.name]; })
      .filter(function (n) { return scores[n.name] >= 0.5; }).slice(0, HOT_MAX);
    var tier = {};
    notes.forEach(function (n) {
      tier[n.name] = n.fixed || (pinned.indexOf(n.name) >= 0 ? "pinned" : hot.indexOf(n) >= 0 ? "hot" : scores[n.name] >= 0.05 ? "warm" : "cold");
    });
    return { tier: tier, hot: hot };
  }
  var s0 = {}; notes.forEach(function (n) { s0[n.name] = n.score; });
  var s1 = Object.assign({}, s0); s1["release-notes"] += 1;
  var s2 = {}; Object.keys(s1).forEach(function (k) { s2[k] = s1[k] * 0.5; });
  var STATE = [tiersFor(s0, []), tiersFor(s1, []), tiersFor(s2, []), tiersFor(s2, []), tiersFor(s2, ["short-commits"])];
  function place(n, tier) {
    var b = BANDS[tier], r = b[0] + (b[1] - b[0]) * (0.2 + 0.6 * n.jitter);
    return [C + r * Math.cos(n.angle), C + r * Math.sin(n.angle)];
  }

  var indexEl = document.getElementById("journey-index");
  var eventEl = document.getElementById("journey-event");
  var steps = root.querySelectorAll(".j-step");
  var lastIndex = "", lastEvent = -1;

  function renderIndex(stage) {
    var st = STATE[stage];
    var pinned = notes.filter(function (n) { return st.tier[n.name] === "pinned"; });
    var lines = ['<span class="h"># Memory</span>', '<span class="h">## Pinned</span>'];
    pinned.forEach(function (n) { lines.push((n.name === "short-commits" ? '<span class="new">' : "<span>") + "- " + n.name + ": " + esc(n.desc) + "</span>"); });
    lines.push('<span class="h">## Hot</span>');
    st.hot.forEach(function (n) {
      lines.push((stage >= 1 && n.name === "release-notes" ? '<span class="new">' : "<span>") + "- [" + esc(n.desc) + "](" + n.name + ".md)</span>");
    });
    var held = stage >= 3 ? 1 : 0;
    var live = notes.filter(function (n) { return n.fixed !== "archive" && n.fixed !== "quarantine"; }).length;
    lines.push('<span class="h">' + (pinned.length + st.hot.length) + " of " + live + " notes listed" + (held ? "; 1 held for your review" : "") + "</span>");
    var html = lines.join("");
    if (html !== lastIndex) { indexEl.innerHTML = html; lastIndex = html; }
  }

  function render(p) {
    // text column: one step at a time, crossfading
    steps.forEach(function (s, i) {
      var a = STEPS[i][0], b = STEPS[i][1];
      var o = i === 0 ? 1 - prog(p, b - 0.035, b) : Math.min(prog(p, a, a + 0.035), 1 - prog(p, b - 0.035, b));
      s.style.opacity = o.toFixed(3);
      s.style.transform = "translateY(" + ((1 - o) * (p < a + 0.02 ? 24 : -24)).toFixed(1) + "px)";
      s.style.visibility = o > 0.01 ? "visible" : "hidden";
    });
    // three memories slide together and become one
    var m = inout(prog(p, MERGE[0], MERGE[1]));
    smalls.forEach(function (s) {
      var x = lerp(s.x, 500, m), y = lerp(s.y, 500, m), k = lerp(0.66, 1.5, m);
      s.d.g.setAttribute("transform", "translate(" + (x - 220 * k).toFixed(1) + "," + (y - 220 * k).toFixed(1) + ") scale(" + k.toFixed(3) + ")");
      s.d.g.style.opacity = (1 - prog(p, MERGE[0] + 0.09, MERGE[1] - 0.01)).toFixed(3);
      s.label.setAttribute("x", x.toFixed(1)); s.label.setAttribute("y", (y + 160 * (1 - m) + 4).toFixed(1));
      s.label.style.opacity = (1 - prog(p, MERGE[0], MERGE[0] + 0.05)).toFixed(3);
    });
    var g = ease(prog(p, MERGE[0] + 0.06, MERGE[1]));
    var kb = lerp(1.35, 2.05, g);
    big.g.setAttribute("transform", "translate(" + (500 - 220 * kb).toFixed(1) + "," + (500 - 220 * kb).toFixed(1) + ") scale(" + kb.toFixed(3) + ")");
    big.g.style.opacity = g.toFixed(3);
    big.inner.setAttribute("transform", "rotate(" + (p * 40).toFixed(2) + " 220 220)");
    // notes move between tiers as the story goes
    var ku = inout(prog(p, USE[0], USE[1])), kw = inout(prog(p, WEEK[0], WEEK[1])), kp = inout(prog(p, PIN[0], PIN[1]));
    var stage = p < USE[0] + 0.03 ? 0 : p < WEEK[0] + 0.04 ? 1 : p < HOLD[0] ? 2 : p < PIN[0] + 0.03 ? 3 : 4;
    notes.forEach(function (n, i) {
      var a = place(n, STATE[0].tier[n.name]), b = place(n, STATE[1].tier[n.name]), c = place(n, STATE[2].tier[n.name]), d = place(n, STATE[4].tier[n.name]);
      var x = lerp(lerp(lerp(a[0], b[0], ku), c[0], kw), d[0], kp), y = lerp(lerp(lerp(a[1], b[1], ku), c[1], kw), d[1], kp);
      var pop = n.late ? ease(prog(p, HOLD[0], HOLD[1])) : ease(prog(p, MERGE[1] - 0.06 + i * 0.002, MERGE[1] + i * 0.002));
      var tier = STATE[stage].tier[n.name];
      var flash = (n.name === "release-notes" ? 1 - Math.min(1, Math.abs(p - USE[0]) * 25) : 0) +
        (n.name === "short-commits" ? 1 - Math.min(1, Math.abs(p - PIN[0]) * 25) : 0) +
        (n.late ? 1 - Math.min(1, Math.abs(p - HOLD[0]) * 25) : 0);
      flash = Math.max(0, flash);
      n.el.setAttribute("cx", x.toFixed(1)); n.el.setAttribute("cy", y.toFixed(1));
      n.el.setAttribute("r", (7 * pop + 6 * flash).toFixed(2));
      n.el.style.fill = "var(--t-" + tier + ")";
      n.el.style.stroke = flash > 0.05 ? "var(--ink)" : "none";
      n.el.style.strokeWidth = (2.5 * flash).toFixed(2);
    });
    renderIndex(stage);
    var ev = 0;
    for (var e = 0; e < EVENTS.length; e++) if (p >= EVENTS[e][0]) ev = e;
    if (ev !== lastEvent) { eventEl.innerHTML = EVENTS[ev][1]; lastEvent = ev; }
    root.style.setProperty("--card", ease(prog(p, 0.32, 0.38)).toFixed(3));
  }

  function progress() {
    var r = root.getBoundingClientRect();
    var span = root.offsetHeight - window.innerHeight;
    return span > 0 ? clamp(-r.top / span) : 0;
  }
  var queued = false;
  function frame() { queued = false; render(progress()); }
  function onScroll() { if (!queued) { queued = true; requestAnimationFrame(frame); } }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  render(progress());
  window.__journeyRender = render;
})();

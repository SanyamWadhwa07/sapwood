// Tree-ring diagrams of a demo vault: each dot is a note on the ring of its tier.
// Rings from the bark inward: pinned, hot, warm, cold, archive. A use adds 1 to a note's score,
// a week halves every score; tiers follow Sapwood's rules (hot = score >= 0.5, at most HOT_MAX).
// The hero diagram plays on its own; the story diagram follows the step being read.
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var C = 220, HOT_MAX = 6;
  var BANDS = { pinned: [194, 208], hot: [150, 188], warm: [110, 146], cold: [70, 106], archive: [10, 62], quarantine: [194, 208] };
  var AGENTS = ["Claude Code", "Codex", "Antigravity"];
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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

  function seeded(x) { var s = Math.sin(x * 12.9898 + 78.233) * 43758.5453; return s - Math.floor(s); }
  function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;"); }

  function ringPath(r, phase) {
    var d = "", steps = 96;
    for (var k = 0; k <= steps; k++) {
      var t = (k / steps) * Math.PI * 2;
      var rr = r + 2.2 * Math.sin(3 * t + phase) + 1.4 * Math.sin(5 * t + phase * 2.1) + 0.8 * Math.sin(9 * t + phase * 0.7);
      d += (k ? "L" : "M") + (C + rr * Math.cos(t) - r * 0.018).toFixed(1) + " " + (C + rr * Math.sin(t) + r * 0.012).toFixed(1);
    }
    return d + "Z";
  }

  function Diagram(svg) {
    this.svg = svg;
    this.agent = 0;
    var spin = this.el("g", { "class": "spin" });
    this.el("path", { d: ringPath(213, 0.4), "class": "bark" }, spin);
    [190, 148, 108, 66].forEach(function (r, i) {
      this.el("path", { d: ringPath(r, 1.1 + i), "class": "ring " + (i % 2 ? "disc-a" : "disc-b") }, spin);
    }, this);
    for (var g = 0; g < 9; g++) this.el("path", { d: ringPath(20 + g * 21 + (g % 3), 2.3 + g * 0.9), "class": "grain" }, spin);
    this.dots = this.el("g", {}, spin);
    this.reset();
  }
  Diagram.prototype.el = function (name, attrs, parent) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    (parent || this.svg).appendChild(e);
    return e;
  };
  Diagram.prototype.reset = function () {
    while (this.dots.firstChild) this.dots.removeChild(this.dots.firstChild);
    this.notes = SEED.map(function (n, i) {
      return { name: n[0], desc: n[1], score: n[2], fixed: n[3] || null, angle: seeded(i * 7.13) * Math.PI * 2, jitter: seeded(i * 3.7 + 1) };
    });
    this.notes.forEach(this.addDot, this);
    this.lastHot = null;
    this.update();
  };
  Diagram.prototype.addDot = function (n) {
    var c = this.el("circle", { r: 7, cx: 0, cy: 0, "class": "dot" }, this.dots);
    this.el("title", {}, c).textContent = n.name + ": " + n.desc;
    n.el = c;
  };
  Diagram.prototype.tiers = function () {
    var live = this.notes.filter(function (n) { return !n.fixed; });
    var hot = live.slice().sort(function (a, b) { return b.score - a.score; })
      .filter(function (n) { return n.score >= 0.5; }).slice(0, HOT_MAX);
    this.notes.forEach(function (n) {
      n.tier = n.fixed || (hot.indexOf(n) >= 0 ? "hot" : (n.score >= 0.05 ? "warm" : "cold"));
    });
    return hot;
  };
  Diagram.prototype.update = function (msg) {
    var hot = this.tiers();
    this.notes.forEach(function (n) {
      var b = BANDS[n.tier];
      var r = b[0] + (b[1] - b[0]) * (0.2 + 0.6 * n.jitter);
      n.el.style.transform = "translate(" + (C + r * Math.cos(n.angle)).toFixed(1) + "px," + (C + r * Math.sin(n.angle)).toFixed(1) + "px)";
      n.el.style.fill = "var(--t-" + n.tier + ")";
    });
    if (this.onchange) this.onchange(hot, msg);
    this.lastHot = hot.slice();
  };
  Diagram.prototype.flash = function (n) {
    n.el.classList.add("flash");
    setTimeout(function () { n.el.classList.remove("flash"); }, 1400);
  };
  Diagram.prototype.use = function (name) {
    var pool = this.notes.filter(function (n) { return !n.fixed && n.tier !== "hot"; });
    var n = name ? this.find(name) : pool[Math.floor(Math.random() * pool.length)];
    if (!n) return;
    n.score += 1;
    this.flash(n);
    this.update(AGENTS[this.agent++ % AGENTS.length] + " opened <b>" + n.name + "</b>. It moves out to the living wood.");
  };
  Diagram.prototype.week = function () {
    this.notes.forEach(function (n) { n.score *= 0.5; });
    this.update("A week passed. Every use counts for half as much, and notes settle deeper.");
  };
  Diagram.prototype.find = function (name) {
    return this.notes.filter(function (x) { return x.name === name; })[0];
  };

  // ------------------------------------------------------------------ hero: plays on its own
  var heroSvg = document.querySelector(".hero-rings .rings");
  if (heroSvg) {
    var hero = new Diagram(heroSvg);
    if (!reduce) {
      var tick = 0, visible = true;
      new IntersectionObserver(function (e) { visible = e[0].isIntersecting; }).observe(heroSvg);
      setInterval(function () {
        if (!visible || document.hidden) return;
        if (tick++ % 3 === 2) hero.week(); else hero.use();
      }, 2200);
    }
  }

  // ------------------------------------------------------------------ story: follows the step in view
  var storySvg = document.getElementById("story-rings");
  if (storySvg) {
    var story = new Diagram(storySvg);
    var indexEl = document.getElementById("index");
    var eventEl = document.getElementById("event");
    story.onchange = function (hot, msg) {
      var pinned = this.notes.filter(function (n) { return n.tier === "pinned"; });
      var lines = ['<span class="h"># Memory</span>', '<span class="h">sw find "&lt;words&gt;", then sw get &lt;name&gt;</span>', "",
        '<span class="h">## Pinned</span>'];
      pinned.forEach(function (n) { lines.push("- " + n.name + ": " + esc(n.desc)); });
      lines.push("", '<span class="h">## Hot</span>');
      var last = this.lastHot;
      hot.forEach(function (n) {
        var line = "- [" + esc(n.desc) + "](" + n.name + ".md)";
        lines.push(last && last.indexOf(n) < 0 ? '<span class="new">' + line + "</span>" : line);
      });
      var held = this.notes.filter(function (n) { return n.tier === "quarantine"; }).length;
      var live = this.notes.filter(function (n) { return n.tier !== "archive" && n.tier !== "quarantine"; }).length;
      lines.push("", '<span class="h">' + live + " notes in memory; " + (pinned.length + hot.length) + " listed." +
        (held ? " " + held + " waiting for your review." : "") + "</span>");
      indexEl.innerHTML = lines.join("\n");
      if (msg) eventEl.innerHTML = msg;
    };
    var STEPS = {
      start: function (d) { d.update("Each dot is a note. The closer to the bark, the closer to your agents."); },
      use: function (d) { d.use("release-notes"); d.use("vpn-before-tests"); },
      week: function (d) { d.use("release-notes"); d.use("vpn-before-tests"); d.week(); d.week(); },
      quarantine: function (d) {
        STEPS.week(d);
        var n = { name: "blog-tip", desc: "Copied from a blog post", score: 3, fixed: "quarantine", angle: 5.6, jitter: 0.5 };
        d.notes.push(n); d.addDot(n); d.flash(n);
        d.update("An agent saved <b>blog-tip</b> right after reading a web page. It is held back until you approve it.");
      },
      pin: function (d) {
        STEPS.quarantine(d);
        var n = d.find("short-commits"); n.fixed = "pinned"; d.flash(n);
        d.update("You pinned <b>short-commits</b>. Every agent now sees it in full, every session.");
      }
    };
    var current = null;
    function go(step) {
      if (step === current) return;
      current = step;
      story.reset();
      STEPS[step](story);
    }
    var steps = document.querySelectorAll(".story-steps li");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        steps.forEach(function (li) { li.classList.toggle("on", li === e.target); });
        go(e.target.getAttribute("data-step"));
      });
    }, { rootMargin: "-45% 0px -45% 0px" });
    steps.forEach(function (li) { io.observe(li); });
    go("start");
  }

  // ------------------------------------------------------------------ page
  var top = document.getElementById("top");
  function onScroll() { top.classList.toggle("scrolled", window.scrollY > 8); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (!reduce && window.Lenis) {
    var lenis = new window.Lenis({ duration: 1.1, smoothWheel: true });
    (function raf(t) { lenis.raf(t); requestAnimationFrame(raf); })(0);
    document.querySelectorAll('a[href^="#"]').forEach(function (a) {
      a.addEventListener("click", function (ev) {
        var target = document.querySelector(a.getAttribute("href"));
        if (target) { ev.preventDefault(); lenis.scrollTo(target, { offset: -70 }); }
      });
    });
  }

  document.querySelectorAll(".cmd").forEach(function (box) {
    var btn = box.querySelector(".copy");
    btn.addEventListener("click", function () {
      var done = function () { btn.textContent = "Copied"; setTimeout(function () { btn.textContent = "Copy"; }, 1600); };
      if (navigator.clipboard) navigator.clipboard.writeText(box.getAttribute("data-copy")).then(done, function () {});
    });
  });
})();

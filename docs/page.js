// Page behaviour: smooth scrolling, the header that settles on scroll, copy buttons.
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var top = document.getElementById("top");
  function onScroll() { top.classList.toggle("scrolled", window.scrollY > 8); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (!reduce && window.Lenis) {
    var lenis = new window.Lenis({ duration: 1.15, smoothWheel: true });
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

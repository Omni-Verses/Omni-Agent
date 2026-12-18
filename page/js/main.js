(function () {
  "use strict";
  var doc = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* theme */
  function isDark() {
    var t = doc.getAttribute("data-theme");
    if (t) return t === "dark";
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  var themeBtn = document.getElementById("theme-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = isDark() ? "light" : "dark";
      doc.setAttribute("data-theme", next);
      try { localStorage.setItem("oa-theme", next); } catch (e) {}
      document.dispatchEvent(new CustomEvent("themechange"));
    });
  }

  /* nav border + active link */
  var nav = document.getElementById("top-nav");
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav-links a"));
  var secs = links.map(function (a) { return document.querySelector(a.getAttribute("href")); });
  function onScroll() {
    if (nav) nav.classList.toggle("scrolled", window.scrollY > 8);
    var y = window.scrollY + 120, cur = -1;
    secs.forEach(function (s, i) { if (s && s.offsetTop <= y) cur = i; });
    links.forEach(function (a, i) { a.classList.toggle("active", i === cur); });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* tabs */
  document.querySelectorAll("[data-tabs]").forEach(function (list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    function select(tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        var p = document.getElementById(t.getAttribute("aria-controls"));
        if (p) p.hidden = !on;
      });
      if (focus) tab.focus();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { select(t); });
      t.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          var j = (i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length;
          select(tabs[j], true);
          e.preventDefault();
        }
      });
    });
  });

  /* copy buttons */
  function copyText(text, btn) {
    function done() {
      var old = btn.textContent;
      btn.textContent = "Copied";
      btn.classList.add("done");
      setTimeout(function () { btn.textContent = old; btn.classList.remove("done"); }, 1400);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else { fallback(); }
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); done(); } catch (e) {}
      document.body.removeChild(ta);
    }
  }
  document.querySelectorAll(".copy").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-copy-target");
      var el = id ? document.getElementById(id) : btn.parentElement.querySelector("pre");
      if (!el) return;
      var text = el.innerText.split("\n").map(function (line) {
        return line.replace(/\s+#\s.*$/, "").replace(/\s+$/, "");
      }).filter(function (line, i, arr) { return !(line === "" && (i === 0 || arr[i - 1] === "")) && !/^#\s/.test(line); }).join("\n").trim();
      if (btn.closest("#cite")) text = el.innerText.trim();
      copyText(text, btn);
    });
  });

  /* screenshot strip */
  document.querySelectorAll("[data-shots]").forEach(function (box) {
    var img = box.querySelector(".shot img");
    var btns = box.querySelectorAll(".shot-strip button");
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        btns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        img.src = b.getAttribute("data-src");
        img.alt = b.getAttribute("data-alt");
      });
    });
  });

  /* lightbox */
  var lb = document.getElementById("lightbox");
  var lbImg = lb ? lb.querySelector("img") : null;
  function openLb(src, alt) { lbImg.src = src; lbImg.alt = alt || ""; lb.classList.add("open"); document.body.style.overflow = "hidden"; lb.querySelector(".close").focus(); }
  function closeLb() { lb.classList.remove("open"); document.body.style.overflow = ""; }
  document.querySelectorAll(".figure img, .shot img").forEach(function (im) {
    im.addEventListener("click", function () { openLb(im.currentSrc || im.src, im.alt); });
  });
  if (lb) {
    lb.addEventListener("click", closeLb);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && lb.classList.contains("open")) closeLb(); });
  }

  /* reveal on scroll */
  var rev = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !reduce) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    rev.forEach(function (el) { io.observe(el); });
  } else { rev.forEach(function (el) { el.classList.add("in"); }); }

  /* results table (numbers as in the README) */
  var RES = [
    { cls: "r-native", name: "Native LLM", sub: "no tools", all: [17.0, 32.6, 31.0], hard: [13.5, 23.3, 21.9] },
    { cls: "r-tools", name: "Tools-only agent", sub: "--preset tools", all: [65.8, 92.6, 98.1], hard: [45.1, 76.4, 94.8] },
    { cls: "r-sense", name: "Omni-Agent, Sense", sub: "--preset sense", all: [67.0, 94.9, 98.1], hard: [49.0, 85.1, 96.2] },
    { cls: "r-omni", name: "Omni-Agent, Sense+Mind", sub: "--preset omni", all: [84.0, 95.9, 98.1], hard: [67.7, 88.5, 96.9] }
  ];
  var tbody = document.querySelector("#res-table tbody");
  var resTitle = document.getElementById("res-title");
  function renderRes(key) {
    if (!tbody) return;
    var best = [0, 1, 2].map(function (j) { return Math.max.apply(null, RES.map(function (r) { return r[key][j]; })); });
    tbody.innerHTML = RES.map(function (r) {
      return '<tr class="' + r.cls + '"><td class="sys">' + r.name + "<small>" + r.sub + "</small></td>" +
        r[key].map(function (v, j) {
          return '<td><div class="cell' + (v === best[j] ? " best" : "") + '"><span class="num">' + v.toFixed(1) +
            '</span><div class="bar" aria-hidden="true"><i style="width:0%" data-w="' + v + '"></i></div></div></td>';
        }).join("") + "</tr>";
    }).join("");
    requestAnimationFrame(function () {
      tbody.querySelectorAll(".bar i").forEach(function (i) { i.style.width = i.getAttribute("data-w") + "%"; });
    });
    if (resTitle) resTitle.textContent = key === "all" ? "Perception accuracy, all 150 test tasks" : "Perception accuracy, hard tier (32 test tasks)";
  }
  var resBtns = document.querySelectorAll("#res-toggle button");
  resBtns.forEach(function (b) {
    b.addEventListener("click", function () {
      resBtns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      renderRes(b.getAttribute("data-v"));
    });
  });
  renderRes("all");

  /* hero ribbons: one signal shape per atlas family */
  var svg = document.getElementById("ribbons");
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function drawRibbons() {
    if (!svg) return;
    var W = 1400, H = 520, N = 420, lanes = 9;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var cols = ["#2a6fdb", "#0f9d8a", "#7b61c9", "#d94f70", "#e08a2e", "#3d9a4a", "#8c6d46", "#1f3f7a", "#5f7385"];
    var r = rng(7);
    var gen = [
      function (x) { var env = 0.35 + 0.65 * Math.abs(Math.sin(x * 9.0)); return env * (r() * 2 - 1); },                     // audio
      function (x) { return 0.7 * Math.sin(x * 40) + 0.25 * Math.sin(x * 121); },                                            // instrument
      function (x) { return (Math.floor(x * 26) % 3 === 0 ? 0.8 : Math.floor(x * 26) % 3 === 1 ? -0.2 : -0.8); },            // symbols
      function (x) { var p = (x * 7.5) % 1; return p < 0.05 ? (p < 0.025 ? -0.3 : 1.0) : p < 0.09 ? -0.45 : 0.15 * Math.sin(p * 9); }, // ECG
      function (x) { return r() < 0.035 ? (r() * 1.6 - 0.8) : 0; },                                                            // events
      function (x) { var t = x - 0.38; return t < 0 ? 0.05 * (r() - 0.5) : Math.exp(-t * 6) * Math.sin(t * 160) * 0.95; },       // seismic
      function (x) { return 0.8 * Math.sin(x * 6.3 + 0.6) * Math.cos(x * 2.1); },                                             // motion
      function (x) { var d = Math.abs(x - 0.62) < 0.035 ? -0.75 : 0; return 0.25 + d + 0.06 * (r() - 0.5); },                  // light curve
      function (x) { var s = 0; [0.18, 0.31, 0.47, 0.66, 0.81].forEach(function (c, k) { s += (0.9 - k * 0.12) / (1 + Math.pow((x - c) / 0.006, 2)); }); return s - 0.4; } // XRD
    ];
    var out = "";
    for (var k = 0; k < lanes; k++) {
      var y0 = 40 + k * ((H - 80) / (lanes - 1)), amp = 20, d = "";
      for (var i = 0; i <= N; i++) {
        var x = i / N, v = gen[k](x);
        d += (i ? "L" : "M") + (x * W).toFixed(1) + " " + (y0 - v * amp).toFixed(1);
      }
      out += '<path d="' + d + '" stroke="' + cols[k] + '" pathLength="1"' + (reduce ? "" : ' style="stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2.4s ' + (k * 0.12).toFixed(2) + 's ease-out forwards"') + "/>";
    }
    svg.innerHTML = '<style>@keyframes draw{to{stroke-dashoffset:0}}</style>' + out;
  }
  drawRibbons();
})();

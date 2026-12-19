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

  /* results table: Table 4 and the full open-weight table of the paper; columns Native, Tools, Sense, Sense+Mind */
  var RES = [
    {"name": "GPT-5.4-mini", "size": "", "all": [17.0, 65.8, 67.0, 84.0], "hard": [13.5, 45.1, 49.0, 67.7], "ans": [5.7, 29.4, 33.5, 64.6], "hans": [5.2, 15.6, 24.0, 58.3]},
    {"name": "GPT-5.5", "size": "", "all": [32.6, 92.6, 94.9, 95.9], "hard": [23.3, 76.4, 85.1, 88.5], "ans": [18.3, 85.6, 89.4, 90.6], "hans": [18.8, 66.7, 85.4, 87.5]},
    {"name": "GPT-6.2-sol", "size": "", "all": [31.0, 98.1, 98.1, 98.1], "hard": [21.9, 94.8, 96.2, 96.9], "ans": [20.2, 93.5, 94.9, 95.4], "hans": [14.6, 87.5, 94.8, 94.8]},
    {"name": "DeepSeek-V4.1-Flash", "size": "552B (16B)", "all": [28.7, 91.0, 92.8, 92.6], "hard": [17.7, 71.9, 79.2, 82.3], "ans": [14.3, 77.4, 84.1, 83.4], "hans": [6.2, 53.1, 71.9, 78.1]},
    {"name": "Qwen3.5-122B-A10B", "size": "122B (10B)", "all": [21.1, 68.0, 69.2, 75.0], "hard": [12.5, 53.1, 55.2, 62.5], "ans": [7.7, 37.4, 40.1, 50.8], "hans": [6.2, 28.1, 28.1, 46.9]},
    {"name": "GLM-4.6V", "size": "106B (12B)", "all": [15.6, 39.0, 41.6, 46.3], "hard": [6.2, 34.4, 31.2, 39.6], "ans": [6.7, 16.0, 11.8, 18.0], "hans": [6.2, 3.1, 9.4, 18.8]},
    {"name": "Qwen4-35B-A3B", "size": "35B (3B)", "all": [20.7, 75.5, 77.8, 78.6], "hard": [15.3, 62.2, 66.3, 71.2], "ans": [9.9, 53.0, 50.2, 57.0], "hans": [5.2, 54.2, 49.0, 50.0]},
    {"name": "Gemma-4-31B", "size": "31B", "all": [13.0, 64.9, 69.1, 72.1], "hard": [7.6, 47.9, 55.2, 56.9], "ans": [5.4, 32.9, 38.1, 44.9], "hans": [7.3, 24.0, 32.3, 35.4]},
    {"name": "GLM-4.6V-Flash", "size": "9B", "all": [12.7, 19.7, 31.0, 31.1], "hard": [7.3, 24.7, 37.5, 37.5], "ans": [5.3, 4.2, 7.7, 10.3], "hans": [2.1, 3.1, 10.4, 9.4]},
    {"name": "Qwen3.5-9B", "size": "9B", "all": [16.7, 51.1, 50.7, 52.9], "hard": [12.8, 39.2, 43.7, 47.6], "ans": [5.8, 18.1, 18.9, 20.7], "hans": [7.3, 11.5, 11.5, 17.7]}
  ];
  var METRIC = {
    hard: ["Perception, hard tier", "Omni-Agent raises hard-tier perception on every backbone, by 10.1 points on average."],
    all: ["Perception, all tasks", "Overall perception rises by 6.1 points on average, and GPT-6.2-sol reaches 98.1%."],
    hans: ["Answers, hard tier", "Hard-tier answer accuracy rises by 15.0 points on average; with GPT-5.4-mini it rises from 15.6% to 58.3%."],
    ans: ["Answers, all tasks", "Overall answer accuracy rises on every backbone, by 8.8 points on average."]
  };
  var tbody = document.querySelector("#res-table tbody");
  var resTitle = document.getElementById("res-title"), resNote = document.getElementById("res-note");
  function renderRes(key) {
    if (!tbody) return;
    var html = "";
    RES.forEach(function (b, n) {
      if (n === 0 || n === 3) html += '<tr class="grp"><td colspan="8">' + (n ? "Open-weight backbones" : "GPT backbones") + "</td></tr>";
      var v = b[key], best = Math.max.apply(null, v), gain = v[3] - v[1];
      html += '<tr><td class="sys">' + b.name + (b.size ? "<small>" + b.size + "</small>" : "") + '</td><td class="size">' + (b.size || "") + "</td>" + v.map(function (x, j) {
        return '<td class="num' + (j === 3 ? " omni" : "") + (x === best ? " best" : "") + '">' + x.toFixed(1) + "</td>";
      }).join("") + '<td class="bars"><div class="track" aria-hidden="true"><i class="t" data-w="' + v[1] + '"></i><i class="g" data-l="' + v[1] +
        '" data-w="' + Math.max(gain, 0) + '"></i></div></td><td class="gain">' + (gain > 0.04 ? "+" : "") + gain.toFixed(1) + "</td></tr>";
    });
    tbody.innerHTML = html;
    requestAnimationFrame(function () {
      tbody.querySelectorAll(".track i").forEach(function (i) {
        i.style.width = i.getAttribute("data-w") + "%";
        if (i.hasAttribute("data-l")) i.style.left = i.getAttribute("data-l") + "%";
      });
    });
    if (resTitle) resTitle.textContent = METRIC[key][0];
    if (resNote) resNote.textContent = METRIC[key][1];
  }
  var resBtns = document.querySelectorAll("#res-toggle button");
  resBtns.forEach(function (b) {
    b.addEventListener("click", function () {
      resBtns.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      renderRes(b.getAttribute("data-v"));
    });
  });
  renderRes("hard");

  /* hero ribbons: one signal shape per atlas family */
  var svg = document.getElementById("ribbons");
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function drawRibbons() {
    if (!svg) return;
    var W = 1400, H = 520, N = 420, lanes = 9;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var cols = ["#C8862B", "#2F7F7A", "#6E5591", "#A63A44", "#D46A3C", "#5F8A45", "#8A5A3C", "#3A4A78", "#66717C"];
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

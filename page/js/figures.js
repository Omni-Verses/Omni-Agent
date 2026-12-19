/* Interactive figures: farm example, flow of modalities to forms, formats, architecture with its demos, Mind. */
(function () {
  "use strict";
  var SHORT = { B: "Instru&shy;ments", C: "Symbols, records", D: "Biology, medicine", E: "Social behavior", F: "Earth, transport" };
  var A = window.ATLAS, OA = window.OA, U = window.UI, D = "assets/demo/";
  var $ = function (id) { return document.getElementById(id); };
  var FAM = {}, FORM = {};
  A.families.forEach(function (f) { FAM[f.id] = f; });
  A.forms.forEach(function (f) { FORM[f.id] = f; });
  var C = { native: "var(--native)", tools: "var(--tools)", sense: "#e5a548", omni: "var(--omni)" };

  /* ================= form glyphs, 40 x 40 ================= */
  var K = "#5e2028", M = "#b04448", L = "#f4ddaf";
  function rnd(s) { return function () { s = (s * 16807) % 2147483647; return s / 2147483647; }; }
  var warm = ["#fbe7c6", "#f0bd74", "#dd8556", "#b04448", "#5e2028"];
  function glyph(f) {
    var o = "", i, j, r = rnd(+f.slice(1) * 97 + 5);
    if (f === "F1") o = [["A", 12, 17], ["C", 28, 17], ["{", 12, 33], ["}", 28, 33]].map(function (t, n) { return '<text x="' + t[1] + '" y="' + t[2] + '" text-anchor="middle" font-size="14" font-weight="700" fill="' + (n < 2 ? K : M) + '">' + t[0] + "</text>"; }).join("");
    if (f === "F2") [11, 20, 29].forEach(function (y, n) { var d = ""; for (i = 0; i <= 60; i++) { var x = i / 60; d += (i ? "L" : "M") + (3 + 34 * x).toFixed(1) + " " + (y - 4.4 * Math.sin(6.28 * (3 + 2 * n) * x) * Math.exp(-(x - .5) * (x - .5) * (2 + n) * 3)).toFixed(1); } o += '<path d="' + d + '" fill="none" stroke="' + (n === 1 ? M : K) + '" stroke-width="1.6"/>'; });
    if (f === "F3") { o = '<path d="M3 29H37" stroke="' + K + '" stroke-width="1.6"/>'; [5, 10, 13, 20, 26, 29, 35].forEach(function (x) { var h = 8 + 12 * r(); o += '<path d="M' + x + " 29V" + (29 - h) + '" stroke="' + M + '" stroke-width="1.7"/><circle cx="' + x + '" cy="' + (29 - h) + '" r="2" fill="' + K + '"/>'; }); }
    if (f === "F4") for (i = 0; i < 5; i++) for (j = 0; j < 5; j++) o += '<rect x="' + (5 + i * 6.1) + '" y="' + (5 + j * 6.1) + '" width="5.6" height="5.6" fill="' + warm[Math.floor(r() * 5)] + '"/>';
    if (f === "F5") for (var k = 2; k >= 0; k--) { o += '<rect x="' + (3 + k * 5) + '" y="' + (13 - k * 5) + '" width="23" height="23" fill="#fff" stroke="#fff" stroke-width="2"/>'; for (i = 0; i < 4; i++) for (j = 0; j < 4; j++) o += '<rect x="' + (3 + k * 5 + i * 5.8) + '" y="' + (13 - k * 5 + j * 5.8) + '" width="5.3" height="5.3" fill="' + warm[Math.floor(r() * 5)] + '"/>'; }
    if (f === "F6") o = '<path d="M6 15 24 15 24 34 6 34Z" fill="' + L + '" stroke="' + K + '"/><path d="M6 15 14 7 32 7 24 15Z" fill="' + M + '" stroke="' + K + '"/><path d="M24 15 32 7 32 26 24 34Z" fill="#f2cf92" stroke="' + K + '"/><path d="M6 25 24 25 32 17" fill="none" stroke="' + K + '"/>';
    if (f === "F7") { for (i = 0; i < 46; i++) { var a = 6.28 * r(), q = 6 + 9 * Math.sqrt(r()); o += '<circle cx="' + (18 + q * Math.cos(a)).toFixed(1) + '" cy="' + (20 + q * Math.sin(a)).toFixed(1) + '" r="1.1" fill="' + K + '"/>'; } o += '<path d="M23 31 35 28 29 19Z" fill="' + M + '" fill-opacity=".85" stroke="' + K + '"/>'; }
    if (f === "F8") { var P = [[8, 28], [18, 8], [20, 24], [33, 14], [31, 31], [7, 13]]; [[0, 2], [2, 1], [1, 3], [2, 4], [3, 4], [5, 1], [5, 0]].forEach(function (e) { o += '<path d="M' + P[e[0]] + "L" + P[e[1]] + '" stroke="' + M + '" stroke-width="1.5"/>'; }); P.forEach(function (p) { o += '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="3.2" fill="' + K + '"/>'; }); }
    if (f === "F9") for (i = 0; i < 4; i++) for (j = 0; j < 5; j++) o += '<rect x="' + (5 + i * 7.6) + '" y="' + (6 + j * 5.8) + '" width="7.2" height="5.4" fill="' + (j === 0 ? M : j % 2 ? L : "#fff") + '" stroke="' + K + '" stroke-width=".6"/>';
    if (f === "F10") o = '<rect x="9" y="4" width="22" height="32" rx="2" fill="#fff" stroke="' + K + '"/><path d="M13 10H27M13 14H27M13 18H27M23 24H27M23 28H27" stroke="' + M + '" stroke-width="1.5"/><rect x="13" y="22" width="8" height="9" fill="' + L + '" stroke="' + K + '" stroke-width=".7"/>';
    if (f === "F11") { o = '<rect x="3" y="5" width="34" height="30" rx="3" fill="#fbf5ec" stroke="' + K + '" stroke-dasharray="3 1.6"/><path d="M6 14q3-7 6 0t6 0" fill="none" stroke="' + K + '" stroke-width="1.5"/>'; for (i = 0; i < 3; i++) for (j = 0; j < 3; j++) o += '<rect x="' + (23 + i * 3.8) + '" y="' + (8 + j * 3.8) + '" width="3.4" height="3.4" fill="' + warm[(i + j) % 4] + '"/>'; for (j = 0; j < 3; j++) o += '<rect x="7" y="' + (22 + j * 3.4) + '" width="26" height="3.1" fill="' + (j % 2 ? L : "#fff") + '" stroke="' + K + '" stroke-width=".5"/>'; }
    return '<svg class="gl" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="8" fill="#fffaf2"/>' + o + "</svg>";
  }
  U.glyph = glyph;

  /* ================= shared audio with a playhead ================= */
  var audio = null, stopAt = null, views = [];
  function player() {
    if (!audio) {
      audio = new Audio(D + "farm.mp3"); audio.preload = "auto";
      ["play", "pause", "ended"].forEach(function (e) { audio.addEventListener(e, sync); });
      audio.addEventListener("timeupdate", function () { if (stopAt !== null && audio.currentTime >= stopAt) { audio.pause(); stopAt = null; } });
    }
    return audio;
  }
  function sync() {
    var on = audio && !audio.paused, t = audio ? audio.currentTime : 0;
    views.forEach(function (v) {
      v.classList.toggle("playing", on); v.classList.toggle("paused", !on && t > 0);
      v.querySelector(".head").style.left = 100 * t / OA.farm.dur + "%";
      var b = v.querySelector(".play"); if (b) { b.querySelector("path").setAttribute("d", on ? "M9.5 8.5v9M15.5 8.5v9" : "M10.5 8.2v9.6l8-4.8z"); b.querySelector("span").textContent = Math.floor(t / 60) + ":" + ("0" + Math.floor(t % 60)).slice(-2) + " / 2:00"; }
    });
    if (on) requestAnimationFrame(sync);
  }
  function toggle() { var p = player(); stopAt = null; if (p.paused) p.play(); else p.pause(); }
  function seek(t, end) { var p = player(); stopAt = end || null; p.currentTime = t; p.play(); }
  var PLAY = '<button type="button" class="play" aria-label="Play or pause"><svg viewBox="0 0 26 26"><circle cx="13" cy="13" r="13" fill="#e5a548"/><path d="M10.5 8.2v9.6l8-4.8z" fill="#2a0f14" stroke="#2a0f14" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/></svg><span>0:00 / 2:00</span></button>';
  var EV = [["sheep", "#ffb347"], ["cow", "#f0796f"], ["rooster", "#63cabb"]];
  function lanes(top, only) {
    return EV.map(function (e, i) {
      return '<div class="lane" style="top:' + (top + i * 26) + 'px" data-k="' + e[0] + '"><b style="color:' + e[1] + '">' + e[0] + "</b>" + OA.farm.ev[e[0]].map(function (s) {
        return '<button type="button" data-s="' + s[0] + "," + s[1] + '" aria-label="' + e[0] + " at " + s[0] + ' s, play" data-tip="' + e[0] + " <b>" + s[0].toFixed(1) + " s</b>" + '" style="left:' + (100 * s[0] / OA.farm.dur) + "%;width:max(7px," + (100 * (s[1] - s[0]) / OA.farm.dur) + "%);background:" + e[1] + '"></button>';
      }).join("") + "</div>";
    }).join("");
  }
  function bindView(v) {
    views.push(v);
    v.addEventListener("click", function (e) {
      var s = e.target.closest("[data-s]"); if (s) { var p = s.getAttribute("data-s").split(","); return seek(Math.max(0, +p[0] - .3), +p[1] + .6); }
      if (e.target.closest(".play")) return toggle();
      var b = v.getBoundingClientRect(); seek((e.clientX - b.left) / b.width * OA.farm.dur);
    });
    U.tips(v);
  }

  /* ================= 02 example ================= */
  (function () {
    var box = $("farm"); if (!box) return;
    var Q = ["How many channels?", "Which animal calls most often?", "When does the rooster crow?", "Time between its first and last call?"];
    var S = [
      { n: "Native LLM", ok: [0, 0, 0, 0], a: ["no answer", "no answer", "no answer", "no answer"] },
      { n: "Tools-only agent", ok: [1, 0, 1, 0], a: ["2", "cow", "54 s", "83 s"] },
      { n: "Omni-Agent", ok: [1, 1, 1, 1], a: ["2", "sheep", "53.6 s", "91.8 s"] }];
    S[0].why = "Audio is rejected"; S[1].why = "Header and energy"; S[2].why = "Events, then listening";
    var env = OA.farm.env, n = env.length, up = "", dn = "";
    env.forEach(function (v, i) { up += (i ? "L" : "M") + i + " " + (76 - 66 * Math.sqrt(v)).toFixed(1); dn = "L" + i + " " + (76 + 66 * Math.sqrt(v)).toFixed(1) + dn; });
    box.innerHTML = '<div class="sysbar" role="group" aria-label="System, all on GPT-5.5">' + S.map(function (s, i) {
        return '<button type="button" aria-pressed="' + (i === 2) + '" data-i="' + i + '">' + s.n + '<span class="dots">' + s.ok.map(U.mark).join("") + "</span></button>"; }).join("") + "</div>" +
      '<div class="farm-view" id="farm-view">' + PLAY + '<div class="head"></div>' +
      '<div class="lay"><div class="msg"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12 13 19H7v10h6l9 7zM31 19l10 10M41 19 31 29"/></svg><span>farm.flac is not an accepted input</span></div></div>' +
      '<div class="lay"><svg class="env" viewBox="0 0 ' + n + ' 152" preserveAspectRatio="none" aria-hidden="true"><path d="' + up + dn + 'Z" fill="#c98f86"/></svg><div class="meta"><code>FLAC</code><code>2 channels</code><code>' + (OA.farm.sr / 1000) + ' kHz</code><code>120 s</code><code>energy envelope</code></div></div>' +
      '<div class="lay on"><img class="spec" src="' + D + 'farm.webp" width="1800" height="280" alt="Spectrogram of the farm recording, 0 to 6 kHz">' + lanes(164) + "</div></div>" +
      '<div class="qa" id="farm-qa"></div>';
    var v = $("farm-view"), qa = $("farm-qa"), lay = v.querySelectorAll(".lay");
    function set(i) {
      U.press(box, ".sysbar button", box.querySelectorAll(".sysbar button")[i]);
      lay.forEach(function (l, j) { l.classList.toggle("on", j === i); });
      qa.innerHTML = Q.map(function (q, j) { return "<div><span>" + q + "</span><b" + (i === 0 ? ' class="no"' : "") + ">" + S[i].a[j] + "</b>" + U.mark(S[i].ok[j]) + "</div>"; }).join("");
    }
    box.querySelector(".sysbar").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) set(+b.getAttribute("data-i")); });
    bindView(v); set(2);

    var tr = $("intro-bars");
    tr.innerHTML = Object.keys(OA.intro).map(function (k) {
      return '<div class="card"><h4>' + k + " (%)</h4>" + OA.intro[k].map(function (x, i) {
        return '<div class="hb"><span>' + ["Native", "Tools-only", "Omni-Agent"][i] + '</span><div class="bar"><i style="background:' + [C.native, C.tools, C.omni][i] + '" data-w="' + x + '"></i></div><b>' + Math.round(x) + "</b></div>"; }).join("") + "</div>";
    }).join("");
    U.once(tr, function () { tr.querySelectorAll("[data-w]").forEach(function (i) { i.style.width = i.getAttribute("data-w") + "%"; }); });
  })();

  /* ================= flow diagrams: ribbons between HTML nodes ================= */
  function ribbon(x0, a0, a1, x1, b0, b1) {
    var m = (x1 - x0) * 0.45;
    return "M" + x0 + " " + a0 + "C" + (x0 + m) + " " + a0 + " " + (x1 - m) + " " + b0 + " " + x1 + " " + b0 + "L" + x1 + " " + b1 + "C" + (x1 - m) + " " + b1 + " " + (x0 + m) + " " + a1 + " " + x0 + " " + a1 + "Z";
  }
  function redraw(el, fn) { fn(); if ("ResizeObserver" in window) new ResizeObserver(fn).observe(el); if (document.fonts) document.fonts.ready.then(fn); }

  /* 03a: families -> forms -> operators */
  (function () {
    var box = $("sankey"); if (!box) return;
    var mods = A.mods.filter(function (m) { return !m.oos; }), flow = {}, nf = {}, nm = {};
    A.mods.forEach(function (m) { nf[m.fam] = (nf[m.fam] || 0) + 1; });
    mods.forEach(function (m) { flow[m.fam + m.form] = (flow[m.fam + m.form] || 0) + 1; nm[m.form] = (nm[m.form] || 0) + 1; });
    var REP = { A: "A02", B: "B04", C: "C13", D: "D06", E: "E02", F: "F04", G: "G01", H: "H01", I: "I01" };
    var ALL = A.forms.map(function (f) { return f.id; });
    var OPS = [["Structure cards", ALL, "var(--cards)"], ["Python sandbox", ALL, "#a06c4a"], ["Signal engine", ["F2", "F3"], "var(--rose)"], ["Perception tools", ["F2", "F4", "F5", "F6", "F7", "F10"], "#d07a3a"], ["Perception experts", ["F2", "F4", "F5"], "var(--teal)"]];
    box.innerHTML = '<div class="fl sk" id="sk"><svg aria-hidden="true"></svg>' +
      '<div class="col"><div class="hd">9 families</div>' + A.families.map(function (f) { return '<button type="button" class="nd fam" data-n="' + f.id + '" style="background:' + f.color + '"><img src="assets/modalities/' + REP[f.id] + '.webp" alt="" width="34" height="34"><span class="lg">' + f.name + '</span><span class="sm">' + (SHORT[f.id] || f.name) + "</span><b>" + nf[f.id] + "</b></button>"; }).join("") + "</div>" +
      '<div class="col"><div class="hd">11 forms</div>' + A.forms.map(function (f) { return '<button type="button" class="nd form" data-n="' + f.id + '">' + glyph(f.id) + f.name + "<b>" + nm[f.id] + "</b></button>"; }).join("") + "</div>" +
      '<div class="col"><div class="hd">Sense operators</div><div class="ophd">' + OPS.map(function (o) { return '<span style="color:' + o[2] + '">' + o[0] + "</span>"; }).join("") + '</div><div class="ops">' +
      OPS.map(function (o, i) { return '<div class="op" data-o="' + i + '" style="color:' + o[2] + '"></div>'; }).join("") + "</div></div></div>" +
      '<div class="rail" id="sk-rail" aria-live="polite"></div>';
    var sk = $("sk"), svg = sk.querySelector("svg"), rail = $("sk-rail"), pin = "F2";
    function rel(e) { var a = sk.getBoundingClientRect(), b = e.getBoundingClientRect(); return { l: b.left - a.left, r: b.right - a.left, t: b.top - a.top, h: b.height }; }
    function draw() {
      var F = {}, G = {}, T = 4.4;
      sk.querySelectorAll(".nd").forEach(function (n) { (n.classList.contains("fam") ? F : G)[n.getAttribute("data-n")] = rel(n); });
      var of = {}, om = {}, s = "";
      A.families.forEach(function (f) { var c = mods.filter(function (m) { return m.fam === f.id; }).length; F[f.id].T = Math.min(T, (F[f.id].h - 6) / c); of[f.id] = F[f.id].t + F[f.id].h / 2 - c * F[f.id].T / 2; });
      A.forms.forEach(function (f) { G[f.id].T = Math.min(T, (G[f.id].h - 4) / nm[f.id]); om[f.id] = G[f.id].t + G[f.id].h / 2 - nm[f.id] * G[f.id].T / 2; });
      A.families.forEach(function (f) { A.forms.forEach(function (g) {
        var v = flow[f.id + g.id]; if (!v) return; var a = v * F[f.id].T, b = v * G[g.id].T;
        s += '<path data-l="' + f.id + " " + g.id + '" fill="' + f.color + '" fill-opacity=".5" style="pointer-events:auto" data-tip="' + f.name + " → " + g.name + " <b>" + v + '</b>" d="' + ribbon(F[f.id].r - 2, of[f.id], of[f.id] + a, G[g.id].l + 2, om[g.id], om[g.id] + b) + '"/>';
        of[f.id] += a; om[g.id] += b; }); });
      var x1 = sk.offsetWidth - 6;
      A.forms.forEach(function (g) { var y = G[g.id].t + G[g.id].h / 2; s += '<path data-g="' + g.id + '" d="M' + G[g.id].r + " " + y + "H" + x1 + '" stroke="var(--line-2)" fill="none"/>'; });
      svg.setAttribute("viewBox", "0 0 " + sk.offsetWidth + " " + sk.offsetHeight); svg.innerHTML = s;
      sk.querySelectorAll(".op").forEach(function (o) {
        var i = +o.getAttribute("data-o"), top = rel(o).t;
        o.innerHTML = A.forms.map(function (g) { var full = OPS[i][1].indexOf(g.id) >= 0; if (!full && g.id !== "F11") return ""; return '<span class="opdot' + (full ? " full" : "") + '" data-g="' + g.id + '" data-tip="' + OPS[i][0] + " · " + g.name + (full ? "" : " (on its parts)") + '" style="top:' + (G[g.id].t + G[g.id].h / 2 - top) + 'px"></span>'; }).join("");
      });
      light(pin);
    }
    function light(id) {
      var on = !!id, fam = id && id[0] !== "F" || id === "F", forms = {}, fs = {};
      if (on) mods.forEach(function (m) { if ((fam ? m.fam : m.form) === id) { forms[m.form] = 1; fs[m.fam] = 1; } });
      sk.classList.toggle("fading", on);
      sk.querySelectorAll(".nd").forEach(function (n) { var k = n.getAttribute("data-n"); n.classList.toggle("lit", on && !!(n.classList.contains("fam") ? fs[k] : forms[k])); });
      svg.querySelectorAll("[data-l]").forEach(function (p) { p.classList.toggle("lit", p.getAttribute("data-l").split(" ")[fam ? 0 : 1] === id); });
      svg.querySelectorAll("[data-g]").forEach(function (p) { p.style.stroke = on && forms[p.getAttribute("data-g")] && !fam ? "var(--brand)" : ""; });
      sk.querySelectorAll(".opdot").forEach(function (p) { p.classList.toggle("lit", on && !!forms[p.getAttribute("data-g")]); });
      if (on) rail.innerHTML = mods.filter(function (m) { return (fam ? m.fam : m.form) === id; }).map(function (m) { return '<figure data-m="' + m.id + '" style="--c:' + FAM[m.fam].color + '"><img src="assets/modalities/' + m.id + '.webp" alt="" width="74" height="56" loading="lazy">' + m.name + "</figure>"; }).join("");
    }
    function id(n) { return n.getAttribute("data-n"); }
    sk.addEventListener("pointerover", function (e) { var n = e.target.closest(".nd"); if (n && e.pointerType !== "touch") light(id(n)); });
    sk.addEventListener("pointerleave", function () { light(pin); });
    sk.addEventListener("click", function (e) { var n = e.target.closest(".nd"); if (n) { pin = id(n); light(pin); } });
    sk.addEventListener("focusin", function (e) { var n = e.target.closest(".nd"); if (n && n.matches(":focus-visible")) light(id(n)); });
    rail.addEventListener("click", function (e) { var f = e.target.closest("figure"); if (f) document.dispatchEvent(new CustomEvent("atlas:select", { detail: f.getAttribute("data-m") })); });
    U.tips(sk); redraw(sk, draw);
  })();

  /* 03b: modality -> form -> format */
  (function () {
    var box = $("levels"); if (!box) return;
    var MOD = [["ecg", "D14", "ECG", "cardiac potential"], ["seis", "F02", "Seismogram", "ground motion"], ["vid", "A03", "Video", "visible light"], ["rad", "B07", "Weather radar", "precipitation echo"], ["nwb", "D24", "Neuro&shy;physiology", "neural activity"]];
    var FRM = ["F2", "F5", "F11"];
    var FMT = [["ecg", "F2", "WFDB 212", "39 33 A2 39 33 A2"], ["ecg", "F2", "EDF+", "30 20 20 20 20 20"], ["ecg", "F2", "CSV", "6C 65 61 64 5F 49"], ["seis", "F2", "miniSEED", "30 30 30 30 30 31"], ["vid", "F5", "MP4", "66 74 79 70 69 73"], ["rad", "F5", "NEXRAD L2", "41 52 32 56 30 30"], ["rad", "F5", "ODIM / HDF5", "89 48 44 46 0D 0A"], ["nwb", "F11", "NWB / HDF5", "89 48 44 46 0D 0A"]];
    var form = { ecg: "F2", seis: "F2", vid: "F5", rad: "F5", nwb: "F11" }, col = {};
    MOD.forEach(function (m) { col[m[0]] = m[0] === "nwb" ? "#7d2b33" : FAM[m[1][0]].color; });
    function ascii(h) { return h.split(" ").map(function (x) { var c = parseInt(x, 16); return c > 31 && c < 127 ? String.fromCharCode(c) : "·"; }).join("").replace(/ /g, "␣"); }
    box.innerHTML = '<div class="fl lv" id="lv"><svg aria-hidden="true"></svg><div class="col"><div class="hd">Modality</div>' + MOD.map(function (m) { return '<button type="button" class="nd" data-k="' + m[0] + '" style="border-color:' + col[m[0]] + '"><img src="assets/modalities/' + m[1] + '.webp" alt="" width="34" height="34"><span>' + m[2] + "<small>" + m[3] + "</small></span></button>"; }).join("") +
      '</div><div class="col"><div class="hd">Form</div>' + FRM.map(function (f) { return '<button type="button" class="nd" data-k="' + f + '">' + glyph(f) + FORM[f].name + "</button>"; }).join("") + '</div><div class="col"><div class="hd">Format</div>' +
      FMT.map(function (f, i) { return '<button type="button" class="nd" data-k="' + i + '" style="border-color:' + col[f[0]] + '" data-tip="First bytes as text: <b>' + ascii(f[3]) + "</b>" + (i > 5 ? "<br>Same HDF5 signature, two modalities" : "") + '">' + f[2] + '<span class="hex">' + f[3] + "</span></button>"; }).join("") + "</div></div>";
    var lv = $("lv"), svg = lv.querySelector("svg");
    function hit(k, m, f, i) { return k === m || k === f || k === String(i); }
    function draw() {
      var R = {}, a = lv.getBoundingClientRect(), s = "", off = {}, offL = {};
      lv.querySelectorAll(".nd").forEach(function (n) { var b = n.getBoundingClientRect(); R[n.getAttribute("data-k")] = { l: b.left - a.left, r: b.right - a.left, t: b.top - a.top, h: b.height }; });
      FRM.forEach(function (f) { var n = FMT.filter(function (x) { return x[1] === f; }).length, r = R[f], nl = MOD.filter(function (m) { return form[m[0]] === f; }).length; r.g = r.h * 0.84 / n; r.gl = r.h * 0.84 / nl; off[f] = offL[f] = r.t + r.h * 0.08; });
      MOD.forEach(function (m) { var f = form[m[0]], q = R[m[0]], r = R[f]; s += '<path data-m="' + m[0] + '" fill="' + col[m[0]] + '" fill-opacity=".42" d="' + ribbon(q.r - 1, q.t + q.h * .25, q.t + q.h * .75, r.l + 1, offL[f], offL[f] + r.gl) + '"/>'; offL[f] += r.gl; });
      FMT.forEach(function (x, i) { var r = R[x[1]], q = R[i]; s += '<path data-m="' + x[0] + '" data-i="' + i + '" fill="' + col[x[0]] + '" fill-opacity=".42" d="' + ribbon(r.r - 1, off[x[1]], off[x[1]] + r.g, q.l + 1, q.t + q.h * .2, q.t + q.h * .8) + '"/>'; off[x[1]] += r.g; });
      svg.setAttribute("viewBox", "0 0 " + lv.offsetWidth + " " + lv.offsetHeight); svg.innerHTML = s;
    }
    function light(k) {
      lv.classList.toggle("fading", k !== null); if (k === null) { lv.querySelectorAll(".lit").forEach(function (x) { x.classList.remove("lit"); }); return; }
      var ms = {}, fs = {}, is = {};
      FMT.forEach(function (x, i) { if (hit(k, x[0], x[1], i) || ((k === "6" || k === "7") && i > 5)) { ms[x[0]] = fs[x[1]] = is[i] = 1; } });
      lv.querySelectorAll(".nd").forEach(function (n) { var q = n.getAttribute("data-k"); n.classList.toggle("lit", !!(ms[q] || fs[q] || is[q])); });
      svg.querySelectorAll("path").forEach(function (p) { var i = p.getAttribute("data-i"); p.classList.toggle("lit", i === null ? !!ms[p.getAttribute("data-m")] : !!is[i]); });
    }
    lv.addEventListener("pointerover", function (e) { var n = e.target.closest(".nd"); light(n ? n.getAttribute("data-k") : null); });
    lv.addEventListener("pointerleave", function () { light(null); });
    lv.addEventListener("focusin", function (e) { var n = e.target.closest(".nd"); if (n) light(n.getAttribute("data-k")); });
    U.tips(lv); redraw(lv, draw);
  })();

  /* ================= 04 architecture ================= */
  function ecgPath(w, h, pad, v) {
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v);
    return { y: function (x) { return h - pad - (x - lo) / (hi - lo) * (h - 2 * pad); }, x: function (i) { return i / (v.length - 1) * w; }, lo: lo, hi: hi };
  }
  function pathOf(v, s) { return v.map(function (q, i) { return (i ? "L" : "M") + s.x(i).toFixed(1) + " " + s.y(q).toFixed(1); }).join(""); }
  (function () {
    var box = $("arch"); if (!box) return;
    var FILES = [["D05", ".nii.gz"], ["B03", ".bin"], ["B07", ".ar2v"], ["D14", ".dat"], ["B20", ".tif"], ["A04", ".wav"], ["D15", ".edf"], ["C11", ".ply"]];
    var e = OA.ecg.v, s = ecgPath(260, 84, 14, e);
    var OPS = [["decode", "Verified decoding", '<span class="pic" style="background-image:url(' + D + 'dem.webp)"></span>'],
      ["signal", "Signal engine", '<span class="pic" style="background:#fdf5e8"><svg viewBox="0 0 260 84" preserveAspectRatio="none"><path d="' + pathOf(e, s) + '" fill="none" stroke="#8a2d3b" stroke-width="1.6" vector-effect="non-scaling-stroke"/>' + OA.ecg.pk.map(function (p) { return '<circle cx="' + s.x(p) + '" cy="' + (s.y(e[p]) - 6) + '" r="3" fill="#e5a548"/>'; }).join("") + "</svg></span>"],
      ["zoom", "Coarse to fine", '<span class="pic" style="background-image:url(' + D + 'map_mid.webp);background-size:330%;background-position:56% 73%"></span>'],
      ["expert", "Perception experts", '<span class="pic" style="background-image:url(' + D + 'farm.webp);background-size:260% 100%;background-position:24% 0"></span>']];
    var HOOK = [["turn.start", [["cards", "s", 1], ["perceive", "s", 1], ["Mind", "m", 2]]], ["request.before", [["perceive", "s", 1], ["image window", "", 0]]], ["request.error", [["retry", "", 0]]], ["tool.before", [["sandbox", "", 0]]], ["tool.after", [["spill", "", 0]]], ["turn.end.before", [["Mind", "m", 2]]], ["turn.end", [["traces", "", 0]]]];
    var dots = function (c, k) { return [0, 1, 2, 3].map(function (j) { return '<i style="background:' + ["#8a2d3b", "#b04448", "#e5a548"][(j + k) % 3] + '"></i>'; }).join(""); };
    box.innerHTML = '<div class="a-files">' + FILES.map(function (f) { return '<figure><img src="assets/modalities/' + f[0] + '.webp" alt="" width="60" height="60">' + f[1] + "</figure>"; }).join("") + "</div>" +
      '<div class="a-link"><svg viewBox="0 0 46 20"><path class="dash" d="M4 10H34" stroke="#b04448"/><path d="M33 4l8 6-8 6" fill="none" stroke="#b04448" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>' +
      '<div class="a-sense"><div class="a-hd">Sense</div><div class="a-ops">' + OPS.map(function (o, i) { return '<button type="button" class="a-op" data-p="' + o[0] + '" aria-pressed="' + !i + '">' + o[2] + o[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="a-core"><svg viewBox="0 0 150 340" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><path class="dash" d="M8 92C40 60 66 62 74 106" stroke="#b04448"/><path d="M67 98l7 10 6-11" fill="none" stroke="#b04448" stroke-width="2.4" stroke-linecap="round"/><text x="62" y="54" fill="var(--rose)" text-anchor="middle">evidence</text>' +
      '<path class="dash" d="M74 234C66 280 40 280 8 250" stroke="#d08a2a"/><path d="M10 262 6 249l13 1" fill="none" stroke="#d08a2a" stroke-width="2.4" stroke-linecap="round"/><text x="62" y="300" fill="#d08a2a" text-anchor="middle">queries</text><path class="dash" d="M130 170H142" stroke="#b04448"/></svg><div class="core">Any LLM<small>unmodified</small></div></div>' +
      '<button type="button" class="a-mind" id="a-mind"><span class="a-hd">Mind</span><span class="trk">' + [["main", "var(--rose)"], ["replica 1", "var(--teal)"], ["replica 2", "var(--teal)"]].map(function (t, k) { return '<div style="color:' + t[1] + '">' + t[0] + dots(t[1], k) + "</div>"; }).join("") + '</span><span class="a-arrow">▾</span><span class="a-step">Compare<span>' + [1, 0, 1, 0].map(U.mark).join("") + '</span></span><span class="a-arrow">▾</span><span class="a-step j">Judge re-measures on the files</span><span class="a-arrow">▾</span><span class="a-ans">Verified answer</span></button>' +
      '<div class="kernel"><div class="top">Kernel <div class="seg" id="preset" role="group" aria-label="Preset">' + ["tools", "sense", "omni"].map(function (p, i) { return '<button type="button" data-l="' + i + '" aria-pressed="' + (i === 2) + '">' + p + "</button>"; }).join("") + '</div></div><div class="hooks">' +
      HOOK.map(function (h) { return '<div class="hook">' + h[0] + "<i></i>" + h[1].map(function (p) { return '<span class="' + p[1] + '" data-l="' + p[2] + '">' + p[0] + "</span>"; }).join("") + "</div>"; }).join("") + "</div></div>";
    $("preset").addEventListener("click", function (ev) {
      var b = ev.target.closest("button"); if (!b) return; U.press(this, "button", b); var l = +b.getAttribute("data-l");
      box.querySelectorAll(".hook span").forEach(function (x) { x.classList.toggle("off", +x.getAttribute("data-l") > l); });
      box.querySelector(".a-sense").style.opacity = l < 1 ? .3 : 1; $("a-mind").style.opacity = l < 2 ? .3 : 1;
    });
    box.querySelector(".a-ops").addEventListener("click", function (ev) { var b = ev.target.closest("button"); if (!b) return; U.press(this, "button", b); part(b.getAttribute("data-p")); var r = $("part").getBoundingClientRect(); if (r.top > window.innerHeight - 200) $("part").scrollIntoView({ behavior: U.reduce ? "auto" : "smooth", block: "center" }); });
    $("a-mind").addEventListener("click", function () { $("mind").scrollIntoView({ behavior: U.reduce ? "auto" : "smooth", block: "center" }); document.dispatchEvent(new Event("mind:play")); });
    U.once($("part"), function () { part("decode"); }, "400px 0px");
  })();

  var DEMO = {}, live = null;
  function part(k) { var box = $("part"); if (live && live.stop) live.stop(); views = views.filter(function (v) { return !box.contains(v); }); if (audio) audio.pause(); box.innerHTML = ""; live = DEMO[k](box); }

  /* ---- verified decoding: the bytes as a relief, under five readings ---- */
  var demP = null;
  DEMO.decode = function (box) {
    var R = [["int16, big-endian", 0.0067], ["uint8 × 2 channels", 0.13], ["int16, little-endian", 0.26], ["uint8", 1.5], ["uint16, little-endian", 2.57]];
    var lo = Math.log10(0.003), hi = Math.log10(4), cur = 0, hex = OA.dem.head;
    box.innerHTML = '<div class="part"><div class="side"><h3>25,934,402 bytes, no header</h3><div class="bytes" id="d-hex"></div>' +
      R.map(function (r, i) { return '<button type="button" class="opt' + (i ? "" : " win") + '" data-i="' + i + '" aria-pressed="' + !i + '">' + r[0] + "<code>" + (i ? "" : "roughness ") + r[1] + '</code><span class="bar"><i style="width:' + (100 * (Math.log10(r[1]) - lo) / (hi - lo)).toFixed(0) + '%"></i></span></button>'; }).join("") +
      '<div class="verdict">' + U.mark(1) + '<span>19.8× smoother than the runner-up</span></div></div><div class="view" id="d-view"><canvas aria-label="Relief of the decoded bytes. Drag to rotate."></canvas><div class="cap"><code id="d-cap"></code></div></div></div>';
    function bytes(i) { var w = i === 3 ? 1 : 2, o = ""; for (var j = 0; j < 36; j += 2 * w) o += "<i>" + hex.slice(j, j + 2 * w).replace(/(..)(?=.)/g, "$1 ").toUpperCase() + "</i> "; $("d-hex").innerHTML = o + "…"; }
    bytes(0);
    var api = null, dead = false;
    demP = demP || fetch(D + "dem.bin").then(function (r) { return r.arrayBuffer(); });
    demP.then(function (b) { if (dead) return; try { api = relief($("d-view").querySelector("canvas"), b, $("d-cap")); } catch (e) { $("d-view").style.background = "url(" + D + "dem.webp) center / cover"; } if (api) api.set(cur); });
    box.querySelector(".side").addEventListener("click", function (e) { var b = e.target.closest(".opt"); if (!b) return; cur = +b.getAttribute("data-i"); U.press(box, ".opt", b); bytes(cur); if (api) api.set(cur); });
    return { stop: function () { dead = true; if (api) api.stop(); } };
  };

  function relief(cv, buf, cap) {
    var gl = cv.getContext("webgl2", { antialias: true, alpha: false }); if (!gl) throw new Error("no webgl2");
    var W = OA.dem.w, H = OA.dem.h, S = 2, NX = W / S, NY = H / S, dv = new DataView(buf), u8 = new Uint8Array(buf);
    var read = [function (r, c) { return dv.getInt16(2 * (r * W + c), false); }, function (r, c) { return u8[2 * (r * W + c)]; }, function (r, c) { return dv.getInt16(2 * (r * W + c), true); }, function (r, c) { return u8[2 * r * W + c + W / 2]; }, function (r, c) { return dv.getUint16(2 * (r * W + c), true); }];
    function layer(i) {
      var z = new Float32Array(NX * NY), r, c; for (r = 0; r < NY; r++) for (c = 0; c < NX; c++) z[r * NX + c] = read[i](r * S, c * S);
      var s = Float32Array.from(z).sort(), a = s[Math.floor(s.length * .01)], b = s[Math.floor(s.length * .998)]; for (r = 0; r < z.length; r++) z[r] = Math.min(1.04, Math.max(0, (z[r] - a) / (b - a || 1)));
      return z;
    }
    var prog = gl.createProgram();
    [[gl.VERTEX_SHADER, "#version 300 es\nlayout(location=0) in float a; layout(location=1) in float b; uniform float uK,uNX,uNY,uY,uP,uA; out vec3 P; out float h;\nvoid main(){ int i=gl_VertexID; float c=float(i%int(uNX)),r=float(i/int(uNX)); h=mix(a,b,uK); vec3 p=vec3((c/(uNX-1.)-.5)*1.42,h*.40-.15,(r/(uNY-1.)-.5)*1.0); P=p; float cy=cos(uY),sy=sin(uY),cp=cos(uP),sp=sin(uP); p=vec3(cy*p.x+sy*p.z,p.y,-sy*p.x+cy*p.z); p=vec3(p.x,cp*p.y-sp*p.z,sp*p.y+cp*p.z); float w=1.75-p.z; gl_Position=vec4(p.x*3.0/max(uA,1.25),p.y*3.0+.1,(w-1.)*.6*w*.5-.0*w,w); gl_Position.z=((w-.2)/3.4*2.-1.)*w; }"],
     [gl.FRAGMENT_SHADER, "#version 300 es\nprecision highp float; in vec3 P; in float h; out vec4 o; vec3 ramp(float t){ vec3 c[7]=vec3[](vec3(.17,.29,.23),vec3(.36,.5,.33),vec3(.73,.65,.41),vec3(.69,.48,.29),vec3(.54,.42,.36),vec3(.91,.9,.89),vec3(1.)); float x=clamp(t,0.,1.)*6.; int i=int(min(x,5.)); return mix(c[i],c[i+1],x-float(i)); }\nvoid main(){ vec3 n=normalize(cross(dFdx(P),dFdy(P))); if(n.y<0.) n=-n; float l=clamp(dot(n,normalize(vec3(-.55,.62,-.45))),0.,1.); vec3 c=ramp(h)*(.34+.95*l); o=vec4(pow(c,vec3(.92)),1.); }"]].forEach(function (s) {
      var x = gl.createShader(s[0]); gl.shaderSource(x, s[1]); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); gl.attachShader(prog, x); });
    gl.linkProgram(prog); gl.useProgram(prog);
    var u = {}; ["uK", "uNX", "uNY", "uY", "uP", "uA"].forEach(function (n) { u[n] = gl.getUniformLocation(prog, n); });
    var idx = new Uint32Array((NX - 1) * (NY - 1) * 6), k = 0;
    for (var r = 0; r < NY - 1; r++) for (var c = 0; c < NX - 1; c++) { var i = r * NX + c; idx[k++] = i; idx[k++] = i + NX; idx[k++] = i + 1; idx[k++] = i + 1; idx[k++] = i + NX; idx[k++] = i + NX + 1; }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    var bufs = {}, from = 0, to = 0, K = 1, yaw = -0.5, pit = 0.62, vy = 0, d = null, raf = 0, on = true, last = performance.now(), seen = true;
    function vb(i) { if (!bufs[i]) { bufs[i] = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bufs[i]); gl.bufferData(gl.ARRAY_BUFFER, layer(i), gl.STATIC_DRAW); } return bufs[i]; }
    function attr(l, b) { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 1, gl.FLOAT, false, 0, 0); }
    function draw(now) {
      raf = 0; if (!on) return; var dt = Math.min((now - last) / 1000, .05); last = now;
      if (!d) { vy += ((U.reduce ? 0 : .16) - vy) * (1 - Math.exp(-dt * 2)); yaw += vy * dt; } if (K < 1) K = Math.min(1, K + dt * 1.1);
      var p = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(cv.clientWidth * p), h = Math.round(cv.clientHeight * p); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
      gl.viewport(0, 0, w, h); gl.clearColor(.10, .04, .055, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
      attr(0, vb(from)); attr(1, vb(to)); gl.uniform1f(u.uK, K * K * (3 - 2 * K)); gl.uniform1f(u.uNX, NX); gl.uniform1f(u.uNY, NY); gl.uniform1f(u.uY, yaw); gl.uniform1f(u.uP, pit); gl.uniform1f(u.uA, w / h);
      gl.drawElements(gl.TRIANGLES, idx.length, gl.UNSIGNED_INT, 0);
      if (seen && (!U.reduce || d || K < 1)) kick();
    }
    function kick() { if (!raf && on) raf = requestAnimationFrame(draw); }
    cv.addEventListener("pointerdown", function (e) { d = { x: e.clientX, y: e.clientY, yaw: yaw, pit: pit, t: performance.now(), lx: e.clientX }; cv.setPointerCapture(e.pointerId); cv.style.cursor = "grabbing"; kick(); });
    cv.addEventListener("pointermove", function (e) { if (!d) return; var n = performance.now(); yaw = d.yaw + (e.clientX - d.x) * .008; vy = .6 * vy + .4 * (e.clientX - d.lx) * .008 / Math.max((n - d.t) / 1000, .004); d.lx = e.clientX; d.t = n; if (e.pointerType !== "touch") pit = Math.max(.12, Math.min(1.45, d.pit + (e.clientY - d.y) * .006)); kick(); });
    ["pointerup", "pointercancel"].forEach(function (t) { cv.addEventListener(t, function () { if (d && performance.now() - d.t > 90) vy = 0; d = null; vy = Math.max(-4, Math.min(4, vy)); cv.style.cursor = ""; kick(); }); });
    var io = new IntersectionObserver(function (es) { seen = es[0].isIntersecting; last = performance.now(); if (seen) kick(); }); io.observe(cv);
    var TX = ["Mount Everest, 8,748 m at 27.989° N, 86.926° E", "two byte planes, no terrain", "bytes swapped, no terrain", "half samples, no terrain", "bytes swapped, no terrain"];
    return { set: function (i) { if (i !== to) { from = to; to = i; K = U.reduce ? 1 : 0; } cap.textContent = TX[i]; last = performance.now(); kick(); }, stop: function () { on = false; io.disconnect(); var x = gl.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); } };
  }

  /* ---- signal engine: an ECG behind a handle, with an adjustable peak query ---- */
  DEMO.signal = function (box) {
    var v = OA.ecg.v, n = v.length, W = 900, H = 420, s = ecgPath(W, H, 60, v), srt = v.slice().sort(function (a, b) { return a - b; }), med = srt[n >> 1], top = srt[Math.floor(n * .995)];
    box.innerHTML = '<div class="part"><div class="side"><h3>Handle S1, two-lead ECG</h3><div class="rng"><label for="s-r">Peak threshold <code id="s-v"></code></label><input type="range" id="s-r" min="5" max="95" value="45"></div><div class="big" id="s-n"></div><div class="big" id="s-b"></div></div>' +
      '<div class="view light"><svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" id="s-svg"><g stroke="var(--line)">' + [1, 2, 3, 4, 5].map(function (i) { return '<path d="M' + i * W / 6 + " 0V" + H + '" vector-effect="non-scaling-stroke"/>'; }).join("") + '</g><path id="s-th" stroke="#e5a548" stroke-width="2" stroke-dasharray="7 6" vector-effect="non-scaling-stroke"/><path id="s-p" d="' + pathOf(v, s) + '" fill="none" stroke="var(--c1)" stroke-width="2.2" vector-effect="non-scaling-stroke" pathLength="1"/><path id="s-x" stroke="var(--ink-3)" vector-effect="non-scaling-stroke"/></svg><div id="s-pk"></div><div class="cap"><code id="s-c">6 s window, 360 Hz</code></div></div></div>';
    var R = $("s-r"), pk = $("s-pk"), svg = $("s-svg"), p = $("s-p");
    if (!U.reduce) { p.style.strokeDasharray = 1; p.style.strokeDashoffset = 1; p.getBoundingClientRect(); p.style.transition = "stroke-dashoffset 1.6s ease-out"; p.style.strokeDashoffset = 0; p.addEventListener("transitionend", function () { p.style.strokeDasharray = "none"; }); }
    function run() {
      var th = med + (top - med) * R.value / 100, out = [], last = -99;
      for (var i = 1; i < n - 1; i++) if (v[i] > th && v[i] >= v[i - 1] && v[i] > v[i + 1]) { if (i - last < 27) { if (v[i] > v[last]) { out[out.length - 1] = last = i; } } else { out.push(i); last = i; } }
      $("s-v").textContent = th.toFixed(2) + " mV"; $("s-th").setAttribute("d", "M0 " + s.y(th) + "H" + W);
      $("s-n").innerHTML = out.length + "<small>peaks in 6 s</small>";
      $("s-b").innerHTML = out.length > 1 ? Math.round(60 * 90 * (out.length - 1) / (out[out.length - 1] - out[0])) + "<small>per minute</small>" : "";
      pk.innerHTML = out.map(function (i) { return '<i style="position:absolute;left:' + (100 * s.x(i) / W) + "%;top:" + (100 * s.y(v[i]) / H) + '%;width:13px;height:13px;margin:-20px 0 0 -6.5px;border-radius:50%;background:#e5a548;border:2px solid #5e2028"></i>'; }).join("");
    }
    R.addEventListener("input", run); run();
    svg.addEventListener("pointermove", function (e) { var b = svg.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((e.clientX - b.left) / b.width * (n - 1)))); $("s-x").setAttribute("d", "M" + s.x(i) + " 0V" + H); $("s-c").textContent = (20 + i / 90).toFixed(2) + " s   " + v[i].toFixed(3) + " mV"; });
    svg.addEventListener("pointerleave", function () { $("s-x").removeAttribute("d"); $("s-c").textContent = "6 s window, 360 Hz"; });
    return {};
  };

  /* ---- coarse to fine: a 52-megapixel map, read by regions ---- */
  DEMO.zoom = function (box) {
    var m = OA.map, W = 1000, k = W / m.w, H = m.h * k, st = [["Overview", null, "52.1 MP"], ["Summit", m.reg.peak, "13,752 ft"], ["Lake", m.reg.lake, "12,165 ft"]];
    box.innerHTML = '<div class="part"><div class="side"><h3>How far is the summit above the lake?</h3>' + st.map(function (s, i) { return '<button type="button" class="opt" style="' + (i ? "border-left:5px solid " + ["", "#b04448", "#2f7f7a"][i] : "") + '" data-i="' + i + '" aria-pressed="' + !i + '">' + s[0] + "<code>" + s[2] + "</code></button>"; }).join("") +
      '<div class="verdict">' + U.mark(1) + '<span>13,752 − 12,165 ft = 484 m</span></div></div><div class="view" id="z-v"><div class="mapv" id="z-m"><img src="' + D + 'map.webp" style="left:0;top:0;width:' + W + "px;height:" + H + 'px" alt="Scanned topographic map"><img src="' + D + 'map_mid.webp" style="left:' + m.mid[0] * k + "px;top:" + m.mid[1] * k + "px;width:" + (m.mid[2] - m.mid[0]) * k + "px;height:" + (m.mid[3] - m.mid[1]) * k + 'px" alt="">' +
      [["peak", "#b04448"], ["lake", "#2f7f7a"]].map(function (r, i) { var q = m.reg[r[0]]; return '<button type="button" class="box" data-i="' + (i + 1) + '" aria-label="Zoom" style="border-color:' + r[1] + ";left:" + q[0] * k + "px;top:" + q[1] * k + "px;width:" + (q[2] - q[0]) * k + "px;height:" + (q[3] - q[1]) * k + 'px"></button>'; }).join("") + '</div><div class="cap"><code id="z-c"></code></div></div></div>';
    var v = $("z-v"), M = $("z-m"), cur = 0;
    function go(i, snap) {
      cur = i; var w = v.clientWidth, h = v.clientHeight, r = st[i][1], z, cx, cy;
      if (!r) { z = Math.max(w / W, h / H); cx = W / 2; cy = Math.max(h / 2 / z, Math.min(H - h / 2 / z, 4100 * k)); } else { z = Math.min(w / ((r[2] - r[0]) * k), h / ((r[3] - r[1]) * k)) * .94; cx = (r[0] + r[2]) / 2 * k; cy = (r[1] + r[3]) / 2 * k; }
      if (snap) M.style.transition = "none"; M.style.transform = "translate(" + (w / 2 - cx * z) + "px," + (h / 2 - cy * z) + "px) scale(" + z + ")"; if (snap) { M.getBoundingClientRect(); M.style.transition = ""; }
      M.querySelectorAll(".box").forEach(function (b) { b.style.borderWidth = (i ? 2 : 3) / z + "px"; b.style.outline = i ? "0" : 5 / z + "px solid rgba(255,255,255,.55)"; });
      U.press(box, ".opt", box.querySelectorAll(".opt")[i]); $("z-c").textContent = r ? ((r[2] - r[0]) * (r[3] - r[1]) / 1e6).toFixed(2) + " MP region at full resolution" : "52.1 MP scan, reduced overview";
    }
    box.addEventListener("click", click); function click(e) { var b = e.target.closest("[data-i]"); if (b && box.contains(b)) { auto = null; go(+b.getAttribute("data-i") === cur && b.classList.contains("box") ? 0 : +b.getAttribute("data-i")); } }
    go(0, true); var ro = "ResizeObserver" in window ? new ResizeObserver(function () { go(cur, true); }) : null; if (ro) ro.observe(v);
    var auto = U.reduce ? null : setTimeout(function () { if (auto) go(1); }, 900);
    return { stop: function () { clearTimeout(auto); box.removeEventListener("click", click); if (ro) ro.disconnect(); } };
  };

  /* ---- perception experts: sound events one can play ---- */
  DEMO.expert = function (box) {
    box.innerHTML = '<div class="part"><div class="side"><h3>Evidence the model can check</h3>' + EV.map(function (e) { return '<button type="button" class="opt" data-k="' + e[0] + '" aria-pressed="true" style="border-left:5px solid ' + e[1] + '">' + e[0] + "<code>" + OA.farm.ev[e[0]].length + " segments</code></button>"; }).join("") + '</div><div class="view farm-view" id="x-v" style="min-height:290px;align-self:start">' + PLAY + '<div class="head"></div><img class="spec" style="height:190px" src="' + D + 'farm.webp" alt="Spectrogram">' + lanes(204) + "</div></div>";
    var v = $("x-v"); bindView(v); sync();
    box.querySelector(".side").addEventListener("click", function (e) { var b = e.target.closest(".opt"); if (!b) return; var k = b.getAttribute("data-k"), on = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", on); v.querySelector('.lane[data-k="' + k + '"]').style.opacity = on ? 1 : .12; });
    return {};
  };

  /* ================= Mind, a recorded run ================= */
  (function () {
    var box = $("mind"); if (!box) return;
    var ct = OA.ct, RUN = [["Main agent", "var(--rose)", [8, 4, 7], "left lung", "15 to 18 mm"], ["Replica 1", "var(--teal)", [5, 2, 5], "right lung", "15 mm"], ["Replica 2", "var(--teal)", [9, 4, 10], "right lung", "15 mm"]];
    RUN[0][2] = [7, 4, 8];
    var DOT = ["#8a2d3b", "#d9646a", "#e5a548"];
    box.innerHTML = '<div class="card-h">Mind settles a disputed CT reading<button type="button" class="replay" id="m-play">Replay</button></div><div class="m-grid" id="m-grid">' +
      '<div class="m-col"><h4><i>1</i>Question</h4><div class="ctv"><div class="sl" id="ct-s"></div><span class="ring" id="ct-r" style="left:' + 100 * ct.x + "%;top:" + 100 * ct.y + '%"></span><b style="left:9px">R</b><b style="right:9px">L</b><code id="ct-c"></code></div><input type="range" id="ct-k" min="0" max="' + (ct.n - 1) + '" value="14" aria-label="CT slice"><div class="m-q">Which lung holds the tumor, and how far does it extend?</div></div>' +
      '<div class="m-col"><h4><i>2</i>Three solutions</h4>' + RUN.map(function (r) { return '<div class="trj" style="--t:' + r[1] + '"><b>' + r[0] + "</b><em>" + r[3] + "<small>" + r[4] + '</small></em><span class="dots">' + r[2].map(function (c, j) { return new Array(c + 1).join('<i style="background:' + DOT[j] + '" data-tip="' + ["Python", "region look", "image view"][j] + '"></i>'); }).join("") + "</span></div>"; }).join("") + '<div class="keys">' + ["Python", "region look", "image view"].map(function (t, j) { return '<span class="key" style="font-size:12px"><i style="width:8px;height:8px;background:' + DOT[j] + '"></i>' + t + "</span>"; }).join("") + "</div></div>" +
      '<div class="m-col"><h4><i>3</i>Compare</h4>' + [["Slice spacing", 1], ["Tumor side", 0], ["Center slice", 1], ["Extent", 0]].map(function (c) { return '<div class="cmp' + (c[1] ? "" : " x") + '">' + c[0] + U.mark(c[1]) + "</div>"; }).join("") + "</div>" +
      '<div class="m-col"><h4><i>4</i>Judge re-measures</h4><div class="jd"><figure><img src="' + D + 'ct_axial.webp" alt="Axial close-up of the tumor" width="300" height="300"><svg viewBox="0 0 100 100" stroke="#e5a548" stroke-width="1.4"><path d="M6 50H28M72 50H94M50 8V28M50 72V92"/></svg><figcaption>axial</figcaption></figure><figure><img src="' + D + 'ct_coronal.webp" alt="Coronal close-up of the tumor" width="300" height="300"><svg viewBox="0 0 100 100" stroke="#e5a548" stroke-width="1.6" fill="none"><path d="M71 41.7H83M71 61.7H83M77 41.7V61.7"/></svg><figcaption>coronal</figcaption></figure><p><b>left lung</b>x = −100 mm in patient space</p><p><b>about 15 mm</b>5 to 6 slices of 2.5 mm</p></div></div></div>' +
      '<div class="m-ans" id="m-ans">Verified answer: left lung, about 15 mm ' + U.mark(1) + "<span>Evidence overrules the 2 to 1 vote. Reference: left lung, 17.5 ± 5 mm</span></div>";
    var s = $("ct-s"), c = $("ct-c"), r = $("ct-r"), k = $("ct-k");
    function slice() { var i = +k.value; s.style.backgroundPosition = 100 * (i % ct.cols) / (ct.cols - 1) + "% " + 100 * Math.floor(i / ct.cols) / (ct.rows - 1) + "%"; c.textContent = "slice " + (ct.k0 + i) + " / 112"; r.style.opacity = Math.abs(ct.k0 + i - 50) <= 4 ? 1 : 0; }
    k.addEventListener("input", function () { manual = true; slice(); }); slice();
    var cols = box.querySelectorAll(".m-col"), ans = $("m-ans"), timers = [], manual = false;
    function play() {
      if (U.reduce) return; timers.forEach(clearTimeout); timers = []; manual = false; box.classList.add("play-on"); cols.forEach(function (x, i) { x.classList.toggle("wait", i > 0); }); ans.classList.add("wait");
      for (var q = 0; q <= 14; q++) (function (q) { timers.push(setTimeout(function () { if (!manual) { k.value = q; slice(); } }, 90 * q)); })(q);
      [1500, 2700, 3900].forEach(function (t, i) { timers.push(setTimeout(function () { cols[i + 1].classList.remove("wait"); }, t)); }); timers.push(setTimeout(function () { ans.classList.remove("wait"); }, 5100));
    }
    $("m-play").addEventListener("click", play); document.addEventListener("mind:play", play); U.tips(box); U.once($("m-grid"), play, "0px 0px -35% 0px");
  })();
})();

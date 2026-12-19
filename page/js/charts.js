/* Result charts and the benchmark composition, drawn from site-data.js. */
(function () {
  "use strict";
  var OA = window.OA, U = window.UI, $ = function (id) { return document.getElementById(id); };
  var C = { native: "var(--native)", tools: "var(--tools)", sense: "#e5a548", omni: "var(--omni)" }, SN = ["Native LLM", "Tools-only", "Sense", "Sense + Mind"], SC = [C.native, C.tools, C.sense, C.omni];
  function key(c, t) { return '<span class="key"><i style="background:' + c + '"></i>' + t + "</span>"; }
  function sgn(x) { return (x > 0.04 ? "+" : "") + x.toFixed(1).replace("-", "−"); }
  function four(v) { return "<table>" + v.map(function (x, i) { return '<tr><td><i style="background:' + SC[i] + '"></i>' + SN[i] + "</td><td>" + x.toFixed(1) + "</td></tr>"; }).join("") + "</table>"; }
  function seg(id, items, on) { return '<div class="seg" id="' + id + '" role="group">' + items.map(function (t) { return '<button type="button" data-v="' + t[0] + '" aria-pressed="' + (t[0] === on) + '">' + t[1] + "</button>"; }).join("") + "</div>"; }
  function onSeg(id, fn) { $(id).addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { U.press(this, "button", b); fn(b.getAttribute("data-v")); } }); }

  /* ---- ten LLMs ---- */
  (function () {
    var box = $("dumbbell"), B = OA.backbones, metric = "hard";
    box.innerHTML = '<div class="card-h"><span class="keys">' + key(C.native, SN[0]) + key(C.tools, "Tools-only agent") + key(C.omni, "Omni-Agent") + "</span>" +
      seg("db-m", [["hard", "Hard perception"], ["all", "Perception"], ["hans", "Hard answers"], ["ans", "Answers"]], "hard") + '</div><div class="db">' +
      B.map(function (b, i) { return (i === 0 ? '<div class="sep">Closed models</div>' : i === 3 ? '<div class="sep">Open-weight models, total (active) parameters</div>' : "") +
        '<div class="row" data-tip="' + i + '" tabindex="0"><b>' + b.name + (b.size ? "<small>" + b.size + "</small>" : "") + '</b><div class="trk2"><u></u><i style="background:' + C.native + ';left:0"></i><i style="background:' + C.tools + ';left:0"></i><i style="background:' + C.omni + ';left:0"></i></div><span class="gain"></span></div>'; }).join("") +
      '<div class="ax"><span></span><div><span>0</span><span>25</span><span>50</span><span>75</span><span>100%</span></div><span></span></div></div>';
    var rows = box.querySelectorAll(".row");
    function set(k) {
      metric = k; rows.forEach(function (r, i) { var v = B[i][k], d = r.querySelectorAll(".trk2 i"), u = r.querySelector("u"); d[0].style.left = v[0] + "%"; d[1].style.left = v[1] + "%"; d[2].style.left = v[3] + "%"; u.style.left = Math.min(v[1], v[3]) + "%"; u.style.width = Math.abs(v[3] - v[1]) + "%"; r.querySelector(".gain").textContent = sgn(v[3] - v[1]); });
    }
    U.once(box, function () { set("hard"); }); onSeg("db-m", set);
    U.tips(box, function (i) { return "<b>" + B[i].name + "</b>" + four(B[i][metric]); });
  })();

  /* ---- modality groups ---- */
  (function () {
    var box = $("heat"), B = OA.backbones, G = OA.groups, cur = "gain";
    box.innerHTML = '<div class="card-h">Perception by modality, test tasks in brackets' + seg("hm-m", [["gain", "Gain"], ["1", "Tools-only"], ["2", "Sense"], ["3", "Sense + Mind"]], "gain") + '</div><div class="hm-w"><div class="hm" style="grid-template-columns:190px repeat(' + B.length + ',minmax(54px,1fr))"><div></div>' +
      B.map(function (b) { return '<div class="cn">' + b.name.replace("-A10B", "").replace("-A3B", "").replace("DeepSeek-", "DeepSeek ").replace("V4.1-Flash", "V4.1") .replace("Gemma-4-31B", "Gemma-4").replace("Qwen4-35B", "Qwen4").replace("Qwen3.5-122B", "Qwen3.5").replace("Qwen3.5-9B", "Qwen3.5").replace("GLM-4.6V-Flash", "GLM-4.6V Flash") + (b.size ? "<small>" + b.size.split(" ")[0] + "</small>" : "") + "</div>"; }).join("") +
      G.map(function (g, r) { return '<div class="rn">' + g.name + "<small>(" + g.n + ")</small></div>" + B.map(function (b, c) { return '<div class="c" tabindex="-1" data-tip="' + r + "," + c + '"></div>'; }).join(""); }).join("") + "</div></div>";
    var cells = box.querySelectorAll(".c");
    function mix(a, b, t) { return "rgb(" + [1, 3, 5].map(function (i) { var x = parseInt(a.slice(i, i + 2), 16), y = parseInt(b.slice(i, i + 2), 16); return Math.round(x + (y - x) * t); }).join(",") + ")"; }
    var R = ["#fdf3e2", "#f5d69c", "#e5a052", "#c25a48", "#8a2d3b", "#54171f"];
    function ramp(t) { t = Math.min(Math.max(t, 0), 1) * 5; var i = Math.min(Math.floor(t), 4); return mix(R[i], R[i + 1], t - i); }
    function paint() {
      cells.forEach(function (c) {
        var q = c.getAttribute("data-tip").split(","), v = G[q[0]].v[B[q[1]].name], x = cur === "gain" ? v[3] - v[1] : v[+cur], bg, dark;
        if (cur === "gain") { if (Math.round(x) === 0) x = 0; bg = x >= 0 ? ramp(x / 48) : mix("#eef3f1", "#2f7f7a", Math.min(-x / 30, 1)); dark = x > 26 || x < -16; } else { bg = ramp(x / 100); dark = x > 58; }
        c.style.background = bg; c.style.color = dark ? "#fff" : "#3a1a1c"; c.textContent = cur === "gain" ? (Math.round(x) > 0 ? "+" : "") + String(Math.round(x)).replace("-", "−").replace("−0", "0") : Math.round(x);
      });
    }
    onSeg("hm-m", function (v) { cur = v; paint(); }); paint();
    U.tips(box, function (d) { var q = d.split(","); return "<b>" + G[q[0]].name + "</b><br>" + B[q[1]].name + four(G[q[0]].v[B[q[1]].name]); });
  })();

  /* ---- accuracy against input tokens, three GPT models ---- */
  (function () {
    var box = $("cost"), W = 360, H = 452, L = 30, Bt = 40, lx = function (t) { return L + (Math.log10(t) - 4.5) / 1.65 * (W - L - 12); }, y = function (a) { return 12 + (100 - a) / 60 * (H - Bt - 12); };
    var col = { Tools: C.tools, Sense: C.sense, Omni: C.omni }, name = { Tools: "Tools-only", Sense: "Sense", Omni: "Sense + Mind" }, s = "", P = OA.cost.filter(function (p) { return p.sys !== "Claude Code"; });
    [40, 60, 80, 100].forEach(function (a) { s += '<path d="M' + L + " " + y(a) + "H" + W + '" stroke="var(--line)"/><text x="' + (L - 7) + '" y="' + (y(a) + 4) + '" text-anchor="end" font-size="11" fill="var(--ink-3)">' + a + "</text>"; });
    [[1e5, "100k"], [3e5, "300k"], [1e6, "1M"]].forEach(function (t) { s += '<text x="' + lx(t[0]) + '" y="' + (H - 14) + '" text-anchor="middle" font-size="11" fill="var(--ink-3)">' + t[1] + "</text>"; });
    ["GPT-5.4-mini", "GPT-5.5", "GPT-6.2-sol"].forEach(function (b) {
      var q = ["Tools", "Sense", "Omni"].map(function (k) { return P.filter(function (p) { return p.b === b && p.sys === k; })[0]; });
      s += '<path d="M' + q.map(function (p) { return lx(p.tok).toFixed(1) + " " + y(p.acc).toFixed(1); }).join("L") + '" fill="none" stroke="var(--line-2)" stroke-width="1.6"/>';
      q.forEach(function (p) { s += '<circle class="pt" cx="' + lx(p.tok) + '" cy="' + y(p.acc) + '" r="7.5" fill="' + col[p.sys] + '" stroke="var(--surface)" stroke-width="2" data-tip="<b>' + b + "</b><br>" + name[p.sys] + ": " + p.acc.toFixed(1) + "% at " + Math.round(p.tok / 1000) + 'k tokens"/>'; });
      var l = b === "GPT-6.2-sol" ? [q[1], 8, 26, "middle"] : b === "GPT-5.5" ? [q[2], 8, 26, "end"] : [q[2], 4, 26, "middle"];
      s += '<text x="' + (lx(l[0].tok) + l[1]) + '" y="' + (y(l[0].acc) + l[2]) + '" text-anchor="' + l[3] + '" font-size="12" font-weight="600" fill="var(--ink-2)">' + b + "</text>";
    });
    box.innerHTML = '<div class="card-h">Hard perception against input tokens<span class="keys">' + key(C.tools, "Tools-only") + key(C.sense, "Sense") + key(C.omni, "Sense + Mind") + '</span></div><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Accuracy against median input tokens per task">' + s + "</svg>";
    U.tips(box);
  })();

  function grow(box) { U.once(box, function () { box.querySelectorAll("[data-w]").forEach(function (i) { i.style.width = i.getAttribute("data-w") + "%"; }); }); }
  /* ---- effect of Mind ---- */
  (function () {
    var box = $("mindfx");
    box.innerHTML = '<div class="card-h">When Mind calls the judge<span class="keys">' + key(C.sense, "before") + key(C.omni, "after") + "</span></div>" + OA.mind.map(function (m) {
      return '<div class="pair pm" data-tip="<b>' + m.b + "</b><br>" + m.fix + " items corrected, " + m.brk + ' broken"><span><b>' + m.b + "</b>judge called on " + Math.round(m.rate) + "%</span>" + [["S", "Perception"], ["M", "Answers"]].map(function (k) {
        return '<div style="display:grid;grid-template-columns:74px 1fr 66px;gap:8px;align-items:center;font-size:12.5px;color:var(--ink-2);margin-top:9px">' + k[1] + '<div><div class="b" style="height:14px"><i style="background:' + C.sense + '" data-w="' + m[k[0]][0] + '"></i></div><div class="b" style="height:14px;margin-top:2px"><i style="background:' + C.omni + '" data-w="' + m[k[0]][1] + '"></i></div></div><span style="font:600 12px/1 var(--mono);color:var(--ink)">' + Math.round(m[k[0]][0]) + " → " + Math.round(m[k[0]][1]) + "</span></div>"; }).join("") + "</div>"; }).join("");
    box.querySelectorAll(".pair").forEach(function (p, i) { var m = OA.mind[i]; p.setAttribute("data-tip", "<b>" + m.b + "</b><table><tr><td>Perception</td><td>" + m.S.map(function (x) { return x.toFixed(1); }).join(" → ") + "</td></tr><tr><td>Answers</td><td>" + m.M.map(function (x) { return x.toFixed(1); }).join(" → ") + "</td></tr><tr><td>Items corrected</td><td>" + m.fix + "</td></tr><tr><td>Items broken</td><td>" + m.brk + "</td></tr></table>"); });
    grow(box); U.tips(box);
  })();
  /* ---- Claude Code ---- */
  (function () {
    var box = $("cc"), a = OA.cc[4], b = OA.cc[0], T = "#b58a4c";
    box.innerHTML = '<div class="card-h">Omni-Agent and Claude Code<span class="keys">' + key(C.omni, "Omni-Agent, GPT-6.2-sol") + key(T, "Claude Code, Claude Opus 5") + "</span></div>" +
      ["Perception", "Hard perception", "Answers", "Hard answers"].map(function (n, i) { return '<div class="pair"><span>' + n + " (%)</span>" + bar(C.omni, a.v[i], a.v[i].toFixed(1)) + bar(T, b.v[i], b.v[i].toFixed(1)) + "</div>"; }).join("") +
      '<div class="pair"><span>Input tokens per task, lower is better</span>' + bar(C.omni, a.tok / b.tok * 84, a.tok + "k") + bar(T, 84, b.tok + "k") + "</div>";
    function bar(c, w, t) { return '<div class="b"><i style="background:' + c + '" data-w="' + w * .84 + '"></i><em>' + t + "</em></div>"; }
    grow(box);
  })();

  /* ================= benchmark composition with cross-filter ================= */
  (function () {
    var box = $("comp"), T = OA.tasks, CAT = OA.cats, cur = null, TC = ["#f0cf8f", "#e5a548", "#8a2d3b"], DC = { e: "#cfe3df", m: "#84b5b0", h: "#2f7f7a" };
    var SUB = [["S1", "structure"], ["S2", "values"], ["S3", "content"], ["S4", "alignment"], ["M1", "one step"], ["M2", "multi-step"], ["M3", "domain"], ["M4", "undetermined"]];
    var order = Object.keys(CAT).sort(function (a, b) { return cnt(b) - cnt(a); }); function cnt(c) { return T.filter(function (t) { return t.c === c; }).length; }
    order = order.filter(function (c) { return c !== "other"; }).concat("other");
    var mx = cnt(order[0]), R = 130;
    box.innerHTML = '<div><h3><span id="c-n"></span><small>tasks</small></h3><div class="keys" style="margin-bottom:8px">' + ["Synthetic", "Real", "Hard"].map(function (t, i) { return key(TC[i], t); }).join("") + "</div>" +
      order.map(function (c) { var q = [0, 1, 2].map(function (k) { return T.filter(function (t) { return t.c === c && t.t === k; }).length; }); return '<button type="button" class="ct-row" aria-pressed="false" data-c="' + c + '" data-tip="<b>' + CAT[c][0] + "</b><br>" + q[0] + " synthetic, " + q[1] + " real, " + q[2] + ' hard"><img src="assets/modalities/' + CAT[c][1] + '.webp" alt="" width="22" height="22">' + CAT[c][0] + "<span>" + q.map(function (x, k) { return x ? '<i style="background:' + TC[k] + ";width:" + (x / mx * 62) + '%"></i>' : ""; }).join("") + "<b>" + cnt(c) + "</b></span></button>"; }).join("") +
      '</div><div><h3><span id="c-e"></span><small>file extensions</small></h3><svg viewBox="-' + R + " -" + R + " " + 2 * R + " " + 2 * R + '" id="c-b" role="img" aria-label="File extensions, sized by the number of tasks"></svg></div><div><h3><span id="c-i"></span><small>scored items</small></h3><div class="keys">' + key(DC.e, "easy") + key(DC.m, "medium") + key(DC.h, "hard") + '</div><h4>Perception</h4><div id="c-s"></div><h4>Answers</h4><div id="c-m"></div><h4>Input size per task</h4><svg viewBox="0 0 240 84" id="c-h" role="img" aria-label="Histogram of input sizes"></svg></div>';
    /* packed circles */
    var ex = {}; T.forEach(function (t) { t.e.forEach(function (e) { ex[e] = (ex[e] || 0) + 1; }); });
    var E = Object.keys(ex).map(function (e) { return { e: e, n: ex[e], r: 7.4 * Math.sqrt(ex[e]) }; }).sort(function (a, b) { return b.n - a.n; }), put = [];
    E.forEach(function (c) {
      if (!put.length) { c.x = c.y = 0; return put.push(c); } var best = null;
      put.forEach(function (p) { for (var a = 0; a < 72; a++) { var q = a / 72 * 6.2832, d = p.r + c.r + 1.2, x = p.x + d * Math.cos(q), y = p.y + d * Math.sin(q), f = x * x + y * y; if (best && f >= best[0]) continue; if (put.every(function (o) { var dx = o.x - x, dy = o.y - y, s = o.r + c.r + 1; return dx * dx + dy * dy >= s * s; })) best = [f, x, y]; } });
      c.x = best[1]; c.y = best[2]; put.push(c);
    });
    var ext = Math.max.apply(null, E.map(function (c) { return Math.hypot(c.x, c.y) + c.r; })), z = (R - 2) / ext, svg = $("c-b");
    svg.innerHTML = E.map(function (c) { var col = c.n >= 14 ? "#8a2d3b" : c.n >= 9 ? "#b04448" : c.n >= 5 ? "#e5a548" : c.n >= 2 ? "#f0cf8f" : "#e6d6c2", fs = Math.min(13, 2 * c.r * z * .82 / (.58 * c.e.length)); return '<circle data-e="' + c.e + '" cx="' + (c.x * z).toFixed(1) + '" cy="' + (c.y * z).toFixed(1) + '" r="' + (c.r * z).toFixed(1) + '" data-r="' + c.r * z + '" fill="' + col + '"/>' + (c.n >= 4 ? '<text x="' + (c.x * z).toFixed(1) + '" y="' + (c.y * z + fs * .35).toFixed(1) + '" text-anchor="middle" font-size="' + fs.toFixed(1) + '" font-weight="650" fill="' + (c.n >= 9 ? "#fff" : "#4a1820") + '">' + c.e + "</text>" : ""); }).join("");
    svg.querySelectorAll("circle").forEach(function (c) { c.setAttribute("data-tip", c.getAttribute("data-e")); });
    var live = {};
    function render() {
      var q = cur ? T.filter(function (t) { return t.c === cur; }) : T, items = {}, n = 0; live = {};
      q.forEach(function (t) { t.e.forEach(function (e) { live[e] = (live[e] || 0) + 1; }); t.i.forEach(function (i) { items[i] = (items[i] || 0) + 1; n++; }); });
      $("c-n").textContent = q.length; $("c-e").textContent = Object.keys(live).length; $("c-i").textContent = n;
      box.querySelectorAll(".ct-row").forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-c") === cur); });
      svg.querySelectorAll("circle").forEach(function (c) { var e = c.getAttribute("data-e"), v = live[e] || 0; c.style.fillOpacity = v ? 1 : .13; }); svg.querySelectorAll("text").forEach(function (t) { t.style.opacity = live[t.textContent] ? 1 : .15; });
      var tot = SUB.map(function (s) { return ["e", "m", "h"].reduce(function (a, d) { return a + (items[s[0] + d] || 0); }, 0); }), m = Math.max.apply(null, tot);
      [["c-s", 0, 4], ["c-m", 4, 8]].forEach(function (g) { $(g[0]).innerHTML = SUB.slice(g[1], g[2]).map(function (s, i) { return '<div class="it"><div><code>' + s[0] + "</code>" + s[1] + "</div><span>" + ["e", "m", "h"].map(function (d) { var v = items[s[0] + d] || 0; return v ? '<i style="background:' + DC[d] + ";width:" + v / m * 74 + '%"></i>' : ""; }).join("") + "<b>" + tot[g[1] + i] + "</b></span></div>"; }).join(""); });
      var bins = new Array(24).fill(0); q.forEach(function (t) { bins[Math.max(0, Math.min(23, Math.floor((Math.log10(t.s) - 2) * 4)))]++; }); var h = Math.max.apply(null, bins);
      $("c-h").innerHTML = bins.map(function (v, i) { var a = 10 * i, H = v / h * 60; return '<rect x="' + (a + .7) + '" y="' + (62 - H).toFixed(1) + '" width="8.6" height="' + H.toFixed(1) + '" rx="1.5" fill="#e5a548" data-tip="' + v + " task" + (v === 1 ? "" : "s") + '"/>'; }).join("") + '<path d="M0 62.5H240" stroke="var(--line-2)"/>' + [["100 B", 0, "start"], ["10 KB", 80, "middle"], ["1 MB", 160, "middle"], ["100 MB", 240, "end"]].map(function (t) { return '<text x="' + t[1] + '" y="78" font-size="11" text-anchor="' + t[2] + '" fill="var(--ink-3)">' + t[0] + "</text>"; }).join("");
    }
    box.addEventListener("click", function (e) { var b = e.target.closest(".ct-row"); if (b) { var c = b.getAttribute("data-c"); cur = cur === c ? null : c; render(); } });
    render(); U.tips(box, function (d, t) { return t.tagName === "circle" ? "<b>" + d + "</b> in " + (live[d] || 0) + " task" + (live[d] === 1 ? "" : "s") : d; });
  })();
})();

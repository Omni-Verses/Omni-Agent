(function () {
  "use strict";
  var A = window.ATLAS;
  var root = document.getElementById("atlas-app");
  if (!A || !root) return;

  var FAM = {}, FORM = {};
  A.families.forEach(function (f) { FAM[f.id] = f; });
  A.forms.forEach(function (f) { FORM[f.id] = f; });
  var ICON = { A: "fam_senses", B: "fam_instrument", C: "fam_symbolic", D: "fam_biomed", E: "fam_social", F: "fam_earth",
               G: "fam_motion", H: "fam_astro", I: "fam_materials" };
  var REPO = "https://github.com/Omni-Verses/Omni-Agent/tree/main/bench/tasks/";

  var INFO = {
    family: { title: "Family", crit: "Families group the atlas by the nature of the signal, from human senses and instruments to biomedicine, earth observation, motion, astronomy and materials." },
    form: { title: "Data form", crit: "The form states the axis structure of the data. Forms are a closed set of eleven, and the operators of Sense are attached to them." },
    origin: { crit: "Can humans sense the information directly, does it need an instrument, or is it a record built by rules?",
      req: "Instrument values carry physical units and need unit and plausibility checks; symbolic data are parsed and queried; human-perceivable data can be shown or played to the model." },
    commonness: { crit: "How mature is the ecosystem of the main delivery format?",
      req: "Common formats have generic readers; professional formats need a dedicated reader and its metadata; long-tail formats need a reader written at run time and checked against the data." },
    media: { crit: "Can generic players and viewers display the content?",
      req: "Only multimedia reaches a native omni-modal model directly; the rest must be converted or measured by tools." },
    time: { crit: "Does the data unfold in time, and is the sampling regular?",
      req: "Regular series need windows, spectra and resampling; events need alignment by timestamp and aggregation." },
    order: { crit: "Is there a total order over the elements?",
      req: "Coarse-to-fine access by intervals, by regions and resolution levels, or by subsets and queries." },
    structure: { crit: "Can fields be queried and computed on without interpretation?",
      req: "Structured data are computed on; unstructured data are rendered and inspected or passed to an expert; semi-structured data are parsed before computing." },
    discipline: { crit: "Which discipline produces and interprets the data?",
      req: "Domain conventions, such as units, reference frames and plausible ranges, decide whether a reading is sensible." }
  };
  var COLOR_KEYS = ["family", "form", "origin", "commonness", "media", "time", "order", "structure", "discipline"];
  var SHORT = { family: "Family", form: "Form", origin: "Origin", commonness: "Maturity", media: "Media", time: "Time",
                order: "Order", structure: "Structure", discipline: "Discipline" };
  var SLOTS = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)", "var(--c7)", "var(--c8)"];

  var state = { group: "family", color: "family", bench: false, mm: false, nonmm: false, q: "", cats: new Set(), sel: null, hover: null };

  function catOf(m, key) {
    if (key === "family") return m.fam;
    if (key === "form") return m.oos ? "-" : m.form;
    return m.v[key];
  }
  function catLabel(key, c) {
    if (key === "family") return FAM[c].name;
    if (key === "form") return c === "-" ? "Out of scope" : c + " " + FORM[c].name;
    if (c === "__other") return "Other";
    return c;
  }
  // category list (with counts) and colour map for the current colour key
  function palette(key) {
    var counts = {};
    A.mods.forEach(function (m) { var c = catOf(m, key); counts[c] = (counts[c] || 0) + 1; });
    var order;
    if (key === "family") order = A.families.map(function (f) { return f.id; });
    else if (key === "form") order = A.forms.map(function (f) { return f.id; }).concat(counts["-"] ? ["-"] : []);
    else order = A.views[key].cats.filter(function (c) { return counts[c]; });
    var color = {}, fold = {};
    if (key === "family") A.families.forEach(function (f) { color[f.id] = f.color; });
    else {
      var ranked = order.filter(function (c) { return c !== "-"; }).slice().sort(function (a, b) { return counts[b] - counts[a]; });
      var keep = ranked.length > 8 ? ranked.slice(0, 7) : ranked;
      keep.forEach(function (c) { color[c] = SLOTS[order.indexOf(c) % 8]; });
      // re-slot kept categories in display order to keep hues stable
      var k = 0;
      order.forEach(function (c) { if (keep.indexOf(c) >= 0) { color[c] = SLOTS[k++]; } });
      ranked.forEach(function (c) { if (keep.indexOf(c) < 0) { color[c] = "var(--c-other)"; fold[c] = true; } });
      if (counts["-"]) color["-"] = "var(--c-other)";
    }
    return { order: order, counts: counts, color: color, fold: fold };
  }

  function matches(m) {
    if (state.bench && !m.bench) return false;
    if (state.mm !== state.nonmm) { if (state.mm && !m.mm) return false; if (state.nonmm && m.mm) return false; }
    if (state.cats.size && !state.cats.has(catOf(m, state.color))) return false;
    if (state.q) {
      var q = state.q.toLowerCase();
      var hay = (m.name + " " + m.formats + " " + m.id + " " + m.form + " " + (FORM[m.form] ? FORM[m.form].name : "")).toLowerCase();
      if (hay.indexOf(q) < 0) return false;
    }
    return true;
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  /* ---- controls ---- */
  var colorSeg = document.getElementById("ctl-color");
  colorSeg.innerHTML = COLOR_KEYS.map(function (k) {
    return '<button type="button" data-v="' + k + '" aria-pressed="' + (k === state.color) + '">' + SHORT[k] + "</button>";
  }).join("");
  function bindSeg(el, key, after) {
    el.addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      state[key] = b.getAttribute("data-v");
      el.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      if (after) after();
      render();
    });
  }
  bindSeg(colorSeg, "color", function () { state.cats.clear(); });
  bindSeg(document.getElementById("ctl-group"), "group", function () {
    if (state.group === "form" && state.color === "form") {
      state.color = "family";
      colorSeg.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x.getAttribute("data-v") === "family" ? "true" : "false"); });
      state.cats.clear();
    }
  });
  ["bench", "mm", "nonmm"].forEach(function (k) {
    document.getElementById("ctl-" + k).addEventListener("change", function (e) { state[k] = e.target.checked; render(); });
  });
  var search = document.getElementById("ctl-search");
  search.addEventListener("input", function () { state.q = search.value.trim(); render(); });

  var legendEl = document.getElementById("atlas-legend");
  var gridEl = document.getElementById("atlas-grid");
  var detailEl = document.getElementById("atlas-detail");
  var countEl = document.getElementById("atlas-count");

  legendEl.addEventListener("click", function (e) {
    var b = e.target.closest(".chip"); if (!b) return;
    var cats = b.getAttribute("data-c").split("|");
    var on = cats.every(function (c) { return state.cats.has(c); });
    cats.forEach(function (c) { if (on) state.cats.delete(c); else state.cats.add(c); });
    render();
  });

  function renderLegend(P) {
    var key = state.color, info = INFO[key] || {};
    var title = info.title || (A.views[key] ? A.views[key].title : key);
    var items = [], other = [];
    P.order.forEach(function (c) { if (P.fold[c]) other.push(c); else items.push([c]); });
    if (other.length) items.push(other);
    var total = A.mods.length;
    var dist = items.map(function (g) {
      var n = g.reduce(function (s, c) { return s + P.counts[c]; }, 0);
      return '<span style="width:' + (100 * n / total).toFixed(2) + "%;background:" + P.color[g[0]] + '" title="' +
        esc(g.length > 1 ? "Other" : catLabel(key, g[0])) + ": " + n + '"></span>';
    }).join("");
    var chips = items.map(function (g) {
      var n = g.reduce(function (s, c) { return s + P.counts[c]; }, 0);
      var on = g.every(function (c) { return state.cats.has(c); });
      var label = g.length > 1 ? "Other (" + g.map(function (c) { return key === "form" ? c : c; }).join(", ") + ")" : catLabel(key, g[0]);
      return '<button type="button" class="chip" aria-pressed="' + on + '" data-c="' + esc(g.join("|")) + '"><span class="sw" style="background:' +
        P.color[g[0]] + '"></span>' + esc(label) + ' <span class="ct">' + n + "</span></button>";
    }).join("");
    legendEl.innerHTML = '<div class="crit"><b>' + esc(title) + ".</b> " + esc(info.crit || "") + "</div>" +
      '<div class="dist" aria-hidden="true">' + dist + "</div>" +
      '<div class="chips' + (state.cats.size ? " filtering" : "") + '">' + chips + "</div>" +
      (info.req ? '<div class="req"><b>What it asks of an agent:</b> ' + esc(info.req) + "</div>" : "");
  }

  function groups() {
    if (state.group === "family") {
      return A.families.map(function (f) {
        return { key: f.id, title: f.name, icon: ICON[f.id], sw: f.color, mods: A.mods.filter(function (m) { return m.fam === f.id; }) };
      });
    }
    var gs = A.forms.map(function (f) {
      return { key: f.id, title: f.id + " " + f.name, sw: null, mods: A.mods.filter(function (m) { return m.form === f.id && !m.oos; }) };
    });
    var oos = A.mods.filter(function (m) { return m.oos; });
    if (oos.length) gs.push({ key: "-", title: "Out of scope (output)", sw: null, mods: oos });
    return gs;
  }

  function renderGrid(P) {
    var shown = 0, shownBench = 0;
    gridEl.innerHTML = groups().map(function (g) {
      var nb = g.mods.filter(function (m) { return m.bench; }).length;
      var head = '<h4>' + (g.icon ? '<img src="assets/icons/' + g.icon + '.webp" alt="" width="22" height="22">' : "") +
        (g.sw ? '<span class="gsw" style="background:' + g.sw + '"></span>' : "") + esc(g.title) +
        ' <span class="cnt">' + g.mods.length + " · " + nb + " in the evaluation</span></h4>";
      var tiles = g.mods.map(function (m) {
        var ok = matches(m);
        if (ok) { shown++; if (m.bench) shownBench++; }
        var c = P.color[catOf(m, state.color)] || "var(--c-other)";
        var tint = "color-mix(in srgb, " + c + " " + (m.bench ? 17 : 7) + "%, var(--surface))";
        var tag = state.group === "family" ? (m.oos ? m.id : m.id + " · " + m.form) : m.id;
        return '<button type="button" class="tile' + (m.bench ? " on" : "") + (ok ? "" : " dim") + (m.oos ? " oos" : "") +
          '" data-id="' + m.id + '" aria-pressed="' + (state.sel === m.id) + '" style="--col:' + c + ";--tint:" + tint + '" title="' + esc(m.name) +
          '"><img class="th" src="assets/modalities/' + m.id + '.webp" alt="" width="320" height="320" loading="lazy"><span class="nm">' + esc(m.name) + '</span><span class="meta"><span class="cov" aria-hidden="true"></span>' + esc(tag) +
          (m.mm ? '<span class="mm" title="multimedia">MM</span>' : "") + '<span class="sr">' + (m.bench ? ", exercised by OmniSense-Bench" : ", not yet in OmniSense-Bench") + "</span></span></button>";
      }).join("");
      return '<div class="group"><div>' + head + '</div><div class="tiles">' + tiles + "</div></div>";
    }).join("");
    countEl.textContent = "Showing " + shown + " of " + A.mods.length + " · " + shownBench + " exercised by OmniSense-Bench";
  }

  function renderDetail() {
    var id = state.hover || state.sel;
    var m = id && A.mods.filter(function (x) { return x.id === id; })[0];
    if (!m) {
      var nb = A.mods.filter(function (x) { return x.bench; }).length;
      var nt = A.mods.filter(function (x) { return x.test; }).length;
      var nm = A.mods.filter(function (x) { return x.mm; }).length;
      detailEl.innerHTML = '<div class="det-id">ATLAS</div><div class="det-name">126 modalities</div>' +
        '<p class="det-empty">Select a tile to see its form, typical formats, its category in each of the seven facets, and the evaluation tasks that exercise it.</p>' +
        '<div class="det-block"><div class="lbl">Coverage</div><div class="val">' + nb + " exercised by OmniSense-Bench (" + nt + " in the test split)<br>" +
        nm + " multimedia, " + (A.mods.length - nm) + " beyond multimedia</div></div>" +
        '<div class="det-block"><div class="lbl">Families</div><div class="val">' + A.families.map(function (f) {
          return '<span class="det-fam" style="margin-right:10px"><span class="sw" style="background:' + f.color + '"></span>' + esc(f.name) + "</span>";
        }).join("<br>") + "</div></div>";
      return;
    }
    var fam = FAM[m.fam];
    var views = ["origin", "commonness", "media", "time", "order", "structure", "discipline"].map(function (k) {
      return "<dt>" + esc(A.views[k].title) + "</dt><dd>" + esc(m.v[k]) + "</dd>";
    }).join("");
    var bench;
    if (m.oos) bench = '<div class="det-bench">Kept as one entry and marked out of scope: the agent only reads, while recorded trajectories and control logs remain in scope.</div>';
    else if (m.bench) {
      var shown = m.tasks.slice(0, 14);
      bench = '<div class="det-bench yes">Exercised by <b>' + m.bench + "</b> task" + (m.bench > 1 ? "s" : "") + " (" + m.test + " in the test split)." +
        '<div class="tasks">' + shown.map(function (t) { return '<a href="' + REPO + t + '">' + t + "</a>"; }).join("") +
        (m.tasks.length > shown.length ? '<span class="muted" style="font-size:12px">+' + (m.tasks.length - shown.length) + " more</span>" : "") + "</div></div>";
    } else bench = '<div class="det-bench">Not yet exercised by OmniSense-Bench.</div>';
    detailEl.innerHTML = (state.sel === m.id ? '<button type="button" class="det-close" aria-label="Close details">&#215;</button>' : "") +
      '<div class="det-id">' + m.id + (m.mm ? " · MULTIMEDIA" : "") + '</div><img class="det-img" src="assets/modalities/' + m.id + '.webp" alt="Typical view of ' + esc(m.name) + '" width="320" height="320"><div class="det-name">' + esc(m.name) + "</div>" +
      '<span class="det-fam"><span class="sw" style="background:' + fam.color + '"></span>' + esc(fam.name) + "</span>" +
      (m.oos ? "" : '<div class="det-block"><div class="lbl">Form</div><div class="val">' + m.form + " · " + esc(FORM[m.form].name) + "</div></div>") +
      (m.formats && m.formats !== "-" ? '<div class="det-block"><div class="lbl">Typical formats</div><div class="val">' + esc(m.formats) + "</div></div>" : "") +
      '<div class="det-block"><div class="lbl">Seven facets</div><dl class="det-views">' + views + "</dl></div>" +
      '<div class="det-block"><div class="lbl">OmniSense-Bench</div>' + bench + "</div>";
  }

  gridEl.addEventListener("click", function (e) {
    var t = e.target.closest(".tile"); if (!t) return;
    var id = t.getAttribute("data-id");
    state.sel = state.sel === id ? null : id;
    syncSel();
  });
  var asideEl = detailEl.parentElement;
  function syncSel() {
    gridEl.querySelectorAll(".tile").forEach(function (x) { x.setAttribute("aria-pressed", x.getAttribute("data-id") === state.sel ? "true" : "false"); });
    asideEl.classList.toggle("open", !!state.sel);
    renderDetail();
  }
  detailEl.addEventListener("click", function (e) {
    if (e.target.closest(".det-close")) { state.sel = null; state.hover = null; syncSel(); }
  });
  var canHover = window.matchMedia && window.matchMedia("(hover: hover)").matches;
  if (canHover) {
    gridEl.addEventListener("mouseover", function (e) {
      var t = e.target.closest(".tile"); var id = t ? t.getAttribute("data-id") : null;
      if (id !== state.hover) { state.hover = id; renderDetail(); }
    });
    gridEl.addEventListener("mouseleave", function () { state.hover = null; renderDetail(); });
  }
  if (canHover) gridEl.addEventListener("focusin", function (e) {
    var t = e.target.closest(".tile"); if (t) { state.hover = t.getAttribute("data-id"); renderDetail(); }
  });
  if (canHover) gridEl.addEventListener("focusout", function () { state.hover = null; renderDetail(); });

  function render() {
    var P = palette(state.color);
    renderLegend(P);
    renderGrid(P);
    renderDetail();
  }
  render();
})();

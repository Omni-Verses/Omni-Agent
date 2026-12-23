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

  /* each way of using it opens its own tab in step 3 */
  document.querySelectorAll("[data-tab]").forEach(function (a) {
    a.addEventListener("click", function () { var t = document.getElementById(a.getAttribute("data-tab")); if (t) t.click(); });
  });

  /* film: a silent preview runs while it is on screen, the film itself loads on click */
  var film = document.getElementById("film");
  if (film) (function () {
    var pre = film.querySelector(".pre"), full = film.querySelector(".full"), box = film.querySelector(".film-frame"), glow = film.querySelector(".glow"), g = glow.getContext("2d");
    var still = reduce || (navigator.connection && navigator.connection.saveData), seen = false, open = false, last = 0;
    var poster = new Image(); poster.onload = function () { g.drawImage(poster, 0, 0, 32, 18); }; poster.src = pre.poster;
    function preview() { if (!seen || open || still) pre.pause(); else { var p = pre.play(); if (p) p.catch(function () {}); } }
    function light(t) {
      if (!seen) return;
      var v = open ? full : pre;
      if (t - last > 70 && v.readyState > 1 && !v.paused) { last = t; g.drawImage(v, 0, 0, 32, 18); }
      requestAnimationFrame(light);
    }
    function start(e) {
      if (e) e.preventDefault();
      if (open) return;
      open = true; film.classList.add("open"); preview();
      if (!full.src) { full.poster = pre.poster; full.src = full.getAttribute("data-src"); }
      full.hidden = false; full.focus({ preventScroll: true });
      var p = full.play(); if (p) p.catch(function () {});
    }
    film.querySelector(".film-btn").addEventListener("click", start);
    box.addEventListener("click", function () { if (!open) start(); });
    full.addEventListener("ended", function () {
      if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen();
      open = false; full.hidden = true; film.classList.remove("open"); preview();
    });
    if (!("IntersectionObserver" in window)) return;
    new IntersectionObserver(function (es) { var was = seen; seen = es[es.length - 1].isIntersecting; preview(); if (seen && !was) requestAnimationFrame(light); }, { threshold: .12 }).observe(box);
  })();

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
  document.querySelectorAll(".shot img").forEach(function (im) {
    im.addEventListener("click", function () { openLb(im.currentSrc || im.src, im.alt); });
  });
  if (lb) {
    lb.addEventListener("click", closeLb);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && lb.classList.contains("open")) closeLb(); });
  }

  /* questions in the hero: touch shows the answer, and one opens by itself in turn */
  var asks = Array.prototype.slice.call(document.querySelectorAll(".ask")), turn = 0, held = false;
  asks.forEach(function (a) { a.addEventListener("click", function () { held = true; var on = !a.classList.contains("on"); asks.forEach(function (x) { x.classList.remove("on"); }); a.classList.toggle("on", on); }); });
  if (!reduce && asks.length) {
    asks[0].classList.add("on");
    setInterval(function () { if (held || window.scrollY > 600) return; turn = (turn + 1) % asks.length; asks.forEach(function (x, i) { x.classList.toggle("on", i === turn); }); }, 3200);
  }

  /* shared helpers for the figures */
  var tip = document.getElementById("tip");
  var U = window.UI = {
    reduce: reduce, isDark: isDark,
    el: function (html) { var t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; },
    mark: function (ok) { return '<i class="mk' + (ok ? " ok" : "") + '" role="img" aria-label="' + (ok ? "correct" : "wrong") + '"><svg viewBox="0 0 12 12" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="' + (ok ? "M2.2 6.3 5 9l4.8-6" : "M3 3l6 6M9 3 3 9") + '"/></svg></i>'; },
    press: function (box, sel, b) { box.querySelectorAll(sel).forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); }); },
    show: function (html, x, y) {
      tip.innerHTML = html; tip.hidden = false;
      var w = tip.offsetWidth, h = tip.offsetHeight, X = x + 14, Y = y + 16;
      if (X + w > window.innerWidth - 8) X = x - w - 12; if (Y + h > window.innerHeight - 8) Y = y - h - 12;
      tip.style.transform = "translate(" + Math.max(8, X) + "px," + Math.max(8, Y) + "px)";
    },
    hide: function () { tip.hidden = true; },
    once: function (el, fn, margin) {
      if (!("IntersectionObserver" in window)) return fn();
      var io = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { io.disconnect(); fn(); } }, { rootMargin: margin || "0px 0px -18% 0px" }); io.observe(el);
    },
    /* elements with data-tip share one tooltip */
    tips: function (root, fn) {
      root.addEventListener("pointermove", function (e) { var t = e.target.closest("[data-tip]"); if (t && root.contains(t)) U.show(fn ? fn(t.getAttribute("data-tip"), t) : t.getAttribute("data-tip"), e.clientX, e.clientY); else U.hide(); });
      root.addEventListener("pointerleave", U.hide);
      root.addEventListener("focusin", function (e) { var t = e.target.closest("[data-tip]"); if (t && t.matches(":focus-visible")) { var b = t.getBoundingClientRect(); U.show(fn ? fn(t.getAttribute("data-tip"), t) : t.getAttribute("data-tip"), b.left + b.width / 2, b.bottom); } });
      root.addEventListener("focusout", U.hide);
    }
  };
  window.addEventListener("scroll", function () { if (!tip.hidden) U.hide(); }, { passive: true });
})();

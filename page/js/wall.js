/* Hero: a ring of modality screens around Omni-Agent. Plain WebGL2, no library. Drag to turn, hover to inspect, click to pin. */
(function () {
  "use strict";
  var A = window.ATLAS, OA = window.OA;
  var stage = document.getElementById("stage"), canvas = document.getElementById("wall");
  if (!A || !OA || !stage || !canvas) return;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var gl = canvas.getContext("webgl2", { alpha: false, antialias: true, powerPreference: "high-performance" });
  if (!gl) { stage.classList.add("no-gl"); return; }

  var ROWS = 6, COLS = 42, N = ROWS * COLS, STEP = 2 * Math.PI / COLS, TILE = STEP * 0.94;
  var WALL = ROWS * STEP, DEPTH = 0.92, FLOOR = -0.46 * WALL, MID = FLOOR + WALL / 2;
  var mods = A.mods.slice().sort(function (a, b) { return a.id < b.id ? -1 : 1; });
  var fams = {}; A.families.forEach(function (f) { fams[f.id] = { name: f.name, rgb: hex(f.color), color: f.color }; });
  var forms = {}; A.forms.forEach(function (f) { forms[f.id] = f.name; });
  function hex(h) { return [1, 3, 5].map(function (i) { return parseInt(h.slice(i, i + 2), 16) / 255; }); }

  /* tiles: the ring holds the atlas twice, so every view of half the ring shows all 126 modalities */
  var tiles = [];
  for (var k = 0; k < N; k++) {
    var c = Math.floor(k / ROWS), r = k % ROWS, m = (k % 126);
    tiles.push({ m: mods[m], layer: m, a: c * STEP, y: FLOOR + (ROWS - 1 - r + 0.5) * STEP, col: fams[mods[m].fam].rgb,
      lift: 0, dim: 0, seed: frac(Math.sin(k * 12.9898) * 43758.5453), seed2: frac(Math.sin(k * 78.233) * 12543.123), q: null });
  }
  function frac(x) { return x - Math.floor(x); }

  /* ---- programs ---- */
  function prog(vs, fs) {
    var p = gl.createProgram();
    [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(function (s) {
      var o = gl.createShader(s[0]); gl.shaderSource(o, "#version 300 es\nprecision highp float;\n" + s[1]); gl.compileShader(o);
      if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o));
      gl.attachShader(p, o);
    });
    gl.linkProgram(p);
    var u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (var i = 0; i < n; i++) { var nm = gl.getActiveUniform(p, i).name; u[nm] = gl.getUniformLocation(p, nm); }
    return { p: p, u: u };
  }
  var GATE = "uniform vec4 uGate; float gate(vec2 n){ return mix(uGate.w, 1.0, smoothstep(0.42, 1.0, length((n - vec2(0.0, uGate.z)) / uGate.xy))); }\n";
  var bg = prog(
    "const vec2 P[3]=vec2[](vec2(-1.,-1.),vec2(3.,-1.),vec2(-1.,3.)); out vec2 n; void main(){ n=P[gl_VertexID]; gl_Position=vec4(n,0.,1.); }",
    "in vec2 n; out vec4 o; uniform float uAsp,uT,uCy;\n" +
    "void main(){ vec2 p=vec2(n.x*uAsp,n.y-uCy); vec3 c=vec3(.066,.022,.030);\n" +
    " float h=exp(-(p.x*p.x/1.7+p.y*p.y/.42)); c+=h*vec3(.34,.10,.085);\n" +
    " float g=exp(-(p.x*p.x/.30+p.y*p.y/.16)); c+=g*(.15+.025*sin(uT*1.3))*vec3(1.,.62,.28);\n" +
    " c*=1.-.35*smoothstep(-.35,-1.1,n.y); float d=fract(sin(dot(gl_FragCoord.xy,vec2(12.9,78.2)))*43758.5)-.5; o=vec4(c+d/255.,1.); }");
  var tp = prog(
    "const vec2 Q[4]=vec2[](vec2(-.5,-.5),vec2(.5,-.5),vec2(-.5,.5),vec2(.5,.5));\n" +
    "layout(location=0) in vec3 c; layout(location=1) in vec3 r; layout(location=2) in vec3 u; layout(location=3) in vec4 k; layout(location=4) in vec4 l;\n" +
    "uniform mat4 uM; uniform float uFloor,uMir; out vec2 uv; out vec3 col; out vec4 s; out float fy; flat out float layer;\n" +
    "void main(){ vec2 q=Q[gl_VertexID]; vec3 p=c+r*q.x+u*q.y; fy=p.y-uFloor; if(uMir>.5) p.y=2.*uFloor-p.y; uv=vec2(q.x+.5,.5-q.y); col=k.rgb; layer=k.w; s=l; gl_Position=uM*vec4(p,1.); }",
    "in vec2 uv; in vec3 col; in vec4 s; in float fy; flat in float layer; out vec4 o; uniform mediump sampler2DArray uTex; uniform float uMir,uReady; uniform vec2 uRes;\n" + GATE +
    "void main(){ vec2 q=abs(uv-.5)-(.5-.055); float d=length(max(q,0.))+min(max(q.x,q.y),0.)-.055; float w=fwidth(d); float a=1.-smoothstep(-w,w,d);\n" +
    " if(a<.01) discard; vec3 im=texture(uTex,vec3((uv-.5)*1.07+.5,layer),uMir*2.6).rgb; im=mix(col*.28,im,uReady);\n" +
    " float b=.030+.012*s.z; vec3 cc=mix(im*s.x,mix(col,vec3(1.,.86,.6),s.z*.75)*(.55+.45*s.x+.5*s.z),smoothstep(-b-w,-b+w,d));\n" +
    " float g=mix(gate(gl_FragCoord.xy/uRes*2.-1.),1.,s.z); cc*=g*s.y; if(uMir>.5){ a*=.36*pow(clamp(1.-fy/.42,0.,1.),1.7);} o=vec4(cc*a,a); }");
  var pp = prog(
    "layout(location=0) in vec4 p; uniform mat4 uM; uniform float uPx; out float a; void main(){ gl_Position=uM*vec4(p.xyz,1.); a=p.w; gl_PointSize=clamp(uPx*(.5+p.w)/gl_Position.w,1.,7.); }",
    "in float a; out vec4 o; void main(){ float d=length(gl_PointCoord-.5)*2.; float g=exp(-d*d*3.5)*a; o=vec4(vec3(1.,.74,.40)*g,0.); }");

  /* ---- buffers ---- */
  var F = 17, data = new Float32Array(N * F), vao = gl.createVertexArray(), vbo = gl.createBuffer();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo); gl.bufferData(gl.ARRAY_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
  [[0, 3, 0], [1, 3, 3], [2, 3, 6], [3, 4, 9], [4, 4, 13]].forEach(function (a) {
    gl.enableVertexAttribArray(a[0]); gl.vertexAttribPointer(a[0], a[1], gl.FLOAT, false, F * 4, a[2] * 4); gl.vertexAttribDivisor(a[0], 1);
  });
  var NP = 170, pd = new Float32Array(NP * 4), pvao = gl.createVertexArray(), pvbo = gl.createBuffer(), parts = [];
  gl.bindVertexArray(pvao); gl.bindBuffer(gl.ARRAY_BUFFER, pvbo); gl.bufferData(gl.ARRAY_BUFFER, pd.byteLength, gl.DYNAMIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0);
  for (k = 0; k < NP; k++) parts.push(spawn({}, Math.random()));
  function spawn(p, t) {
    p.a = (Math.random() * 2 - 1) * 1.45; p.y = FLOOR + Math.random() * WALL; p.t = t; p.v = 0.10 + Math.random() * 0.13; p.b = (Math.random() - 0.5) * 0.5; p.s = 0.25 + Math.random() * 0.6; return p;
  }

  /* ---- texture array, cut from the sprite in idle slices ---- */
  var ready = 0, CELL = OA.wall.cell, tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D_ARRAY, tex);
  gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 9, gl.RGB8, CELL, CELL, 126);
  var img = new Image(); img.decoding = "async";
  img.onload = function () {
    var cv = document.createElement("canvas"); cv.width = cv.height = CELL;
    var cx = cv.getContext("2d", { willReadFrequently: true }), i = 0;
    (function slice() {
      gl.bindTexture(gl.TEXTURE_2D_ARRAY, tex);
      for (var e = Math.min(i + 21, 126); i < e; i++) {
        cx.drawImage(img, (i % OA.wall.cols) * CELL, Math.floor(i / OA.wall.cols) * CELL, CELL, CELL, 0, 0, CELL, CELL);
        gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, i, CELL, CELL, 1, gl.RGB, gl.UNSIGNED_BYTE, cv);
      }
      if (i < 126) return setTimeout(slice, 0);
      gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
      gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      var ext = gl.getExtension("EXT_texture_filter_anisotropic");
      if (ext) gl.texParameterf(gl.TEXTURE_2D_ARRAY, ext.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      ready = 1; t0 = performance.now(); stage.classList.add("ready"); kick();
    })();
  };
  img.src = canvas.getAttribute("data-src");

  /* ---- view ---- */
  var W = 1, H = 1, dpr = 1, asp = 1, hh = 0.5, shift = 0, narrow = false;
  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2); W = stage.clientWidth; H = stage.clientHeight;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    asp = W / H; narrow = asp < 0.95; hh = narrow ? 0.60 : Math.max(0.40, Math.min(0.60, 0.95 / asp)); shift = narrow ? 0.52 : 0.02; kick();
  }
  var yaw = 0.35, vel = 0, tilt = 0, tiltV = 0, px = 0, pxT = 0, focus = null, spin = null, t0 = performance.now(), M = new Float32Array(16);
  function matrix() {
    var n = 0.03, f = 6, ex = px * 0.10, ey = MID + tilt * 0.55, ez = DEPTH, p = tilt * 0.29, cp = Math.cos(p), sp = Math.sin(p);
    var sx = 1 / (hh * asp), sy = 1 / hh, A_ = -(f + n) / (f - n), B_ = -2 * f * n / (f - n);
    /* view: translate by -eye, pitch p about x; then projection with a vertical offset */
    var vy = [0, cp, -sp, -ey * cp + ez * sp], vz = [0, sp, cp, -ey * sp - ez * cp];
    var R = [[sx, 0, 0, -ex * sx], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
    for (var j = 0; j < 4; j++) { R[1][j] = sy * vy[j] - shift * vz[j]; R[2][j] = A_ * vz[j] + (j === 3 ? B_ : 0); R[3][j] = -vz[j]; }
    for (var i = 0; i < 4; i++) for (j = 0; j < 4; j++) M[j * 4 + i] = R[i][j];
  }
  function project(x, y, z) {
    var w = M[3] * x + M[7] * y + M[11] * z + M[15];
    if (w < 0.05) return null;
    return [((M[0] * x + M[4] * y + M[8] * z + M[12]) / w * 0.5 + 0.5) * W, (0.5 - (M[1] * x + M[5] * y + M[9] * z + M[13]) / w * 0.5) * H];
  }

  var hover = null, pin = null, fam = null, last = 0, raf = 0, visible = true, order = tiles.slice();
  function ease(x) { x = Math.min(Math.max(x, 0), 1); return 1 - Math.pow(1 - x, 4); }
  function wrap(a) { return a - 2 * Math.PI * Math.round(a / (2 * Math.PI)); }
  function frame(now) {
    raf = 0;
    var dt = Math.min((now - last) / 1000, 0.05); last = now;
    var T = (now - t0) / 1000;
    if (spin !== null) { var d = wrap(spin - yaw); yaw += d * (1 - Math.exp(-dt * 4)); if (Math.abs(d) < 0.004) spin = null; }
    else if (!drag) { var idle = reduce || hover || pin || fam ? 0 : 0.045; vel += (idle - vel) * (1 - Math.exp(-dt * (Math.abs(vel) > 0.1 ? 1.6 : 2.5))); yaw += vel * dt; }
    if (!drag) tilt += (tiltV - tilt) * (1 - Math.exp(-dt * 3));
    px += (pxT - px) * (1 - Math.exp(-dt * 4));
    matrix();
    var i, t, o = 0;
    tiles.forEach(function (t) {
      var a = wrap(t.a + yaw), up = t === hover || t === pin ? 1 : 0, dm = fam && t.m.fam !== fam ? 0.16 : 1;
      t.lift += (up - t.lift) * (1 - Math.exp(-dt * 10)); t.dim += (dm - t.dim) * (1 - Math.exp(-dt * 6));
      var in_ = reduce ? 1 : ease((T - 0.15 - Math.abs(a) * 0.45 - t.seed * 0.5) / 1.25), far = 1 - in_;
      var R = 1 - 0.07 * t.lift + far * (0.8 + t.seed * 1.6), y = t.y + far * (t.seed2 - 0.5) * 1.6, s = TILE * (1 + 0.34 * t.lift), th = a + far * (t.seed - 0.5) * 1.2, tw = far * (t.seed2 - 0.5) * 5;
      var ca = Math.cos(a), sa = Math.sin(a), ct = Math.cos(tw), st = Math.sin(tw);
      t.x = Math.sin(th) * R; t.z = -Math.cos(th) * R; t.yy = y;
      t.rx = ca * s * ct; t.ry = s * st; t.rz = sa * s * ct; t.ux = -ca * s * st; t.uy = s * ct; t.uz = -sa * s * st;
      t.vis = t.z < 0.86; t.d = t.z + (t.lift > 0.02 ? 9 : 0);
      t.al = in_; t.light = (0.86 + 0.34 * Math.min(Math.abs(a) / 1.41, 1)) * (1 + 0.15 * t.lift);
    });
    order.sort(function (a, b) { return a.d - b.d; });
    for (i = 0; i < N; i++) {
      t = order[i]; if (!t.vis) continue;
      data.set([t.x, t.yy, t.z, t.rx, t.ry, t.rz, t.ux, t.uy, t.uz, t.col[0], t.col[1], t.col[2], t.layer, t.light, t.dim * t.al, t.lift, 0], o * F); o++;
    }
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.disable(gl.BLEND);
    gl.useProgram(bg.p); gl.bindVertexArray(null);
    gl.uniform1f(bg.u.uAsp, asp); gl.uniform1f(bg.u.uT, reduce ? 0 : T); gl.uniform1f(bg.u.uCy, shift + 0.02);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(tp.p); gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo); gl.bufferSubData(gl.ARRAY_BUFFER, 0, data.subarray(0, o * F));
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, tex);
    gl.uniformMatrix4fv(tp.u.uM, false, M); gl.uniform1f(tp.u.uFloor, FLOOR - 0.012); gl.uniform1f(tp.u.uReady, ready); gl.uniform2f(tp.u.uRes, canvas.width, canvas.height);
    if (narrow) gl.uniform4f(tp.u.uGate, 0.01, 0.01, 0, 1); else gl.uniform4f(tp.u.uGate, Math.min(430 / W * 2, 0.95), 0.92, 0.10, 0.07);
    gl.uniform1f(tp.u.uMir, 1); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, o);
    gl.uniform1f(tp.u.uMir, 0); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, o);
    if (!reduce && T > 1) {
      for (i = 0; i < NP; i++) {
        var p = parts[i]; p.t += p.v * dt; if (p.t > 1) spawn(p, 0);
        var q = p.t * p.t * (3 - 2 * p.t), rr = 1 - q, an = p.a + p.b * q;
        pd[i * 4] = Math.sin(an) * rr; pd[i * 4 + 1] = p.y * rr + MID * q + Math.sin(q * Math.PI) * p.b * 0.18; pd[i * 4 + 2] = -Math.cos(an) * rr;
        pd[i * 4 + 3] = Math.sin(Math.min(p.t * 1.15, 1) * Math.PI) * p.s * Math.min(T - 1, 1);
      }
      gl.blendFunc(gl.ONE, gl.ONE); gl.useProgram(pp.p); gl.bindVertexArray(pvao); gl.bindBuffer(gl.ARRAY_BUFFER, pvbo); gl.bufferSubData(gl.ARRAY_BUFFER, 0, pd);
      gl.uniformMatrix4fv(pp.u.uM, false, M); gl.uniform1f(pp.u.uPx, 6.5 * dpr); gl.drawArrays(gl.POINTS, 0, NP);
    }
    place();
    if (!reduce || moving(T)) kick();
  }
  function moving(T) {
    return !ready || T < 0.3 || drag || spin !== null || Math.abs(vel) > 0.002 || Math.abs(tiltV - tilt) > 0.002 || Math.abs(pxT - px) > 0.002 ||
      tiles.some(function (t) { return (t.lift > 0.01 && t.lift < 0.99) || (t.dim > 0.17 && t.dim < 0.99); });
  }
  function kick() { if (!raf && visible) raf = requestAnimationFrame(frame); }

  /* ---- picking and the label ---- */
  function pick(x, y) {
    var best = null;
    for (var i = order.length - 1; i >= 0; i--) {
      var t = order[i]; if (!t.vis || t.al < 0.95) continue;
      var c = corners(t); if (c && inside(c, x, y)) { best = t; break; }
    }
    return best;
  }
  function corners(t) {
    var out = [];
    for (var i = 0; i < 4; i++) {
      var a = [-0.5, 0.5, 0.5, -0.5][i], b = [-0.5, -0.5, 0.5, 0.5][i];
      var p = project(t.x + t.rx * a + t.ux * b, t.yy + t.ry * a + t.uy * b, t.z + t.rz * a + t.uz * b); if (!p) return null; out.push(p);
    }
    return out;
  }
  function inside(c, x, y) {
    var s = 0;
    for (var i = 0; i < 4; i++) { var p = c[i], q = c[(i + 1) % 4], d = (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]); if (d > 0) s++; else s--; }
    return Math.abs(s) === 4;
  }
  var label = document.getElementById("wall-label"), shown = null;
  function place() {
    var t = pin || hover;
    if (t !== shown) {
      shown = t; label.hidden = !t; label.classList.toggle("pinned", !!pin);
      if (t) {
        label.style.setProperty("--fam", fams[t.m.fam].color);
        label.innerHTML = (pin ? '<img src="assets/modalities/' + t.m.id + '.webp" alt="" width="240" height="240">' : "") + "<b>" + t.m.name + "</b><span>" + fams[t.m.fam].name + (t.m.oos ? "" : " · " + forms[t.m.form]) + "</span>" +
          (pin ? "<code>" + (t.m.formats || "") + '</code><a href="#atlas" data-mod="' + t.m.id + '">Open in the atlas</a>' : "");
      }
    }
    if (!t) return;
    var c = corners(t); if (!c) { label.hidden = true; return; } label.hidden = false;
    var xs = c.map(function (p) { return p[0]; }), ys = c.map(function (p) { return p[1]; });
    var w = label.offsetWidth, h = label.offsetHeight, x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y1 = Math.max.apply(null, ys), y0 = Math.min.apply(null, ys);
    var x = (x0 + x1) / 2 - w / 2, y = y1 + 8;
    if (pin) { var mid = (x0 + x1) / 2; x = mid < W / 2 ? Math.min(mid - w / 2, W / 2 - 290 - w) : Math.max(mid - w / 2, W / 2 + 290); if (narrow) x = mid - w / 2; y = (y0 + y1) / 2 - h / 2; } else if (y + h > H - 8) y = y0 - h - 8;
    label.style.transform = "translate(" + Math.round(Math.max(8, Math.min(W - w - 8, x))) + "px," + Math.round(Math.max(66, Math.min(H - h - 8, y))) + "px)";
  }
  label.addEventListener("click", function (e) {
    var a = e.target.closest("a"); if (a) document.dispatchEvent(new CustomEvent("atlas:select", { detail: a.getAttribute("data-mod") }));
  });

  /* ---- pointer ---- */
  var drag = null;
  function at(e) { var b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; }
  function kx() { return 2 * hh * asp / W * 1.25; }
  stage.addEventListener("pointerdown", function (e) {
    if (e.button || e.target.closest("a,button,.wall-label,.ask")) return;
    var p = at(e); drag = { x: p[0], y: p[1], x0: p[0], y0: p[1], t: performance.now(), v: 0, tilt: tilt, id: e.pointerId, touch: e.pointerType === "touch" }; spin = null; vel = 0; kick();
  });
  window.addEventListener("pointermove", function (e) {
    var p = at(e);
    if (drag && e.pointerId === drag.id) {
      var now = performance.now(), dx = p[0] - drag.x, da = dx * kx();
      yaw += da; drag.v = 0.7 * drag.v + 0.3 * da / Math.max((now - drag.t) / 1000, 0.004); drag.t = now; drag.x = p[0];
      if (!drag.touch) tilt = Math.max(-0.45, Math.min(0.45, drag.tilt + (p[1] - drag.y0) / H * 1.1));
      if (Math.abs(p[0] - drag.x0) + Math.abs(p[1] - drag.y0) > 5) { drag.moved = true; stage.classList.add("grabbing"); hover = null; pin = null; stage.classList.add("touched"); }
      kick(); return;
    }
    if (e.pointerType === "touch") return;
    var over = stage.contains(e.target) && !e.target.closest(".wall-label,.ask,.fams,a,button");
    pxT = over ? p[0] / W * 2 - 1 : 0;
    var h = over ? pick(p[0], p[1]) : null;
    if (h !== hover) { hover = h; stage.classList.toggle("over", !!h); }
    kick();
  }, { passive: true });
  function up(e) {
    if (!drag || e.pointerId !== drag.id) return;
    var d = drag; drag = null; stage.classList.remove("grabbing");
    if (!d.moved && e.type === "pointerup") { var t = pick(d.x0, d.y0); pin = pin === t ? null : t; }
    else vel = performance.now() - d.t > 80 ? 0 : Math.max(-3.2, Math.min(3.2, d.v));
    tiltV = 0; kick();
  }
  window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && pin) { pin = null; kick(); } });
  canvas.addEventListener("keydown", function (e) {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { vel = e.key === "ArrowLeft" ? -0.9 : 0.9; spin = null; e.preventDefault(); kick(); }
  });

  /* ---- family legend ---- */
  var leg = document.getElementById("fams");
  var SHORT = { B: "Instruments", C: "Symbols and records", D: "Biology and medicine", F: "Earth and transport" };
  leg.innerHTML = A.families.map(function (f) {
    return '<button type="button" data-f="' + f.id + '" title="' + f.name + '" aria-pressed="false"><i style="background:' + f.color + '"></i>' + (SHORT[f.id] || f.name) + "</button>";
  }).join("");
  var keep = null;
  function setFam(f, turn) {
    fam = f; pin = null;
    if (f && turn) {
      var as = tiles.filter(function (t) { return t.m.fam === f; }).map(function (t) { return t.a; }).filter(function (a) { return a < Math.PI; });
      var mid = (Math.min.apply(null, as) + Math.max.apply(null, as)) / 2, off = narrow ? 0 : 0.62;
      var opt = [-mid + off, -mid - off, -mid + off + Math.PI, -mid - off + Math.PI].map(function (y) { return [Math.abs(wrap(y - yaw)), y]; }).sort(function (a, b) { return a[0] - b[0]; });
      spin = opt[0][1]; vel = 0;
    }
    kick();
  }
  leg.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return; var f = b.getAttribute("data-f"); keep = keep === f ? null : f;
    leg.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x.getAttribute("data-f") === keep ? "true" : "false"); });
    setFam(keep, true);
  });
  if (window.matchMedia("(hover: hover)").matches) {
    leg.addEventListener("mouseover", function (e) { var b = e.target.closest("button"); if (b) setFam(b.getAttribute("data-f"), false); });
    leg.addEventListener("mouseleave", function () { setFam(keep, false); });
  }

  new IntersectionObserver(function (es) { visible = es[0].isIntersecting; last = performance.now(); kick(); }).observe(stage);
  if ("ResizeObserver" in window) new ResizeObserver(resize).observe(stage); else window.addEventListener("resize", resize);
  canvas.addEventListener("webglcontextlost", function (e) { e.preventDefault(); visible = false; stage.classList.add("no-gl"); });
  last = performance.now(); resize();
})();

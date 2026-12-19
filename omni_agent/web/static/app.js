/* Omni-Agent web UI. Plain JavaScript, no dependencies, no requests to other hosts. */
"use strict";

const I18N = {
  en: {
    new_conv: "New conversation", conversations: "Conversations", no_convs: "No conversations yet", settings: "Settings",
    hero_title: "Ask about files of any modality",
    hero_sub: "Signals and sensor logs, audio, video, 3D scans, medical volumes, scientific formats and documents. Add your files, look at what Sense reads from them, then ask a question.",
    hero_kinds: ["ECG, EEG, IMU", "WAV, MP3, MP4", "PLY, OBJ, LAS", "DICOM, NIfTI", "HDF5, NetCDF, FITS", "PDF, scans, charts"],
    drop_here: "Drop files or folders to add them", add_files: "Add files", add_folder: "Add folder",
    use_examples: "Use the example files", files: "Files", open_sense: "Open with Sense", opening: "Opening...",
    open_hint: "Format and perception cards with overview images, no model call.",
    st_pending: "new", st_ready: "in the run", remove: "Remove", no_files: "No files yet. Drop them anywhere on this page.",
    ask_ph: "Ask about your files...", send: "Send", stop: "Stop", stopping: "Stopping after the current step...",
    enter_hint: "Enter to send, Shift+Enter for a new line. Files stay with the conversation.",
    preset_tools: "Tools only", preset_sense: "Sense", preset_omni: "Sense + Mind",
    hint_tools: "Generic tools, no perception layer.",
    hint_sense: "Cards, series engine, perception tools and experts.",
    hint_omni: "Two blind replicas check the first answer, a judge settles disagreements. About 3 to 8 times the tokens of Sense.",
    preset_locked: "The preset is fixed after the first question.",
    s_running: "Working", s_ok: "Done", s_stopped: "Stopped", s_error: "Error", s_budget_stop: "Budget reached",
    s_infra_fail: "Model request failed", s_context_limit: "Context window full", s_interrupted: "Interrupted",
    steps: "Steps", step_n: "Step {n}", n_step: "1 step", n_steps: "{n} steps", n_call: "1 tool call", n_calls: "{n} tool calls", context: "Cards and notes given to the model",
    overview: "Overview images attached by Sense", answer: "Answer", tokens: "tokens", draft: "Draft answer",
    no_answer: "(no answer)", harness_note: "Harness note", forced: "Written after the step budget ran out",
    readonly: "This conversation is from an earlier session and can only be viewed.",
    continue_copy: "New conversation with these files", run_dir: "Run directory", copy: "Copy", copied: "Copied",
    mind: "Mind", mind_done: "done", mind_running: "running", show_all: "Show all", show_less: "Show less",
    provider: "Provider", model: "Model", base_url: "Base URL", base_url_ph: "Provider default", api_key: "API key",
    key_env: "Using {env} from the environment. Enter a key here to override it.",
    key_settings: "A key is set in these settings {hint}. Leave the field empty to keep it.",
    key_missing: "No key found. Enter one here or set {env} before starting the server.",
    remember: "Remember these settings on this computer",
    remember_hint: "Saved to ~/.config/omni-agent/web.json, readable only by your user account. Without it, the key is kept in memory until the server stops.",
    default_preset: "Preset for new conversations", language: "Language of the interface and the prompts",
    save: "Save", cancel: "Cancel", clear_key: "Remove the key", saved: "Settings saved",
    model_default: "default: {m}",
    no_key_banner: "No API key is configured, so the agent cannot answer yet. Opening files with Sense works without one.",
    open_settings: "Open settings", upload_failed: "Upload failed", lang_switch: "中文",
    figures: "Images from this turn", result: "Result", code: "Code", args: "Arguments", spilled: "Full output",
    error_title: "Something went wrong", turn_k: "Question {n}",
  },
  zh: {
    new_conv: "新对话", conversations: "对话", no_convs: "还没有对话", settings: "设置",
    hero_title: "就任意模态的文件提问",
    hero_sub: "信号与传感器日志、音频、视频、三维扫描、医学影像、科学数据格式和文档。先添加文件，看看 Sense 从中读出了什么，再提问。",
    hero_kinds: ["心电、脑电、IMU", "WAV、MP3、MP4", "PLY、OBJ、LAS", "DICOM、NIfTI", "HDF5、NetCDF、FITS", "PDF、扫描件、图表"],
    drop_here: "拖入文件或文件夹即可添加", add_files: "添加文件", add_folder: "添加文件夹",
    use_examples: "使用示例文件", files: "文件", open_sense: "用 Sense 打开", opening: "正在打开…",
    open_hint: "格式卡片、感知卡片和概览图，不调用模型。",
    st_pending: "新添加", st_ready: "已在运行目录", remove: "移除", no_files: "还没有文件，可以直接拖到页面上。",
    ask_ph: "就你的文件提问…", send: "发送", stop: "停止", stopping: "当前步骤结束后停止…",
    enter_hint: "Enter 发送，Shift+Enter 换行。文件会一直保留在这个对话里。",
    preset_tools: "仅通用工具", preset_sense: "Sense", preset_omni: "Sense + Mind",
    hint_tools: "通用工具，没有感知层。",
    hint_sense: "格式卡片、计算引擎、感知工具和专家模型。",
    hint_omni: "两个盲复核副本检查第一个回答，有分歧时由裁判决定。token 约为 Sense 的 3 到 8 倍。",
    preset_locked: "第一个问题之后预设不能再改。",
    s_running: "进行中", s_ok: "完成", s_stopped: "已停止", s_error: "出错", s_budget_stop: "达到预算",
    s_infra_fail: "模型请求失败", s_context_limit: "超出上下文窗口", s_interrupted: "已中断",
    steps: "步骤", step_n: "第 {n} 步", n_step: "1 步", n_steps: "{n} 步", n_call: "1 次工具调用", n_calls: "{n} 次工具调用", context: "随问题给模型的卡片和提示",
    overview: "Sense 附上的概览图", answer: "回答", tokens: "token", draft: "草稿回答",
    no_answer: "（没有回答）", harness_note: "Harness 提示", forced: "步数预算用完后写出",
    readonly: "这个对话来自之前的会话，只能查看。",
    continue_copy: "用这些文件新建对话", run_dir: "运行目录", copy: "复制", copied: "已复制",
    mind: "Mind", mind_done: "完成", mind_running: "进行中", show_all: "展开全部", show_less: "收起",
    provider: "服务商", model: "模型", base_url: "接口地址", base_url_ph: "服务商默认", api_key: "API key",
    key_env: "正在使用环境变量 {env}。在这里填写可以覆盖它。",
    key_settings: "设置里已经有一个 key {hint}。留空则保持不变。",
    key_missing: "没有找到 key。请在这里填写，或在启动服务前设置 {env}。",
    remember: "在这台电脑上记住这些设置",
    remember_hint: "保存在 ~/.config/omni-agent/web.json，只有你的用户账户能读取。不勾选时，key 只保存在内存里，服务停止后清除。",
    default_preset: "新对话的预设", language: "界面和提示词的语言",
    save: "保存", cancel: "取消", clear_key: "删除 key", saved: "设置已保存",
    model_default: "默认：{m}",
    no_key_banner: "还没有配置 API key，agent 暂时不能回答。用 Sense 打开文件不需要 key。",
    open_settings: "打开设置", upload_failed: "上传失败", lang_switch: "English",
    figures: "本轮生成或查看的图像", result: "结果", code: "代码", args: "参数", spilled: "完整输出",
    error_title: "出错了", turn_k: "第 {n} 个问题",
  },
};

const S = {
  state: null, lang: "en", convs: [], cur: null, events: [], lastSeq: 0, timer: null, openKeys: new Set(),
  uploads: new Map(), stopping: false,
};

const $ = (id) => document.getElementById(id);
function t(key, vars) {
  let s = (I18N[S.lang] || I18N.en)[key];
  if (s === undefined) s = I18N.en[key] || key;
  if (vars) for (const k in vars) s = s.replaceAll("{" + k + "}", vars[k]);
  return s;
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function fmtSize(n) {
  if (n < 1024) return n + " B";
  const u = ["KB", "MB", "GB"]; let i = -1;
  do { n /= 1024; i++; } while (n >= 1024 && i < u.length - 1);
  return n.toFixed(n < 10 ? 1 : 0) + " " + u[i];
}
function fmtNum(n) { return n >= 10000 ? (n / 1000).toFixed(n >= 100000 ? 0 : 1) + "k" : String(n); }
function fmtWhen(sec) {
  const d = new Date(sec * 1000), now = new Date();
  const same = d.toDateString() === now.toDateString();
  return same ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { month: "short", day: "numeric" });
}

/* ---------------------------------------------------------------- API */

async function api(path, opts = {}) {
  const headers = { "X-Omni-Agent": "1", ...(opts.headers || {}) };
  let body = opts.body;
  if (body !== undefined && !(body instanceof Blob)) { headers["Content-Type"] = "application/json"; body = JSON.stringify(body); }
  const r = await fetch(path, { method: opts.method || "GET", headers, body, credentials: "same-origin" });
  let data = null;
  try { data = await r.json(); } catch (e) { data = null; }
  if (!r.ok) {
    if (r.status === 401) { location.reload(); }
    throw new Error((data && data.error) || r.status + " " + r.statusText);
  }
  return data;
}

function toast(msg, err) {
  const el = document.createElement("div");
  el.className = "toast" + (err ? " err" : "");
  el.textContent = msg;
  $("toasts").appendChild(el);
  setTimeout(() => el.remove(), err ? 7000 : 3000);
}

/* ---------------------------------------------------------------- markdown (small, escapes everything first) */

function mdInline(s) {
  const codes = [];
  s = s.replace(/`([^`\n]+)`/g, (m, c) => { codes.push(c); return "\u0000" + (codes.length - 1) + "\u0000"; });
  s = esc(s);
  s = s.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>").replace(/__([^_\n]+)__/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  s = s.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  s = s.replace(/\u0000(\d+)\u0000/g, (m, i) => "<code>" + esc(codes[+i]) + "</code>");
  return s;
}
function md(src) {
  const lines = String(src || "").replace(/\r\n?/g, "\n").split("\n");
  const out = []; let i = 0;
  const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l);
  const cells = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
  while (i < lines.length) {
    const l = lines[i];
    if (/^\s*```/.test(l)) {
      const buf = []; i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
      i++; out.push("<pre><code>" + esc(buf.join("\n")) + "</code></pre>"); continue;
    }
    if (/^\s*$/.test(l)) { i++; continue; }
    const h = l.match(/^(#{1,4})\s+(.*)$/);
    if (h) { out.push(`<h${h[1].length}>${mdInline(h[2])}</h${h[1].length}>`); i++; continue; }
    if (l.includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      const head = cells(l); i += 2; const rows = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) rows.push(cells(lines[i++]));
      out.push("<table><thead><tr>" + head.map((c) => "<th>" + mdInline(c) + "</th>").join("") + "</tr></thead><tbody>" +
        rows.map((r) => "<tr>" + r.map((c) => "<td>" + mdInline(c) + "</td>").join("") + "</tr>").join("") + "</tbody></table>");
      continue;
    }
    if (/^\s*>/.test(l)) {
      const buf = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, ""));
      out.push("<blockquote>" + md(buf.join("\n")) + "</blockquote>"); continue;
    }
    const li = l.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
    if (li) {
      const ordered = /\d/.test(li[2]); const items = [];
      while (i < lines.length) {
        const m = lines[i].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
        if (m) { items.push(m[3]); i++; continue; }
        if (/^\s{2,}\S/.test(lines[i]) && items.length) { items[items.length - 1] += " " + lines[i].trim(); i++; continue; }
        break;
      }
      out.push((ordered ? "<ol>" : "<ul>") + items.map((x) => "<li>" + mdInline(x) + "</li>").join("") + (ordered ? "</ol>" : "</ul>"));
      continue;
    }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^\s*(```|#{1,4}\s|>|[-*+]\s|\d+[.)]\s)/.test(lines[i]) &&
      !(lines[i].includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1]))) buf.push(lines[i++]);
    if (!buf.length) { buf.push(lines[i++]); }
    out.push("<p>" + buf.map(mdInline).join("<br>") + "</p>");
  }
  return out.join("\n");
}

/* ---------------------------------------------------------------- static text */

function applyI18n() {
  document.documentElement.lang = S.lang === "zh" ? "zh-CN" : "en";
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = t(el.dataset.i18nTitle); el.setAttribute("aria-label", t(el.dataset.i18nTitle)); });
  $("toggle-lang").textContent = t("lang_switch");
  $("composer-foot").textContent = t("enter_hint");
  fillPresetSelect($("preset"), $("preset").value || (S.state && S.state.settings.preset) || "sense");
  fillPresetSelect($("s-preset"), $("s-preset").value || (S.state && S.state.settings.preset) || "sense");
  updatePresetHint();
}
function fillPresetSelect(sel, value) {
  sel.innerHTML = ["tools", "sense", "omni"].map((p) => `<option value="${p}">${esc(t("preset_" + p))}</option>`).join("");
  sel.value = value;
}
function updatePresetHint() {
  const locked = S.cur && S.cur.preset;
  $("preset-hint").textContent = locked ? t("preset_locked") : t("hint_" + $("preset").value);
}

/* ---------------------------------------------------------------- theme */

function applyTheme(th) {
  const dark = th === "dark" || (th !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}
function toggleTheme() {
  const now = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("omni-theme", now); applyTheme(now);
}

/* ---------------------------------------------------------------- sidebar */

function renderConvs() {
  const el = $("conv-list");
  if (!S.convs.length) { el.innerHTML = `<div class="conv-empty">${esc(t("no_convs"))}</div>`; return; }
  el.innerHTML = S.convs.map((c) => `
    <button class="conv-item${S.cur && S.cur.id === c.id ? " active" : ""}" data-id="${esc(c.id)}">
      <span class="ci-title">${esc(c.title || t("new_conv"))}</span>
      <span class="ci-meta">${c.running ? '<span class="spin"></span>' : ""}${esc(fmtWhen(c.created))}
        ${c.preset ? "· " + esc(t("preset_" + c.preset)) : ""}${c.turns ? " · " + c.turns : ""}</span>
    </button>`).join("");
  el.querySelectorAll(".conv-item").forEach((b) => b.addEventListener("click", () => { selectConv(b.dataset.id); closeSidebar(); }));
}
async function loadConvs() {
  const d = await api("/api/conversations");
  S.convs = d.conversations; renderConvs();
}
function closeSidebar() { $("app").classList.remove("side-open"); }

/* ---------------------------------------------------------------- conversation */

async function selectConv(id) {
  stopPolling();
  S.cur = await api("/api/conversations/" + encodeURIComponent(id));
  S.events = []; S.lastSeq = 0; S.openKeys = new Set(); S.stopping = false;
  history.replaceState(null, "", "#c=" + encodeURIComponent(id));
  await fetchEvents();
  render(true);
  renderConvs();
  if (S.cur.running || S.cur.opening) startPolling();
}
async function newConv(extra) {
  stopPolling();
  S.cur = await api("/api/conversations", { method: "POST", body: extra || {} });
  S.events = []; S.lastSeq = 0; S.openKeys = new Set();
  history.replaceState(null, "", "#c=" + encodeURIComponent(S.cur.id));
  $("preset").value = S.state.settings.preset;
  await loadConvs();
  render(true);
  return S.cur;
}
async function ensureConv() { return S.cur || (await newConv()); }

async function fetchEvents() {
  if (!S.cur) return;
  const d = await api(`/api/conversations/${encodeURIComponent(S.cur.id)}/events?after=${S.lastSeq}`);
  for (const e of d.events) { S.events.push(e); S.lastSeq = Math.max(S.lastSeq, e.seq || 0); }
}
async function refresh() {
  if (!S.cur) return;
  const id = S.cur.id;
  const [det] = await Promise.all([api("/api/conversations/" + encodeURIComponent(id)), fetchEvents()]);
  if (!S.cur || S.cur.id !== id) return;
  S.cur = det;
  render(false);
}
function startPolling() {
  stopPolling();
  const tick = async () => {
    try { await refresh(); } catch (e) { /* keep polling */ }
    if (S.cur && (S.cur.running || S.cur.opening)) S.timer = setTimeout(tick, 900);
    else { S.timer = null; S.stopping = false; render(false); loadConvs(); }
  };
  S.timer = setTimeout(tick, 600);
}
function stopPolling() { if (S.timer) clearTimeout(S.timer); S.timer = null; }

/* ---------------------------------------------------------------- rendering */

function badge(status) {
  const cls = { running: "run", ok: "ok", stopped: "warn", budget_stop: "warn", context_limit: "warn", interrupted: "warn" }[status] || "err";
  const icon = status === "running" ? '<span class="spin"></span>' : '<span class="dot"></span>';
  return `<span class="badge ${cls}">${icon}${esc(t("s_" + status))}</span>`;
}
function imgGrid(urls, caption) {
  if (!urls || !urls.length) return "";
  return `<div class="img-grid">${urls.map((u) => `<img src="${esc(u)}" loading="lazy" alt="" data-cap="${esc(caption || u.split("/").pop())}">`).join("")}</div>`;
}
function fold(key, summary, body, openDefault) {
  const open = S.openKeys.has(key) || (openDefault && !S.openKeys.has("!" + key));
  return `<details class="fold" data-key="${esc(key)}" data-was="${open ? 1 : 0}"${open ? " open" : ""}><summary>${summary}</summary><div class="fold-body">${body}</div></details>`;
}
function preBox(text, key, limit = 40) {
  const lines = String(text || "").split("\n");
  if (lines.length <= limit || S.openKeys.has("pre:" + key)) {
    const more = lines.length > limit ? `<button class="show-more" data-toggle="pre:${esc(key)}">${esc(t("show_less"))}</button>` : "";
    return `<div class="pre-box${lines.length > limit ? " tall" : ""}"><pre>${esc(text)}</pre></div>${more}`;
  }
  return `<div class="pre-box"><pre>${esc(lines.slice(0, limit).join("\n"))}</pre></div><button class="show-more" data-toggle="pre:${esc(key)}">${esc(t("show_all"))} (${lines.length})</button>`;
}

function filesCard(c) {
  const files = c.files || [];
  const prog = [...S.uploads.entries()].filter(([k]) => k.startsWith(c.id + "/"));
  const chips = files.map((f) => `
    <span class="file-chip ${f.state}" title="${esc(f.name)}">
      <span class="fname">${esc(f.name)}</span><span class="fsize">${esc(fmtSize(f.size))}</span>
      ${f.state === "pending" ? `<span class="chip accent">${esc(t("st_pending"))}</span>` : ""}
      ${f.state === "pending" && !c.readonly ? `<button class="x" data-remove="${esc(f.name)}" aria-label="${esc(t("remove"))}">×</button>` : ""}
    </span>`).join("") + prog.map(([k, p]) => `
    <span class="file-chip pending"><span class="fname">${esc(k.slice(c.id.length + 1))}</span>
      <span class="progress"><div data-p="${Math.round(p * 100)}"></div></span></span>`).join("");
  const actions = c.readonly ? `<button class="btn small" id="copy-conv">${esc(t("continue_copy"))}</button>` : `
    <button class="btn small" id="btn-add-files">${esc(t("add_files"))}</button>
    <button class="btn small" id="btn-add-folder">${esc(t("add_folder"))}</button>
    <button class="btn small primary" id="btn-open"${files.length && !c.opening ? "" : " disabled"}>
      ${c.opening ? '<span class="spin"></span> ' + esc(t("opening")) : esc(t("open_sense"))}</button>
    <span class="muted small">${esc(t("open_hint"))}</span>`;
  const opened = (c.opened || []).map((o) => `
    <div class="opened-item">
      <div class="oi-head"><span>${esc(o.name)}</span>${o.error ? `<span class="badge err">${esc(o.error)}</span>` : ""}</div>
      ${imgGrid(o.images, o.name)}
      ${o.text ? preBox(o.text, "open:" + o.name, 10) : ""}
    </div>`).join("");
  return `<div class="card">
    <div class="card-head"><h3>${esc(t("files"))}</h3><span class="muted small">${files.length || ""}</span></div>
    <div class="card-body">
      ${chips ? `<div class="files">${chips}</div>` : `<div class="muted small">${esc(t("no_files"))}</div>`}
      <div class="files-actions">${actions}</div>
      ${opened ? `<div class="opened">${opened}</div>` : ""}
    </div></div>`;
}

function groupEvents(events) {
  const groups = []; let g = null;
  for (const e of events) {
    if (e.type === "user") { g = { user: e, items: [] }; groups.push(g); continue; }
    if (g) g.items.push(e);
  }
  return groups;
}
function buildSteps(items) {
  const steps = []; const calls = {}; let cur = null; let final = null; const usage = { input: 0, output: 0 };
  for (const e of items) {
    if (e.type === "assistant") {
      cur = { step: e.step, text: e.text, forced: e.forced_final, calls: [], notes: [] };
      steps.push(cur);
      if (e.usage) { usage.input += e.usage.input || 0; usage.output += e.usage.output || 0; }
      for (const c of e.tool_calls || []) { const rec = { ...c, result: null }; cur.calls.push(rec); calls[c.id] = rec; }
    } else if (e.type === "tool_result") {
      if (calls[e.call_id]) calls[e.call_id].result = e;
    } else if (e.type === "system_note" || e.type === "card") {
      (cur ? cur.notes : (steps.pre = steps.pre || [])).push(e.text);
    } else if (["llm_error", "retry", "budget_stop", "tool_error"].includes(e.type)) {
      const info = e.info || {};
      const msg = e.type + (info.kind ? " (" + info.kind + ")" : "") + (info.message ? ": " + info.message : info.reason ? ": " + info.reason : "");
      (cur ? cur.notes : (steps.pre = steps.pre || [])).push(msg);
    } else if (e.type === "final") final = e;
  }
  return { steps, final, usage };
}
function argSummary(c) {
  const a = c.args || {};
  if (c.name === "run_python") return (a.code || "").split("\n").find((l) => l.trim()) || "";
  return Object.entries(a).map(([k, v]) => k + "=" + (typeof v === "string" ? v : JSON.stringify(v))).join(", ");
}
function toolBox(c, key) {
  const r = c.result;
  const st = !r ? '<span class="spin"></span>' : r.ok ? '<span class="badge ok">ok</span>' : '<span class="badge err">error</span>';
  const a = c.args || {};
  let args = "";
  if (c.name === "run_python" && a.code) {
    const rest = { ...a }; delete rest.code;
    args = `<div class="lbl">${esc(t("code"))}</div>${preBox(a.code, key + ":code", 30)}` +
      (Object.keys(rest).length ? `<div class="lbl">${esc(t("args"))}</div>${preBox(JSON.stringify(rest, null, 1), key + ":args", 12)}` : "");
  } else if (Object.keys(a).length) {
    args = `<div class="lbl">${esc(t("args"))}</div>${preBox(JSON.stringify(a, null, 1), key + ":args", 12)}`;
  }
  const res = r ? `<div class="lbl">${esc(t("result"))}${r.spill ? ` · <a href="${esc(r.spill)}" target="_blank" rel="noopener">${esc(t("spilled"))}</a>` : ""}</div>${preBox(r.content, key + ":res", 24)}` : "";
  return `<div class="tool"><div class="tool-head">${st}<span class="tool-name">${esc(c.name)}</span><span class="tool-args">${esc(argSummary(c))}</span></div>
    ${r && r.images && r.images.length ? imgGrid(r.images) : ""}
    ${fold(key, esc(c.name === "run_python" ? t("code") : t("args")) + " / " + esc(t("result")), args + res, false)}</div>`;
}

function turnBlock(c, turn, idx, group) {
  const status = turn.status || "running";
  const { steps, final, usage } = group ? buildSteps(group.items) : { steps: [], final: null, usage: { input: 0, output: 0 } };
  const answer = (final && final.answer) || turn.answer || "";
  const ncalls = steps.reduce((n, s) => n + s.calls.length, 0);
  const secs = turn.finished && turn.started ? Math.round(turn.finished - turn.started) : turn.started ? Math.round(Date.now() / 1000 - turn.started) : 0;
  const stats = steps.length ? `${esc(t(steps.length === 1 ? "n_step" : "n_steps", { n: steps.length }))} · ${ncalls ? esc(t(ncalls === 1 ? "n_call" : "n_calls", { n: ncalls })) + " · " : ""}${fmtNum(usage.input)} / ${fmtNum(usage.output)} ${esc(t("tokens"))} · ${secs} s` : "";
  const key = `${c.id}:${idx}`;
  const stepHtml = steps.map((s, j) => {
    const isFinal = !s.calls.length && s.text && answer && s.text.trim() === answer.trim();
    const text = s.text && !isFinal ? `<div class="step-text">${s.calls.length ? md(s.text) : `<strong>${esc(t("draft"))}:</strong> ${md(s.text)}`}</div>` : "";
    const notes = s.notes.map((n) => `<div class="note"><strong>${esc(t("harness_note"))}:</strong> ${esc(n)}</div>`).join("");
    if (!text && !s.calls.length && !notes) return "";
    return `<div class="step"><div class="step-head">${esc(t("step_n", { n: s.step ?? j + 1 }))}${s.forced ? " · " + esc(t("forced")) : ""}</div>${text}${s.calls.map((x) => toolBox(x, key + ":" + x.id)).join("")}${notes}</div>`;
  }).join("");
  const ctx = group && group.user && group.user.context ? fold(key + ":ctx", esc(t("context")), preBox(group.user.context, key + ":ctxpre", 30), false) : "";
  const ov = turn.overview && turn.overview.length ? fold(key + ":ov", esc(t("overview")) + ` (${turn.overview.length})`, imgGrid(turn.overview), status === "running") : "";
  const mind = idx === 0 && c.preset === "omni" && (c.mind || []).length ?
    `<div class="mind-row">${c.mind.map((m) => `<span class="chip">${esc(t("mind"))} · ${esc(m.name)} · ${esc(t("mind_" + m.status))}</span>`).join("")}</div>` : "";
  const stepsFold = stepHtml ? fold(key + ":steps", `${esc(t("steps"))} (${steps.length})`, stepHtml, status === "running") : "";
  const viewed = steps.flatMap((s) => s.calls.flatMap((x) => (x.result && x.result.images) || []));
  const allFigs = [...new Set([...(turn.written || []), ...viewed])];
  const [answerHtml, inlined] = answerWithFigures(answer || "", allFigs);
  const body = answer ? `<div class="answer">${answerHtml}</div>` : status === "running" ? "" : `<div class="answer muted">${esc(t("no_answer"))}</div>`;
  const err = turn.error ? `<div class="err-box">${esc(turn.error)}</div>` : "";
  const figs = allFigs.filter((u) => !inlined.has(u)).slice(-4);
  const figHtml = answer && figs.length ? `<div class="figs"><div class="lbl">${esc(t("figures"))}</div>${imgGrid(figs)}</div>` : "";
  const stopping = status === "running" && S.stopping ? `<div class="note-box">${esc(t("stopping"))}</div>` : "";
  return `<div class="turn">
    <div class="q-bubble">${esc(turn.question)}</div>
    <div class="card a-card">
      <div class="card-head"><span class="who">Omni-Agent</span>${badge(status)}${mind}<span class="stats">${stats}</span></div>
      ${stopping}${ov}${ctx}${stepsFold}${err}${body}${figHtml}
    </div></div>`;
}

function fileName(u) {
  const n = String(u).split(/[?#]/)[0].split("/").pop();
  try { return decodeURIComponent(n); } catch (e) { return n; }
}

/* An answer may reference its plots as ![alt](sandbox:/work/plot.png): show the figure of this turn there. */
function answerWithFigures(src, figs) {
  const used = new Set();
  const parts = src.split(/^[ \t]*!\[([^\]\n]*)\]\(([^)\n]+)\)[ \t]*$/m);
  let html = md(parts[0]);
  for (let i = 1; i < parts.length; i += 3) {
    const u = figs.find((x) => fileName(x) === fileName(parts[i + 1].trim()));
    if (u && !used.has(u)) { used.add(u); html += imgGrid([u], parts[i]); } else if (!u && parts[i]) html += md(parts[i]);
    html += md(parts[i + 2]);
  }
  return [html, used];
}

function heroBlock() {
  const ex = (S.state.examples || []);
  return `<div class="hero">
    <h1>${esc(t("hero_title"))}</h1><p>${esc(t("hero_sub"))}</p>
    <div class="modal-grid">${t("hero_kinds").map((k) => `<span>${esc(k)}</span>`).join("")}</div>
  </div>
  <div class="dropzone">${esc(t("drop_here"))}
    <div class="row">
      <button class="btn" id="hero-files">${esc(t("add_files"))}</button>
      <button class="btn" id="hero-folder">${esc(t("add_folder"))}</button>
      ${ex.length ? `<button class="btn" id="hero-examples" title="${esc(ex.join(", "))}">${esc(t("use_examples"))}</button>` : ""}
    </div></div>`;
}

function render(scrollBottom) {
  const th = $("thread"); const sc = $("scroll");
  const nearBottom = sc.scrollHeight - sc.scrollTop - sc.clientHeight < 120;
  const keepTop = sc.scrollTop;
  const c = S.cur;
  const st = S.state;
  const parts = [];
  if (st.settings.key.source === "missing" && !(c && c.readonly)) {
    parts.push(`<div class="banner"><span>${esc(t("no_key_banner"))}</span><button class="btn small" id="banner-settings">${esc(t("open_settings"))}</button></div>`);
  }
  if (!c) {
    $("conv-title").textContent = "Omni-Agent";
    $("conv-chips").innerHTML = "";
    parts.push(heroBlock());
  } else {
    $("conv-title").textContent = c.title || t("new_conv");
    const chips = [];
    if (c.preset) chips.push(`<span class="chip accent keep">${esc(t("preset_" + c.preset))}</span>`);
    if (c.model) chips.push(`<span class="chip">${esc(c.model)}</span>`);
    chips.push(`<button class="chip" id="copy-run" title="${esc(c.run_dir)}">${esc(t("run_dir"))}</button>`);
    $("conv-chips").innerHTML = chips.join("");
    if (c.readonly) parts.push(`<div class="banner info"><span>${esc(t("readonly"))}</span></div>`);
    parts.push(filesCard(c));
    const groups = groupEvents(S.events);
    c.turns.forEach((tu, i) => parts.push(turnBlock(c, tu, i, tu.k !== undefined && tu.k !== null ? groups[tu.k] : null)));
  }
  th.innerHTML = parts.join("");
  bindThread();
  if (scrollBottom || nearBottom) sc.scrollTop = sc.scrollHeight; else sc.scrollTop = keepTop;
  // composer
  const running = c && c.running;
  $("send").hidden = !!running; $("stop").hidden = !running;
  $("question").disabled = !!(c && c.readonly);
  $("send").disabled = !!(c && c.readonly);
  $("attach").disabled = !!(c && c.readonly);
  if (c && c.preset) $("preset").value = c.preset;
  $("preset").disabled = !!(c && (c.preset || c.readonly));
  updatePresetHint();
}

function bindThread() {
  const th = $("thread");
  th.querySelectorAll(".progress > div[data-p]").forEach((d) => { d.style.width = d.dataset.p + "%"; });
  th.querySelectorAll("details.fold").forEach((d) => d.addEventListener("toggle", () => {
    if (String(+d.open) === d.dataset.was) return;
    d.dataset.was = String(+d.open);
    const k = d.dataset.key;
    if (d.open) { S.openKeys.add(k); S.openKeys.delete("!" + k); } else { S.openKeys.delete(k); S.openKeys.add("!" + k); }
  }));
  th.querySelectorAll("[data-toggle]").forEach((b) => b.addEventListener("click", () => {
    const k = b.dataset.toggle; if (S.openKeys.has(k)) S.openKeys.delete(k); else S.openKeys.add(k); render(false);
  }));
  th.querySelectorAll(".img-grid img").forEach((im) => im.addEventListener("click", () => {
    $("lightbox-img").src = im.src; $("lightbox-cap").textContent = im.dataset.cap || ""; $("lightbox").hidden = false;
  }));
  th.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", async () => {
    try { S.cur = await api(`/api/conversations/${encodeURIComponent(S.cur.id)}/files?name=${encodeURIComponent(b.dataset.remove)}`, { method: "DELETE" }); render(false); }
    catch (e) { toast(e.message, true); }
  }));
  const on = (id, fn) => { const el = $(id); if (el) el.addEventListener("click", fn); };
  on("btn-add-files", () => $("file-input").click());
  on("btn-add-folder", () => $("folder-input").click());
  on("hero-files", () => $("file-input").click());
  on("hero-folder", () => $("folder-input").click());
  on("hero-examples", async () => { try { await newConv({ examples: S.state.examples }); } catch (e) { toast(e.message, true); } });
  on("banner-settings", openSettings);
  on("btn-open", openWithSense);
  on("copy-conv", async () => { try { await newConv({ copy_from: S.cur.id }); } catch (e) { toast(e.message, true); } });
  on("copy-run", async () => {
    try { await navigator.clipboard.writeText(S.cur.run_dir); toast(t("copied") + ": " + S.cur.run_dir); }
    catch (e) { toast(S.cur.run_dir); }
  });
}

/* ---------------------------------------------------------------- actions */

async function openWithSense() {
  const c = S.cur; if (!c) return;
  S.cur.opening = true; render(false);
  try { S.cur = await api(`/api/conversations/${encodeURIComponent(c.id)}/open`, { method: "POST", body: {} }); }
  catch (e) { toast(e.message, true); await refresh(); }
  render(false);
}

async function send() {
  const q = $("question").value.trim();
  if (!q) return;
  try {
    const c = await ensureConv();
    const d = await api(`/api/conversations/${encodeURIComponent(c.id)}/ask`, { method: "POST", body: { question: q, preset: $("preset").value } });
    $("question").value = ""; autosize();
    S.cur = d; render(true); loadConvs(); startPolling();
  } catch (e) { toast(e.message, true); }
}
async function stop() {
  if (!S.cur) return;
  S.stopping = true; render(false);
  try { await api(`/api/conversations/${encodeURIComponent(S.cur.id)}/stop`, { method: "POST", body: {} }); } catch (e) { toast(e.message, true); }
}

function uploadOne(cid, file, name) {
  return new Promise((resolve, reject) => {
    const key = cid + "/" + name;
    const x = new XMLHttpRequest();
    x.open("PUT", `/api/conversations/${encodeURIComponent(cid)}/files?name=${encodeURIComponent(name)}`);
    x.setRequestHeader("X-Omni-Agent", "1");
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.upload.onprogress = (ev) => { if (ev.lengthComputable) { S.uploads.set(key, ev.loaded / ev.total); throttledRender(); } };
    x.onload = () => {
      S.uploads.delete(key);
      if (x.status >= 200 && x.status < 300) resolve(JSON.parse(x.responseText));
      else { let m = x.statusText; try { m = JSON.parse(x.responseText).error; } catch (e) { /* plain text */ } reject(new Error(name + ": " + m)); }
    };
    x.onerror = () => { S.uploads.delete(key); reject(new Error(name + ": " + t("upload_failed"))); };
    S.uploads.set(key, 0);
    x.send(file);
  });
}
let renderPending = false;
function throttledRender() { if (renderPending) return; renderPending = true; setTimeout(() => { renderPending = false; render(false); }, 150); }

async function addFiles(list) {
  const items = list.filter((x) => !x.name.split("/").some((p) => p.startsWith(".")));
  if (!items.length) return;
  const c = await ensureConv();
  if (c.readonly) return;
  render(false);
  for (const it of items) {
    try { S.cur = await uploadOne(c.id, it.file, it.name); } catch (e) { toast(e.message, true); }
    render(false);
  }
}
function fromInput(input) {
  const out = [...input.files].map((f) => ({ file: f, name: f.webkitRelativePath || f.name }));
  input.value = "";
  return out;
}
async function readEntry(entry, prefix, out) {
  if (entry.isFile) {
    await new Promise((res) => entry.file((f) => { out.push({ file: f, name: prefix + f.name }); res(); }, () => res()));
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    let batch;
    do {
      batch = await new Promise((res) => reader.readEntries(res, () => res([])));
      for (const e of batch) await readEntry(e, prefix + entry.name + "/", out);
    } while (batch.length);
  }
}
async function fromDrop(dt) {
  const out = [];
  const entries = [...(dt.items || [])].map((i) => (i.webkitGetAsEntry ? i.webkitGetAsEntry() : null)).filter(Boolean);
  if (entries.length) { for (const e of entries) await readEntry(e, "", out); return out; }
  return [...dt.files].map((f) => ({ file: f, name: f.name }));
}

/* ---------------------------------------------------------------- settings */

function keyStatus(k) {
  if (k.source === "settings") return t("key_settings", { hint: k.hint ? "(" + k.hint + ")" : "" });
  if (k.source === "environment") return t("key_env", { env: k.env });
  return t("key_missing", { env: k.env });
}
function openSettings() {
  const s = S.state.settings;
  $("s-provider").innerHTML = S.state.providers.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("");
  $("s-provider").value = s.provider;
  $("s-model").value = s.model; $("s-model").placeholder = t("model_default", { m: s.default_model || "" });
  $("s-base-url").value = s.base_url;
  $("s-key").value = ""; $("s-key-status").textContent = keyStatus(s.key);
  $("s-remember").checked = !!s.remember;
  fillPresetSelect($("s-preset"), s.preset);
  $("s-lang").value = s.lang;
  $("s-clear-key").hidden = s.key.source !== "settings";
  $("settings-modal").hidden = false;
  $("s-model").focus();
}
async function saveSettings(extra) {
  const body = {
    provider: $("s-provider").value, model: $("s-model").value.trim(), base_url: $("s-base-url").value.trim(),
    preset: $("s-preset").value, lang: $("s-lang").value, remember: $("s-remember").checked, ...(extra || {}),
  };
  const k = $("s-key").value.trim();
  if (k) body.api_key = k;
  try {
    S.state = await api("/api/settings", { method: "POST", body });
    $("s-key").value = "";
    S.lang = S.state.settings.lang;
    $("settings-modal").hidden = true;
    if (!S.cur || !S.cur.preset) $("preset").value = S.state.settings.preset;
    applyI18n(); render(false); renderConvs();
    toast(t("saved"));
  } catch (e) { toast(e.message, true); }
}
async function toggleLang() {
  try {
    S.state = await api("/api/settings", { method: "POST", body: { lang: S.lang === "zh" ? "en" : "zh" } });
    S.lang = S.state.settings.lang; applyI18n(); render(false); renderConvs();
  } catch (e) { toast(e.message, true); }
}

/* ---------------------------------------------------------------- composer */

function autosize() { const q = $("question"); q.style.height = "auto"; q.style.height = Math.min(q.scrollHeight, 220) + "px"; }

function bindStatic() {
  $("new-conv").addEventListener("click", async () => { try { await newConv(); closeSidebar(); } catch (e) { toast(e.message, true); } });
  $("open-settings").addEventListener("click", openSettings);
  $("toggle-lang").addEventListener("click", toggleLang);
  $("toggle-theme").addEventListener("click", toggleTheme);
  $("toggle-sidebar").addEventListener("click", () => $("app").classList.toggle("side-open"));
  $("scrim").addEventListener("click", closeSidebar);
  $("send").addEventListener("click", send);
  $("stop").addEventListener("click", stop);
  $("attach").addEventListener("click", () => $("file-input").click());
  $("preset").addEventListener("change", updatePresetHint);
  $("question").addEventListener("input", autosize);
  $("question").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!(S.cur && S.cur.running)) send(); }
  });
  $("file-input").addEventListener("change", (e) => addFiles(fromInput(e.target)));
  $("folder-input").addEventListener("change", (e) => addFiles(fromInput(e.target)));
  $("s-save").addEventListener("click", () => saveSettings());
  $("s-cancel").addEventListener("click", () => { $("settings-modal").hidden = true; });
  $("s-clear-key").addEventListener("click", () => saveSettings({ clear_key: true }));
  $("settings-modal").addEventListener("click", (e) => { if (e.target === $("settings-modal")) $("settings-modal").hidden = true; });
  $("lightbox").addEventListener("click", () => { $("lightbox").hidden = true; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { $("lightbox").hidden = true; $("settings-modal").hidden = true; }
  });
  const main = $("main"); let depth = 0;
  const hasFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  main.addEventListener("dragenter", (e) => { if (!hasFiles(e)) return; e.preventDefault(); depth++; $("drop-overlay").hidden = !!(S.cur && S.cur.readonly); });
  main.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
  main.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) $("drop-overlay").hidden = true; });
  main.addEventListener("drop", async (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault(); depth = 0; $("drop-overlay").hidden = true;
    if (S.cur && S.cur.readonly) return;
    addFiles(await fromDrop(e.dataTransfer));
  });
}

async function init() {
  applyTheme(localStorage.getItem("omni-theme") || "auto");
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => applyTheme(localStorage.getItem("omni-theme") || "auto"));
  bindStatic();
  try {
    S.state = await api("/api/state");
  } catch (e) {
    $("thread").innerHTML = `<div class="err-box">${esc(t("error_title"))}: ${esc(e.message)}</div>`;
    return;
  }
  S.lang = S.state.settings.lang || "en";
  $("version").textContent = "v" + S.state.version;
  $("preset").value = S.state.settings.preset;
  applyI18n();
  await loadConvs();
  const m = location.hash.match(/^#c=(.+)$/);
  if (m) { try { await selectConv(decodeURIComponent(m[1])); return; } catch (e) { history.replaceState(null, "", "#"); } }
  render(true);
}
init();

"""Sense series engine: one-dimensional numeric series behind handles, plus programmatic checks.

Long signals never enter the context. The agent opens a series with ``series_open`` and then uses compact
operations (overview, spectrum, window statistics, peaks, onsets). When the sampling rate is unknown, every
time quantity is reported in samples and the result says so. The check tools (``sense_verify_timebase``,
``sense_verify_layout``) return check IDs ``V#``.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from ..base.tools import Tool, ToolContext, ToolError
from ..i18n import Text
from ..kernel.kernel import Plugin

TIME_COLS = ("t", "time", "time_s", "timestamp", "ts", "t_s", "seconds", "sec")

T = Text({
    "en": {
        "no_numeric": "{name} has no usable numeric column",
        "prov_comment": "file (comment line {key}={val})",
        "conflict": "the comment gives fs={fs}, but the time-column step corresponds to {fs_t:.4g} Hz; the two contradict each other",
        "prov_inferred": "inferred (time column {col} has a regular step; can be checked with sense_verify_timebase)",
        "npy_axes": "the meaning of the axes is not declared; the longer axis is taken as time",
        "npy_ndim": "an npy array with {ndim} dimensions is not a series; select the axis yourself with run_python",
        "prov_mseed": "file (miniSEED header)",
        "counts": "counts (no instrument response)",
        "prov_edf": "file (EDF header)",
        "unknown_format": "Unrecognized format of {name}; for a binary file run sense_verify_layout first, then open it with dtype",
        "not_found": "File not found: {path}",
        "no_handle": "No handle {hid}; call series_open first",
        "empty_seg": "The selected interval is empty",
        "samples": "samples",
        "prov_caller": "given by the caller (source: {src})",
        "unstated": "not stated",
        "dur_unknown": "unknown (sampling rate unknown)",
        "unknown": "unknown",
        "opened": "Handle {hid}: {path}, {n} samples, sampling rate {fs} (source: {prov}), duration {dur}, "
                  "{bad} non-finite values.\nOther information: {info}\n",
        "fs_unknown_note": "Note: the sampling rate is unknown, so all later time quantities are in samples.",
        "overview": "Interval [{a:.6g}, {b:.6g}] {unit}, {n} points. Mean {mean:.6g}, standard deviation {std:.6g}; "
                    "percentiles 0/1/25/50/75/99/100%: {q}.",
        "envelope_plot": "\nEnvelope plot: {path} (view it with view_image)",
        "cycles": "cycles/sample",
        "peak_row": "  {f:.6g} {unit}  power {p:.4g} (relative to the maximum {r:.3f})",
        "env_spec": "Envelope spectrum", "pow_spec": "Power spectrum",
        "spectrum": "{kind}, resolution {res:.4g} {unit}, main peaks:\n{rows}",
        "win_long": "The window is longer than the interval",
        "winstats": "{n} full windows (window length {w} {unit}; the last {rest} points that do not fill a window are not "
                    "counted). {stat} median {med:.5g}, max {mx:.5g}, min {mn:.5g}. Starts of the {k} largest windows: {tops}. "
                    "Full table: {path}",
        "few_peaks": "Found only {n} peaks (polarity {pol}, minimum distance {dist} samples, minimum prominence {prom:.4g}). "
                     "Adjust prominence, min_distance or polarity.",
        "peaks_head": "Polarity {pol}, minimum distance {dist} samples, minimum prominence {prom:.4g}: {n} peaks in total.",
        "peaks_ibi": "Peak intervals ({u}): median {med:.5g}, mean {mean:.5g}, 5–95% percentiles {p5:.5g}–{p95:.5g}.",
        "rate_fs": "Mean rate {r1:.4g} per minute (over the total interval duration); {r2:.4g} per minute from the median interval.",
        "rate_nofs": "On average {r:.4g} peaks per 1000 samples (the sampling rate is unknown, so this cannot be converted to per minute).",
        "cluster": "Shape cluster {k}: {n} peaks; median half-height width {w:.4g} {u}, median amplitude {amp:.4g}, "
                   "median preceding interval {pre:.4g} {u}.",
        "cluster_note": "(The two clusters are only an automatic grouping by width, amplitude and prominence; whether they "
                        "correspond to a physiological or physical class requires domain judgement.)",
        "rate_win": "Counts in full windows of {win} {u} ({n} windows; the incomplete last window is not counted): median {med:.4g}; "
                    "windows with the most peaks: ",
        "rate_win_item": "start {t:.6g} count {c}",
        "peak_table": "Per-peak table: {path}",
        "onsets_none": "STA/LTA ({sta}/{lta} samples): maximum ratio {mx:.3g}, below the threshold {thr}.",
        "onsets": "STA/LTA (short window {sta}, long window {lta} samples, threshold {thr}) triggered {n} times; "
                  "first 10 ({unit}, from the start of the file): ",
        "onsets_tail": ". Maximum ratio {mx:.3g}.",
        "no_time_col": "No recognizable time column in the file",
        "tb_pass": "passed (regular step)", "tb_fail": "failed (irregular step)",
        "timebase": "Check {vid}: the time column {col} gives a sampling rate of {fs} Hz, step coefficient of variation {cv}, {verdict}.",
        "timebase_conflict": " Also: {c}.",
        "layout_name": "{dt} × {nc} interleaved channels",
        "no_layout": "No candidate layout divides the file size",
        "none": "none",
        "twins": " ({names} read exactly the same values as the best layout; the data contain no negative numbers, so signedness does not matter)",
        "grid_sq": "; the sample count {n} is a perfect square {sq}×{sq}",
        "grid_nosq": "; the sample count {n} is not a perfect square",
        "layout_row": "  {layout}: roughness {r:.4g}",
        "lay_pass": "Passed (the best layout clearly wins)",
        "lay_fail": "Failed (the candidates are too close to decide uniquely)",
        "layout": "Check {vid}: file {size} bytes (offset {off}). Sorted by roughness (adjacent-sample difference / "
                  "standard deviation):\n{rows}\nThe best layout is {ratio:.2f} times smoother than the runner-up ({second})"
                  "{twins}{grid}. {verdict}. Note: smoothness only distinguishes the data type, byte order and channel "
                  "interleaving; it cannot determine the physical unit or sensitivity.",
        "p_handle": "handle returned by series_open, e.g. S1",
        "p_time": "seconds; sample index when the sampling rate is unknown",
        "p_dtype": "for raw binary, e.g. <i2",
        "d_open": "Open a one-dimensional numeric series (CSV/TXT with one or more columns, npy, miniSEED, EDF, a MAT variable, "
                  "or raw binary with a given dtype) and return a handle and a card (number of samples, sampling rate and its "
                  "source, duration). Work on long signals through the handle; do not print raw values into the context. Pass fs "
                  "only when the sampling rate comes from a reliable source outside the file, and state that source in fs_source.",
        "d_overview": "Statistics and a min/max envelope plot of the series (the first, coarse step before zooming in).",
        "d_spectrum": "Welch power spectrum or envelope spectrum (with envelope_band=[low,high] Hz, band-pass first and then take "
                      "the envelope); returns the main peaks.",
        "d_winstats": "Compute rms/mean/std/max/min/ptp over fixed-length windows; returns the largest windows and a file with "
                      "the full table.",
        "d_peaks": "Peak detection (e.g. heartbeat R peaks, impacts): returns the count, interval statistics and rate; splits "
                   "the peaks automatically into two shape clusters by half-height width, amplitude and prominence; with "
                   "rate_window, counts peaks per full window. min_distance and rate_window are in seconds (samples when "
                   "the sampling rate is unknown).",
        "d_onsets": "STA/LTA onset detection (e.g. seismic first arrivals, sudden events); returns the trigger times.",
        "d_timebase": "Programmatic check: derive the sampling rate from the time column of a text file, check that the step "
                      "is regular, and compare it with the sampling rate given in comments. Returns a check ID V#.",
        "d_layout": "Programmatic check: for a headerless binary file, enumerate data types, byte orders and channel "
                    "interleavings, sort them by smoothness, and decide whether the best layout wins uniquely. Returns a "
                    "check ID V#.",
    },
    "zh": {
        "no_numeric": "{name} 里没有可用的数值列",
        "prov_comment": "file（注释行 {key}={val}）",
        "conflict": "注释给出 fs={fs}，时间列步长对应 {fs_t:.4g} Hz，两者矛盾",
        "prov_inferred": "inferred（时间列 {col} 步长规则，可用 sense_verify_timebase 核验）",
        "npy_axes": "轴的含义未声明，按较长轴为时间轴",
        "npy_ndim": "npy 维数 {ndim} 不是序列；请用 run_python 自己选轴",
        "prov_mseed": "file（miniSEED 头）",
        "counts": "counts（无仪器响应）",
        "prov_edf": "file（EDF 头）",
        "unknown_format": "不认识 {name} 的格式；二进制文件请先 sense_verify_layout，再带 dtype 打开",
        "not_found": "文件不存在：{path}",
        "no_handle": "没有句柄 {hid}；先用 series_open",
        "empty_seg": "选取区间为空",
        "samples": "样本",
        "prov_caller": "由调用者给出（来源：{src}）",
        "unstated": "未说明",
        "dur_unknown": "未知（采样率未知）",
        "unknown": "未知",
        "opened": "句柄 {hid}：{path}，{n} 个样本，采样率 {fs}（来源：{prov}），时长 {dur}，"
                  "非有限值 {bad} 个。\n其他信息：{info}\n",
        "fs_unknown_note": "注意：采样率未知，后续所有时间量都以样本为单位。",
        "overview": "区间 [{a:.6g}, {b:.6g}] {unit}，{n} 点。均值 {mean:.6g}，标准差 {std:.6g}；"
                    "分位数 0/1/25/50/75/99/100%：{q}。",
        "envelope_plot": "\n包络图：{path}（可用 view_image 查看）",
        "cycles": "周期/样本",
        "peak_row": "  {f:.6g} {unit}  功率 {p:.4g}（相对最大 {r:.3f}）",
        "env_spec": "包络谱", "pow_spec": "功率谱",
        "spectrum": "{kind}，分辨率 {res:.4g} {unit}，主要峰：\n{rows}",
        "win_long": "窗口比区间长",
        "winstats": "{n} 个整窗（窗长 {w} {unit}，末尾不足一窗的 {rest} 点未计）。{stat} 中位数 {med:.5g}，"
                    "最大 {mx:.5g}，最小 {mn:.5g}。最大的 {k} 窗起点：{tops}。"
                    "全表：{path}",
        "few_peaks": "只找到 {n} 个峰（极性 {pol}，最小间距 {dist} 样本，最小显著度 {prom:.4g}）。可调 prominence、min_distance 或 polarity。",
        "peaks_head": "极性 {pol}，最小间距 {dist} 样本，最小显著度 {prom:.4g}：共 {n} 个峰。",
        "peaks_ibi": "峰间隔（{u}）：中位数 {med:.5g}，均值 {mean:.5g}，5–95% 分位 {p5:.5g}–{p95:.5g}。",
        "rate_fs": "平均速率 {r1:.4g} 次/分钟（按区间总时长）；按中位间隔 {r2:.4g} 次/分钟。",
        "rate_nofs": "平均每 1000 样本 {r:.4g} 个峰（采样率未知，不能换算成每分钟）。",
        "cluster": "形态簇 {k}：{n} 个；半高宽中位数 {w:.4g} {u}，幅值中位数 {amp:.4g}，"
                   "前一间隔中位数 {pre:.4g} {u}。",
        "cluster_note": "（两簇只是按宽度、幅值、显著度的自动分组；是否对应某种生理或物理类别，需要结合领域判断。）",
        "rate_win": "按 {win} {u} 整窗计数（{n} 窗，末尾不足一窗不计）：中位数 {med:.4g}，最多的窗：",
        "rate_win_item": "起点 {t:.6g} 计 {c}",
        "peak_table": "逐峰表：{path}",
        "onsets_none": "STA/LTA（{sta}/{lta} 样本）最大比值 {mx:.3g}，未超过阈值 {thr}。",
        "onsets": "STA/LTA（短窗 {sta}、长窗 {lta} 样本，阈值 {thr}）触发 {n} 次，前 10 次（{unit}，自文件起点）：",
        "onsets_tail": "。最大比值 {mx:.3g}。",
        "no_time_col": "文件里没有可识别的时间列",
        "tb_pass": "通过（步长规则）", "tb_fail": "未通过（步长不规则）",
        "timebase": "核验 {vid}：由时间列 {col} 得采样率 {fs} Hz，步长变异系数 {cv}，{verdict}。",
        "timebase_conflict": " 另：{c}。",
        "layout_name": "{dt} × {nc} 通道交错",
        "no_layout": "没有能整除文件大小的候选布局",
        "none": "无",
        "twins": "（{names} 与最优读出的数值完全相同，数据中没有负数，有无符号不影响）",
        "grid_sq": "；样本数 {n} 是完全平方数 {sq}×{sq}",
        "grid_nosq": "；样本数 {n} 不是完全平方数",
        "layout_row": "  {layout}：粗糙度 {r:.4g}",
        "lay_pass": "通过（最优布局明显胜出）",
        "lay_fail": "未通过（候选之间差距不足，不能唯一确定）",
        "layout": "核验 {vid}：文件 {size} 字节（偏移 {off}）。按相邻样本差/标准差的粗糙度排序：\n{rows}\n"
                  "最优比次优（{second}）平滑 {ratio:.2f} 倍{twins}{grid}。{verdict}。"
                  "注意：平滑度只区分数据类型、字节序与通道交错，不能确定物理单位或灵敏度。",
        "p_handle": "series_open 返回的句柄，如 S1",
        "p_time": "秒；采样率未知时为样本序号",
        "p_dtype": "原始二进制用，如 <i2",
        "d_open": "打开一维数值序列（CSV/TXT 单列或多列、npy、miniSEED、EDF、MAT 变量，或给出 dtype 的原始二进制），返回句柄与卡片"
                  "（样本数、采样率及其来源、时长）。长信号请用句柄操作，不要把原始数值打印进上下文。只有在采样率来自文件以外的可靠来源时才传 fs，并写明 fs_source。",
        "d_overview": "序列的统计与 min/max 包络图（由粗到细的第一步）。",
        "d_spectrum": "Welch 功率谱或包络谱（给 envelope_band=[低,高] Hz 时先带通再取包络），返回主要峰。",
        "d_winstats": "按固定窗长计算 rms/mean/std/max/min/ptp，返回最大的几个窗与全表文件。",
        "d_peaks": "峰检测（如心搏 R 峰、冲击）：返回个数、间隔统计、速率；按半高宽、幅值、显著度自动分成两个形态簇；"
                   "给 rate_window 时按整窗计数。min_distance、rate_window 单位为秒（采样率未知时为样本）。",
        "d_onsets": "STA/LTA 起始检测（如地震初至、突发事件），返回触发时刻。",
        "d_timebase": "程序核验：由文本文件的时间列推出采样率，检查步长是否规则，并与注释中的采样率比对。返回核验编号 V#，可在 record_fact 中引用。",
        "d_layout": "程序核验：对无头二进制文件枚举数据类型、字节序与通道交错，按平滑度排序，判断最优布局是否唯一胜出。返回核验编号 V#。",
    },
})


def _load_csv(p: Path, column, lang: str = "en"):
    meta, lines = {}, p.read_text(errors="replace").splitlines()
    i = 0
    while i < len(lines) and lines[i].lstrip().startswith("#"):
        for k, v in re.findall(r"(\w+)\s*=\s*([^\s,;]+)", lines[i]):
            meta[k.lower()] = v
        i += 1
    rows = [r for r in lines[i:] if r.strip()]
    first = re.split(r"[,\t;]", rows[0])
    has_header = any(re.search(r"[A-Za-z_]", c) and not re.fullmatch(r"[-+0-9.eE]+", c.strip()) for c in first)
    names = [c.strip() for c in first] if has_header else [f"col{j}" for j in range(len(first))]
    body = rows[1:] if has_header else rows
    cols = {n: [] for n in names}
    for r in body:
        parts = re.split(r"[,\t;]", r)
        for n, v in zip(names, parts):
            cols[n].append(v.strip())
    num = {}
    for n, vs in cols.items():
        try:
            num[n] = np.array(vs, dtype=float)
        except ValueError:
            pass
    tcol = next((n for n in num if n.lower() in TIME_COLS), None)
    data_cols = [n for n in num if n != tcol]
    if not data_cols:
        raise ToolError(T(lang, "no_numeric", name=p.name))
    col = column if column in num else data_cols[0]
    x = num[col]
    fs, prov = None, "unknown"
    for key in ("fs", "sampling_rate", "sample_rate", "srate"):
        if key in meta:
            fs = float(re.sub(r"[^0-9.]", "", meta[key]))
            prov = T(lang, "prov_comment", key=key, val=meta[key])
    t_info = None
    if tcol is not None:
        d = np.diff(num[tcol])
        d = d[np.isfinite(d)]
        if len(d) and np.median(d) > 0:
            fs_t = 1.0 / np.median(d)
            cv = float(np.std(d) / np.median(d))
            t_info = {"column": tcol, "fs_from_time_column": round(fs_t, 6), "step_cv": round(cv, 5)}
            if fs is not None and abs(fs_t - fs) / fs > 0.01:
                t_info["conflict"] = T(lang, "conflict", fs=fs, fs_t=fs_t)
            elif fs is None and cv < 0.01:
                fs, prov = fs_t, T(lang, "prov_inferred", col=tcol)
    return x, fs, prov, {"columns": list(num), "used_column": col, "header_meta": meta, "time_column": t_info}


def _load(path: Path, column=None, channel=None, variable=None, dtype=None, n_channels=1, offset=0, lang: str = "en"):
    suf = "".join(path.suffixes).lower()
    if suf.endswith((".csv", ".txt", ".tsv")):
        return _load_csv(path, column, lang)
    if suf.endswith(".npy"):
        a = np.load(path)
        if a.ndim == 1:
            return a.astype(float), None, "unknown", {"shape": a.shape}
        if a.ndim == 2:
            ch = int(channel or 0)
            x = a[:, ch] if a.shape[0] > a.shape[1] else a[ch]
            return x.astype(float), None, "unknown", {"shape": a.shape, "channel": ch, "note": T(lang, "npy_axes")}
        raise ToolError(T(lang, "npy_ndim", ndim=a.ndim))
    if suf.endswith((".mseed", ".miniseed")):
        from obspy import read
        st = read(str(path))
        tr = st[int(channel or 0)]
        return tr.data.astype(float), float(tr.stats.sampling_rate), T(lang, "prov_mseed"), {
            "id": tr.id, "starttime": str(tr.stats.starttime), "unit": T(lang, "counts")}
    if suf.endswith(".edf"):
        import pyedflib
        f = pyedflib.EdfReader(str(path))
        labels = [lb.strip() for lb in f.getSignalLabels()]
        idx = labels.index(channel) if isinstance(channel, str) and channel in labels else int(channel or 0)
        x = f.readSignal(idx)
        fs = float(f.getSampleFrequency(idx))
        unit = f.getPhysicalDimension(idx)
        f.close()
        return x, fs, T(lang, "prov_edf"), {"channel": labels[idx], "unit": unit, "channels": labels}
    if suf.endswith(".mat"):
        from scipy.io import loadmat
        m = {k: v for k, v in loadmat(str(path)).items() if not k.startswith("__")}
        key = variable or next(k for k, v in m.items() if np.asarray(v).size > 100)
        return np.asarray(m[key], dtype=float).ravel(), None, "unknown", {"variable": key, "variables": list(m)}
    if dtype:
        raw = np.fromfile(path, dtype=np.dtype(dtype), offset=int(offset))
        n = int(n_channels or 1)
        raw = raw[: len(raw) // n * n].reshape(-1, n)
        return raw[:, int(channel or 0)].astype(float), None, "unknown", {"dtype": dtype, "n_channels": n, "offset": offset}
    raise ToolError(T(lang, "unknown_format", name=path.name))


class SeriesEnginePlugin(Plugin):
    name = "engine"
    requires = ("tools",)
    options = {}

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.run_dir = Path(c["run_dir"])
        self.handles: dict[str, dict] = {}
        self.verifications: dict[str, dict] = {}
        reg = ctx.get("tools")
        for t in self.tools():
            reg.register(t)

    def _path(self, p):
        q = (self.run_dir / p).resolve()
        if not q.is_file():
            raise ToolError(T(self.lang, "not_found", path=p))
        return q

    def _h(self, hid):
        if hid not in self.handles:
            raise ToolError(T(self.lang, "no_handle", hid=hid))
        return self.handles[hid]

    def _seg(self, h, start, end):
        fs = h["fs"]
        n = len(h["x"])
        conv = (lambda v: int(round(v * fs))) if fs else (lambda v: int(v))
        a = 0 if start is None else max(0, conv(start))
        b = n if end is None else min(n, conv(end))
        if b <= a:
            raise ToolError(T(self.lang, "empty_seg"))
        return a, b

    def _unit(self, h):
        return "s" if h["fs"] else T(self.lang, "samples")

    def _t(self, h, idx):
        return idx / h["fs"] if h["fs"] else idx

    def _verify_id(self, rec):
        vid = f"V{len(self.verifications) + 1}"
        self.verifications[vid] = rec
        return vid

    def _work_dir(self) -> Path:
        d = self.run_dir / "work"
        d.mkdir(exist_ok=True)
        return d

    def series_open(self, a, c: ToolContext):
        L = self.lang
        p = self._path(a["path"])
        x, fs, prov, info = _load(p, a.get("column"), a.get("channel"), a.get("variable"), a.get("dtype"),
                                  a.get("n_channels", 1), a.get("offset", 0), L)
        if a.get("fs"):
            fs, prov = float(a["fs"]), T(L, "prov_caller", src=a.get("fs_source", T(L, "unstated")))
        hid = f"S{len(self.handles) + 1}"
        x = np.asarray(x, dtype=float)
        self.handles[hid] = {"x": x, "fs": fs, "path": a["path"], "prov": prov}
        dur = f"{len(x) / fs:.3f} s" if fs else T(L, "dur_unknown")
        bad = int((~np.isfinite(x)).sum())
        return (T(L, "opened", hid=hid, path=a["path"], n=len(x), fs=fs if fs else T(L, "unknown"), prov=prov, dur=dur,
                  bad=bad, info=json.dumps(info, ensure_ascii=False, default=str)[:1200])
                + (T(L, "fs_unknown_note") if not fs else ""))

    def series_overview(self, a, c: ToolContext):
        h = self._h(a["handle"])
        x0, x1 = self._seg(h, a.get("start"), a.get("end"))
        x = h["x"][x0:x1]
        nb = int(a.get("n_bins", 300))
        edges = np.linspace(0, len(x), nb + 1).astype(int)
        mins = np.array([np.nanmin(x[edges[i]:edges[i + 1]]) for i in range(nb) if edges[i + 1] > edges[i]])
        maxs = np.array([np.nanmax(x[edges[i]:edges[i + 1]]) for i in range(nb) if edges[i + 1] > edges[i]])
        q = np.nanpercentile(x, [0, 1, 25, 50, 75, 99, 100])
        out = T(self.lang, "overview", a=self._t(h, x0), b=self._t(h, x1), unit=self._unit(h), n=len(x),
                mean=np.nanmean(x), std=np.nanstd(x), q=", ".join(f"{v:.5g}" for v in q))
        if a.get("plot", True):
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            tt = np.array([self._t(h, x0 + (edges[i] + edges[i + 1]) / 2) for i in range(len(mins))])
            fig, ax = plt.subplots(figsize=(10, 2.6))
            ax.fill_between(tt, mins, maxs, lw=0.5)
            ax.set_xlabel(self._unit(h))
            fig.tight_layout()
            fp = self._work_dir() / f"overview_{a['handle']}_{x0}_{x1}.png"
            fig.savefig(fp, dpi=90)
            plt.close(fig)
            out += T(self.lang, "envelope_plot", path=fp.relative_to(self.run_dir))
        return out

    def series_spectrum(self, a, c: ToolContext):
        from scipy.signal import butter, find_peaks, hilbert, sosfiltfilt, welch
        h = self._h(a["handle"])
        x0, x1 = self._seg(h, a.get("start"), a.get("end"))
        x = h["x"][x0:x1]
        x = x - np.nanmean(x)
        fs = h["fs"] or 1.0
        if a.get("envelope_band"):
            lo, hi = a["envelope_band"]
            sos = butter(4, [lo, hi], btype="band", fs=fs, output="sos")
            x = np.abs(hilbert(sosfiltfilt(sos, x)))
            x = x - x.mean()
        nper = min(len(x), int(a.get("nperseg", 2 ** int(np.log2(max(256, min(len(x) // 4, 65536)))))))
        f, P = welch(x, fs, nperseg=nper)
        if a.get("fmax"):
            m = f <= float(a["fmax"])
            f, P = f[m], P[m]
        pk, _ = find_peaks(P, distance=max(1, len(P) // 200))
        top = pk[np.argsort(P[pk])[::-1][: int(a.get("top", 8))]]
        unit = "Hz" if h["fs"] else T(self.lang, "cycles")
        rows = "\n".join(T(self.lang, "peak_row", f=f[i], unit=unit, p=P[i], r=P[i] / P[top[0]])
                         for i in sorted(top, key=lambda i: -P[i]))
        kind = T(self.lang, "env_spec") if a.get("envelope_band") else T(self.lang, "pow_spec")
        return T(self.lang, "spectrum", kind=kind, res=f[1] - f[0], unit=unit, rows=rows)

    def series_window_stats(self, a, c: ToolContext):
        h = self._h(a["handle"])
        x0, x1 = self._seg(h, a.get("start"), a.get("end"))
        x = h["x"][x0:x1]
        fs = h["fs"]
        win = int(round(float(a["window"]) * fs)) if fs else int(a["window"])
        stat = a.get("stat", "rms")
        n = len(x) // win
        if n < 1:
            raise ToolError(T(self.lang, "win_long"))
        seg = x[: n * win].reshape(n, win)
        fn = {"rms": lambda s: np.sqrt(np.mean((s - s.mean(1, keepdims=True)) ** 2, 1)), "mean": lambda s: s.mean(1),
              "std": lambda s: s.std(1), "max": lambda s: s.max(1), "min": lambda s: s.min(1), "ptp": lambda s: np.ptp(s, 1)}[stat](seg)
        fp = self._work_dir() / f"winstats_{a['handle']}_{stat}.csv"
        np.savetxt(fp, np.c_[self._t(h, x0 + np.arange(n) * win), fn], delimiter=",", header=f"start_{self._unit(h)},{stat}", comments="")
        k = int(a.get("top", 5))
        order = np.argsort(fn)[::-1]
        tops = ", ".join(f"{self._t(h, x0 + i * win):.6g}({fn[i]:.4g})" for i in order[:k])
        return T(self.lang, "winstats", n=n, w=a["window"], unit=self._unit(h), rest=len(x) - n * win, stat=stat,
                 med=np.median(fn), mx=fn.max(), mn=fn.min(), k=k, tops=tops, path=fp.relative_to(self.run_dir))

    def series_peaks(self, a, c: ToolContext):
        from scipy.signal import butter, find_peaks, peak_widths, sosfiltfilt
        L = self.lang
        h = self._h(a["handle"])
        x0, x1 = self._seg(h, a.get("start"), a.get("end"))
        x = h["x"][x0:x1].copy()
        x = x - np.nanmedian(x)
        fs = h["fs"]
        if a.get("highpass") and fs:
            x = sosfiltfilt(butter(2, float(a["highpass"]), btype="high", fs=fs, output="sos"), x)
        pol = a.get("polarity", "auto")
        if pol == "auto":
            pol = "positive" if np.percentile(x, 99.5) >= -np.percentile(x, 0.5) else "negative"
        y = x if pol == "positive" else -x
        if a.get("min_distance") is not None:
            dist = int(round(float(a["min_distance"]) * fs)) if fs else int(a["min_distance"])
        else:
            dist = None
        prom = a.get("prominence")
        prom = float(prom) if prom is not None else 0.35 * (np.percentile(y, 99.5) - np.median(y))
        if dist is None:
            pre, _ = find_peaks(y, prominence=prom)
            iv = np.diff(pre)
            dist = max(1, int(0.5 * np.percentile(iv, 25))) if len(iv) > 5 else 1
        pk, pr = find_peaks(y, distance=dist, prominence=prom)
        if len(pk) < 2:
            return T(L, "few_peaks", n=len(pk), pol=pol, dist=dist, prom=prom)
        w = peak_widths(y, pk, rel_height=0.5)[0]
        amp = x[pk]
        ibi = np.diff(pk)
        u = self._unit(h)
        conv = (lambda v: v / fs) if fs else (lambda v: v)
        out = [T(L, "peaks_head", pol=pol, dist=dist, prom=prom, n=len(pk)),
               T(L, "peaks_ibi", u=u, med=conv(np.median(ibi)), mean=conv(ibi.mean()), p5=conv(np.percentile(ibi, 5)),
                 p95=conv(np.percentile(ibi, 95)))]
        if fs:
            out.append(T(L, "rate_fs", r1=len(pk) / ((x1 - x0) / fs) * 60, r2=60 / (np.median(ibi) / fs)))
        else:
            out.append(T(L, "rate_nofs", r=len(pk) / (x1 - x0) * 1000))
        if a.get("cluster", True) and len(pk) >= 20:
            F = np.c_[w, amp, pr["prominences"]]
            Z = (F - F.mean(0)) / (F.std(0) + 1e-12)
            rng = np.random.default_rng(0)
            best = None
            for _ in range(5):
                C = Z[rng.choice(len(Z), 2, replace=False)]
                for _ in range(50):
                    lab = np.argmin(((Z[:, None, :] - C[None]) ** 2).sum(-1), 1)
                    C = np.array([Z[lab == k].mean(0) if (lab == k).any() else C[k] for k in range(2)])
                inert = ((Z - C[lab]) ** 2).sum()
                if best is None or inert < best[0]:
                    best = (inert, lab)
            lab = best[1]
            for k in range(2):
                m = lab == k
                prev = np.r_[np.nan, ibi][m]
                pre_med = conv(np.nanmedian(prev)) if np.isfinite(prev).any() else float("nan")
                out.append(T(L, "cluster", k=k, n=m.sum(), w=conv(np.median(w[m])), u=u, amp=np.median(amp[m]), pre=pre_med))
            out.append(T(L, "cluster_note"))
        win = a.get("rate_window")
        if win:
            ww = int(round(float(win) * fs)) if fs else int(win)
            n = (x1 - x0) // ww
            counts = np.bincount(pk // ww, minlength=n)[:n]
            order = np.argsort(counts)[::-1][:5]
            out.append(T(L, "rate_win", win=win, u=u, n=n, med=np.median(counts))
                       + ", ".join(T(L, "rate_win_item", t=self._t(h, x0 + i * ww), c=counts[i]) for i in order))
        fp = self._work_dir() / f"peaks_{a['handle']}_{x0}_{x1}.csv"
        np.savetxt(fp, np.c_[self._t(h, x0 + pk), amp, w, pr["prominences"]], delimiter=",",
                   header=f"t_{u},amplitude,width_samples,prominence", comments="")
        out.append(T(L, "peak_table", path=fp.relative_to(self.run_dir)))
        return "\n".join(out)

    def series_onsets(self, a, c: ToolContext):
        from obspy.signal.trigger import classic_sta_lta
        h = self._h(a["handle"])
        x0, x1 = self._seg(h, a.get("start"), a.get("end"))
        x = h["x"][x0:x1] - np.nanmean(h["x"][x0:x1])
        fs = h["fs"] or 1.0
        sta = int(float(a.get("sta", 1.0)) * fs) if h["fs"] else int(a.get("sta", 50))
        lta = int(float(a.get("lta", 30.0)) * fs) if h["fs"] else int(a.get("lta", 1500))
        if a.get("band") and h["fs"]:
            from scipy.signal import butter, sosfiltfilt
            x = sosfiltfilt(butter(4, a["band"], btype="band", fs=fs, output="sos"), x)
        r = classic_sta_lta(x, sta, lta)
        r[: lta] = 0
        thr = float(a.get("threshold", 4.0))
        on = np.flatnonzero((r[1:] >= thr) & (r[:-1] < thr)) + 1
        if not len(on):
            return T(self.lang, "onsets_none", sta=sta, lta=lta, mx=r.max(), thr=thr)
        return (T(self.lang, "onsets", sta=sta, lta=lta, thr=thr, n=len(on), unit=self._unit(h))
                + ", ".join(f"{self._t(h, x0 + i):.6g}" for i in on[:10]) + T(self.lang, "onsets_tail", mx=r.max()))

    def sense_verify_timebase(self, a, c: ToolContext):
        L = self.lang
        p = self._path(a["path"])
        _, fs, prov, info = _load_csv(p, a.get("column"), L)
        t = info.get("time_column")
        if not t:
            raise ToolError(T(L, "no_time_col"))
        ok = t["step_cv"] < 0.01
        rec = {"name": "sampling_rate", "value": t["fs_from_time_column"], "passed": bool(ok),
               "method": f"time column {t['column']} step cv {t['step_cv']}", "path": a["path"], "conflict": t.get("conflict")}
        vid = self._verify_id(rec)
        return (T(L, "timebase", vid=vid, col=t["column"], fs=t["fs_from_time_column"], cv=t["step_cv"],
                  verdict=T(L, "tb_pass") if ok else T(L, "tb_fail"))
                + (T(L, "timebase_conflict", c=t["conflict"]) if t.get("conflict") else ""))

    def sense_verify_layout(self, a, c: ToolContext):
        L = self.lang
        p = self._path(a["path"])
        size = p.stat().st_size
        off = int(a.get("offset", 0))
        raw = p.read_bytes()[off:]
        cands = []
        for dt in ["i2", "u2", "i4", "f4", "f8", "u1"]:
            for bo in ["<", ">"] if dt != "u1" else ["|"]:
                d = np.dtype(bo + dt) if dt != "u1" else np.dtype("u1")
                if len(raw) % d.itemsize:
                    continue
                v = np.frombuffer(raw[: len(raw) // d.itemsize * d.itemsize], d).astype(float)
                if not np.isfinite(v).all() or v.std() == 0:
                    continue
                for nc in ([int(a["n_channels"])] if a.get("n_channels") else [1, 2, 3, 4]):
                    if len(v) % nc:
                        continue
                    m = v.reshape(-1, nc)
                    rough = float(np.median([np.mean(np.abs(np.diff(m[:, j]))) / (m[:, j].std() + 1e-12) for j in range(nc)]))
                    if d.kind == "u" and d.itemsize > 1:
                        half = 2 ** (8 * d.itemsize - 1)
                        if np.mean(np.abs(np.diff(m, axis=0)) > half) > 1e-3:
                            rough *= 10
                    cands.append({"layout": T(L, "layout_name", dt=d.str, nc=nc), "roughness": rough,
                                  "key": (d.byteorder, d.itemsize, d.kind, nc)})
        if not cands:
            raise ToolError(T(L, "no_layout"))
        cands.sort(key=lambda r: r["roughness"])
        best = cands[0]
        twins = [r for r in cands[1:] if r["key"][0] == best["key"][0] and r["key"][1] == best["key"][1] and r["key"][3] == best["key"][3]
                 and abs(r["roughness"] - best["roughness"]) < 1e-9]
        rest = [r for r in cands[1:] if r not in twins]
        second = rest[0] if rest else {"roughness": np.inf, "layout": T(L, "none")}
        twin_note = T(L, "twins", names=", ".join(t["layout"] for t in twins)) if twins else ""
        n = (len(raw)) // np.dtype(best["layout"].split()[0]).itemsize
        sq = int(round(n ** 0.5))
        grid = T(L, "grid_sq", n=n, sq=sq) if sq * sq == n else T(L, "grid_nosq", n=n)
        ratio = second["roughness"] / max(best["roughness"], 1e-12)
        ok = ratio >= 2.5
        rec = {"name": "binary_layout", "value": best["layout"] + grid, "passed": bool(ok),
               "method": f"roughness best {best['roughness']:.3g}, second {second['roughness']:.3g}, ratio {ratio:.2f}", "path": a["path"]}
        vid = self._verify_id(rec)
        rows = "\n".join(T(L, "layout_row", layout=r["layout"], r=r["roughness"]) for r in cands[:6])
        return T(L, "layout", vid=vid, size=size, off=off, rows=rows, second=second["layout"], ratio=ratio, twins=twin_note,
                 grid=grid, verdict=T(L, "lay_pass") if ok else T(L, "lay_fail"))

    def tools(self) -> list[Tool]:
        L = self.lang
        H = {"type": "string", "description": T(L, "p_handle")}
        TT = {"type": "number", "description": T(L, "p_time")}
        return [
            Tool("series_open", T(L, "d_open"),
                 {"type": "object", "properties": {"path": {"type": "string"}, "column": {"type": "string"}, "channel": {"type": ["string", "integer"]},
                                                   "variable": {"type": "string"}, "dtype": {"type": "string", "description": T(L, "p_dtype")},
                                                   "n_channels": {"type": "integer"}, "offset": {"type": "integer"},
                                                   "fs": {"type": "number"}, "fs_source": {"type": "string"}}, "required": ["path"]},
                 self.series_open, kind="compute"),
            Tool("series_overview", T(L, "d_overview"),
                 {"type": "object", "properties": {"handle": H, "start": TT, "end": TT, "n_bins": {"type": "integer"}, "plot": {"type": "boolean"}},
                  "required": ["handle"]}, self.series_overview, kind="compute"),
            Tool("series_spectrum", T(L, "d_spectrum"),
                 {"type": "object", "properties": {"handle": H, "start": TT, "end": TT, "fmax": {"type": "number"},
                                                   "envelope_band": {"type": "array", "items": {"type": "number"}}, "top": {"type": "integer"},
                                                   "nperseg": {"type": "integer"}}, "required": ["handle"]}, self.series_spectrum, kind="compute"),
            Tool("series_window_stats", T(L, "d_winstats"),
                 {"type": "object", "properties": {"handle": H, "window": {"type": "number"}, "stat": {"type": "string"}, "start": TT, "end": TT,
                                                   "top": {"type": "integer"}}, "required": ["handle", "window"]}, self.series_window_stats, kind="compute"),
            Tool("series_peaks", T(L, "d_peaks"),
                 {"type": "object", "properties": {"handle": H, "start": TT, "end": TT, "polarity": {"type": "string", "enum": ["auto", "positive", "negative"]},
                                                   "min_distance": {"type": "number"}, "prominence": {"type": "number"}, "highpass": {"type": "number"},
                                                   "cluster": {"type": "boolean"}, "rate_window": {"type": "number"}}, "required": ["handle"]},
                 self.series_peaks, kind="compute"),
            Tool("series_onsets", T(L, "d_onsets"),
                 {"type": "object", "properties": {"handle": H, "start": TT, "end": TT, "sta": {"type": "number"}, "lta": {"type": "number"},
                                                   "threshold": {"type": "number"}, "band": {"type": "array", "items": {"type": "number"}}},
                  "required": ["handle"]}, self.series_onsets, kind="compute"),
            Tool("sense_verify_timebase", T(L, "d_timebase"),
                 {"type": "object", "properties": {"path": {"type": "string"}, "column": {"type": "string"}}, "required": ["path"]},
                 self.sense_verify_timebase, kind="compute"),
            Tool("sense_verify_layout", T(L, "d_layout"),
                 {"type": "object", "properties": {"path": {"type": "string"}, "offset": {"type": "integer"}, "n_channels": {"type": "integer"}},
                  "required": ["path"]}, self.sense_verify_layout, kind="compute"),
        ]

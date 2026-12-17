"""Sense perception adapter worker: turns a file of any perceptual modality into a text card (structure and
metadata) plus overview images (frame sheets, waveform and spectrogram, orthographic views, orthogonal slices,
rendered pages). Run with the tool interpreter:

    python -I perceive_worker.py '<json args>'  ->  one JSON line {"text": ..., "images": [...], "kind": ...}

args: {"op": "perceive" | "look", "path": ..., "out_dir": ..., "lang": "en" | "zh", plus the look parameters}
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp", ".ogv", ".mts"}
AUDIO = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".aif", ".aiff", ".wma", ".au", ".snd"}
MESH = {".ply", ".obj", ".stl", ".off", ".glb", ".gltf", ".3mf", ".dae"}
PCD = {".pcd", ".xyz", ".pts", ".las", ".laz"}
VOL = {".nii", ".gz", ".nrrd", ".mha", ".mhd", ".mgz"}
IMG = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".jp2", ".pgm", ".ppm", ".exr", ".hdr"}
DOC = {".pdf"}

LANG = "en"
TEXT = {
    "en": {
        "rotate": "  note: has rotation metadata; the display orientation differs from the storage orientation",
        "decode_fail": "  (frame-by-frame decoding failed: {e})",
        "video_hint": "  The overview sheet is a thumbnail (about 350 pixels wide per frame), only for getting a sense of the content "
                      "and locating time ranges; to read text, count objects, judge details or find exact moments, use look: "
                      "at=[t,...] with ≤4 frames gives single frames at the original resolution, region=[x0,y0,x1,y1] (original "
                      "pixel coordinates) zooms into an area, and range=[t0,t1] samples frames densely within a time range so "
                      "you can narrow it step by step.",
        "single": "; each frame given separately",
        "single_region": " (region enlarged)",
        "single_full": " (original resolution; frames narrower than 768 px enlarged)",
        "sheet": "; with more than 4 frames a contact sheet (thumbnails) is returned; to read text or see details, use at "
                 "with ≤4 frames plus region",
        "audio_hint": "  Use look to zoom into a time range (range=[t0,t1]); use listen to have an audio model listen to a segment "
                      "and answer questions (expert output, may be wrong, check against the spectrogram).",
        "pcd_lzf": "binary_compressed PCD: decode it yourself with run_python (LZF)",
        "mesh_units": " (units are squared/cubed file coordinate units; the volume of a non-watertight mesh is unreliable)",
        "unit_hint": "  unit hint: largest extent {x:.4g} (file coordinate units; {guess}; check against the question)",
        "mm": "looks like millimetres", "m": "looks like metres", "small": "possibly metres (small object) or normalised",
        "three_hint": "  Use look to crop a region (region=[xmin,ymin,zmin,xmax,ymax,zmax]) or change the viewpoint (view=[elev,azim]).",
        "vol_4d": "  4D/multi-channel: shape={shape}, showing volume 0",
        "labels": "  looks like a label map: ",
        "vol_hint": "  voxel spacing after reorientation for display (mm)={sp}; use look with axis (0/1/2) and index, or window=[lo,hi].",
        "tiff_fail": "  (tifffile failed: {e})",
        "region": "  region [{x0},{y0},{x1},{y1}] → shape {shape} (enlarged for display)",
        "stretch": "  not 8-bit or out of range: stretched to the 0.5–99.5 percentiles for display ({lo:.4g}–{hi:.4g})",
        "image_hint": "  The overview image has been scaled for display; to read small text or count small objects, use look with "
                      "region=[x0,y0,x1,y1] (original pixel coordinates) to zoom in.",
        "no_pdf": "  (neither PyMuPDF nor poppler is available in this environment, so the PDF cannot be rendered; parse it "
                  "yourself with run_python)",
        "no_adapter": "[{k}] {path}: no dedicated perception adapter; use the format cards and series tools for tables and numeric "
                      "series, and run_python for other binary formats.",
        "error": "[{k}] perception adapter error: {err}\n{tb}",
    },
    "zh": {
        "rotate": "  注意：带旋转元数据，显示方向与存储方向不同",
        "decode_fail": "  (逐帧解码失败：{e})",
        "video_hint": "  概览拼图是缩略图（每帧约 350 像素宽），只用于了解内容与定位时段；读文字、数目标、判断细节或精确时刻，"
                      "请用 look：at=[t,...] 取 ≤4 帧给原分辨率单帧，region=[x0,y0,x1,y1]（原始像素坐标）放大局部，range=[t0,t1] 在时段内密集取帧逐步缩小区间。",
        "single": "；每帧单独给出",
        "single_region": "（区域已放大）",
        "single_full": "（原分辨率，宽度不足 768 的已放大）",
        "sheet": "；帧数多于 4 时为拼图（缩略），读文字或看细节请用 at 取 ≤4 帧并加 region",
        "audio_hint": "  可用 look 放大时间段（range=[t0,t1]）；可用 listen 让音频模型直接听某一段并回答问题（专家输出，可能出错，需与频谱核对）。",
        "pcd_lzf": "binary_compressed PCD：请用 run_python 自行解码（LZF）",
        "mesh_units": " (单位为文件坐标单位的平方/立方；非水密网格体积不可靠)",
        "unit_hint": "  单位提示：最大边长 {x:.4g}（文件坐标单位；{guess}，请结合题意核对）",
        "mm": "像是毫米", "m": "像是米", "small": "可能是米（小物体）或已归一化",
        "three_hint": "  可用 look 裁剪区域（region=[xmin,ymin,zmin,xmax,ymax,zmax]）或换视角（view=[elev,azim]）。",
        "vol_4d": "  4D/多通道：shape={shape}，显示第 0 个体",
        "labels": "  看起来是标签图：",
        "vol_hint": "  显示用重排后的体素间距(mm)={sp}；可用 look 指定 axis(0/1/2) 与 index，或 window=[lo,hi]。",
        "tiff_fail": "  (tifffile 失败：{e})",
        "region": "  region [{x0},{y0},{x1},{y1}] → shape {shape}（显示时已放大）",
        "stretch": "  非 8 位或超范围：显示时按 0.5–99.5 百分位拉伸（{lo:.4g}–{hi:.4g}）",
        "image_hint": "  概览图按显示尺寸缩放过；读小字、数小目标请用 look 加 region=[x0,y0,x1,y1]（原始像素坐标）放大。",
        "no_pdf": "  (本环境没有 PyMuPDF 或 poppler，无法渲染 PDF；请用 run_python 自行解析)",
        "no_adapter": "[{k}] {path}: 没有专门的感知适配器；表格与数值序列请用格式卡片与 series 工具，其他二进制格式请用 run_python。",
        "error": "[{k}] 感知适配器出错：{err}\n{tb}",
    },
}


def _t(key, **kw):
    s = TEXT[LANG][key]
    return s.format(**kw) if kw else s



def _out(out_dir, stem):
    """Atomically claim a new file name so that parallel look calls never overwrite each other."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    i = 0
    while True:
        p = Path(out_dir) / f"{stem}{'_' + str(i) if i else ''}.png"
        try:
            os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return p
        except FileExistsError:
            i += 1


def _save(fig, out_dir, stem):
    p = _out(out_dir, stem)
    fig.savefig(p, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return str(p)


def _ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "{}")


def _fmt_meta(d, keys):
    return ", ".join(f"{k}={d[k]}" for k in keys if k in d and d[k] not in (None, "", "N/A"))


# ---------------------------------------------------------------------- video
def _video_frames(path, times, width=480):
    import av
    out = []
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        for t in times:
            c.seek(int(max(t, 0) / s.time_base), stream=s, any_frame=False, backward=True)
            best = None
            for f in c.decode(s):
                ft = float(f.pts * s.time_base) if f.pts is not None else 0.0
                best = (ft, f)
                if ft >= t - 1e-3:
                    break
            if best:
                img = best[1].to_ndarray(format="rgb24")
                out.append((best[0], img))
    return out


def _sheet(frames, title, out_dir, stem, cols=4):
    n = len(frames)
    rows = int(np.ceil(n / cols))
    h, w = frames[0][1].shape[:2]
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 3.2, rows * 3.2 * h / w + 0.4))
    for ax in np.atleast_1d(axes).ravel():
        ax.axis("off")
    for ax, (t, img) in zip(np.atleast_1d(axes).ravel(), frames):
        ax.imshow(img)
        ax.set_title(f"t={t:.2f}s", fontsize=8)
    fig.suptitle(title, fontsize=9)
    return _save(fig, out_dir, stem)


def video_perceive(path, out_dir, n=12):
    pr = _ffprobe(path)
    vs = [s for s in pr.get("streams", []) if s.get("codec_type") == "video"]
    aus = [s for s in pr.get("streams", []) if s.get("codec_type") == "audio"]
    fmt = pr.get("format", {})
    v = vs[0] if vs else {}
    dur = float(fmt.get("duration") or v.get("duration") or 0)
    fr = v.get("avg_frame_rate", "0/1")
    try:
        a, b = fr.split("/")
        fps = float(a) / float(b) if float(b) else None
    except Exception:  # noqa: BLE001
        fps = None
    lines = [f"[video] {Path(path).name}: container={fmt.get('format_name')}, duration={dur:.3f}s, size={fmt.get('size')} bytes",
             f"  video: {_fmt_meta(v, ['codec_name', 'width', 'height', 'avg_frame_rate', 'r_frame_rate', 'nb_frames', 'pix_fmt'])}"
             + (f", fps≈{fps:.4f}" if fps else "")]
    if v.get("tags", {}).get("rotate") or any(sd.get("rotation") for sd in v.get("side_data_list", []) or []):
        lines.append(_t("rotate"))
    for a_ in aus:
        lines.append(f"  audio: {_fmt_meta(a_, ['codec_name', 'sample_rate', 'channels', 'channel_layout', 'duration'])}")
    tags = fmt.get("tags") or {}
    if tags:
        lines.append("  tags: " + ", ".join(f"{k}={v_}" for k, v_ in list(tags.items())[:8]))
    imgs = []
    # exact frame count and motion energy from a low-resolution full decode
    try:
        import av
        diffs, ts, prev = [], [], None
        with av.open(str(path)) as c:
            s = c.streams.video[0]
            s.thread_type = "AUTO"
            for f in c.decode(s):
                g = f.to_ndarray(format="gray")[::4, ::4].astype(np.float32)
                ts.append(float(f.pts * s.time_base) if f.pts is not None else len(ts) / (fps or 25))
                diffs.append(0.0 if prev is None else float(np.mean(np.abs(g - prev))))
                prev = g
        lines.append(f"  decoded frames={len(ts)}, first pts={ts[0]:.3f}s, last pts={ts[-1]:.3f}s")
        d = np.array(diffs)
        if len(d) > 3:
            thr = np.median(d) + 6 * (np.median(np.abs(d - np.median(d))) + 1e-6)
            cuts = [round(ts[i], 2) for i in np.where(d > max(thr, 12))[0]]
            if cuts:
                lines.append(f"  possible scene cuts / abrupt changes at t≈ {cuts[:20]}")
            fig, ax = plt.subplots(figsize=(8, 2.2))
            ax.plot(ts, d, lw=0.8)
            ax.set_xlabel("time (s)")
            ax.set_ylabel("mean |Δ| (gray)")
            ax.set_title("frame-to-frame change (motion energy)")
            imgs.append(_save(fig, out_dir, "video_motion"))
    except Exception as e:  # noqa: BLE001
        lines.append(_t("decode_fail", e=e))
    if dur > 0:
        times = list(np.linspace(0, max(dur - 1e-3, 0), n))
        fr_ = _video_frames(path, times)
        if fr_:
            imgs.insert(0, _sheet(fr_, f"{Path(path).name}: {len(fr_)} frames evenly spaced", out_dir, "video_sheet"))
    lines.append(_t("video_hint"))
    return "\n".join(lines), imgs


def _upscale(im, min_w=768, max_w=1600):
    from PIL import Image
    h, w = im.shape[:2]
    f = min(max(1.0, min_w / max(w, 1)), max_w / max(w, 1))
    if abs(f - 1) < 1e-3:
        return im
    return np.array(Image.fromarray(im).resize((int(w * f), int(h * f)), Image.LANCZOS))


def _single(im, title, out_dir, stem):
    from PIL import Image, ImageDraw
    img = Image.fromarray(_upscale(im))
    canvas = Image.new("RGB", (img.width, img.height + 22), "white")
    canvas.paste(img.convert("RGB"), (0, 22))
    ImageDraw.Draw(canvas).text((4, 4), title, fill="black")
    p = _out(out_dir, stem)
    canvas.save(p)
    return str(p)


def video_look(path, out_dir, at=None, range_=None, n=12, region=None):
    if range_:
        at = list(np.linspace(range_[0], range_[1], n))
    frames = _video_frames(path, at or [0])
    if region:
        x0, y0, x1, y1 = [int(v) for v in region]
        frames = [(t, im[y0:y1, x0:x1]) for t, im in frames]
    txt = f"frames at t={[round(t, 3) for t, _ in frames]}" + (f", region={region}" if region else "") + f", shape={frames[0][1].shape if frames else None}"
    if not frames:
        return txt, []
    if len(frames) <= 4:
        txt += _t("single") + (_t("single_region") if region else _t("single_full"))
        return txt, [_single(im, f"t={t:.3f}s" + (f" region={region}" if region else ""), out_dir, "video_frame") for t, im in frames]
    if region:
        frames = [(t, _upscale(im, 400, 800)) for t, im in frames]
    txt += _t("sheet")
    return txt, [_sheet(frames, txt[:120], out_dir, "video_look", cols=min(4, len(frames)))]


# ---------------------------------------------------------------------- audio
def _load_audio(path):
    try:
        import soundfile as sf
        y, sr = sf.read(str(path), always_2d=True)
        return y.T.astype(np.float32), sr, "soundfile"
    except Exception:  # noqa: BLE001
        import librosa
        y, sr = librosa.load(str(path), sr=None, mono=False)
        return np.atleast_2d(y).astype(np.float32), sr, "librosa"


def audio_perceive(path, out_dir, t0=None, t1=None):
    pr = _ffprobe(path)
    a = next((s for s in pr.get("streams", []) if s.get("codec_type") == "audio"), {})
    y, sr, how = _load_audio(path)
    ch, n = y.shape
    lines = [f"[audio] {Path(path).name}: codec={a.get('codec_name')}, sample_rate={sr} Hz, channels={ch}, samples={n}, duration={n / sr:.3f}s"
             + (f", bits={a.get('bits_per_sample') or a.get('bits_per_raw_sample')}" if (a.get('bits_per_sample') or a.get('bits_per_raw_sample')) else "")]
    tags = (pr.get("format", {}) or {}).get("tags") or {}
    if tags:
        lines.append("  tags: " + ", ".join(f"{k}={v}" for k, v in list(tags.items())[:8]))
    s0, s1 = int((t0 or 0) * sr), int((t1 or n / sr) * sr)
    seg = y[:, s0:s1]
    mono = seg.mean(0)
    peak = float(np.max(np.abs(seg))) if seg.size else 0
    rms = float(np.sqrt(np.mean(mono ** 2))) if mono.size else 0
    lines.append(f"  peak={peak:.4f} ({20 * np.log10(peak + 1e-12):.1f} dBFS), rms={rms:.4f} ({20 * np.log10(rms + 1e-12):.1f} dBFS)")
    if ch > 1:
        corr = [float(np.corrcoef(seg[0], seg[i])[0, 1]) if np.std(seg[i]) > 0 and np.std(seg[0]) > 0 else float("nan") for i in range(1, ch)]
        lines.append(f"  inter-channel correlation with ch0: {[round(c, 3) for c in corr]}")
    import librosa
    import librosa.display
    hop = max(1, sr // 100)
    env = librosa.feature.rms(y=mono, frame_length=hop * 4, hop_length=hop)[0]
    tt = (np.arange(len(env)) * hop + s0) / sr
    on = librosa.onset.onset_detect(y=mono, sr=sr, hop_length=hop, units="time", backtrack=False)
    on = [round(float(x) + s0 / sr, 3) for x in on]
    lines.append(f"  onsets detected (librosa, may over/under-count): n={len(on)}, first ≤30: {on[:30]}")
    try:
        f0, vflag, _ = librosa.pyin(mono[: sr * 30], fmin=50, fmax=2000, sr=sr, hop_length=hop * 2)
        if np.any(vflag):
            lines.append(f"  pitch (pYIN, voiced frames {np.mean(vflag):.0%}): median f0={np.nanmedian(f0[vflag]):.1f} Hz")
    except Exception:  # noqa: BLE001
        pass
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) if 0 < len(mono) <= sr * 600 else None
    if spec is not None and spec.size > 10:
        fr = np.fft.rfftfreq(len(mono), 1 / sr)
        top = np.argsort(spec[1:])[::-1][:5] + 1
        lines.append(f"  strongest spectral peaks (Hz): {[round(float(fr[i]), 1) for i in sorted(top)]}")
    fig, axes = plt.subplots(2, 1, figsize=(10, 5), sharex=True, gridspec_kw={"height_ratios": [1, 2]})
    tx = (np.arange(len(mono)) + s0) / sr
    step = max(1, len(mono) // 20000)
    axes[0].plot(tx[::step], mono[::step], lw=0.5)
    axes[0].plot(tt, env, lw=1, color="r")
    for o in on[:200]:
        axes[0].axvline(o, color="g", lw=0.4, alpha=0.6)
    axes[0].set_ylabel("amplitude")
    axes[0].set_title(f"{Path(path).name}: waveform (red=RMS, green=onsets) and spectrogram")
    S = librosa.amplitude_to_db(np.abs(librosa.stft(mono, n_fft=2048 if sr > 16000 else 1024, hop_length=hop)), ref=np.max)
    librosa.display.specshow(S, sr=sr, hop_length=hop, x_axis="time", y_axis="log", ax=axes[1], x_coords=np.linspace(tx[0], tx[-1], S.shape[1]))
    axes[1].set_xlabel("time (s)")
    imgs = [_save(fig, out_dir, "audio_overview")]
    lines.append(_t("audio_hint"))
    return "\n".join(lines), imgs


# ---------------------------------------------------------------------- 3D
def _load_points(path):
    ext = Path(path).suffix.lower()
    if ext == ".pcd":
        return _read_pcd(path), {"format": "pcd"}
    if ext in (".xyz", ".pts"):
        arr = np.loadtxt(path, comments="#", max_rows=5_000_000)
        return arr[:, :3], {"format": ext[1:], "columns": arr.shape[1]}
    if ext in (".las", ".laz"):
        import laspy  # noqa
        f = laspy.read(path)
        return np.vstack([f.x, f.y, f.z]).T, {"format": "las", "scales": list(f.header.scales)}
    raise ValueError(ext)


def _read_pcd(path):
    raw = open(path, "rb").read()
    hdr = {}
    lines = raw.split(b"\n")
    off = 0
    for ln in lines:
        off += len(ln) + 1
        t = ln.decode("ascii", "replace").strip()
        if not t or t.startswith("#"):
            continue
        k, *v = t.split()
        hdr[k.upper()] = v
        if k.upper() == "DATA":
            break
    fields, size, typ = hdr["FIELDS"], [int(x) for x in hdr["SIZE"]], hdr["TYPE"]
    count = [int(x) for x in hdr.get("COUNT", ["1"] * len(fields))]
    npts = int(hdr["POINTS"][0])
    mode = hdr["DATA"][0].lower()
    if mode == "ascii":
        arr = np.loadtxt(raw[off:].decode().splitlines(), ndmin=2)
        cols = {f: j for j, f in enumerate(fields)}
        return arr[:, [cols["x"], cols["y"], cols["z"]]]
    dt = np.dtype([(f, {("F", 4): "<f4", ("F", 8): "<f8", ("U", 1): "u1", ("U", 2): "<u2", ("U", 4): "<u4", ("I", 1): "i1", ("I", 2): "<i2", ("I", 4): "<i4"}[(t, s)], (c,) if c > 1 else ())
                   for f, s, t, c in zip(fields, size, typ, count)])
    if mode == "binary":
        a = np.frombuffer(raw[off: off + dt.itemsize * npts], dtype=dt)
        return np.vstack([a["x"], a["y"], a["z"]]).T.astype(np.float64)
    raise ValueError(_t("pcd_lzf"))


def three_perceive(path, out_dir, region=None, view=None):
    ext = Path(path).suffix.lower()
    lines, faces = [], None
    if ext in MESH:
        import trimesh
        m = trimesh.load(str(path), force="mesh", process=False)
        V = np.asarray(m.vertices)
        faces = np.asarray(m.faces) if hasattr(m, "faces") else None
        lines.append(f"[3d mesh] {Path(path).name}: vertices={len(V)}, faces={0 if faces is None else len(faces)}, watertight={m.is_watertight}")
        try:
            lines.append(f"  surface area={m.area:.6g}, volume={m.volume:.6g}" + _t("mesh_units"))
        except Exception:  # noqa: BLE001
            pass
        if ext == ".ply":
            head = open(path, "rb").read(2048).split(b"end_header")[0].decode("ascii", "replace")
            lines.append("  ply header: " + " | ".join(head.splitlines()[:14]))
    else:
        V, info = _load_points(path)
        lines.append(f"[3d points] {Path(path).name}: points={len(V)}, {info}")
    V = V[np.all(np.isfinite(V), axis=1)]
    lo, hi = V.min(0), V.max(0)
    ext_ = hi - lo
    lines.append(f"  bbox min={np.round(lo, 4).tolist()}, max={np.round(hi, 4).tolist()}, extent={np.round(ext_, 4).tolist()}, centroid={np.round(V.mean(0), 4).tolist()}")
    lines.append(_t("unit_hint", x=ext_.max(), guess=_t("mm") if ext_.max() > 50 else _t("m") if ext_.max() > 0.5 else _t("small")))
    if region:
        lo_r, hi_r = np.array(region[:3]), np.array(region[3:])
        V = V[np.all((V >= lo_r) & (V <= hi_r), axis=1)]
        lines.append(f"  region crop → {len(V)} points")
    S = V[np.random.default_rng(0).choice(len(V), min(len(V), 60000), replace=False)] if len(V) else V
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    for ax, (i, j, name) in zip(axes, [(0, 1, "top (x-y)"), (0, 2, "front (x-z)"), (1, 2, "side (y-z)")]):
        k = 3 - i - j
        o = np.argsort(S[:, k])
        ax.scatter(S[o, i], S[o, j], c=S[o, k], s=0.3, cmap="viridis")
        ax.set_aspect("equal")
        ax.set_title(name, fontsize=9)
        ax.set_xlabel("xyz"[i])
        ax.set_ylabel("xyz"[j])
    fig.suptitle(f"{Path(path).name}: orthographic projections, colour = depth along the third axis", fontsize=9)
    imgs = [_save(fig, out_dir, "3d_views")]
    try:
        fig = plt.figure(figsize=(5.5, 5))
        ax = fig.add_subplot(111, projection="3d")
        ax.scatter(S[:, 0], S[:, 1], S[:, 2], c=S[:, 2], s=0.3, cmap="viridis")
        if view:
            ax.view_init(elev=view[0], azim=view[1])
        ax.set_box_aspect(tuple(np.maximum(ext_, 1e-9)))
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.set_zlabel("z")
        imgs.append(_save(fig, out_dir, "3d_persp"))
    except Exception:  # noqa: BLE001
        pass
    lines.append(_t("three_hint"))
    return "\n".join(lines), imgs


# ---------------------------------------------------------------------- volume / medical
def _load_volume(path):
    p = Path(path)
    if p.is_dir() or p.suffix.lower() in (".dcm", "") or _is_dicom(p):
        return _load_dicom_series(p if p.is_dir() else p.parent)
    import nibabel as nib
    img = nib.load(str(p))
    data = np.asanyarray(img.dataobj)
    zooms = img.header.get_zooms()
    ax = "".join(nib.aff2axcodes(img.affine))
    info = {"format": "nifti/" + type(img).__name__, "shape": list(data.shape), "spacing": [round(float(z), 5) for z in zooms],
            "axcodes": ax, "dtype": str(img.get_data_dtype()), "scl_slope": _f(img.header.get("scl_slope")), "scl_inter": _f(img.header.get("scl_inter")),
            "affine": np.round(img.affine, 4).tolist()}
    can = nib.as_closest_canonical(img)
    return np.asanyarray(can.dataobj).astype(np.float32), [float(z) for z in can.header.get_zooms()[:3]], info


def _f(x):
    try:
        x = float(x)
        return None if np.isnan(x) else x
    except Exception:  # noqa: BLE001
        return None


def _is_dicom(p):
    try:
        with open(p, "rb") as f:
            f.seek(128)
            return f.read(4) == b"DICM"
    except Exception:  # noqa: BLE001
        return False


def _load_dicom_series(d):
    import pydicom
    files = [f for f in sorted(Path(d).rglob("*")) if f.is_file() and _is_dicom(f)]
    ds = [pydicom.dcmread(str(f)) for f in files]
    series = {}
    for x in ds:
        series.setdefault(getattr(x, "SeriesInstanceUID", "?"), []).append(x)
    uid, sl = max(series.items(), key=lambda kv: len(kv[1]))
    pos_ok = all(hasattr(x, "ImagePositionPatient") for x in sl)
    if pos_ok:
        n = np.cross(*np.array(sl[0].ImageOrientationPatient, float).reshape(2, 3))
        sl.sort(key=lambda x: float(np.dot(n, np.array(x.ImagePositionPatient, float))))
    else:
        sl.sort(key=lambda x: int(getattr(x, "InstanceNumber", 0)))
    arr = np.stack([x.pixel_array.astype(np.float32) * float(getattr(x, "RescaleSlope", 1) or 1) + float(getattr(x, "RescaleIntercept", 0) or 0) for x in sl])
    ps = [float(v) for v in getattr(sl[0], "PixelSpacing", [1, 1])]
    if pos_ok and len(sl) > 1:
        dz = float(np.median(np.diff([np.dot(n, np.array(x.ImagePositionPatient, float)) for x in sl])))
    else:
        dz = float(getattr(sl[0], "SpacingBetweenSlices", getattr(sl[0], "SliceThickness", 1)) or 1)
    x0 = sl[0]
    info = {"format": "dicom", "files": len(files), "series": len(series), "slices_in_largest_series": len(sl),
            "modality": getattr(x0, "Modality", None), "rows_cols": [int(x0.Rows), int(x0.Columns)], "pixel_spacing": ps, "slice_spacing": round(dz, 4),
            "slice_thickness": _f(getattr(x0, "SliceThickness", None)), "orientation": [round(float(v), 4) for v in getattr(x0, "ImageOrientationPatient", [])],
            "rescale": [_f(getattr(x0, "RescaleSlope", None)), _f(getattr(x0, "RescaleIntercept", None))], "units": getattr(x0, "RescaleType", None),
            "body_part": getattr(x0, "BodyPartExamined", None), "series_desc": getattr(x0, "SeriesDescription", None),
            "temporal_positions": len({getattr(x, "TriggerTime", None) for x in ds}) if hasattr(x0, "TriggerTime") else None}
    vol = np.transpose(arr, (2, 1, 0))  # approximately (x, y, z), display only
    return vol, [ps[1], ps[0], abs(dz)], info


def volume_perceive(path, out_dir, index=None, axis=None, window=None):
    vol, sp, info = _load_volume(path)
    lines = [f"[volume] {Path(path).name}: " + json.dumps(info, ensure_ascii=False, default=str)]
    if vol.ndim > 3:
        lines.append(_t("vol_4d", shape=list(vol.shape)))
        vol = vol[..., 0] if vol.shape[-1] < vol.shape[0] else vol[0]
    v = vol[np.isfinite(vol)]
    uniq = np.unique(v[: 2_000_000]) if v.size else []
    lines.append(f"  values: min={v.min():.4g}, max={v.max():.4g}, mean={v.mean():.4g}, p1={np.percentile(v, 1):.4g}, p99={np.percentile(v, 99):.4g}")
    vox_ml = float(np.prod(sp[:3])) / 1000.0
    if 1 < len(uniq) <= 64 and np.allclose(uniq, np.round(uniq)):
        cnt = {int(u): int(np.sum(vol == u)) for u in uniq}
        lines.append(_t("labels") + ", ".join(f"label {k}: {c} vox = {c * vox_ml:.3f} mL" for k, c in cnt.items()))
    lo, hi = window or (np.percentile(v, 1), np.percentile(v, 99))
    names = ["sagittal (x)", "coronal (y)", "axial (z)"]
    axes_ = [axis] if axis is not None else [0, 1, 2]
    fig, axs = plt.subplots(1, len(axes_), figsize=(4.4 * len(axes_), 4.6))
    for ax, a in zip(np.atleast_1d(axs), axes_):
        k = vol.shape[a] // 2 if index is None else int(index)
        sl = np.take(vol, k, axis=a)
        asp = {0: sp[2] / sp[1], 1: sp[2] / sp[0], 2: sp[1] / sp[0]}[a]
        ax.imshow(np.rot90(sl), cmap="gray", vmin=lo, vmax=hi, aspect=asp)
        ax.set_title(f"{names[a]} index {k}/{vol.shape[a]}", fontsize=9)
        ax.axis("off")
    fig.suptitle(f"{Path(path).name}: canonical (RAS+) orthogonal slices; image left = patient right for axial/coronal" if info.get("format", "").startswith("nifti") else f"{Path(path).name}: slices (DICOM, display only)", fontsize=8)
    imgs = [_save(fig, out_dir, "volume_slices")]
    lines.append(_t("vol_hint", sp=np.round(sp[:3], 4).tolist()))
    return "\n".join(lines), imgs


# ---------------------------------------------------------------------- image
def image_perceive(path, out_dir, region=None, scale=None):
    from PIL import ExifTags, Image
    lines, arr = [], None
    ext = Path(path).suffix.lower()
    if ext in (".tif", ".tiff"):
        try:
            import tifffile
            with tifffile.TiffFile(str(path)) as tf:
                pg = tf.pages[0]
                arr = pg.asarray()
                tags = {t.name: (str(t.value)[:80]) for t in pg.tags.values() if t.name not in ("StripOffsets", "StripByteCounts", "TileOffsets", "TileByteCounts")}
                lines.append(f"[image/tiff] {Path(path).name}: pages={len(tf.pages)}, shape={arr.shape}, dtype={arr.dtype}")
                lines.append("  tags: " + "; ".join(f"{k}={v}" for k, v in list(tags.items())[:25]))
                if tf.is_geotiff:
                    lines.append(f"  geotiff: {str(tf.geotiff_metadata)[:600]}")
        except Exception as e:  # noqa: BLE001
            lines.append(_t("tiff_fail", e=e))
    if arr is None:
        im = Image.open(str(path))
        lines.append(f"[image] {Path(path).name}: format={im.format}, mode={im.mode}, size={im.size} (w×h), frames={getattr(im, 'n_frames', 1)}")
        info = {k: (str(v)[:80]) for k, v in im.info.items() if k not in ("icc_profile", "exif")}
        if info:
            lines.append(f"  info: {info}")
        try:
            ex = im.getexif()
            if ex:
                lines.append("  exif: " + "; ".join(f"{ExifTags.TAGS.get(k, k)}={str(v)[:60]}" for k, v in list(ex.items())[:20]))
        except Exception:  # noqa: BLE001
            pass
        arr = np.array(im)
    a = arr.astype(np.float64)
    lines.append(f"  array shape={arr.shape}, dtype={arr.dtype}, min={a.min():.4g}, max={a.max():.4g}, mean={a.mean():.4g}")
    if region:
        x0, y0, x1, y1 = [int(v) for v in region]
        arr = arr[y0:y1, x0:x1]
        lines.append(_t("region", x0=x0, y0=y0, x1=x1, y1=y1, shape=arr.shape))
        if arr.dtype == np.uint8:
            return "\n".join(lines), [_single(arr, f"{Path(path).name} region {region}", out_dir, "image_region")]
    disp = arr
    if arr.dtype != np.uint8 or arr.ndim == 2 and (a.max() > 255 or a.min() < 0):
        d = arr.astype(np.float64)
        lo, hi = np.percentile(d, 0.5), np.percentile(d, 99.5)
        disp = np.clip((d - lo) / (hi - lo + 1e-12), 0, 1)
        lines.append(_t("stretch", lo=lo, hi=hi))
    h, w = disp.shape[:2]
    fig, ax = plt.subplots(figsize=(min(12, max(4, w / 100 * (scale or 1))), min(12, max(3, h / 100 * (scale or 1)))))
    ax.imshow(disp, cmap="gray" if disp.ndim == 2 else None, interpolation="nearest" if max(h, w) < 400 else "antialiased")
    ax.set_title(f"{Path(path).name}" + (f" region {region}" if region else "") + " (pixel coordinates on axes)", fontsize=8)
    imgs = [_save(fig, out_dir, "image_view")]
    lines.append(_t("image_hint"))
    return "\n".join(lines), imgs


# ---------------------------------------------------------------------- pdf
def pdf_perceive(path, out_dir, pages=None):
    lines, imgs = [], []
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
        doc = fitz.open(str(path))
        lines.append(f"[pdf] {Path(path).name}: pages={doc.page_count}, metadata={ {k: v for k, v in (doc.metadata or {}).items() if v} }")
        sel = pages or list(range(min(doc.page_count, 4)))
        for i in sel:
            pg = doc[int(i)]
            txt = pg.get_text()[:3000]
            lines.append(f"  --- page {i + 1} text (≤3000 chars) ---\n{txt}")
            p = _out(out_dir, f"pdf_p{i + 1}")
            pg.get_pixmap(dpi=110).save(str(p))
            imgs.append(str(p))
        return "\n".join(lines), imgs
    except ImportError:
        pass
    r = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True)
    lines.append(f"[pdf] {Path(path).name}\n{r.stdout}")
    r = subprocess.run(["pdftotext", "-layout", "-l", "4", str(path), "-"], capture_output=True, text=True)
    lines.append(r.stdout[:8000])
    pre = Path(out_dir) / "pdf_page"
    subprocess.run(["pdftoppm", "-png", "-r", "100", "-l", "4", str(path), str(pre)], capture_output=True)
    imgs = sorted(str(p) for p in Path(out_dir).glob("pdf_page*.png"))
    if not imgs and not r.stdout:
        lines.append(_t("no_pdf"))
    return "\n".join(lines), imgs


# ---------------------------------------------------------------------- dispatch
def kind_of(path):
    p = Path(path)
    if p.is_dir():
        return "volume" if any(_is_dicom(f) for f in list(p.rglob("*"))[:50] if f.is_file()) else "dir"
    ext = p.suffix.lower()
    name = p.name.lower()
    if name.endswith((".nii.gz", ".nii")) or ext in (".nrrd", ".mgz", ".mha", ".mhd"):
        return "volume"
    if ext in VIDEO:
        return "video"
    if ext in AUDIO:
        return "audio"
    if ext in MESH or ext in PCD:
        return "3d"
    if ext in IMG:
        return "image"
    if ext in DOC:
        return "pdf"
    if ext == ".dcm" or _is_dicom(p):
        return "volume"
    try:
        pr = _ffprobe(p)
        types = {s.get("codec_type") for s in pr.get("streams", [])}
        if "video" in types and float(pr.get("format", {}).get("duration") or 0) > 0.5:
            return "video"
        if "audio" in types:
            return "audio"
    except Exception:  # noqa: BLE001
        pass
    return "other"


def main():
    global LANG
    a = json.loads(sys.argv[1])
    LANG = a.get("lang", "en")
    path, out_dir, op = a["path"], a["out_dir"], a.get("op", "perceive")
    k = a.get("kind") or kind_of(path)
    try:
        if k == "video":
            text, imgs = (video_look(path, out_dir, a.get("at"), a.get("range"), a.get("n", 12), a.get("region")) if op == "look"
                          else video_perceive(path, out_dir, a.get("n", 12)))
        elif k == "audio":
            r = a.get("range") or [None, None]
            text, imgs = audio_perceive(path, out_dir, r[0], r[1])
        elif k == "3d":
            text, imgs = three_perceive(path, out_dir, a.get("region"), a.get("view"))
        elif k == "volume":
            text, imgs = volume_perceive(path, out_dir, a.get("index"), a.get("axis"), a.get("window"))
        elif k == "image":
            text, imgs = image_perceive(path, out_dir, a.get("region"), a.get("scale"))
        elif k == "pdf":
            text, imgs = pdf_perceive(path, out_dir, a.get("pages"))
        else:
            text, imgs = _t("no_adapter", k=k, path=path), []
        print(json.dumps({"kind": k, "text": text, "images": imgs}, ensure_ascii=False))
    except Exception as e:  # noqa: BLE001
        import traceback
        print(json.dumps({"kind": k, "text": _t("error", k=k, err=f"{type(e).__name__}: {e}", tb=traceback.format_exc()[-800:]), "images": []},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Sense perception experts worker. Runs in the experts environment (``python -I``); models are read from the
local cache only, so it works offline after ``scripts/setup_experts.sh``.

usage: python -I experts_worker.py '<json args>'  ->  last stdout line is JSON {"text": ..., "images": [...]}
ops:
  audio_events  {path, start?, end?, win?, hop?, top?, thr?}  AST (AudioSet, 527 classes) on sliding windows -> event timeline
  diarize       {path, start?, end?, n_speakers?, threshold?}  webrtcvad + ECAPA embeddings + hierarchical clustering
  ocr           {path, at?, region?, lang?}                   tesseract on an image or a video frame, text with boxes
  track         {path, classes?, start?, end?, fps?, line?, conf?}  YOLOv8n + ByteTrack: unique tracks, time spans, line crossings
"_lang" selects the language of the output text (en | zh).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("YOLO_OFFLINE", "1")
AST_ID = "MIT/ast-finetuned-audioset-10-10-0.4593"
ECAPA_ID = "speechbrain/spkrec-ecapa-voxceleb"
CACHE = Path(os.environ.get("OMNI_AGENT_CACHE") or Path.home() / ".cache" / "omni-agent")
AST_DIR = CACHE / "ast"
ECAPA_DIR = str(CACHE / "ecapa")
YOLO_W = os.environ.get("OMNI_AGENT_YOLO_WEIGHTS", str(CACHE / "yolov8n.pt"))

LANG = "en"
TEXT = {
    "en": {
        "ae_note": "(Expert model output: AudioSet label granularity does not always match the wording of the question, and "
                   "similar classes get confused; check counts and times with listen, the spectrogram and the energy envelope.)",
        "agree_same": "  Conclusion: all methods agree, about {lo} speakers.",
        "agree_close": "  Conclusion: the methods give {lo}–{hi} speakers, broadly consistent; the difference may come from "
                       "very short interjections or similar voices; checking with listen is recommended.",
        "agree_no": "  Conclusion: the methods disagree ({lo}–{hi} speakers), so the speaker count is unreliable; compare a few "
                    "candidate counts with n_speakers, and use listen on each cluster's segments to judge whether they are the "
                    "same person.",
        "too_little": "[diarize] too little speech ({n} windows) to cluster.",
        "how_fixed": "n_speakers as given",
        "how_thr": "AHC cosine distance threshold {th}",
        "d_head": "[diarize · webrtcvad + ECAPA speaker embeddings + hierarchical clustering] {name}: analysed {dur:.1f}s "
                  "(from {off:.1f}s), {nseg} speech segments, total speech {speech:.1f}s, {nwin} embedding windows "
                  "({win}s windows, {hop}s hop)",
        "d_est": "Speaker-count estimates (different methods; agreement makes them more credible, disagreement means the count "
                 "itself is uncertain and needs checking with listen):",
        "d_scan": "  AHC threshold scan ",
        "d_scan_join": ", ",
        "d_scan_tail": " (only clusters with ≥3 windows count)",
        "d_sil": "  silhouette scores (higher is better) ",
        "d_eig": "  spectral clustering eigengap estimate k={k}",
        "d_split": "Split below by {how} into {n} speakers",
        "d_small": " ({n} small clusters with <3 windows not counted)",
        "d_split_tail": ":",
        "d_spk": "  {name}: about {tot:.1f}s of speech ({n} windows), first at about {first:.1f}s",
        "d_f0": ", median F0 {f0:.0f} Hz",
        "d_turns": "Turns (window centre ± half window, approximate): ",
        "d_segs": "Speech segments (webrtcvad): ",
        "d_note": "(Expert output: far-field audio, overlap and similar voices make the speaker count unstable; fix the count "
                  "with n_speakers to see whether each speaker's duration is plausible, or check suspicious segments with "
                  "listen (\"is this the same person?\"). F0 of about 85–180 Hz is mostly male and 165–255 Hz mostly female; "
                  "this is only a cue.)",
        "ocr_head": " (recognised at {sc:.1f}x magnification)",
        "ocr_full": "Full text (by layout):\n",
        "ocr_words": "Words and positions (original image pixels x,y,w,h, confidence): ",
        "ocr_note": "(OCR is unreliable for handwriting, skewed text, low contrast and dial scales; check key digits by zooming "
                    "into the original image with look.)",
        "tr_head": "[track · YOLOv8n (80 COCO classes) + ByteTrack] {name}: from {start:.1f}s, {frames} frames sampled at {fps:g} fps",
        "tr_cls": "  {nm}: {n} unique tracks (seen in ≥2 frames); time span of each track: ",
        "tr_peak": "  most visible in a single frame: ",
        "tr_peak_item": "{nm} {n} (t={t}s)",
        "tr_line": "  line crossings (segment {line}): ",
        "tr_line_item": "{nm} {n} times {v}",
        "tr_none": "none",
        "tr_note": "(Expert output: occlusion, small distant objects and objects leaving and re-entering break tracks or count "
                   "them twice; classes are limited to the 80 COCO classes. Check counts by sampling frames with look.)",
        "error": "[{op}] expert call failed: {err}\n{tb}",
    },
    "zh": {
        "ae_note": "（专家模型输出：AudioSet 标签粒度与题目用语不一定一致，相近类别会混淆；计数与时刻请结合 listen、频谱与能量包络核对。）",
        "agree_same": "  结论：各方法一致，约 {lo} 人。",
        "agree_close": "  结论：各方法在 {lo}–{hi} 人之间，基本一致，差别可能来自很短的插话或相近的声音，建议 listen 核对。",
        "agree_no": "  结论：各方法不一致（{lo}–{hi} 人），人数估计不可信；请用 n_speakers 固定几个候选人数比较，并对各簇的片段用 listen 判断是不是同一人。",
        "too_little": "[diarize] 有效语音太少（{n} 个窗），无法聚类。",
        "how_fixed": "按 n_speakers 指定",
        "how_thr": "AHC 余弦距离阈值 {th}",
        "d_head": "[diarize · webrtcvad + ECAPA 声纹 + 层次聚类] {name}: 分析 {dur:.1f}s（从 {off:.1f}s 起），语音段 {nseg} 个、"
                  "总语音 {speech:.1f}s，嵌入窗 {nwin} 个（{win}s 窗、{hop}s 步）",
        "d_est": "人数估计（不同方法；一致时较可信，不一致说明人数本身不确定，需要 listen 核对）：",
        "d_scan": "  AHC 阈值扫描 ",
        "d_scan_join": "，",
        "d_scan_tail": "（≥3 窗的簇才计数）",
        "d_sil": "  轮廓系数（越高越好）",
        "d_eig": "  谱聚类特征值间隔估计 k={k}",
        "d_split": "下面按 {how} 分出 {n} 人",
        "d_small": "（另有 {n} 个 <3 窗的小簇未计）",
        "d_split_tail": "：",
        "d_spk": "  {name}: 约 {tot:.1f}s 语音（{n} 窗），首次约 {first:.1f}s",
        "d_f0": "，中位基频 {f0:.0f} Hz",
        "d_turns": "发言轮次（窗中心 ± 半窗，粗略）：",
        "d_segs": "语音段（webrtcvad）：",
        "d_note": "（专家输出：远场、重叠、声音相近会让人数估计不稳；可用 n_speakers 固定人数比较各人时长是否合理，或对可疑片段用 listen 核对\"是不是同一个人\"。基频约 85–180 Hz 多为男声，165–255 Hz 多为女声，仅作线索。）",
        "ocr_head": "（放大 {sc:.1f} 倍识别）",
        "ocr_full": "整段文字（按版面）：\n",
        "ocr_words": "词与位置（原图像素 x,y,w,h，置信度）：",
        "ocr_note": "（OCR 对手写、倾斜、低对比度、表盘刻度不可靠；关键数字请用 look 放大原图核对。）",
        "tr_head": "[track · YOLOv8n(COCO 80 类)+ByteTrack] {name}: {start:.1f}s 起，按 {fps:g} fps 抽 {frames} 帧",
        "tr_cls": "  {nm}: 去重轨迹 {n} 条（出现 ≥2 帧）；各轨迹出现时段: ",
        "tr_peak": "  单帧最多同时可见：",
        "tr_peak_item": "{nm} {n} 个（t={t}s）",
        "tr_line": "  越线（线段 {line}）：",
        "tr_line_item": "{nm} {n} 次 {v}",
        "tr_none": "无",
        "tr_note": "（专家输出：遮挡、远处小目标、离开再进入都会让轨迹断开或重复计数；类别只限 COCO 80 类。数量请用 look 抽帧核对。）",
        "error": "[{op}] 专家调用出错：{err}\n{tb}",
    },
}


def _t(key, **kw):
    s = TEXT[LANG][key]
    return s.format(**kw) if kw else s


def _ast_source():
    return str(AST_DIR) if (AST_DIR / "config.json").is_file() else AST_ID


def _pcm(path, sr=16000, start=None, end=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(start)] if start is not None else []) + ["-i", str(path)]
    if end is not None:
        cmd += ["-t", str(float(end) - float(start or 0))]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def _segments(flags, times, min_len=0.0, gap=0.0):
    out, cur = [], None
    for f, t in zip(flags, times):
        if f and cur is None:
            cur = [t, t]
        elif f:
            cur[1] = t
        elif cur is not None:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    merged = []
    for s in out:
        if merged and s[0] - merged[-1][1] <= gap:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return [s for s in merged if s[1] - s[0] >= min_len]


# ---------------------------------------------------------------------- sound events
def audio_events(a):
    import torch
    from transformers import ASTFeatureExtractor, ASTForAudioClassification
    off = float(a.get("start") or 0)
    y = _pcm(a["path"], 16000, a.get("start"), a.get("end"))
    fe = ASTFeatureExtractor.from_pretrained(_ast_source())
    m = ASTForAudioClassification.from_pretrained(_ast_source()).eval()
    labels = m.config.id2label
    win, hop = float(a.get("win", 1.0)), float(a.get("hop", 0.5))
    W, H = int(win * 16000), int(hop * 16000)
    starts = list(range(0, max(1, len(y) - W + 1), H)) or [0]
    probs = []
    with torch.no_grad():
        for i in range(0, len(starts), 16):
            batch = [y[s: s + W] if len(y[s: s + W]) == W else np.pad(y[s: s + W], (0, W - len(y[s: s + W]))) for s in starts[i: i + 16]]
            x = fe(batch, sampling_rate=16000, return_tensors="pt")
            probs.append(torch.sigmoid(m(**x).logits).numpy())
    P = np.concatenate(probs)
    tc = np.array(starts) / 16000 + win / 2 + off
    rms = np.array([np.sqrt(np.mean(y[s: s + W] ** 2) + 1e-12) for s in starts])
    quiet = 20 * np.log10(rms + 1e-12) < 20 * np.log10(rms.max() + 1e-12) - 45
    top = int(a.get("top", 12))
    clip_rank = np.argsort(P.max(0))[::-1][:top]
    lines = [f"[audio_events · AST/AudioSet] {Path(a['path']).name}: {len(y) / 16000:.2f}s analysed from {off:.2f}s, window {win}s hop {hop}s",
             "clip-level labels (max prob over windows): " + "; ".join(f"{labels[i]} {P[:, i].max():.2f}" for i in clip_rank)]
    generic = {"Speech", "Music", "Silence", "Inside, small room", "Outside, rural or natural", "Outside, urban or manmade", "Noise", "Environmental noise"}
    lines.append("timeline (label: segments where prob ≥ 0.25; times are window centres in the original file):")
    thr = float(a.get("thr", 0.25))
    for i in clip_rank:
        segs = _segments((P[:, i] >= thr) & ~quiet, tc, gap=hop * 1.01)
        if segs:
            lines.append(f"  {labels[i]}{' (generic)' if labels[i] in generic else ''}: " + ", ".join(f"{s:.1f}–{e:.1f}" for s, e in segs[:30]))
    seq, last = [], None
    for k in range(len(tc)):
        if quiet[k]:
            last = None
            continue
        j = int(np.argmax(np.where([labels[q] in generic for q in range(P.shape[1])], -1, P[k])))
        if P[k, j] >= thr and j != last:
            seq.append(f"{tc[k]:.1f}s {labels[j]} ({P[k, j]:.2f})")
        last = j if P[k, j] >= thr else None
    lines.append("dominant non-generic label changes: " + " → ".join(seq[:40]))
    lines.append(_t("ae_note"))
    return {"text": "\n".join(lines), "images": []}


# ---------------------------------------------------------------------- speakers
def _vad(y, sr=16000, mode=2):
    import webrtcvad
    v = webrtcvad.Vad(mode)
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()
    n = int(0.03 * sr)
    flags = [v.is_speech(pcm[2 * i: 2 * (i + n)], sr) for i in range(0, len(y) - n, n)]
    t = np.arange(len(flags)) * 0.03
    return np.array(flags), t


def _agree(ests):
    lo, hi = min(ests), max(ests)
    if lo == hi:
        return _t("agree_same", lo=lo)
    if hi - lo == 1:
        return _t("agree_close", lo=lo, hi=hi)
    return _t("agree_no", lo=lo, hi=hi)


def diarize(a):
    import torch
    from scipy.cluster.hierarchy import fcluster, linkage
    from speechbrain.inference.speaker import EncoderClassifier
    off = float(a.get("start") or 0)
    y = _pcm(a["path"], 16000, a.get("start"), a.get("end"))
    flags, ft = _vad(y)
    segs = _segments(flags, ft + 0.015, min_len=0.3, gap=0.3)
    enc = EncoderClassifier.from_hparams(source=ECAPA_ID, savedir=ECAPA_DIR, run_opts={"device": "cpu"})
    win, hop = 1.5, 0.75
    chunks, cent = [], []
    for s, e in segs:
        k = s
        while True:
            a0, a1 = k, min(e, k + win)
            if a1 - a0 >= 0.6:
                chunks.append(y[int(a0 * 16000): int(a1 * 16000)])
                cent.append((a0 + a1) / 2)
            if a1 >= e:
                break
            k += hop
    if len(chunks) < 3:
        return {"text": _t("too_little", n=len(chunks)), "images": []}
    embs = []
    with torch.no_grad():
        for c in chunks:
            embs.append(enc.encode_batch(torch.tensor(c).unsqueeze(0)).squeeze().numpy())
    X = np.array(embs)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    cent = np.array(cent)
    Z = linkage(X, "average", metric="cosine")
    def counted(lab):
        n = len(lab)
        return sum(1 for c in set(lab) if np.sum(lab == c) >= max(3, 0.02 * n))
    scan = {th: counted(fcluster(Z, th, "distance")) for th in (0.5, 0.6, 0.7, 0.8, 0.9)}
    S = X @ X.T
    from sklearn.metrics import silhouette_score
    sil = {}
    for k in range(2, min(9, len(X) - 1)):
        lab = fcluster(Z, k, "maxclust")
        if len(set(lab)) > 1:
            sil[k] = float(silhouette_score(X, lab, metric="cosine"))
    A = np.clip(S, 0, None)
    np.fill_diagonal(A, 0)
    d = A.sum(1)
    L = np.eye(len(A)) - A / np.sqrt(np.outer(d, d) + 1e-9)
    ev = np.sort(np.linalg.eigvalsh(L))[:11]
    gaps = np.diff(ev)
    k_eig = int(np.argmax(gaps[:10]) + 1)
    if a.get("n_speakers"):
        k_use, how = int(a["n_speakers"]), _t("how_fixed")
    else:
        th = float(a.get("threshold", 0.7))
        k_use, how = None, _t("how_thr", th=th)
        lab = fcluster(Z, th, "distance")
    if k_use:
        lab = fcluster(Z, k_use, "maxclust")
    sizes = {c: int(np.sum(lab == c)) for c in set(lab)}
    keep = [c for c, n in sizes.items() if n >= max(3, 0.02 * len(lab))]
    order = sorted(keep, key=lambda c: cent[lab == c].min())
    name = {c: f"S{i + 1}" for i, c in enumerate(order)}
    vt = ft[flags] + 0.015
    near = np.abs(vt[:, None] - cent[None, :]).argmin(1)
    frame_lab = lab[near]
    import librosa
    lines = [_t("d_head", name=Path(a['path']).name, dur=len(y) / 16000, off=off, nseg=len(segs), speech=flags.sum() * 0.03,
               nwin=len(X), win=win, hop=hop),
             _t("d_est"),
             _t("d_scan") + _t("d_scan_join").join(f"{t}→{n}" for t, n in scan.items()) + _t("d_scan_tail"),
             _t("d_sil") + _t("d_scan_join").join(f"k={k}:{v:.2f}" for k, v in sil.items()),
             _t("d_eig", k=k_eig),
             _agree([scan[0.6], scan[0.7], scan[0.8], max(sil, key=sil.get) if sil else scan[0.7], k_eig]),
             _t("d_split", how=how, n=len(keep)) + (_t("d_small", n=len(sizes) - len(keep)) if len(sizes) > len(keep) else "") + _t("d_split_tail")]
    for c in order:
        idx = np.where(lab == c)[0]
        tot = float(np.sum(frame_lab == c) * 0.03)
        f0s = []
        for i in idx[:30]:
            f0, vf, _ = librosa.pyin(chunks[i], fmin=60, fmax=400, sr=16000)
            if np.any(vf):
                f0s.append(np.nanmedian(f0[vf]))
        first = max(0.0, cent[idx].min() - win / 2) + off
        lines.append(_t("d_spk", name=name[c], tot=tot, n=len(idx), first=first) + (_t("d_f0", f0=np.median(f0s)) if f0s else ""))
    turns = []
    for c_, lb in zip(cent, lab):
        sp = name.get(lb, "S?")
        if turns and turns[-1][2] == sp and c_ - turns[-1][1] <= hop * 1.6:
            turns[-1][1] = c_
        else:
            turns.append([c_, c_, sp])
    lines.append(_t("d_turns") + "; ".join(f"{max(0, s - win / 2) + off:.1f}–{e + win / 2 + off:.1f} {sp}" for s, e, sp in turns[:80]))
    lines.append(_t("d_segs") + ", ".join(f"{s + off:.2f}–{e + off:.2f}" for s, e in segs[:80]))
    lines.append(_t("d_note"))
    return {"text": "\n".join(lines), "images": []}


# ---------------------------------------------------------------------- OCR
def _frame(path, at):
    import av
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        c.seek(int(max(at, 0) / s.time_base), stream=s, backward=True)
        best = None
        for f in c.decode(s):
            ft = float(f.pts * s.time_base)
            if best is None or abs(ft - at) < abs(best[0] - at):
                best = (ft, f.to_ndarray(format="rgb24"))
            if ft > at:
                break
        return best


def ocr(a):
    import cv2
    import pytesseract
    from PIL import Image
    p = Path(a["path"])
    note = ""
    if a.get("at") is not None:
        t, img = _frame(p, float(a["at"]))
        note = f" frame t={t:.3f}s"
    else:
        img = np.array(Image.open(p).convert("RGB"))
    x0 = y0 = 0
    if a.get("region"):
        x0, y0, x1, y1 = [int(v) for v in a["region"]]
        img = img[y0:y1, x0:x1]
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    sc = 1.0
    if g.shape[0] < 600:
        sc = min(4.0, 600 / max(g.shape[0], 1))
        g = cv2.resize(g, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
    lang = a.get("lang", "eng")
    d = pytesseract.image_to_data(g, lang=lang, config="--psm 11", output_type=pytesseract.Output.DICT)
    words = [(d["text"][i], float(d["conf"][i]), int(d["left"][i] / sc) + x0, int(d["top"][i] / sc) + y0, int(d["width"][i] / sc), int(d["height"][i] / sc))
             for i in range(len(d["text"])) if d["text"][i].strip() and float(d["conf"][i]) > 30]
    full = pytesseract.image_to_string(g, lang=lang, config="--psm 6").strip()
    lines = [f"[ocr · tesseract {lang}] {p.name}{note}" + (f" region={a['region']}" if a.get("region") else "") + _t("ocr_head", sc=sc),
             _t("ocr_full") + full[:3000],
             _t("ocr_words") + "; ".join(f"{w}@{x},{y},{ww},{hh}({c:.0f})" for w, c, x, y, ww, hh in words[:150])]
    lines.append(_t("ocr_note"))
    return {"text": "\n".join(lines), "images": []}


# ---------------------------------------------------------------------- detection and tracking
def track(a):
    import av
    from ultralytics import YOLO
    m = YOLO(YOLO_W)
    names = m.names
    want = a.get("classes")
    cls_ids = [k for k, v in names.items() if not want or v in want]
    start, end = float(a.get("start") or 0), a.get("end")
    fps_s = float(a.get("fps", 5))
    seen, first, last, frames = {}, {}, {}, 0
    per_t = []
    line = a.get("line")
    side, crossings = {}, {}
    with av.open(str(a["path"])) as c:
        s = c.streams.video[0]
        vfps = float(s.average_rate or 25)
        step = max(1, int(round(vfps / fps_s)))
        c.seek(int(start / s.time_base), stream=s, backward=True)
        k = 0
        for f in c.decode(s):
            t = float(f.pts * s.time_base)
            if t < start:
                continue
            if end is not None and t > float(end):
                break
            k += 1
            if (k - 1) % step:
                continue
            img = f.to_ndarray(format="bgr24")
            r = m.track(img, persist=True, classes=cls_ids, conf=float(a.get("conf", 0.3)), verbose=False, tracker="bytetrack.yaml")[0]
            frames += 1
            cnt = {}
            if r.boxes is not None and r.boxes.id is not None:
                for b, tid, cl in zip(r.boxes.xyxy.numpy(), r.boxes.id.numpy().astype(int), r.boxes.cls.numpy().astype(int)):
                    nm = names[cl]
                    key = (nm, tid)
                    seen[key] = seen.get(key, 0) + 1
                    first.setdefault(key, t)
                    last[key] = t
                    cnt[nm] = cnt.get(nm, 0) + 1
                    if line:
                        x1_, y1_, x2_, y2_ = line
                        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                        sgn = np.sign((x2_ - x1_) * (cy - y1_) - (y2_ - y1_) * (cx - x1_))
                        if key in side and sgn != 0 and side[key] != 0 and sgn != side[key]:
                            crossings.setdefault(nm, []).append((round(t, 2), "+→-" if side[key] > 0 else "-→+"))
                        if sgn != 0:
                            side[key] = sgn
            per_t.append((round(t, 2), cnt))
    stable = {k: v for k, v in seen.items() if v >= 2}
    by_cls = {}
    for nm, tid in stable:
        by_cls.setdefault(nm, []).append((tid, first[(nm, tid)], last[(nm, tid)]))
    lines = [_t("tr_head", name=Path(a['path']).name, start=start, fps=fps_s, frames=frames)]
    for nm, lst in sorted(by_cls.items(), key=lambda kv: -len(kv[1])):
        lines.append(_t("tr_cls", nm=nm, n=len(lst)) + ", ".join(f"#{tid} {s_:.1f}–{e_:.1f}s" for tid, s_, e_ in sorted(lst, key=lambda x: x[1])[:40]))
    peak = {}
    for t, cnt in per_t:
        for nm, n in cnt.items():
            if n > peak.get(nm, (0, 0))[0]:
                peak[nm] = (n, t)
    if peak:
        lines.append(_t("tr_peak") + "; ".join(_t("tr_peak_item", nm=nm, n=n, t=t) for nm, (n, t) in peak.items()))
    if line:
        lines.append(_t("tr_line", line=line) + ("; ".join(_t("tr_line_item", nm=nm, n=len(v), v=v[:20]) for nm, v in crossings.items()) or _t("tr_none")))
    lines.append(_t("tr_note"))
    return {"text": "\n".join(lines), "images": []}


def main():
    global LANG
    a = json.loads(sys.argv[1])
    LANG = a.pop("_lang", "en")
    try:
        res = {"audio_events": audio_events, "diarize": diarize, "ocr": ocr, "track": track}[a["op"]](a)
    except Exception as e:  # noqa: BLE001
        import traceback
        res = {"text": _t("error", op=a.get("op"), err=f"{type(e).__name__}: {e}", tb=traceback.format_exc()[-600:]), "images": []}
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

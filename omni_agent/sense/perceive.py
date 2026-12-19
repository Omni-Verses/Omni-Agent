"""Sense perception plugin: lets the model see and hear any perceptual modality.

- At the start of a turn, every video, audio, 3D, volume/DICOM, image and PDF file in ``inputs/`` is opened by
  the perception adapter (``perceive_worker.py``, run with the tool interpreter). The text cards are appended to
  the first message and the overview images are attached to it, so the model sees them at step one. In a
  conversation, later turns perceive only the files added since, and their images go with that turn's question.
- Tools: ``perceive`` (any file, including files the agent made), ``look`` (a given time, range, region, slice
  or view), ``listen`` (an audio model answers a question about a clip) and ``transcribe`` (speech to text with
  timestamps). listen and transcribe are expert outputs and the results say so.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from ..base.tools import Tool, ToolContext, ToolError
from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import ToolResult

WORKER = Path(__file__).resolve().parent / "perceive_worker.py"
PERCEPTUAL = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp", ".ogv", ".mts",
              ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".aif", ".aiff", ".wma", ".au",
              ".ply", ".obj", ".stl", ".off", ".glb", ".gltf", ".pcd", ".xyz", ".pts", ".las", ".laz",
              ".nii", ".nrrd", ".mha", ".mhd", ".mgz", ".dcm",
              ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".jp2", ".pgm", ".ppm",
              ".pdf"}
LISTEN_SYSTEM = ("You are an audio analyst. Answer only from what is audible. Give times in seconds from the start of "
                 "the clip. Say when unsure.")
LISTEN_DEFAULT_Q = "Describe what you hear in detail, with approximate times (seconds from the start of this clip)."

T = Text({
    "en": {
        "timeout": "perception adapter timed out ({t:g}s)",
        "failed": "perception adapter failed: {err}",
        "more_files": "({n} more files were not perceived automatically; use the perceive tool to view them one by one)",
        "none": "none",
        "img_sep": ", ",
        "note": "[Perception cards] Sense's perception adapter has opened the files below, read their structure and metadata, "
                "and generated overview images (attached to this message: {shown}). The cards are read by a program, and the "
                "overview images let you observe the content directly; to see a specific moment, time range, slice, region "
                "or view, use look; to hear audio, use listen or transcribe.\n",
        "not_found": "File not found: {path}",
        "attached": "\nOverview images {imgs} will be attached to the next message.",
        "seg_fail": "audio extraction failed: {err}",
        "too_long": "At most 600 seconds can be listened to at once; narrow the range with start/end.",
        "no_backend": "listen and transcribe need an OpenAI-compatible model backend; set OPENAI_API_KEY.",
        "listen_fail": "audio model call failed: {err}",
        "listen": "[listen · {model}] clip starting at {off:.2f}s, duration {dur:.2f}s (times in the answer are relative to the "
                  "start of the clip; add {off:.2f}s to convert to the original file):\n{ans}\n"
                  "(Expert model output: it may mishear or invent details; check counts, times, pitch, etc. against the "
                  "waveform/spectrogram or a programmatic detection.)",
        "tr_fail": "transcription model call failed: {err}",
        "tr_head": "[transcribe · {model}] times converted to the original file (start offset {off:.2f}s)",
        "tr_note": "(Expert model output: non-speech (pure tones, noise, music) can also be \"transcribed\" into text; first "
                   "confirm that the clip really contains a human voice.)",
        "p_path": "path relative to the run directory, e.g. inputs/x.mp4; for a DICOM series give the directory",
        "d_perceive": "Open a file with the Sense perception adapter (video, audio, 3D mesh/point cloud, NIfTI/DICOM, image, "
                      "PDF): returns a structure and metadata card and attaches overview images. Also works on files you "
                      "generated yourself.",
        "d_look": "Look again at part of a file on demand: for video, at=[seconds,...] takes frames at given times, "
                  "range=[t0,t1] takes n frames densely within a time range, and region=[x0,y0,x1,y1] zooms into an area "
                  "of the frame; for audio, range=[t0,t1] zooms into the waveform and spectrogram of a segment; for volumes, "
                  "axis (0=sagittal, 1=coronal, 2=axial) + index selects a slice and window=[lo,hi] sets the display window; "
                  "for 3D, region=[xmin,ymin,zmin,xmax,ymax,zmax] crops and view=[elev,azim] changes the viewpoint; for "
                  "images, region zooms in; for PDF, pages=[page numbers from 0].",
        "d_listen": "Have an audio model listen directly to a segment of audio (or of a video's audio track) and answer your "
                    "question, e.g. which sounds occur, how many times, when, how many people speak, what is said, musical "
                    "features. start/end are in seconds, at most 600 seconds per call. Expert output can be wrong; check it "
                    "against the spectrogram or a programmatic detection.",
        "d_transcribe": "Speech transcription (with segment and word timestamps, converted to the original file's time). Only "
                        "for audio or video audio tracks that contain a human voice.",
    },
    "zh": {
        "timeout": "感知适配器超时（{t:g}s）",
        "failed": "感知适配器失败：{err}",
        "more_files": "（另有 {n} 个文件未自动感知，可用 perceive 工具逐个查看）",
        "none": "无",
        "img_sep": "、",
        "note": "【感知卡片】Sense 的感知适配器已经打开下列文件，读出结构与元数据，并生成概览图（已附在本消息中：{shown}）。"
                "卡片由程序读出，概览图供你直接观察内容；需要看指定时刻、时间段、切片、区域或视角时用 look，"
                "需要听音频用 listen 或 transcribe。\n",
        "not_found": "文件不存在：{path}",
        "attached": "\n概览图 {imgs} 将附在下一条消息里。",
        "seg_fail": "音频截取失败：{err}",
        "too_long": "一次最多听 600 秒，请用 start/end 缩小范围。",
        "no_backend": "listen 和 transcribe 需要 OpenAI 兼容的模型后端；请设置 OPENAI_API_KEY。",
        "listen_fail": "音频模型调用失败：{err}",
        "listen": "[listen · {model}] 片段 {off:.2f}s 起、时长 {dur:.2f}s（回答里的时间相对片段起点，换算到原文件要加 {off:.2f}s）：\n{ans}\n"
                  "（专家模型输出，可能听错或编造细节；计数、时刻、音高等请与波形/频谱或程序检测核对。）",
        "tr_fail": "转写模型调用失败：{err}",
        "tr_head": "[transcribe · {model}] 时间已换算到原文件（起点偏移 {off:.2f}s）",
        "tr_note": "（专家模型输出：非语音（纯音、噪声、音乐）也可能被\"转写\"成文字，请先确认片段里确实有人声。）",
        "p_path": "相对运行目录的路径，如 inputs/x.mp4；DICOM 序列给目录",
        "d_perceive": "用 Sense 感知适配器打开一个文件（视频、音频、3D 网格/点云、NIfTI/DICOM、图像、PDF）："
                      "返回结构与元数据卡片，并附上概览图。也可用于你自己生成的文件。",
        "d_look": "按需再看一个文件的局部：视频用 at=[秒,...] 取指定时刻的帧、range=[t0,t1] 在时间段内密集取 n 帧、"
                  "region=[x0,y0,x1,y1] 放大画面区域；音频用 range=[t0,t1] 放大一段波形与频谱；体数据用 axis(0=矢状,1=冠状,2=轴位)+index 取切片、"
                  "window=[lo,hi] 调窗；3D 用 region=[xmin,ymin,zmin,xmax,ymax,zmax] 裁剪、view=[elev,azim] 换视角；图像用 region 放大；PDF 用 pages=[页码从0起]。",
        "d_listen": "让音频模型直接听一段音频（或视频的音轨）并回答你的问题，如有什么声音、几次、何时、几个人说话、说了什么、音乐特征。"
                    "start/end 为秒，一次最多 600 秒。专家输出会出错，要与频谱或程序检测核对。",
        "d_transcribe": "语音转写（带分段与逐词时间戳，已换算到原文件时间）。只适用于有人声的音频或视频音轨。",
    },
})


def _is_dicom(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            f.seek(128)
            return f.read(4) == b"DICM"
    except OSError:
        return False


def perceptual_targets(root: Path) -> list[Path]:
    """Files under ``root`` the adapter can perceive; DICOM files are grouped by directory."""
    root = Path(root)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    out, dicom_dirs = [], set()
    for p in files:
        ext = p.suffix.lower()
        if ext == ".dcm" or (ext not in PERCEPTUAL and _is_dicom(p)):
            dicom_dirs.add(p.parent)
            continue
        if ext in PERCEPTUAL or p.name.lower().endswith(".nii.gz"):
            out.append(p)
    return [*sorted(dicom_dirs), *out]


class PerceivePlugin(Plugin):
    name = "perceive"
    requires = ("tools",)
    options = {
        "python": (None, "interpreter that runs the perception worker (default: the interpreter running omni-agent)"),
        "auto": (True, "perceive the input files automatically at the start of a turn"),
        "max_auto_files": (8, "maximum files perceived automatically"),
        "max_auto_images": (8, "maximum overview images attached to the first message"),
        "audio_model": ("gpt-audio", "model used by listen (chat completions with audio input)"),
        "transcribe_model": ("whisper-1", "model used by transcribe (whisper-1 returns segment and word timestamps)"),
        "audio_base_url": (None, "endpoint for listen (default: the backbone's endpoint), e.g. a vLLM server "
                                 "running an open audio-language model"),
        "audio_api_key_env": (None, "environment variable with the key for audio_base_url (default: OPENAI_API_KEY; "
                                    "a local server without a key needs none)"),
        "transcribe_base_url": (None, "endpoint for transcribe (default: the backbone's endpoint), e.g. a vLLM "
                                      "server running whisper-large-v3"),
        "transcribe_api_key_env": (None, "environment variable with the key for transcribe_base_url"),
        "timeout_s": (240, "time limit for one worker call"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.ctx = ctx
        self.lang = c.get("lang", "en")
        self.run_dir = Path(c["run_dir"])
        self.python = c["python"] or sys.executable
        self.auto = c["auto"]
        self.max_files = int(c["max_auto_files"])
        self.max_images = int(c["max_auto_images"])
        self.audio_model = c["audio_model"]
        self.transcribe_model = c["transcribe_model"]
        self.endpoints = {"listen": (c["audio_base_url"], c["audio_api_key_env"]),
                          "transcribe": (c["transcribe_base_url"], c["transcribe_api_key_env"])}
        self._clients: dict[str, object] = {}
        self.timeout_s = float(c["timeout_s"])
        self.auto_images: list[str] = []
        self.turn_images: dict[int, list[str]] = {}
        self._turn = 0
        self._perceived: set[Path] | None = None
        self.log: list[dict] = []
        reg = ctx.get("tools")
        for t in self.tools():
            reg.register(t)
        ctx.on("turn.start", self._auto, order=15)
        ctx.on("request.before", self._attach, order=60)
        ctx.on("turn.end", self._dump, order=61)

    def work(self, args: dict) -> dict:
        """Run the worker once; returns ``{"kind", "text", "images"}`` with paths relative to ``run_dir``."""
        args = {**args, "out_dir": str(self.run_dir.resolve() / "work" / "views"), "lang": self.lang}
        try:
            r = subprocess.run([self.python, "-I", str(WORKER), json.dumps(args, ensure_ascii=False)],
                               capture_output=True, text=True, timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            return {"kind": "?", "text": T(self.lang, "timeout", t=self.timeout_s), "images": []}
        line = (r.stdout.strip().splitlines() or [""])[-1]
        try:
            res = json.loads(line)
        except json.JSONDecodeError:
            return {"kind": "?", "text": T(self.lang, "failed", err=r.stderr.strip()[-400:]), "images": []}
        root = str(self.run_dir.resolve()) + "/"
        res["images"] = [i.replace(root, "") for i in res.get("images", [])]
        res["text"] = res.get("text", "").replace(root, "")
        self.log.append({"args": {k: v for k, v in args.items() if k not in ("out_dir", "lang")}, "kind": res.get("kind"),
                         "images": res["images"]})
        return res

    def perceive_all(self, root: Path) -> tuple[list[str], list[str]]:
        return self._perceive_targets(perceptual_targets(root))

    def _perceive_targets(self, targets: list[Path]) -> tuple[list[str], list[str]]:
        texts, imgs = [], []
        for t in targets[: self.max_files]:
            res = self.work({"op": "perceive", "path": str(t)})
            texts.append(res["text"])
            imgs += res["images"]
        if len(targets) > self.max_files:
            texts.append(T(self.lang, "more_files", n=len(targets) - self.max_files))
        return texts, imgs

    def _auto(self, p):
        turn, self._turn = self._turn, self._turn + 1
        targets = perceptual_targets(self.run_dir / "inputs")
        if not self.auto or not targets:
            return None
        if self._perceived is None:
            texts, imgs = self.perceive_all(self.run_dir / "inputs")
        else:
            # later turns of a conversation: perceive only the files added since
            new = [t for t in targets if t not in self._perceived]
            if not new:
                return None
            texts, imgs = self._perceive_targets(new)
        self._perceived = set(targets)
        imgs = imgs[: self.max_images]
        if turn == 0:
            self.auto_images = imgs
        else:
            self.turn_images[turn] = imgs
        shown = T(self.lang, "img_sep").join(imgs) if imgs else T(self.lang, "none")
        note = T(self.lang, "note", shown=shown) + "\n\n".join(texts)
        return {"notes": tuple(p["notes"]) + (note,)}

    def _attach(self, p):
        """Attach the overview images to the question message of the turn that perceived them (the first user
        message for the first turn)."""
        if not self.auto_images and not any(self.turn_images.values()):
            return None
        msgs = list(p["messages"])
        changed = False
        if self.auto_images:
            for i, m in enumerate(msgs):
                if m.get("role") == "user":
                    c = m.get("content")
                    if isinstance(c, str):
                        parts = [{"type": "text", "text": c}] + [{"type": "image_path", "path": x} for x in self.auto_images]
                        msgs[i] = {**m, "content": parts}
                        changed = True
                    break
        if any(self.turn_images.values()) and self.ctx.has("session"):
            questions = [ev.data.get("text") for ev in self.ctx.get("session").events if ev.type == "user"]
            for turn, imgs in self.turn_images.items():
                if not imgs or turn >= len(questions):
                    continue
                for i, m in enumerate(msgs):
                    if m.get("role") == "user" and m.get("content") == questions[turn]:
                        msgs[i] = {**m, "content": [{"type": "text", "text": questions[turn]}]
                                   + [{"type": "image_path", "path": x} for x in imgs]}
                        changed = True
                        break
        return {"messages": msgs} if changed else None

    def _dump(self, p):
        (self.run_dir / "perceive.json").write_text(json.dumps(self.log, ensure_ascii=False, indent=1), encoding="utf-8")
        return None

    def _path(self, ctx: ToolContext, path: str) -> Path:
        q = (ctx.run_dir / path).resolve()
        if not q.exists():
            raise ToolError(T(self.lang, "not_found", path=path))
        return q

    def _result(self, ctx, res, extra=""):
        imgs = res.get("images", [])
        summ = res.get("text", "") + (extra or "") + (T(self.lang, "attached", imgs=", ".join(imgs)) if imgs else "")
        return ToolResult(ctx.call_id, True, summ, data={"attach_images": imgs} if imgs else None)

    def _perceive(self, args, ctx):
        return self._result(ctx, self.work({"op": "perceive", "path": str(self._path(ctx, args["path"]))}))

    def _look(self, args, ctx):
        a = {k: args[k] for k in ("at", "range", "region", "index", "axis", "window", "view", "n", "scale", "pages") if k in args}
        return self._result(ctx, self.work({"op": "look", "path": str(self._path(ctx, args["path"])), **a}))

    def _segment(self, src: Path, start, end, fmt="wav"):
        (self.run_dir / "work").mkdir(parents=True, exist_ok=True)
        td = Path(tempfile.mkdtemp(dir=self.run_dir / "work"))
        out = td / f"seg.{fmt}"
        cmd = ["ffmpeg", "-loglevel", "error", "-y"] + (["-ss", str(start)] if start is not None else []) + ["-i", str(src)]
        cmd += (["-t", str(float(end) - float(start or 0))] if end is not None else []) + ["-vn", "-ac", "1", "-ar", "16000", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not out.exists():
            raise ToolError(T(self.lang, "seg_fail", err=r.stderr[-300:]))
        return out

    def _client(self, kind: str = "listen"):
        """Client for ``listen`` or ``transcribe``: its own endpoint when configured, else the backbone's."""
        url, key_env = self.endpoints.get(kind, (None, None))
        if url:
            if kind not in self._clients:
                import openai
                key = os.environ.get(key_env or "OPENAI_API_KEY") or "EMPTY"
                self._clients[kind] = openai.OpenAI(base_url=url, api_key=key, timeout=300, max_retries=2)
            return self._clients[kind]
        if not self.ctx.has("llm"):
            raise ToolError(T(self.lang, "no_backend"))
        return self.ctx.get("llm").client

    def _listen(self, args, ctx):
        src = self._path(ctx, args["path"])
        seg = self._segment(src, args.get("start"), args.get("end"))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(seg)],
                                   capture_output=True, text=True).stdout.strip() or 0)
        if dur > 600:
            raise ToolError(T(self.lang, "too_long"))
        q = args.get("question") or LISTEN_DEFAULT_Q
        b = base64.b64encode(seg.read_bytes()).decode()
        client = self._client("listen")
        try:
            r = client.chat.completions.create(model=self.audio_model, modalities=["text"], messages=[
                {"role": "system", "content": LISTEN_SYSTEM},
                {"role": "user", "content": [{"type": "text", "text": q},
                                             {"type": "input_audio", "input_audio": {"data": b, "format": "wav"}}]}])
            ans = r.choices[0].message.content or ""
        except Exception as e:  # noqa: BLE001
            raise ToolError(T(self.lang, "listen_fail", err=str(e)[:300])) from None
        off = float(args.get("start") or 0)
        self.log.append({"tool": "listen", "path": args["path"], "start": args.get("start"), "end": args.get("end")})
        return T(self.lang, "listen", model=self.audio_model, off=off, dur=dur, ans=ans)

    def _transcribe(self, args, ctx):
        src = self._path(ctx, args["path"])
        seg = self._segment(src, args.get("start"), args.get("end"))
        off = float(args.get("start") or 0)
        client = self._client("transcribe")
        try:
            kw = ({"response_format": "verbose_json", "timestamp_granularities": ["segment", "word"]}
                  if self.transcribe_model == "whisper-1"
                  else {"response_format": "verbose_json"} if "whisper" in self.transcribe_model.lower() else {})
            with open(seg, "rb") as f:
                r = client.audio.transcriptions.create(model=self.transcribe_model, file=f, **kw,
                                                       **({"language": args["language"]} if args.get("language") else {}))
        except Exception as e:  # noqa: BLE001
            raise ToolError(T(self.lang, "tr_fail", err=str(e)[:300])) from None
        lines = [T(self.lang, "tr_head", model=self.transcribe_model, off=off)]
        segs = getattr(r, "segments", None) or []
        if segs:
            for s in segs:
                g = s if isinstance(s, dict) else s.__dict__
                lines.append(f"  [{g['start'] + off:7.2f}–{g['end'] + off:7.2f}] {g['text'].strip()}")
            words = getattr(r, "words", None) or []
            if words and len(words) <= 400:
                ws = [w if isinstance(w, dict) else w.__dict__ for w in words]
                lines.append("  words: " + " ".join(f"{w['word']}@{w['start'] + off:.2f}" for w in ws))
        else:
            lines.append("  " + (getattr(r, "text", "") or str(r)))
        lines.append(T(self.lang, "tr_note"))
        self.log.append({"tool": "transcribe", "path": args["path"], "start": args.get("start"), "end": args.get("end")})
        return "\n".join(lines)

    def tools(self) -> list[Tool]:
        L = self.lang
        P = {"path": {"type": "string", "description": T(L, "p_path")}}
        return [
            Tool("perceive", T(L, "d_perceive"),
                 {"type": "object", "properties": P, "required": ["path"]}, self._perceive, timeout_s=self.timeout_s + 10),
            Tool("look", T(L, "d_look"),
                 {"type": "object", "properties": {
                     **P,
                     "at": {"type": "array", "items": {"type": "number"}}, "range": {"type": "array", "items": {"type": "number"}},
                     "region": {"type": "array", "items": {"type": "number"}}, "index": {"type": "integer"}, "axis": {"type": "integer"},
                     "window": {"type": "array", "items": {"type": "number"}}, "view": {"type": "array", "items": {"type": "number"}},
                     "n": {"type": "integer"}, "pages": {"type": "array", "items": {"type": "integer"}}}, "required": ["path"]},
                 self._look, timeout_s=self.timeout_s + 10),
            Tool("listen", T(L, "d_listen"),
                 {"type": "object", "properties": {**P, "question": {"type": "string"}, "start": {"type": "number"}, "end": {"type": "number"}},
                  "required": ["path"]}, self._listen, timeout_s=300),
            Tool("transcribe", T(L, "d_transcribe"),
                 {"type": "object", "properties": {**P, "start": {"type": "number"}, "end": {"type": "number"}, "language": {"type": "string"}},
                  "required": ["path"]}, self._transcribe, timeout_s=300),
        ]

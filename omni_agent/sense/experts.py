"""Sense perception experts: sound-event timeline, speaker diarization, OCR, object detection and tracking.

Each call runs ``experts_worker.py`` as a subprocess with the experts interpreter (a separate environment with
torch, transformers, speechbrain, ultralytics and tesseract; see ``scripts/setup_experts.sh``). Models are read
from the local cache only. Expert outputs can be wrong and the results say so.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from ..base.tools import Tool, ToolContext, ToolError
from ..i18n import Text
from ..kernel.kernel import Plugin

WORKER = Path(__file__).resolve().parent / "experts_worker.py"
EXPERT_TOOLS = ("audio_events", "diarize", "ocr", "track")
EXPERTS_ENV = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "KMP_DUPLICATE_LIB_OK": "TRUE",
               "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}

T = Text({
    "en": {
        "not_found": "File not found: {path}",
        "timeout": "{op} timed out ({t:g}s); narrow the range with start/end.",
        "failed": "{op} failed: {err}",
        "p_path": "path relative to the run directory",
        "p_sec": "seconds",
        "d_audio_events": "Sound event expert (AudioSet, 527 classes): labels sliding windows of an audio file or a video's "
                          "audio track and returns a clip-level label ranking, the time segments of each class, and the "
                          "sequence of dominant label changes. Use it for \"which sounds occur, in what order, how many "
                          "times, and when they start\".",
        "p_win": "window length in seconds, default 1",
        "p_hop": "hop in seconds, default 0.5",
        "p_thr": "probability threshold for time segments, default 0.25",
        "d_diarize": "Speaker diarization expert: speech detection + clustering of speaker embeddings; returns speaker-count "
                     "estimates from several methods and whether they agree, each speaker's speech duration, first time "
                     "speaking, median F0 (a gender cue), turns and speech segments. Use n_speakers to fix the count for "
                     "comparison.",
        "p_threshold": "clustering cosine distance threshold, default 0.7; smaller gives more speakers",
        "d_ocr": "Text recognition expert (tesseract): recognises an image or a video frame at a given time (at=seconds), "
                 "optionally limited to region=[x0,y0,x1,y1]; returns the full text and the position of each word. "
                 "Unreliable for handwriting, dials and low contrast; verify by zooming in with look.",
        "p_lang": "e.g. eng, chi_sim; default eng",
        "d_track": "Object detection and tracking expert (YOLOv8n, 80 COCO classes: person, car, bicycle, bus, truck, dog, "
                   "bird, sports ball, etc.): samples frames at fps within a time range of a video, detects and tracks "
                   "objects, and returns the number of unique tracks per class, the time span of each track and the "
                   "maximum number visible in a single frame; with line=[x1,y1,x2,y2] it also counts line crossings and "
                   "their direction.",
        "p_fps": "frames sampled per second, default 5",
        "p_conf": "confidence threshold, default 0.3",
    },
    "zh": {
        "not_found": "文件不存在：{path}",
        "timeout": "{op} 超时（{t:g}s），请用 start/end 缩小范围。",
        "failed": "{op} 失败：{err}",
        "p_path": "相对运行目录的路径",
        "p_sec": "秒",
        "d_audio_events": "声音事件识别专家（AudioSet 527 类）：对音频或视频音轨滑窗打标签，返回全段标签排名、每类出现的时间段、"
                          "主要标签的变化序列。用于\"有哪些声音、先后顺序、出现几次、何时开始\"。",
        "p_win": "窗长秒，默认 1",
        "p_hop": "步长秒，默认 0.5",
        "p_thr": "时间段阈值，默认 0.25",
        "d_diarize": "说话人分离专家：语音检测 + 说话人声纹聚类，返回几种方法的人数估计及其是否一致、每人语音时长、首次开口时间、"
                     "中位基频（性别线索）、发言轮次与语音段。可用 n_speakers 固定人数对比。",
        "p_threshold": "聚类余弦距离阈值，默认 0.35，越小人数越多",
        "d_ocr": "文字识别专家（tesseract）：识别图像或视频某一时刻的帧（at=秒），可限定 region=[x0,y0,x1,y1]；"
                 "返回整段文字和每个词的位置。手写、表盘、低对比度不可靠，要用 look 放大核对。",
        "p_lang": "如 eng、chi_sim，默认 eng",
        "d_track": "目标检测与跟踪专家（YOLOv8n，COCO 80 类：person、car、bicycle、bus、truck、dog、bird、sports ball 等）："
                   "在视频的时间段内按 fps 抽帧检测并跟踪，返回各类去重轨迹数、每条轨迹出现的时段、单帧最多同时可见数；"
                   "给 line=[x1,y1,x2,y2] 可统计越线次数与方向。",
        "p_fps": "抽帧频率，默认 5",
        "p_conf": "置信度阈值，默认 0.3",
    },
})


def default_experts_python() -> str:
    return os.environ.get("OMNI_AGENT_EXPERTS_PYTHON") or sys.executable


class ExpertsPlugin(Plugin):
    name = "experts"
    requires = ("tools",)
    options = {
        "python": (None, "interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON, "
                         "else the interpreter running omni-agent)"),
        "timeout_s": (600, "time limit for one expert call"),
        "enable": (list(EXPERT_TOOLS), "expert tools to register"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.run_dir = Path(c["run_dir"])
        self.python = c["python"] or default_experts_python()
        self.timeout_s = float(c["timeout_s"])
        self.log: list[dict] = []
        enable = set(c["enable"])
        reg = ctx.get("tools")
        for t in self.tools():
            if t.name in enable:
                reg.register(t)
        ctx.on("turn.end", self._dump, order=62)

    def _dump(self, p):
        (self.run_dir / "experts.json").write_text(json.dumps(self.log, ensure_ascii=False, indent=1), encoding="utf-8")
        return None

    def call(self, op: str, args: dict, ctx: ToolContext) -> str:
        p = (ctx.run_dir / args["path"]).resolve()
        if not p.exists():
            raise ToolError(T(self.lang, "not_found", path=args["path"]))
        a = {**args, "op": op, "path": str(p), "_lang": self.lang}
        try:
            r = subprocess.run([self.python, "-I", str(WORKER), json.dumps(a, ensure_ascii=False)],
                               capture_output=True, text=True, timeout=self.timeout_s, env={**os.environ, **EXPERTS_ENV})
        except subprocess.TimeoutExpired:
            raise ToolError(T(self.lang, "timeout", op=op, t=self.timeout_s)) from None
        line = (r.stdout.strip().splitlines() or [""])[-1]
        try:
            res = json.loads(line)
        except json.JSONDecodeError:
            raise ToolError(T(self.lang, "failed", op=op, err=r.stderr.strip()[-400:])) from None
        self.log.append({"op": op, "args": dict(args), "chars": len(res.get("text", ""))})
        return res.get("text", "").replace(str(ctx.run_dir.resolve()) + "/", "")

    def tools(self) -> list[Tool]:
        L = self.lang
        P = {"path": {"type": "string", "description": T(L, "p_path")}}
        S = {"start": {"type": "number", "description": T(L, "p_sec")}, "end": {"type": "number", "description": T(L, "p_sec")}}
        to = self.timeout_s + 10
        return [
            Tool("audio_events", T(L, "d_audio_events"),
                 {"type": "object", "properties": {**P, **S, "win": {"type": "number", "description": T(L, "p_win")},
                                                   "hop": {"type": "number", "description": T(L, "p_hop")},
                                                   "thr": {"type": "number", "description": T(L, "p_thr")}}, "required": ["path"]},
                 lambda a, c: self.call("audio_events", a, c), timeout_s=to),
            Tool("diarize", T(L, "d_diarize"),
                 {"type": "object", "properties": {**P, **S, "n_speakers": {"type": "integer"},
                                                   "threshold": {"type": "number", "description": T(L, "p_threshold")}},
                  "required": ["path"]},
                 lambda a, c: self.call("diarize", a, c), timeout_s=to),
            Tool("ocr", T(L, "d_ocr"),
                 {"type": "object", "properties": {**P, "at": {"type": "number"}, "region": {"type": "array", "items": {"type": "number"}},
                                                   "lang": {"type": "string", "description": T(L, "p_lang")}}, "required": ["path"]},
                 lambda a, c: self.call("ocr", a, c), timeout_s=to),
            Tool("track", T(L, "d_track"),
                 {"type": "object", "properties": {**P, **S, "classes": {"type": "array", "items": {"type": "string"}},
                                                   "fps": {"type": "number", "description": T(L, "p_fps")},
                                                   "line": {"type": "array", "items": {"type": "number"}},
                                                   "conf": {"type": "number", "description": T(L, "p_conf")}}, "required": ["path"]},
                 lambda a, c: self.call("track", a, c), timeout_s=to),
        ]

"""Session log: an append-only event stream, the single source of truth for a run.

- Each event is written as one line of ``<run_dir>/events.jsonl`` and flushed immediately.
- The model history is not stored separately; it is derived from the events at every step.
- Errors, retries and hook traces are bookkeeping events and are skipped when deriving the history.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import Event, Usage, to_dict

HISTORY_TYPES = {"user", "card", "assistant", "tool_result", "system_note", "compact"}

T = Text({
    "en": {
        "images_intro": "Here are the images you asked to view:",
        "note": "[harness note] {text}",
    },
    "zh": {
        "images_intro": "以下是你请求查看的图片：",
        "note": "[harness 提示] {text}",
    },
})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Session:
    def __init__(self, run_dir: str | Path, agent: str = "main", parent: str | None = None, lang: str = "en"):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.agent, self.parent, self.lang = agent, parent, lang
        self.events: list[Event] = []
        self._lock = threading.Lock()
        self._fh = open(self.run_dir / "events.jsonl", "a", encoding="utf-8")

    def append(self, type: str, data: dict | None = None, *, step: int | None = None,
               usage: Usage | None = None, dur_ms: int | None = None) -> Event:
        with self._lock:
            ev = Event(seq=len(self.events) + 1, t=_now(), agent=self.agent, type=type,
                       data=data or {}, step=step, parent=self.parent, usage=usage, dur_ms=dur_ms)
            self.events.append(ev)
            self._fh.write(json.dumps(to_dict(ev), ensure_ascii=False, default=str) + "\n")
            self._fh.flush()
            return ev

    def close(self):
        if not self._fh.closed:
            self._fh.close()

    def derive_messages(self) -> list[dict]:
        """Events -> chat messages (without the system message).

        Tool results that attach images (``attach_images``) are followed by one user message holding the
        images, because tool messages must directly follow the assistant message and can only carry text.
        Images are kept as ``{"type": "image_path"}`` parts; the LLM backend encodes them.
        """
        msgs: list[dict] = []
        pending_images: list[str] = []

        def flush_images():
            if pending_images:
                parts = [{"type": "text", "text": T(self.lang, "images_intro")}]
                parts += [{"type": "image_path", "path": p} for p in pending_images]
                msgs.append({"role": "user", "content": parts})
                pending_images.clear()

        for ev in self.events:
            if ev.type not in HISTORY_TYPES:
                continue
            d = ev.data
            if ev.type != "tool_result":
                flush_images()
            if ev.type in ("user", "card"):
                msgs.append({"role": "user", "content": d["text"]})
            elif ev.type == "system_note":
                msgs.append({"role": "user", "content": T(self.lang, "note", text=d["text"])})
            elif ev.type == "assistant":
                m = {"role": "assistant", "content": d.get("text") or None}
                if d.get("tool_calls"):
                    m["tool_calls"] = [{"id": c["id"], "type": "function",
                                        "function": {"name": c["name"],
                                                     "arguments": json.dumps(c["args"], ensure_ascii=False)}}
                                       for c in d["tool_calls"]]
                msgs.append(m)
            elif ev.type == "tool_result":
                msgs.append({"role": "tool", "tool_call_id": d["call_id"], "content": d["content"]})
                pending_images += d.get("attach_images", [])
        flush_images()
        return msgs

    def stats(self) -> dict:
        s = {"steps": 0, "llm_calls": 0, "tool_calls": 0, "tool_errors": 0, "llm_errors": 0, "retries": 0,
             "tokens_in": 0, "tokens_cached": 0, "tokens_out": 0, "llm_ms": 0, "tool_ms": 0,
             "hook_changes": 0, "hook_errors": 0, "tools_by_name": {}}
        for ev in self.events:
            if ev.type == "assistant":
                s["llm_calls"] += 1
                s["steps"] = max(s["steps"], ev.step or 0)
                if ev.usage:
                    s["tokens_in"] += ev.usage.input
                    s["tokens_cached"] += ev.usage.cached
                    s["tokens_out"] += ev.usage.output
                s["llm_ms"] += ev.dur_ms or 0
            elif ev.type == "tool_result":
                s["tool_calls"] += 1
                s["tool_ms"] += ev.dur_ms or 0
                name = ev.data.get("name", "?")
                s["tools_by_name"][name] = s["tools_by_name"].get(name, 0) + 1
                if not ev.data.get("ok", True):
                    s["tool_errors"] += 1
            elif ev.type == "llm_error":
                s["llm_errors"] += 1
            elif ev.type == "retry":
                s["retries"] += 1
            elif ev.type == "hook":
                s["hook_changes"] += 1
            elif ev.type == "hook_error":
                s["hook_errors"] += 1
        if self.events:
            t0 = datetime.fromisoformat(self.events[0].t.replace("Z", "+00:00"))
            t1 = datetime.fromisoformat(self.events[-1].t.replace("Z", "+00:00"))
            s["wall_s"] = round((t1 - t0).total_seconds(), 3)
        return s


class SessionPlugin(Plugin):
    """Provides the ``session`` service and records hook traces in the log."""
    name = "session"
    options = {}

    def setup(self, ctx):
        c = self.settings(ctx)
        self.session = Session(c["run_dir"], lang=c.get("lang", "en"))
        ctx.provide("session", self.session)
        ctx.kernel.hooks.on_trace = lambda rec: self.session.append(
            "hook_error" if rec.get("kind") == "error" else "hook", rec)

    def dispose(self):
        self.session.close()

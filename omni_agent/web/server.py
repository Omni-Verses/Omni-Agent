"""Local web interface: ``omni-agent web``.

A standard-library HTTP server serves one static page (``static/``) and a JSON API. Each conversation is one
``omni_agent.Conversation`` with its own run directory under ``--runs-dir``: uploads, the Sense overview of the
files, every model step and tool call, and the answers are read from that directory and its session log.

Security: the server binds to 127.0.0.1 by default. On any other address it requires an access token (given
with ``--token`` or ``$OMNI_AGENT_WEB_TOKEN``, or generated and printed). Without a token, requests must name a
loopback host (no DNS rebinding). Every state-changing request needs the ``X-Omni-Agent`` header, which a page
on another origin cannot send without a preflight the server never grants. Files are served only from inside a
conversation directory, with a sandboxing content security policy. API keys stay on the server.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import sys
import threading
import time
import webbrowser
from dataclasses import asdict, dataclass
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .. import Agent, Conversation, __version__, new_run_dir
from ..base.llm import PROVIDERS, LLMError
from ..i18n import check_lang
from ..types import to_dict

STATIC = Path(__file__).resolve().parent / "static"
EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "data"
META = "web.json"
UPLOADS = ".uploads"
OPEN_DIR = "open"
PRESETS = ("tools", "sense", "omni")
COOKIE = "omni_agent_token"
HEADER = "X-Omni-Agent"
MAX_TEXT = 6000
MAX_CONTEXT = 20000
CHUNK = 1 << 20
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
LOOPBACK_NAMES = {"localhost", "127.0.0.1", "::1"}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
INLINE_TYPES = IMAGE_TYPES | {".txt", ".csv", ".json", ".md", ".log"}


class HTTPError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _is_loopback(host: str) -> bool:
    h = host.strip("[]")
    if h in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def _default_model(preset: str) -> str:
    from ..app import load_preset
    for it in load_preset(preset)["plugins"]:
        if it["id"] == "llm":
            return os.environ.get("OMNI_AGENT_MODEL") or it["config"].get("model") or ""
    return os.environ.get("OMNI_AGENT_MODEL", "")


def _clip(s, n: int):
    if not isinstance(s, str) or len(s) <= n:
        return s
    return s[:n] + f"\n... [{len(s) - n} more characters]"


def _clip_args(args):
    if isinstance(args, dict):
        return {k: _clip_args(v) for k, v in args.items()}
    if isinstance(args, list):
        return [_clip_args(v) for v in args[:50]]
    return _clip(args, MAX_TEXT)


def safe_relpath(name: str) -> PurePosixPath:
    """An upload name (``a.csv`` or ``series/IM0001.dcm``) as a safe relative path, or ``HTTPError(400)``."""
    if not name or len(name) > 400 or "\x00" in name or "\\" in name:
        raise HTTPError(400, "invalid file name")
    p = PurePosixPath(name)
    if p.is_absolute() or len(p.parts) > 12 or any(x in ("", ".", "..") or x.startswith(".") for x in p.parts):
        raise HTTPError(400, f"invalid file name: {name!r}")
    return p


def _within(root: Path, p: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def _make_cancellable(llm, event: threading.Event) -> None:
    """Make ``llm.complete`` raise once ``event`` is set. The class is swapped (not the bound method), so the
    copies made by ``with_model`` for auxiliary models stay cancellable and keep their own model."""
    base = type(llm)
    if getattr(base, "_omni_cancellable", False):
        llm._omni_cancel = event
        return

    def complete(self, messages, tools=None):
        ev = getattr(self, "_omni_cancel", None)
        if ev is not None and ev.is_set():
            raise LLMError("cancelled", "stopped by the user")
        return base.complete(self, messages, tools)

    llm.__class__ = type(f"Cancellable{base.__name__}", (base,), {"complete": complete, "_omni_cancellable": True})
    llm._omni_cancel = event


# ----------------------------------------------------------------------------- settings


@dataclass
class Settings:
    provider: str = "openai"
    model: str = ""
    base_url: str = ""
    preset: str = "sense"
    lang: str = "en"
    api_key: str = ""
    remember: bool = False

    def key_env(self) -> str:
        return PROVIDERS[self.provider]["key_env"]

    def key_status(self) -> dict:
        if self.api_key:
            return {"source": "settings", "hint": "..." + self.api_key[-4:] if len(self.api_key) >= 12 else ""}
        if os.environ.get(self.key_env()):
            return {"source": "environment", "env": self.key_env()}
        return {"source": "missing", "env": self.key_env()}

    def public(self) -> dict:
        d = asdict(self)
        d.pop("api_key")
        d["key"] = self.key_status()
        d["default_model"] = _default_model(self.preset)
        return d


class SettingsStore:
    """Settings of the web UI. Kept in memory; with ``remember`` also in ``<config_dir>/web.json`` (mode 600)."""

    def __init__(self, config_dir: str | Path | None, lang: str):
        self.path = Path(config_dir or os.environ.get("OMNI_AGENT_CONFIG_DIR") or "~/.config/omni-agent").expanduser() / "web.json"
        self.lock = threading.Lock()
        self.s = Settings(lang=lang)
        if self.path.is_file():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                self.s = self._validated(Settings(lang=lang), saved)
                self.s.remember = True
            except (OSError, ValueError, HTTPError):
                pass

    def get(self) -> Settings:
        with self.lock:
            return Settings(**asdict(self.s))

    @staticmethod
    def _validated(cur: Settings, d: dict) -> Settings:
        s = Settings(**asdict(cur))
        if "provider" in d:
            if d["provider"] not in PROVIDERS:
                raise HTTPError(400, f"unknown provider {d['provider']!r}")
            s.provider = d["provider"]
        if "model" in d:
            m = str(d["model"] or "").strip()
            if len(m) > 200 or any(c.isspace() for c in m):
                raise HTTPError(400, "invalid model name")
            s.model = m
        if "base_url" in d:
            u = str(d["base_url"] or "").strip()
            if u and not re.match(r"^https?://[^\s]+$", u):
                raise HTTPError(400, "the base URL must start with http:// or https://")
            s.base_url = u
        if "preset" in d:
            if d["preset"] not in PRESETS:
                raise HTTPError(400, f"unknown preset {d['preset']!r}")
            s.preset = d["preset"]
        if "lang" in d:
            try:
                s.lang = check_lang(d["lang"])
            except ValueError as e:
                raise HTTPError(400, str(e)) from None
        if d.get("api_key"):
            k = str(d["api_key"]).strip()
            if len(k) > 500 or any(c.isspace() for c in k):
                raise HTTPError(400, "invalid API key")
            s.api_key = k
        if d.get("clear_key"):
            s.api_key = ""
        if "remember" in d:
            s.remember = bool(d["remember"])
        return s

    def update(self, d: dict) -> Settings:
        with self.lock:
            self.s = self._validated(self.s, d)
            self._persist()
            return Settings(**asdict(self.s))

    def _persist(self) -> None:
        if not self.s.remember:
            if self.path.is_file():
                self.path.unlink()
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {k: v for k, v in asdict(self.s).items() if k != "remember"}
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)


# ----------------------------------------------------------------------------- conversations


class WebConversation:
    """One conversation of the web UI: a run directory, pending uploads and, after the first question, an
    ``omni_agent.Conversation`` (one kernel). Conversations found on disk from earlier sessions are read-only."""

    def __init__(self, app: WebApp, run_dir: Path, readonly: bool = False, meta: dict | None = None):
        meta = meta or {}
        self.app, self.dir, self.id = app, Path(run_dir), Path(run_dir).name
        self.readonly = readonly
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.conv: Conversation | None = None
        self.running = False
        self.title = meta.get("title", "")
        self.created = meta.get("created", time.time())
        self.preset = meta.get("preset")
        self.model = meta.get("model")
        self.lang = meta.get("lang")
        self.turns: list[dict] = meta.get("turns", [])
        self.opened: list[dict] = meta.get("opened", [])
        self.opening = False

    # --- files

    @property
    def uploads(self) -> Path:
        return self.dir / UPLOADS

    def upload(self, name: str, stream, length: int) -> None:
        if self.readonly:
            raise HTTPError(409, "this conversation is read-only")
        rel = safe_relpath(name)
        if length > self.app.max_upload:
            raise HTTPError(413, f"file larger than the upload limit ({self.app.max_upload // 2**20} MB)")
        dst = self.uploads / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not _within(self.uploads, dst.parent) or dst.is_symlink():
            raise HTTPError(400, "invalid file name")
        tmp = dst.with_name(f".part-{secrets.token_hex(4)}")
        left = length
        try:
            with open(tmp, "wb") as f:
                while left > 0:
                    b = stream.read(min(CHUNK, left))
                    if not b:
                        raise HTTPError(400, "upload ended early")
                    f.write(b)
                    left -= len(b)
            os.replace(tmp, dst)
        finally:
            if tmp.exists():
                tmp.unlink()

    def remove_upload(self, name: str) -> None:
        rel = safe_relpath(name)
        p = self.uploads / rel
        if not p.is_file() or not _within(self.uploads, p):
            raise HTTPError(404, "no pending file with that name")
        p.unlink()
        for d in list(p.parents):
            if d == self.uploads or not _within(self.uploads, d):
                break
            if not any(d.iterdir()):
                d.rmdir()

    def _pending_entries(self) -> list[Path]:
        if not self.uploads.is_dir():
            return []
        return sorted(p for p in self.uploads.iterdir() if not p.name.startswith("."))

    def files(self) -> list[dict]:
        out = []
        for root, state in ((self.dir / "inputs", "ready"), (self.uploads, "pending")):
            if root.is_dir():
                for p in sorted(root.rglob("*")):
                    if p.is_file() and not any(x.startswith(".") for x in p.relative_to(root).parts):
                        out.append({"name": p.relative_to(root).as_posix(), "size": p.stat().st_size, "state": state})
        return out

    def open_files(self, names: list[str] | None = None) -> None:
        """Sense overview of the top-level entries (pending and staged) that were not opened yet, or of ``names``."""
        from ..sense.overview import Opener
        with self.lock:
            if self.opening:
                raise HTTPError(409, "already opening files")
            self.opening = True
        try:
            entries = {}
            for root in (self.dir / "inputs", self.uploads):
                if root.is_dir():
                    for p in sorted(root.iterdir()):
                        if not p.name.startswith("."):
                            entries.setdefault(p.name, p)
            done = {o["name"] for o in self.opened}
            todo = [n for n in (names or entries) if n in entries and (names or n not in done)]
            if not todo:
                return
            lang = self.lang or self.app.settings.get().lang
            with Opener(self.dir / OPEN_DIR, lang=lang, python=self.app.python) as op:
                for n in todo:
                    try:
                        text, images = op.open(entries[n])
                        rec = {"name": n, "text": text, "images": [str(i.relative_to(self.dir)) for i in images]}
                    except Exception as e:  # noqa: BLE001
                        rec = {"name": n, "text": "", "images": [], "error": f"{type(e).__name__}: {e}"}
                    self.opened = [o for o in self.opened if o["name"] != n] + [rec]
            self.save()
        finally:
            self.opening = False

    # --- turns

    def ask(self, question: str, preset: str | None) -> int:
        question = (question or "").strip()
        if not question:
            raise HTTPError(400, "empty question")
        if preset is not None and preset not in PRESETS:
            raise HTTPError(400, f"unknown preset {preset!r}")
        with self.lock:
            if self.readonly:
                raise HTTPError(409, "this conversation is read-only")
            if self.running:
                raise HTTPError(409, "the agent is still working on the previous question")
            self.running = True
            self.cancel.clear()
            turn = {"question": question, "started": time.time(), "status": "running"}
            self.turns.append(turn)
            if not self.title:
                first = question.splitlines()[0].strip()
                self.title = first if len(first) <= 80 else first[:79].rstrip() + "…"
            idx = len(self.turns) - 1
        threading.Thread(target=self._run, args=(turn, idx, preset), daemon=True, name=f"web-turn-{self.id}").start()
        return idx

    def _run(self, turn: dict, idx: int, preset: str | None) -> None:
        try:
            pending = self._pending_entries()
            if self.conv is None:
                s = self.app.settings.get()
                if preset:
                    s.preset = preset
                agent = self.app.make_agent(s)
                try:
                    conv = Conversation(agent, pending, run_dir=self.dir)
                except BaseException:
                    shutil.rmtree(self.dir / "inputs", ignore_errors=True)
                    raise
                _make_cancellable(conv.kernel.get("llm"), self.cancel)
                self.conv = conv
                self.preset, self.lang = s.preset, s.lang
                self.model = conv.kernel.configs.get("llm", {}).get("model")
            elif pending:
                self.conv.add(pending)
            for p in pending:
                (shutil.rmtree if p.is_dir() else os.unlink)(p)
            turn["k"] = self.conv.turns
            r = self.conv.ask(turn["question"])
            stopped = self.cancel.is_set() and r.status != "ok"
            turn.update(answer=r.answer, status="stopped" if stopped else r.status, error=None if stopped else r.error)
        except LLMError as e:
            turn.update(status="error", error=e.message)
        except HTTPError as e:
            turn.update(status="error", error=e.message)
        except Exception as e:  # noqa: BLE001
            turn.update(status="error", error=f"{type(e).__name__}: {e}")
        finally:
            turn["overview"] = self._overview(turn)
            turn["written"] = self._written(turn)
            turn["finished"] = time.time()
            with self.lock:
                self.running = False
            self.save()

    def stop(self) -> None:
        if self.running:
            self.cancel.set()

    def _overview(self, turn: dict) -> list[str]:
        """Overview images that Sense attached to the question of ``turn`` (relative to the run directory)."""
        k = turn.get("k")
        if self.conv is None or k is None:
            return list(turn.get("overview", []))
        p = self.conv.kernel.plugins.get("perceive")
        if p is None:
            return []
        imgs = p.auto_images if k == 0 else p.turn_images.get(k, [])
        return [i for i in imgs if (self.dir / i).is_file()]

    def _written(self, turn: dict, limit: int = 8) -> list[str]:
        """Images that the agent's code wrote under work/ during ``turn`` (Sense views excluded)."""
        work, t0, skip = self.dir / "work", turn.get("started", 0) - 1, set(turn.get("overview", []))
        found = []
        for f in work.rglob("*") if work.is_dir() else []:
            rel = f.relative_to(self.dir).as_posix()
            if (f.suffix.lower() in IMAGE_TYPES and "views" not in f.relative_to(work).parts[:-1]
                    and rel not in skip and not f.is_symlink() and f.is_file() and f.stat().st_mtime >= t0):
                found.append((f.stat().st_mtime, rel))
        out, seen = [], set()
        for _, rel in sorted(found, reverse=True):
            digest = hashlib.sha1((self.dir / rel).read_bytes()).hexdigest()
            if digest not in seen and len(out) < limit:
                seen.add(digest)
                out.append(rel)
        return out[::-1]

    # --- views

    def events(self, after: int = 0) -> list[dict]:
        if self.conv is not None:
            raw = [to_dict(e) for e in self.conv.kernel.get("session").events[after:]]
        else:
            raw = []
            f = self.dir / "events.jsonl"
            if f.is_file():
                for line in f.read_text(encoding="utf-8").splitlines():
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if e.get("seq", 0) > after:
                        raw.append(e)
        return [x for x in (self._shape(e) for e in raw) if x]

    def _url(self, rel: str) -> str:
        p = Path(rel)
        if p.is_absolute():
            if not _within(self.dir, p):
                return ""
            rel = p.resolve().relative_to(self.dir.resolve()).as_posix()
        return f"/files/{quote(self.id)}/{quote(rel)}"

    def _shape(self, e: dict) -> dict | None:
        t, d = e.get("type"), e.get("data") or {}
        out = {"seq": e.get("seq"), "type": t, "step": e.get("step"), "t": e.get("t"), "dur_ms": e.get("dur_ms")}
        if t == "user":
            q = d.get("question", "")
            text = d.get("text", "")
            ctx = text[len(q):].strip() if text.startswith(q) else text
            out.update(question=q, files=d.get("files", []), context=_clip(ctx, MAX_CONTEXT))
        elif t == "assistant":
            out.update(text=_clip(d.get("text") or "", MAX_TEXT * 2), usage=e.get("usage"),
                       tool_calls=[{"id": c.get("id"), "name": c.get("name"), "args": _clip_args(c.get("args", {}))}
                                   for c in d.get("tool_calls", [])], forced_final=bool(d.get("forced_final")))
        elif t == "tool_result":
            out.update(call_id=d.get("call_id"), name=d.get("name"), ok=d.get("ok", True),
                       content=_clip(d.get("content", ""), MAX_TEXT),
                       images=[u for u in (self._url(i) for i in d.get("attach_images", [])) if u],
                       spill=self._url(d["spill"]) if d.get("spill") else None)
        elif t in ("system_note", "card"):
            out.update(text=_clip(d.get("text", ""), MAX_TEXT))
        elif t in ("llm_error", "retry", "budget_stop", "tool_error"):
            out.update(info={k: _clip(v, 500) for k, v in d.items()})
        elif t == "final":
            out.update(answer=d.get("answer", ""), status=d.get("status"), error=d.get("error"))
        else:
            return None
        return out

    def mind(self) -> list[dict]:
        out = []
        for d in sorted(self.dir.parent.glob(f"{self.id}__*")):
            if d.is_dir():
                out.append({"name": d.name.rsplit("__", 1)[1],
                            "status": "done" if (d / "result.json").is_file() else "running"})
        return out

    def detail(self) -> dict:
        with self.lock:
            turns = []
            for t in self.turns:
                tt = {k: v for k, v in t.items() if k not in ("overview", "written")}
                tt["overview"] = [self._url(x) for x in self._overview(t)]
                tt["written"] = [self._url(x) for x in t.get("written", [])]
                turns.append(tt)
            last = len(self.conv.kernel.get("session").events) if self.conv else None
            return {"id": self.id, "title": self.title, "created": self.created, "readonly": self.readonly,
                    "running": self.running, "opening": self.opening, "preset": self.preset, "model": self.model,
                    "lang": self.lang, "run_dir": str(self.dir.resolve()), "files": self.files(),
                    "opened": [{**o, "images": [self._url(i) for i in o.get("images", [])]} for o in self.opened],
                    "turns": turns, "mind": self.mind(), "last_seq": last}

    def summary(self) -> dict:
        return {"id": self.id, "title": self.title, "created": self.created, "readonly": self.readonly,
                "running": self.running, "preset": self.preset, "turns": len(self.turns)}

    def save(self) -> None:
        with self.lock:
            meta = {"title": self.title, "created": self.created, "preset": self.preset, "model": self.model,
                    "lang": self.lang, "turns": self.turns, "opened": self.opened, "omni_agent": __version__}
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / (META + ".tmp")
        tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        os.replace(tmp, self.dir / META)

    def close(self) -> None:
        self.cancel.set()
        if self.conv is not None:
            self.conv.close()


# ----------------------------------------------------------------------------- application


class WebApp:
    """State of one ``omni-agent web`` server.

    plugins / overrides are passed to every ``Agent`` (tests use ``plugins={"llm": FakeLLMPlugin(...)}``).
    """

    def __init__(self, runs_dir: str | Path = "runs", lang: str | None = None, python: str | None = None,
                 experts_python: str | None = None, token: str | None = None, max_upload_mb: int = 1024,
                 plugins: dict | None = None, overrides: dict | None = None, config_dir: str | Path | None = None,
                 verbose: bool = False):
        self.runs_dir = Path(runs_dir).expanduser().resolve()
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.python, self.experts_python = python, experts_python
        self.token = token or None
        self.max_upload = int(max_upload_mb) * 2**20
        self.plugins, self.overrides = plugins, overrides
        self.verbose = verbose
        self.settings = SettingsStore(config_dir, check_lang(lang))
        self.lock = threading.Lock()
        self.convs: dict[str, WebConversation] = {}
        self.bound_host = "127.0.0.1"

    def make_agent(self, s: Settings) -> Agent:
        if not (self.plugins and "llm" in self.plugins) and not (s.api_key or os.environ.get(s.key_env())):
            raise HTTPError(400, f"no API key for provider {s.provider}: set {s.key_env()} in the environment "
                                 "or enter a key in Settings")
        return Agent(s.preset, model=s.model or None, lang=s.lang, provider=s.provider, base_url=s.base_url or None,
                     api_key=s.api_key or None, python=self.python, experts_python=self.experts_python,
                     runs_dir=self.runs_dir, overrides=self.overrides, plugins=self.plugins)

    def create(self, copy_from: str | None = None, examples: list[str] | None = None) -> WebConversation:
        d = new_run_dir(self.runs_dir, "web")
        wc = WebConversation(self, d)
        if copy_from:
            src = self.get(copy_from).dir / "inputs"
            if src.is_dir():
                shutil.copytree(src, wc.uploads, dirs_exist_ok=True)
        for n in examples or []:
            p = EXAMPLES / n
            if not EXAMPLES.is_dir() or p.parent != EXAMPLES or not p.is_file():
                raise HTTPError(400, f"unknown example file {n!r}")
            wc.uploads.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, wc.uploads / n)
        wc.save()
        with self.lock:
            self.convs[wc.id] = wc
        return wc

    def get(self, cid: str) -> WebConversation:
        if not ID_RE.match(cid or "") or "__" in cid:
            raise HTTPError(404, "no such conversation")
        with self.lock:
            wc = self.convs.get(cid)
            if wc:
                return wc
            d = self.runs_dir / cid
            if not (d / META).is_file():
                raise HTTPError(404, "no such conversation")
            try:
                meta = json.loads((d / META).read_text(encoding="utf-8"))
            except ValueError:
                meta = {}
            wc = WebConversation(self, d, readonly=True, meta=meta)
            for t in wc.turns:
                if t.get("status") == "running":
                    t["status"] = "interrupted"
            self.convs[cid] = wc
            return wc

    def list(self) -> list[dict]:
        seen = {}
        for d in self.runs_dir.iterdir():
            if d.is_dir() and (d / META).is_file() and "__" not in d.name and d.name not in seen:
                try:
                    seen[d.name] = self.get(d.name).summary()
                except HTTPError:
                    pass
        return sorted(seen.values(), key=lambda x: x["created"], reverse=True)

    def state(self) -> dict:
        ex = sorted(p.name for p in EXAMPLES.iterdir() if p.is_file()) if EXAMPLES.is_dir() else []
        return {"version": __version__, "settings": self.settings.get().public(), "providers": sorted(PROVIDERS),
                "presets": list(PRESETS), "max_upload_mb": self.max_upload // 2**20, "examples": ex,
                "runs_dir": str(self.runs_dir), "token": bool(self.token)}

    def close(self) -> None:
        with self.lock:
            convs = list(self.convs.values())
        for wc in convs:
            wc.close()


# ----------------------------------------------------------------------------- HTTP


class Handler(BaseHTTPRequestHandler):
    server_version = f"omni-agent/{__version__}"

    @property
    def app(self) -> WebApp:
        return self.server.app  # type: ignore[attr-defined]

    def log_message(self, fmt, *args):
        if self.app.verbose:
            sys.stderr.write("web: " + (fmt % args) + "\n")

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    # --- plumbing

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, status: int = 200, headers: dict | None = None) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                   "application/json; charset=utf-8", headers)

    def _body_json(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2**20:
            raise HTTPError(413, "request too large")
        if not n:
            return {}
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            raise HTTPError(400, "invalid JSON") from None
        if not isinstance(d, dict):
            raise HTTPError(400, "expected a JSON object")
        return d

    def _token_ok(self, query: dict) -> bool:
        tok = self.app.token
        if not tok:
            return True
        cands = [self.headers.get("Authorization", "").removeprefix("Bearer ").strip(),
                 (query.get("token") or [""])[0]]
        c = SimpleCookie()
        try:
            c.load(self.headers.get("Cookie", ""))
        except Exception:  # noqa: BLE001
            pass
        if COOKIE in c:
            cands.append(c[COOKIE].value)
        return any(x and hmac.compare_digest(x.encode(), tok.encode()) for x in cands)

    def _host_ok(self) -> bool:
        if self.app.token:
            return True
        host = (self.headers.get("Host") or "").strip()
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        return _is_loopback(name)

    def _dispatch(self, method: str) -> None:
        url = urlsplit(self.path)
        path, query = url.path, parse_qs(url.query)
        try:
            if not self._host_ok():
                raise HTTPError(403, "unexpected Host header; open the address printed by omni-agent web")
            if not self._token_ok(query):
                if method == "GET" and not path.startswith(("/api/", "/files/")):
                    return self._send(401, _token_page(), "text/html; charset=utf-8")
                raise HTTPError(401, "access token required")
            if method != "GET" and self.headers.get(HEADER) != "1":
                raise HTTPError(403, f"missing {HEADER} header")
            if method == "GET" and self.app.token and (query.get("token") or [""])[0] and not path.startswith("/api/"):
                return self._send(303, b"", "text/plain", {
                    "Location": path or "/",
                    "Set-Cookie": f"{COOKIE}={self.app.token}; Path=/; HttpOnly; SameSite=Strict"})
            self._route(method, path, query)
        except HTTPError as e:
            self._json({"error": e.message}, e.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def _route(self, method: str, path: str, query: dict) -> None:
        app = self.app
        if method == "GET" and path in ("/", "/index.html"):
            return self._static("index.html")
        if method == "GET" and path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if method == "GET" and path.startswith("/files/"):
            return self._file(path[len("/files/"):])
        parts = [p for p in path.split("/") if p]
        if parts[:1] != ["api"]:
            raise HTTPError(404, "not found")
        rest = parts[1:]
        if rest == ["state"] and method == "GET":
            return self._json(app.state())
        if rest == ["settings"] and method == "POST":
            app.settings.update(self._body_json())
            return self._json(app.state())
        if rest == ["conversations"]:
            if method == "GET":
                return self._json({"conversations": app.list()})
            if method == "POST":
                d = self._body_json()
                wc = app.create(copy_from=d.get("copy_from"), examples=d.get("examples"))
                return self._json(wc.detail(), 201)
        if len(rest) >= 2 and rest[0] == "conversations":
            wc = app.get(rest[1])
            sub = rest[2:]
            if not sub and method == "GET":
                return self._json(wc.detail())
            if sub == ["events"] and method == "GET":
                after = int((query.get("after") or ["0"])[0] or 0)
                return self._json({"events": wc.events(max(0, after)), "running": wc.running})
            if sub == ["files"] and method == "PUT":
                n = self.headers.get("Content-Length")
                if n is None:
                    raise HTTPError(411, "Content-Length required")
                wc.upload((query.get("name") or [""])[0], self.rfile, int(n))
                return self._json(wc.detail(), 201)
            if sub == ["files"] and method == "DELETE":
                if wc.readonly:
                    raise HTTPError(409, "this conversation is read-only")
                wc.remove_upload((query.get("name") or [""])[0])
                return self._json(wc.detail())
            if sub == ["open"] and method == "POST":
                d = self._body_json()
                wc.open_files(d.get("names"))
                return self._json(wc.detail())
            if sub == ["ask"] and method == "POST":
                d = self._body_json()
                idx = wc.ask(d.get("question", ""), d.get("preset"))
                return self._json({"turn": idx, **wc.detail()}, 202)
            if sub == ["stop"] and method == "POST":
                wc.stop()
                return self._json(wc.detail())
        raise HTTPError(404, "not found")

    def _static(self, name: str) -> None:
        p = STATIC / name
        if "/" in name or name.startswith(".") or not p.is_file():
            raise HTTPError(404, "not found")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        headers = {}
        if name == "index.html":
            headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
                "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            headers["X-Frame-Options"] = "DENY"
        self._send(200, p.read_bytes(), ctype, headers)

    def _file(self, rest: str) -> None:
        cid, _, rel = rest.partition("/")
        wc = self.app.get(unquote(cid))
        rel = unquote(rel)
        parts = PurePosixPath(rel).parts
        if not rel or "\x00" in rel or "\\" in rel or PurePosixPath(rel).is_absolute() or ".." in parts:
            raise HTTPError(403, "forbidden")
        p = wc.dir / rel
        if not _within(wc.dir, p):
            raise HTTPError(403, "forbidden")
        if not p.is_file():
            raise HTTPError(404, "not found")
        suf = p.suffix.lower()
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if suf not in INLINE_TYPES:
            ctype = "application/octet-stream"
        elif suf not in IMAGE_TYPES:
            ctype = "text/plain; charset=utf-8"
        headers = {"Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"}
        if suf not in INLINE_TYPES:
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(p.name)}"
        size = p.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        with open(p, "rb") as f:
            shutil.copyfileobj(f, self.wfile, CHUNK)


def _token_page() -> bytes:
    return (b"<!doctype html><meta charset='utf-8'><title>Omni-Agent</title>"
            b"<body style='font-family:system-ui;max-width:32rem;margin:4rem auto;line-height:1.5'>"
            b"<h2>Access token required</h2><p>This Omni-Agent server needs its access token. Open the address that "
            b"<code>omni-agent web</code> printed, which ends with <code>?token=...</code>.</p>"
            b"<form method='get' action='/'><input name='token' placeholder='token' style='width:100%;padding:.5rem'>"
            b"</form></body>")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app: WebApp, host: str = "127.0.0.1", port: int = 3080) -> ThreadingHTTPServer:
    if not _is_loopback(host) and not app.token:
        app.token = secrets.token_urlsafe(18)
    srv = _Server((host, port), Handler)
    srv.app = app  # type: ignore[attr-defined]
    app.bound_host = host
    return srv


def serve(host: str = "127.0.0.1", port: int = 3080, open_browser: bool = True, **kw) -> None:
    app = WebApp(**kw)
    srv = make_server(app, host, port)
    shown = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
    url = f"http://{'[' + shown + ']' if ':' in shown else shown}:{srv.server_address[1]}/"
    full = url + (f"?token={app.token}" if app.token else "")
    print(f"Omni-Agent {__version__} web UI: {full}", file=sys.stderr)
    if not _is_loopback(host):
        print("listening on a non-loopback address; anyone with the token can use this server and your API key",
              file=sys.stderr)
    print(f"conversations are saved under {app.runs_dir}; press Ctrl-C to stop", file=sys.stderr)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(full)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping", file=sys.stderr)
    finally:
        srv.server_close()
        app.close()

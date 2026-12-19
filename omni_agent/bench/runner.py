"""Benchmark runners: Omni-Agent presets and the native (no tools) baseline.

Every run writes ``<out>/<task>/<tag>/`` with ``answer.md`` and ``meta.json`` (plus the event log, ``result.json``,
``replicas.json`` and ``gate.json`` for agent runs, ``inputs_given.json`` for native runs). Runs whose
``meta.json`` exists with a status other than ``infra_fail`` are skipped, so an interrupted run can be resumed.
"""
from __future__ import annotations

import base64
import concurrent.futures as cf
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .. import Agent, __version__
from .tasks import Task
from .texts import NATIVE

COPY = ("events.jsonl", "result.json", "replicas.json", "gate.json")
PAPER_AUX = {"gpt-5.4-mini": "gpt-5.5"}


def paper_aux_model(model: str) -> str | None:
    """Auxiliary model for Mind's comparison and adjudicator as in the paper: gpt-5.5 when the main model is
    gpt-5.4-mini, otherwise the main model itself."""
    for prefix, aux in PAPER_AUX.items():
        if model.startswith(prefix):
            return aux
    return None


def run_tag(preset: str, lang: str, model: str, i: int) -> str:
    return f"{Path(str(preset)).stem}_{lang}_{model}_r{i}"


def is_done(dst: Path) -> bool:
    m = dst / "meta.json"
    return m.is_file() and json.loads(m.read_text(encoding="utf-8")).get("status") != "infra_fail"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def claim(dst: Path) -> Path | None:
    """Lock file for run ``dst`` (``.<tag>.lock`` next to it), so that several bench processes over one output
    directory, e.g. one per model server, share the jobs. Returns the lock, or None if a live process on this host
    holds it; a lock left by a process that no longer runs is taken over."""
    lock = dst.parent / f".{dst.name}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    host = socket.gethostname()
    tmp = lock.with_name(f"{lock.name}.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(f"{host} {os.getpid()}", encoding="utf-8")
    try:
        for _ in range(2):
            try:
                os.link(tmp, lock)  # atomic: fails if the lock exists
                return lock
            except FileExistsError:
                try:
                    h, pid = lock.read_text(encoding="utf-8").split()
                    stale = h == host and not _alive(int(pid))
                except (OSError, ValueError):
                    stale = False
                if not stale:
                    return None
                lock.unlink(missing_ok=True)
        return None
    finally:
        tmp.unlink(missing_ok=True)


def _write_meta(dst: Path, meta: dict) -> None:
    (dst / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")


# ----------------------------------------------------------------------------- Omni-Agent presets

def run_agent_task(task: Task, preset: str, model: str, i: int, out: Path, lang: str = "zh",
                   aux_model: str | None = None, python: str | None = None, experts_python: str | None = None,
                   overrides: dict | None = None, work_root: Path | None = None, keep_work: bool = False) -> dict:
    """One run of an Omni-Agent preset on one task. The inputs are copied into a fresh run directory as
    ``inputs/<name>`` (the agent sees the same file list as in the paper's runs)."""
    tag = run_tag(preset, lang, model, i)
    work_root = Path(work_root or Path(tempfile.gettempdir()) / "omni-bench-work")
    wd = work_root / task.id / tag
    for d in [wd, *wd.parent.glob(f"{tag}__*")]:
        shutil.rmtree(d, ignore_errors=True)
    wd.parent.mkdir(parents=True, exist_ok=True)
    ov = {k: dict(v) for k, v in (overrides or {}).items()}
    if aux_model:
        ov.setdefault("mind", {})["aux_model"] = aux_model
    agent = Agent(preset, model=model, lang=lang, python=python, experts_python=experts_python, runs_dir=work_root,
                  overrides=ov)
    t0 = time.time()
    r = agent.ask(task.question(lang), sorted(task.inputs.iterdir()), run_dir=wd)
    dst = out / task.id / tag
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    for f in COPY:
        if (wd / f).exists():
            shutil.copy(wd / f, dst)
    (dst / "answer.md").write_text(r.answer or "", encoding="utf-8")
    stats = {k: v for k, v in r.stats.items() if k != "children"}
    meta = {"task": task.id, "preset": Path(str(preset)).stem, "model": model, "lang": lang, "run": i,
            "status": r.status, "error": r.error, "wall_s": round(time.time() - t0, 1), "aux_model": aux_model,
            "omni_agent": __version__, **stats}
    _write_meta(dst, meta)
    if not keep_work:
        for d in [wd, *wd.parent.glob(f"{tag}__*")]:
            shutil.rmtree(d, ignore_errors=True)
        try:
            wd.parent.rmdir()
        except OSError:
            pass
    return meta


# ----------------------------------------------------------------------------- native baseline

IMG = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
AUD = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".aif", ".aiff"}
FILE_CAP, TOTAL_CAP, IMG_CAP = 300_000, 600_000, 20 * 1024 * 1024


def is_text(p: Path) -> bool:
    try:
        b = p.read_bytes()[: 1 << 20]
    except OSError:
        return False
    if b"\x00" in b:
        return False
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError as e:
        if e.start > len(b) - 4:
            return True
        try:
            b.decode("gbk")
            return True
        except UnicodeDecodeError:
            return False


def audio_b64(p: Path) -> tuple[str, str]:
    """wav and mp3 as they are; other audio containers converted to wav with ffmpeg (container and codec only)."""
    if p.suffix.lower() in (".wav", ".mp3"):
        return base64.b64encode(p.read_bytes()).decode(), p.suffix.lower()[1:]
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(p), str(out)], check=True)
        return base64.b64encode(out.read_bytes()).decode(), "wav"


def native_content(task_dir: Path, question: str, lang: str = "zh", audio: bool = False, shrink: int = 1):
    """The user message of the native baseline: text files inlined (at most 300k characters per file and 600k in
    total, divided by ``shrink``), images (PNG/JPEG/GIF/WEBP up to 20 MB) attached, audio attached only when
    ``audio``; every other file is named with its size only. Returns ``(parts, listing)``."""
    inp = task_dir / "inputs"
    files = sorted(p for p in inp.rglob("*") if p.is_file())
    parts, total, listing = [], 0, []
    for p in files:
        rel = p.relative_to(inp).as_posix()
        size = p.stat().st_size
        ext = p.suffix.lower()
        if ext in IMG and size <= IMG_CAP:
            parts.append({"type": "text", "text": NATIVE(lang, "image", rel=rel, size=size)})
            parts.append({"type": "image_url", "image_url": {"url": f"data:{IMG[ext]};base64,{base64.b64encode(p.read_bytes()).decode()}"}})
            listing.append((rel, "image"))
        elif audio and ext in AUD and size <= IMG_CAP:
            data, fmt = audio_b64(p)
            parts.append({"type": "text", "text": NATIVE(lang, "audio", rel=rel, size=size)})
            parts.append({"type": "input_audio", "input_audio": {"data": data, "format": fmt}})
            listing.append((rel, "audio"))
        elif is_text(p) and total < TOTAL_CAP // shrink:
            txt = p.read_bytes().decode("utf-8", errors="replace")
            cap = min(FILE_CAP // shrink, TOTAL_CAP // shrink - total)
            cut = len(txt) > cap
            txt = txt[:cap]
            total += len(txt)
            parts.append({"type": "text", "text": NATIVE(lang, "text_cut" if cut else "text", rel=rel, size=size, cap=cap, txt=txt)})
            listing.append((rel, "text_truncated" if cut else "text"))
        else:
            parts.append({"type": "text", "text": NATIVE(lang, "unsupported", rel=rel, size=size)})
            listing.append((rel, "unsupported"))
    parts.append({"type": "text", "text": NATIVE(lang, "question", question=question)})
    return parts, listing


# one native request carries every input; a slow self-hosted server can need longer than the API default
NATIVE_TIMEOUT_S = float(os.environ.get("OMNI_AGENT_NATIVE_TIMEOUT_S", "600"))


def run_native_task(task: Task, model: str, i: int, out: Path, lang: str = "zh", llm_factory=None) -> dict:
    """One native run: a single request without tools. Requests that exceed the context are retried with half
    the text budget (status ``input_too_large``); other errors are retried up to 5 times."""
    from ..base.llm import OpenAIChat
    tag = run_tag("native", lang, model, i)
    dst = out / task.id / tag
    dst.mkdir(parents=True, exist_ok=True)
    audio = "audio" in model
    question = task.question(lang)
    parts, listing = native_content(task.dir, question, lang, audio=audio)
    msgs = [{"role": "system", "content": NATIVE(lang, "system")}, {"role": "user", "content": parts}]
    t0 = time.time()
    status, err, ans, tin, tout, shrink = "ok", None, "", None, None, 1
    for attempt in range(5):
        try:
            llm = (llm_factory or (lambda m: OpenAIChat(model=m, base_dir=task.dir, timeout_s=NATIVE_TIMEOUT_S)))(model)
            if audio:
                r = llm.client.chat.completions.create(model=model, messages=msgs, modalities=["text"])
                ans, tin, tout = r.choices[0].message.content or "", r.usage.prompt_tokens, r.usage.completion_tokens
            else:
                resp, _ = llm.complete(msgs)
                ans, tin, tout = resp.text or "", resp.usage.input, resp.usage.output
            status, err = "ok", None
            break
        except Exception as e:  # noqa: BLE001
            status, err = "infra_fail", str(e)[:300]
            if any(x in str(e).lower() for x in ("context", "too large", "exceed")):
                shrink *= 2
                parts, listing = native_content(task.dir, question, lang, audio=audio, shrink=shrink)
                msgs = [{"role": "system", "content": NATIVE(lang, "system")}, {"role": "user", "content": parts}]
                status = "input_too_large"
                continue
            time.sleep(5 * (attempt + 1))
    (dst / "answer.md").write_text(ans, encoding="utf-8")
    (dst / "inputs_given.json").write_text(json.dumps(listing, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {"task": task.id, "preset": "native", "model": model, "lang": lang, "run": i, "status": status, "error": err,
            "wall_s": round(time.time() - t0, 1), "tokens_in": tin, "tokens_out": tout, "steps": 1, "tool_calls": 0,
            "omni_agent": __version__}
    _write_meta(dst, meta)
    return meta


# ----------------------------------------------------------------------------- driver

def run_all(tasks: list[Task], preset: str, model: str, runs: int, out: str | Path, lang: str = "zh",
            parallel: int = 4, log=print, **kw) -> list[dict]:
    """Run ``runs`` repetitions of every task (missing or failed runs only). ``preset`` is an Omni-Agent preset,
    ``native`` (the native baseline), ``claude_code`` (Claude Code CLI) or ``claude_code_plugin`` (Claude Code CLI
    with the Omni-Agent plugin); keyword arguments go to the runner. Several processes can run over the same
    ``out`` on one machine (e.g. one per model server): each run is taken with a lock file and skipped if it was
    finished or taken meanwhile."""
    out = Path(out)
    missing = [t for t in tasks if not t.inputs.is_dir() or not any(t.inputs.iterdir())]
    if missing:
        raise FileNotFoundError(f"inputs missing for {len(missing)} tasks (e.g. {missing[0].id}); run: omni-agent bench fetch")
    cc = preset in ("claude_code", "claude_code_plugin")
    tag_model = (model or "default") if cc else model
    jobs = [(t, i) for i in range(1, runs + 1) for t in tasks
            if not is_done(out / t.id / run_tag(preset, lang, tag_model, i))]
    log(f"{len(jobs)} runs to do ({len(tasks)} tasks x {runs} runs, {len(tasks) * runs - len(jobs)} done)")
    done = []

    def one(job):
        t, i = job
        dst = out / t.id / run_tag(preset, lang, tag_model, i)
        lock = None if is_done(dst) else claim(dst)
        if lock is None:
            return None  # finished or taken by another bench process over the same output directory
        try:
            if is_done(dst):
                return None
            if preset == "native":
                return run_native_task(t, model, i, out, lang)
            if cc:
                from .claude_code import run_claude_task
                return run_claude_task(t, i, out, lang, model=model, plugin=preset == "claude_code_plugin", **kw)
            return run_agent_task(t, preset, model, i, out, lang, **kw)
        finally:
            lock.unlink(missing_ok=True)

    with cf.ThreadPoolExecutor(max(1, parallel)) as ex:
        futs = {ex.submit(one, j): j for j in jobs}
        for f in cf.as_completed(futs):
            t, i = futs[f]
            try:
                m = f.result()
                if m is None:
                    continue
                done.append(m)
                log(f"{t.id} r{i} {m['status']} steps={m.get('steps')} tokens_in={m.get('tokens_in')}")
            except Exception as e:  # noqa: BLE001
                log(f"{t.id} r{i} FAILED {e!r}"[:400])
    return done

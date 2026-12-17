"""Omni-Agent: a tool-using agent that perceives files of any modality and cross-checks its answers.

    from omni_agent import Agent
    r = Agent(preset="omni", model="gpt-5.5").ask("How many tone bursts are in this recording?", ["tones.wav"])
    print(r.answer, r.stats, r.run_dir)

    with Agent(preset="sense").conversation(["recording.wav"]) as c:     # several questions, one history
        c.ask("How many speakers are there?")
        c.ask("When does the second one start?")
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.2.0"
__all__ = ["Agent", "Conversation", "Result", "build", "__version__"]

MAX_LISTED_FILES = 60


@dataclass
class Result:
    answer: str
    status: str
    stats: dict = field(default_factory=dict)
    run_dir: Path | None = None
    error: str | None = None

    def __str__(self) -> str:
        return self.answer


def build(*args, **kwargs):
    """Build and start a kernel from a preset; see ``omni_agent.app.build``."""
    from .app import build as _build
    return _build(*args, **kwargs)


def new_run_dir(runs_dir: str | Path, label: str) -> Path:
    root = Path(runs_dir)
    root.mkdir(parents=True, exist_ok=True)
    while True:
        d = root / f"{time.strftime('%Y%m%d-%H%M%S')}-{label}-{secrets.token_hex(2)}"
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue


def stage_inputs(run_dir: Path, files) -> list[str]:
    """Copy files and directories into ``run_dir/inputs`` and return the paths the agent is told about."""
    inputs = Path(run_dir) / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    for f in files:
        src = Path(f).expanduser()
        if not src.exists():
            raise FileNotFoundError(f"input not found: {f}")
        dst, n = inputs / src.name, 2
        while dst.exists():
            dst = inputs / f"{src.stem}_{n}{src.suffix}"
            n += 1
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    listed = sorted(f"inputs/{p.relative_to(inputs)}" for p in inputs.rglob("*") if p.is_file())
    if len(listed) > MAX_LISTED_FILES:
        listed = sorted({str(Path(f).parent) + "/" for f in listed})
    return listed


def _children_stats(run_dir: Path) -> dict | None:
    f = run_dir / "replicas.json"
    if not f.is_file():
        return None
    recs = json.loads(f.read_text(encoding="utf-8"))
    out = {"runs": len(recs), "tokens_in": 0, "tokens_out": 0}
    for r in recs:
        st = r.get("stats") or {}
        out["tokens_in"] += int(st.get("tokens_in", 0))
        out["tokens_out"] += int(st.get("tokens_out", 0))
    return out


class Agent:
    """A configured agent. Each ``ask`` runs one task in a fresh run directory.

    preset: ``tools``, ``sense``, ``omni`` (default) or a path to a preset YAML file.
    model: model name for the llm plugin (default: ``$OMNI_AGENT_MODEL``, then the preset's model).
    lang: ``en`` (default) or ``zh``; the language of every prompt and tool text the model sees.
    python / experts_python: interpreters for the tool and perception workers / the perception experts.
    overrides: ``{plugin_id: {key: value}}`` applied over the preset.
    plugins: ``{plugin_id: class or instance}`` added to or replacing the built-in plugins.
    """

    def __init__(self, preset: str | Path = "omni", model: str | None = None, lang: str | None = None, *,
                 provider: str | None = None, base_url: str | None = None, api_key: str | None = None,
                 api: str | None = None, python: str | None = None, experts_python: str | None = None,
                 max_steps: int | None = None, runs_dir: str | Path = "runs", overrides: dict | None = None,
                 plugins: dict | None = None):
        self.preset = preset
        self.lang = lang
        self.runs_dir = Path(runs_dir)
        self.plugins = plugins
        ov: dict[str, dict] = {}

        def put(pid: str, **kw):
            kw = {k: v for k, v in kw.items() if v is not None}
            if kw:
                ov.setdefault(pid, {}).update(kw)

        put("llm", model=model or os.environ.get("OMNI_AGENT_MODEL"), provider=provider, base_url=base_url,
            api_key=api_key, api=api)
        for pid in ("base_tools", "cards", "perceive"):
            put(pid, python=python)
        put("experts", python=experts_python)
        put("loop", max_steps=max_steps)
        for pid, kv in (overrides or {}).items():
            ov.setdefault(pid, {}).update(kv)
        self.overrides = ov

    def ask(self, question: str, files=(), run_dir: str | Path | None = None) -> Result:
        from .app import build as _build
        files = [files] if isinstance(files, (str, Path)) else list(files)
        missing = [str(f) for f in files if not Path(f).expanduser().exists()]
        if missing:
            raise FileNotFoundError(f"input not found: {', '.join(missing)}")
        label = Path(str(self.preset)).stem
        run_dir = Path(run_dir) if run_dir else new_run_dir(self.runs_dir, label)
        rel = stage_inputs(run_dir, files)
        k = _build(self.preset, run_dir, self.overrides, extra_plugins=self.plugins, lang=self.lang)
        meta = _meta(self.preset, k)
        try:
            r = k.get("loop").run_turn(question, rel)
        finally:
            k.shutdown()
        return _save_result(run_dir, meta, r)

    def conversation(self, files=(), run_dir: str | Path | None = None) -> Conversation:
        """Start a multi-turn conversation: one kernel and one run directory for several questions, so the model
        keeps the history, the opened files and the series handles. Use it as a context manager or call ``close``."""
        return Conversation(self, files, run_dir)


class Conversation:
    """Several questions on one kernel and one run directory (see ``Agent.conversation``).

    Each ``ask`` is one turn of the agent loop with the full history of the earlier turns. Files added with
    ``add`` (or passed to ``ask``) are copied into ``inputs/``; the next turn lists them, and Sense opens only
    the new ones. With the ``omni`` preset, Mind cross-checks the first turn only.
    """

    def __init__(self, agent: Agent, files=(), run_dir: str | Path | None = None):
        from .app import build as _build
        self.agent = agent
        self.run_dir = Path(run_dir) if run_dir else new_run_dir(agent.runs_dir, Path(str(agent.preset)).stem)
        self.files: list[str] = []
        self._pending: list[str] = []
        self.turns = 0
        self.add(files)
        self.kernel = _build(agent.preset, self.run_dir, agent.overrides, extra_plugins=agent.plugins, lang=agent.lang)
        self._meta = _meta(agent.preset, self.kernel)
        self._closed = False

    def add(self, files) -> list[str]:
        """Copy files or directories into ``inputs/``; returns the newly listed paths."""
        files = [files] if isinstance(files, (str, Path)) else list(files)
        missing = [str(f) for f in files if not Path(f).expanduser().exists()]
        if missing:
            raise FileNotFoundError(f"input not found: {', '.join(missing)}")
        listed = stage_inputs(self.run_dir, files)
        new = [f for f in listed if f not in self.files]
        self.files = listed
        self._pending += new
        return new

    def ask(self, question: str, files=()) -> Result:
        if self._closed:
            raise RuntimeError("the conversation is closed")
        if files:
            self.add(files)
        new, self._pending = self._pending, []
        r = self.kernel.get("loop").run_turn(question, new)
        self.turns += 1
        res = _save_result(self.run_dir, {**self._meta, "turns": self.turns}, r)
        return res

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self.kernel.shutdown()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _meta(preset, k) -> dict:
    return {"preset": str(preset), "lang": k.meta.get("lang"), "model": k.configs.get("llm", {}).get("model"),
            "plugins": list(k.plugins)}


def _save_result(run_dir: Path, meta: dict, r) -> Result:
    stats = dict(r.stats)
    children = _children_stats(run_dir)
    if children:
        stats["children"] = children
    f = run_dir / "result.json"
    saved = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    f.write_text(json.dumps({**saved, **meta, "stats": stats}, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return Result(answer=r.answer, status=r.status, stats=stats, run_dir=run_dir, error=r.error)

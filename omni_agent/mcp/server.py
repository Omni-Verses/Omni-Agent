"""MCP server (stdio) exposing the Sense layer to other agents (Claude Code, Codex, Cursor, ...).

Tools:
  sense_open        format card + perception card + overview images for a file or directory
  series_* / sense_verify_*   the series engine (numeric tables, signals, verification of time base and layout)
  perceive / look / listen / transcribe       the perception adapter
  audio_events / diarize / ocr / track        the perception experts (need the experts environment)
  omni_ask          run a whole Omni-Agent on a question and files (needs a model API key)

File arguments are absolute paths (relative paths are resolved against the server's working directory).
Images are returned as MCP image content.
"""
from __future__ import annotations

import functools
import inspect
import itertools
import operator
import os
import threading
import time
from pathlib import Path
from typing import Annotated, Any, Optional

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from .. import Agent, __version__
from ..base.llm import LLMPlugin
from ..base.tools import ToolsPlugin
from ..i18n import check_lang
from ..kernel.kernel import Kernel
from ..sense.cards import run_cards
from ..sense.engine import SeriesEnginePlugin
from ..sense.experts import ExpertsPlugin
from ..sense.perceive import PerceivePlugin
from ..types import ToolCall

INSTRUCTIONS = (
    "Omni-Agent Sense tools. Start with sense_open on a file or directory: it returns a structure card and overview "
    "images. Then use look (time, range, region, slice, view), listen / transcribe (audio), the series_* tools "
    "(numeric data) and the experts (audio_events, diarize, ocr, track). Pass absolute file paths. Expert outputs "
    "can be wrong; check them against the data.")
PATH_DESC = "absolute path to the file (for a DICOM series, the directory)"
KEY_ENVS = ("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY", "OPENROUTER_API_KEY")
PY_TYPES = {"string": str, "number": float, "integer": int, "boolean": bool, "object": dict}
MAX_IMAGES = 8


def default_workdir() -> Path:
    base = os.environ.get("OMNI_AGENT_MCP_DIR")
    if base:
        return Path(base)
    cache = Path(os.environ.get("OMNI_AGENT_CACHE") or Path.home() / ".cache" / "omni-agent")
    return cache / "mcp" / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"


def _py_type(schema: dict) -> Any:
    t = schema.get("type")
    if isinstance(t, list):
        return functools.reduce(operator.or_, [_py_type({**schema, "type": x}) for x in t])
    if t == "array":
        return list[_py_type(schema["items"])] if schema.get("items") else list
    return PY_TYPES.get(t, Any)


def _signature(params: dict) -> inspect.Signature:
    req = set(params.get("required", []))
    out = []
    for name, ps in params.get("properties", {}).items():
        typ = _py_type(ps)
        ann = Annotated[typ, Field(description=ps["description"])] if ps.get("description") else typ
        if name in req:
            out.append(inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, annotation=ann))
        else:
            out.append(inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, annotation=Optional[ann], default=None))  # noqa: UP045
    return inspect.Signature(out)


class SenseHost:
    """A long-lived kernel with the Sense tools, rooted at ``workdir``."""

    def __init__(self, workdir: str | Path | None = None, lang: str | None = None, python: str | None = None,
                 experts_python: str | None = None, model: str | None = None):
        self.workdir = Path(workdir or default_workdir()).resolve()
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.lang = check_lang(lang)
        self.python = python
        self.experts_python = experts_python
        self.model = model or os.environ.get("OMNI_AGENT_MODEL") or "gpt-5.5"
        common = {"run_dir": str(self.workdir), "lang": self.lang}
        k = Kernel()
        k.use(ToolsPlugin, {**common, "parallel": 10})
        if any(os.environ.get(e) for e in KEY_ENVS):
            k.use(LLMPlugin, {**common, "model": self.model})
        k.use(SeriesEnginePlugin, common)
        k.use(PerceivePlugin, {**common, "auto": False, "python": python})
        k.use(ExpertsPlugin, {**common, "python": experts_python})
        k.start()
        self.kernel = k
        self.registry = k.get("tools")
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _abs(self, args: dict) -> dict:
        if "path" in args:
            args = {**args, "path": str(Path(args["path"]).expanduser().resolve())}
        return args

    def _content(self, text: str, images: list[str]) -> list:
        imgs = [self.workdir / i for i in images if (self.workdir / i).is_file()][:MAX_IMAGES]
        if "work/" in text:
            text += f"\n[relative paths are under {self.workdir}]"
        return [text, *[Image(path=str(p)) for p in imgs]]

    def call(self, name: str, args: dict) -> list:
        with self._lock:
            step = next(self._ids)
        res, _ = self.registry.run_one(ToolCall(f"mcp{step}", name, self._abs(args)), step)
        if not res.ok:
            raise ToolError(res.error or "tool failed")
        images = list((res.data or {}).get("attach_images", [])) if isinstance(res.data, dict) else []
        return self._content(res.summary, images)

    def sense_open(self, path: str) -> list:
        p = Path(path).expanduser().resolve()
        if not p.exists():
            raise ToolError(f"File not found: {path}")
        perceive = self.kernel.plugins["perceive"]
        cards = run_cards(self.python or perceive.python, p, lang=self.lang)
        texts, images = perceive.perceive_all(p)
        return self._content("\n\n".join([cards, *texts]), images)

    def omni_ask(self, question: str, paths: list[str], preset: str = "sense") -> str:
        if not any(os.environ.get(e) for e in KEY_ENVS):
            raise ToolError("omni_ask needs a model API key (OPENAI_API_KEY)")
        agent = Agent(preset, model=self.model, lang=self.lang, python=self.python, experts_python=self.experts_python,
                      runs_dir=self.workdir / "runs")
        r = agent.ask(question, [str(Path(x).expanduser().resolve()) for x in paths])
        st = r.stats
        return (f"{r.answer}\n\n[status {r.status}; run dir {r.run_dir}; steps {st.get('steps')}; "
                f"tokens in {st.get('tokens_in')} out {st.get('tokens_out')}]" + (f"\nerror: {r.error}" if r.error else ""))


def _wrap(host: SenseHost, name: str, params: dict):
    def fn(**kw):
        return host.call(name, {k: v for k, v in kw.items() if v is not None})
    fn.__name__ = name
    fn.__signature__ = _signature(params)
    return fn


def create_server(host: SenseHost) -> MCPServer:
    server = MCPServer(name="omni-agent-sense", version=__version__, instructions=INSTRUCTIONS)

    def sense_open(path: Annotated[str, Field(description="absolute path to a file or a directory")]) -> list:
        return host.sense_open(path)

    def omni_ask(question: Annotated[str, Field(description="the question")],
                 paths: Annotated[list[str], Field(description="absolute paths of the input files or directories")],
                 preset: Annotated[str, Field(description="tools | sense | omni")] = "sense") -> str:
        return host.omni_ask(question, paths, preset)

    server.add_tool(sense_open, name="sense_open", structured_output=False,
                    description="Open a file or directory with Sense: returns the format card (structure, metadata, "
                                "statistics) and, for video, audio, 3D, volume, image and PDF files, a perception card "
                                "with overview images.")
    for tool in host.registry.visible():
        params = {**tool.params, "properties": dict(tool.params.get("properties", {}))}
        if "path" in params["properties"]:
            params["properties"]["path"] = {**params["properties"]["path"], "description": PATH_DESC}
        server.add_tool(_wrap(host, tool.name, params), name=tool.name, description=tool.description,
                        structured_output=False)
    server.add_tool(omni_ask, name="omni_ask", structured_output=False,
                    description="Run a complete Omni-Agent (preset tools, sense or omni) on a question about the given "
                                "files and return its answer. Slow and uses model tokens (omni runs three agents).")
    return server


def serve(workdir: str | Path | None = None, lang: str | None = None, python: str | None = None,
          experts_python: str | None = None, model: str | None = None) -> None:
    host = SenseHost(workdir, lang, python, experts_python, model)
    create_server(host).run("stdio")

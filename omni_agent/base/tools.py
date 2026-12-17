"""Tool registry: registration, schemas for the model, and execution.

Execution order for one call: ``tool.before`` hook (may rewrite or block) -> run with a timeout ->
``tool.after`` hook (may rewrite the result).

- A tool function has the signature ``fn(args: dict, ctx: ToolContext) -> ToolResult | str | dict``;
  ``str`` and ``dict`` are wrapped into a successful ``ToolResult``.
- Exceptions never propagate: they become ``ok=False`` results that the model sees.
- Several calls in one step run in parallel; results keep the requested order.
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import Block, ToolCall, ToolResult

T = Text({
    "en": {
        "blocked": "Call blocked: {reason}",
        "no_tool": "No tool named {name!r}. Available tools: {names}",
        "bad_json": "The arguments are not a valid JSON object; please regenerate them. Received: {raw}",
        "timeout": "Tool {name} did not finish within {t:g} s and this call was abandoned. "
                   "Retry on a smaller data range, or use a different method.",
    },
    "zh": {
        "blocked": "调用被拦下：{reason}",
        "no_tool": "没有名为 {name!r} 的工具。可用的工具：{names}",
        "bad_json": "参数不是合法的 JSON 对象，请重新生成。收到的是：{raw}",
        "timeout": "工具 {name} 超过 {t:g} 秒未完成，已放弃本次调用。可以缩小数据范围后重试，或换一种方法。",
    },
})


class ToolError(Exception):
    """An error meant for the model (bad arguments, missing file, ...). Say how to fix it."""


@dataclass
class ToolContext:
    run_dir: Path
    step: int
    call_id: str
    services: Any = None
    lang: str = "en"


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: dict
    fn: Callable[[dict, ToolContext], Any]
    kind: str = "base"
    timeout_s: float = 60

    def schema(self) -> dict:
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": self.params}}


def _normalize(call_id: str, out: Any) -> ToolResult:
    if isinstance(out, ToolResult):
        return out
    if isinstance(out, str):
        return ToolResult(call_id=call_id, ok=True, summary=out)
    return ToolResult(call_id=call_id, ok=True, summary=json.dumps(out, ensure_ascii=False, default=str), data=out)


class ToolRegistry:
    def __init__(self, run_dir: Path, parallel: int = 10, hooks=None, services=None, lang: str = "en"):
        self.run_dir = Path(run_dir)
        self.parallel = parallel
        self.hooks = hooks
        self.services = services
        self.lang = lang
        self.tools: dict[str, Tool] = {}
        self.hidden: set[str] = set()

    def register(self, tool: Tool) -> None:
        if tool.name in self.tools:
            raise ValueError(f"duplicate tool name: {tool.name}")
        self.tools[tool.name] = tool

    def hide(self, name: str) -> None:
        self.hidden.add(name)

    def visible(self) -> list[Tool]:
        return [t for n, t in self.tools.items() if n not in self.hidden]

    def schemas(self) -> list[dict]:
        return [t.schema() for t in self.visible()]

    def run_one(self, call: ToolCall, step: int) -> tuple[ToolResult, int]:
        """Run one call; returns ``(result, ms)`` and never raises."""
        t0 = time.monotonic()
        if self.hooks:
            p = self.hooks.chain("tool.before", step=step, call=call)
            if isinstance(p, Block):
                return ToolResult(call.id, False, "", error=T(self.lang, "blocked", reason=p.reason)), 0
            call = p["call"]
        res = self._execute(call, step)
        if self.hooks:
            res = self.hooks.chain("tool.after", step=step, call=call, result=res)["result"]
        return res, int((time.monotonic() - t0) * 1000)

    def _execute(self, call: ToolCall, step: int) -> ToolResult:
        tool = self.tools.get(call.name)
        if tool is None or call.name in self.hidden:
            names = ", ".join(t.name for t in self.visible())
            return ToolResult(call.id, False, "", error=T(self.lang, "no_tool", name=call.name, names=names))
        if "_raw" in call.args:
            return ToolResult(call.id, False, "", error=T(self.lang, "bad_json", raw=str(call.args["_raw"])[:300]))
        ctx = ToolContext(run_dir=self.run_dir, step=step, call_id=call.id, services=self.services, lang=self.lang)
        pool = ThreadPoolExecutor(max_workers=1)
        fut = pool.submit(tool.fn, call.args, ctx)
        try:
            return _normalize(call.id, fut.result(timeout=tool.timeout_s))
        except FutureTimeout:
            return ToolResult(call.id, False, "", error=T(self.lang, "timeout", name=call.name, t=tool.timeout_s))
        except ToolError as e:
            return ToolResult(call.id, False, "", error=str(e))
        except Exception as e:  # noqa: BLE001
            return ToolResult(call.id, False, "", error=f"{type(e).__name__}: {e}")
        finally:
            pool.shutdown(wait=False)

    def run_parallel(self, calls: list[ToolCall], step: int) -> list[tuple[ToolResult, int]]:
        if len(calls) <= 1:
            return [self.run_one(c, step) for c in calls]
        with ThreadPoolExecutor(max_workers=min(self.parallel, len(calls))) as ex:
            return list(ex.map(lambda c: self.run_one(c, step), calls))


class ToolsPlugin(Plugin):
    """Provides the ``tools`` service."""
    name = "tools"
    options = {"parallel": (10, "maximum tool calls executed in parallel within one step")}

    def setup(self, ctx):
        c = self.settings(ctx)
        ctx.provide("tools", ToolRegistry(c["run_dir"], c["parallel"], hooks=ctx.kernel.hooks, services=ctx,
                                          lang=c.get("lang", "en")))

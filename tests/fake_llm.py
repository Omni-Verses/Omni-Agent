"""A scripted fake model and the plugins that install it in place of the real ``llm`` plugin.

Each script item is an ``LLMResponse``, an ``Exception`` (raised) or ``callable(messages, tools) -> LLMResponse``.
"""
from __future__ import annotations

from pathlib import Path

from omni_agent.kernel.kernel import Plugin
from omni_agent.types import LLMResponse, ToolCall, Usage


def say(text, **kw):
    return LLMResponse(text=text, usage=Usage(100, 50, 10), finish_reason="stop", **kw)


def call(*calls):
    """call(("c1", "run_python", {"code": "print(1)"}), ...)"""
    return LLMResponse(text="", tool_calls=tuple(ToolCall(i, n, a) for i, n, a in calls),
                       usage=Usage(100, 50, 10), finish_reason="tool_calls")


class FakeLLM:
    def __init__(self, script, model="fake-model"):
        self.script = list(script)
        self.seen = []
        self.model = model
        self.settings = {"model": model}

    def with_model(self, model):
        return self

    def complete(self, messages, tools=None):
        self.seen.append((messages, tools))
        if not self.script:
            raise AssertionError("script exhausted: the model was called once more than expected")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            item = item(messages, tools)
        return item, 5


class FakeLLMPlugin(Plugin):
    name = "llm"

    def __init__(self, fake: FakeLLM):
        self.fake = fake

    def setup(self, ctx):
        ctx.provide("llm", self.fake)


def routed(fakes: dict[str, FakeLLM]):
    """A plugin class that picks a fake by the suffix of the run directory: ``__rep1``, ``__judge``, or ``main``."""

    class RoutedFakePlugin(Plugin):
        name = "llm"

        def setup(self, ctx):
            name = Path(ctx.config["run_dir"]).name
            key = name.rsplit("__", 1)[1] if "__" in name else "main"
            ctx.provide("llm", fakes[key])

    return RoutedFakePlugin

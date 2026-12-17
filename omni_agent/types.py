"""Shared data structures.

All dataclasses are frozen; use ``dataclasses.replace`` to derive a modified copy. Lists are tuples so that
hook callbacks cannot mutate what they receive.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    args: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    """Uniform tool result.

    ``summary`` is the text shown to the model; ``data`` is structured output (``{"attach_images": [...]}``
    attaches images to the next message). When ``ok`` is False, ``error`` is returned to the model verbatim.
    """
    call_id: str
    ok: bool
    summary: str
    data: Any = None
    error: str | None = None
    spill: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> ToolResult:
        return cls(**d)


@dataclass(frozen=True)
class Usage:
    """Token usage of one model request. ``input`` includes ``cached``."""
    input: int = 0
    cached: int = 0
    output: int = 0


@dataclass(frozen=True)
class LLMResponse:
    text: str
    tool_calls: tuple[ToolCall, ...] = ()
    usage: Usage = Usage()
    finish_reason: str | None = None
    raw_id: str | None = None
    filtered: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> LLMResponse:
        return cls(**{**d,
                      "tool_calls": tuple(ToolCall(**c) for c in d.get("tool_calls", ())),
                      "usage": Usage(**d.get("usage", {}))})


EVENT_TYPES = frozenset({
    # part of the model history
    "user", "card", "assistant", "tool_result", "system_note", "compact",
    # bookkeeping only
    "tool_call", "tool_error", "llm_error", "retry", "hook", "hook_error",
    "subagent_spawn", "subagent_done", "budget_stop", "final",
})


@dataclass(frozen=True)
class Event:
    """One line of the append-only session log (``events.jsonl``)."""
    seq: int
    t: str
    agent: str
    type: str
    data: dict = field(default_factory=dict)
    step: int | None = None
    parent: str | None = None
    usage: Usage | None = None
    dur_ms: int | None = None

    def __post_init__(self):
        if self.type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {self.type!r}; see EVENT_TYPES")

    @classmethod
    def from_dict(cls, d: dict) -> Event:
        u = d.get("usage")
        return cls(**{**d, "usage": Usage(**u) if u else None})


@dataclass(frozen=True)
class Block:
    """Returned by an intercepting hook to block a call; ``reason`` is shown to the model."""
    reason: str


def to_dict(obj) -> dict:
    return asdict(obj)

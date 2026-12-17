"""Hook list and hook bus.

Two kinds of hooks:

- notify: callbacks can only observe. Fired with ``emit()``; a failing callback is traced and ignored.
- intercept: callbacks may replace the fields listed in ``mutable`` or, where allowed, block. Fired with
  ``chain()``; callbacks run in ascending ``order`` and each sees the result of the previous one.

An intercepting callback receives a read-only payload and returns ``None`` (no change), a dict with the
fields to replace, or ``Block(reason)``.
"""
from __future__ import annotations

import traceback
from collections.abc import Callable
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from ..types import Block


@dataclass(frozen=True)
class HookSpec:
    mode: str
    params: tuple[str, ...]
    mutable: tuple[str, ...] = ()
    can_block: bool = False
    where: str = ""


HOOKS: dict[str, HookSpec] = {
    "turn.start": HookSpec(
        "intercept", ("question", "files", "notes"), mutable=("files", "notes"),
        where="after the question and files arrive, before the first message is written; notes are appended to it"),
    "step.start": HookSpec(
        "notify", ("step", "stats"), where="at the start of every step"),
    "request.before": HookSpec(
        "intercept", ("step", "messages", "tools"), mutable=("messages", "tools"),
        where="before each model request: trim history, filter tools, attach content"),
    "request.after": HookSpec(
        "notify", ("step", "response", "ms"), where="after a successful model response"),
    "request.error": HookSpec(
        "intercept", ("step", "error", "attempt", "action", "wait_s"), mutable=("action", "wait_s"),
        where="after a failed model request; action is retry or abort"),
    "tool.before": HookSpec(
        "intercept", ("step", "call"), mutable=("call",), can_block=True,
        where="before each tool call: rewrite arguments or block"),
    "tool.progress": HookSpec(
        "notify", ("step", "call_id", "message"), where="while a long tool call is running"),
    "tool.after": HookSpec(
        "intercept", ("step", "call", "result"), mutable=("result",),
        where="after each tool call: truncate, spill, annotate"),
    "turn.end.before": HookSpec(
        "intercept", ("step", "answer", "continue_with"), mutable=("answer", "continue_with"),
        where="when the model gives a final answer; setting continue_with asks for more steps"),
    "turn.end": HookSpec(
        "notify", ("answer", "status", "stats"), where="when the turn ends"),
    "subagent.spawn": HookSpec(
        "notify", ("child_id", "task", "files"), where="when a sub-agent is spawned"),
    "subagent.done": HookSpec(
        "notify", ("child_id", "ok", "summary"), where="when a sub-agent finishes"),
}


@dataclass
class _Handler:
    fn: Callable
    order: int
    owner: str


class HookBus:
    def __init__(self, on_trace: Callable[[dict], None] | None = None):
        self._handlers: dict[str, list[_Handler]] = {h: [] for h in HOOKS}
        self.on_trace = on_trace

    def on(self, hook: str, fn: Callable, *, owner: str, order: int = 0) -> None:
        if hook not in HOOKS:
            raise KeyError(f"hook {hook!r} is not in the hook list (see kernel/hooks.py HOOKS)")
        hs = self._handlers[hook]
        hs.append(_Handler(fn, order, owner))
        hs.sort(key=lambda h: h.order)

    def off_owner(self, owner: str) -> None:
        for hs in self._handlers.values():
            hs[:] = [h for h in hs if h.owner != owner]

    def handlers(self, hook: str) -> list[tuple[str, int]]:
        return [(h.owner, h.order) for h in self._handlers[hook]]

    def _check_payload(self, hook: str, payload: dict) -> HookSpec:
        spec = HOOKS[hook]
        if set(payload) != set(spec.params):
            raise ValueError(f"hook {hook} expects parameters {spec.params}, got {tuple(payload)}")
        return spec

    def emit(self, hook: str, **payload) -> None:
        spec = self._check_payload(hook, payload)
        if spec.mode != "notify":
            raise TypeError(f"{hook} is an intercepting hook; use chain()")
        view = MappingProxyType(payload)
        for h in self._handlers[hook]:
            try:
                h.fn(view)
            except Exception as e:  # noqa: BLE001
                self._trace(hook=hook, owner=h.owner, kind="error", error=f"{type(e).__name__}: {e}",
                            tb=traceback.format_exc(limit=3))

    def chain(self, hook: str, **payload) -> dict[str, Any] | Block:
        """Run intercepting callbacks in order; return the final payload or the first ``Block``.

        A callback that raises is traced and treated as "no change".
        """
        spec = self._check_payload(hook, payload)
        if spec.mode != "intercept":
            raise TypeError(f"{hook} is a notify hook; use emit()")
        cur = dict(payload)
        for h in self._handlers[hook]:
            try:
                out = h.fn(MappingProxyType(cur))
            except Exception as e:  # noqa: BLE001
                self._trace(hook=hook, owner=h.owner, kind="error", error=f"{type(e).__name__}: {e}",
                            tb=traceback.format_exc(limit=3))
                continue
            if out is None:
                continue
            if isinstance(out, Block):
                if not spec.can_block:
                    raise TypeError(f"plugin {h.owner} returned Block from {hook}, which cannot block")
                self._trace(hook=hook, owner=h.owner, kind="block", reason=out.reason)
                return out
            if not isinstance(out, dict):
                raise TypeError(f"plugin {h.owner} returned {type(out).__name__} from {hook}; "
                                "expected None, dict or Block")
            bad = set(out) - set(spec.mutable)
            if bad:
                raise PermissionError(f"plugin {h.owner} tried to modify {sorted(bad)} in {hook}; "
                                      f"mutable fields are {spec.mutable}")
            self._trace(hook=hook, owner=h.owner, kind="modify", fields=sorted(out))
            cur = {**cur, **out}
        return cur

    def _trace(self, **rec) -> None:
        if self.on_trace:
            self.on_trace(rec)

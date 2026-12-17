"""Kernel: plugin lifecycle, service registry and hook bus.

The kernel knows nothing about models or modalities; every feature is a plugin. Plugins never import each
other. They interact through services (``ctx.provide`` / ``ctx.get``) and hooks (``ctx.on``).

    k = Kernel()
    k.use(SessionPlugin, {"run_dir": "runs/x"})
    k.use(LoopPlugin, {"max_steps": 40})
    k.start()                      # setup in dependency order
    k.get("loop").run_turn(...)
    k.remove("spill")              # revoke a plugin's services and hooks
"""
from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType
from typing import Any

from .hooks import HookBus

RESERVED_KEYS = ("run_dir", "lang")


class Plugin:
    """Base class. Subclasses set ``name``, ``requires`` and ``options`` and implement ``setup()``.

    ``options`` maps each config key to ``(default, help)``; ``settings(ctx)`` fills in defaults and rejects
    unknown keys so that typos in presets fail loudly.
    """
    name: str = ""
    requires: tuple[str, ...] = ()
    options: dict[str, tuple[Any, str]] = {}

    def setup(self, ctx: Context) -> None:
        raise NotImplementedError

    def dispose(self) -> None:
        pass

    def settings(self, ctx: Context) -> dict:
        unknown = set(ctx.config) - set(self.options) - set(RESERVED_KEYS)
        if unknown:
            raise KeyError(f"plugin {self.name!r} got unknown config keys {sorted(unknown)}; "
                           f"known keys: {sorted(self.options)}")
        out = {k: v[0] for k, v in self.options.items()}
        out.update(ctx.config)
        return out


class Context:
    """Handle passed to a plugin. Services and hooks registered through it are owned by that plugin."""

    def __init__(self, kernel: Kernel, owner: str, config: dict):
        self.kernel = kernel
        self.owner = owner
        self.config = MappingProxyType(dict(config))

    def provide(self, name: str, obj: Any) -> None:
        self.kernel._provide(name, obj, self.owner)

    def get(self, name: str) -> Any:
        return self.kernel.get(name)

    def has(self, name: str) -> bool:
        return self.kernel.has(name)

    def on(self, hook: str, fn: Callable, order: int = 0) -> None:
        self.kernel.hooks.on(hook, fn, owner=self.owner, order=order)

    def emit(self, hook: str, **payload) -> None:
        self.kernel.hooks.emit(hook, **payload)

    def chain(self, hook: str, **payload):
        return self.kernel.hooks.chain(hook, **payload)


class Kernel:
    def __init__(self):
        self.hooks = HookBus()
        self._pending: list[tuple[Plugin, dict]] = []
        self.plugins: dict[str, Plugin] = {}
        self.configs: dict[str, dict] = {}
        self._services: dict[str, tuple[Any, str]] = {}
        self.meta: dict[str, Any] = {}
        self.started = False

    def use(self, plugin: type[Plugin] | Plugin, config: dict | None = None) -> None:
        p = plugin() if isinstance(plugin, type) else plugin
        if not p.name:
            raise ValueError(f"{type(p).__name__} has no name")
        if p.name in self.plugins or any(q.name == p.name for q, _ in self._pending):
            raise ValueError(f"duplicate plugin name: {p.name}")
        self._pending.append((p, config or {}))
        self.configs[p.name] = dict(config or {})
        if self.started:
            self._setup_all()

    def start(self) -> None:
        self._setup_all()
        self.started = True

    def _setup_all(self) -> None:
        for p, cfg in self._toposort():
            p.setup(Context(self, p.name, cfg))
            self.plugins[p.name] = p
        self._pending.clear()

    def _toposort(self) -> list[tuple[Plugin, dict]]:
        """Order pending plugins so that requirements are set up first; ties keep ``use()`` order."""
        pending = {p.name: (p, c) for p, c in self._pending}
        known = set(self.plugins) | set(pending)
        for p, _ in self._pending:
            missing = [r for r in p.requires if r not in known]
            if missing:
                raise LookupError(f"plugin {p.name} requires {missing}, which are not installed")
        order, done, visiting = [], set(self.plugins), set()

        def visit(name: str, path: list[str]):
            if name in done:
                return
            if name in visiting:
                raise RuntimeError("plugin dependency cycle: " + " -> ".join(path + [name]))
            visiting.add(name)
            p, c = pending[name]
            for r in p.requires:
                visit(r, path + [name])
            visiting.discard(name)
            done.add(name)
            order.append((p, c))

        for p, _ in self._pending:
            visit(p.name, [])
        return order

    def remove(self, name: str) -> None:
        """Dispose a plugin and revoke its services and hooks; refuses if another plugin requires it."""
        if name not in self.plugins:
            raise LookupError(f"no installed plugin {name}")
        users = [p.name for p in self.plugins.values() if name in p.requires]
        if users:
            raise RuntimeError(f"cannot remove {name}: plugins {users} depend on it")
        self.plugins.pop(name).dispose()
        self.configs.pop(name, None)
        self._services = {k: v for k, v in self._services.items() if v[1] != name}
        self.hooks.off_owner(name)

    def shutdown(self) -> None:
        """Dispose all plugins in reverse setup order; errors are ignored."""
        for name in reversed(list(self.plugins)):
            try:
                self.plugins[name].dispose()
            except Exception:  # noqa: BLE001
                pass
        self.plugins.clear()
        self._services.clear()

    def _provide(self, name: str, obj: Any, owner: str) -> None:
        if name in self._services:
            raise ValueError(f"service {name} is already provided by plugin {self._services[name][1]}; "
                             f"{owner} cannot provide it again")
        self._services[name] = (obj, owner)

    def get(self, name: str) -> Any:
        if name not in self._services:
            raise LookupError(f"no service named {name!r}; available: {sorted(self._services)}")
        return self._services[name][0]

    def has(self, name: str) -> bool:
        return name in self._services

    def services(self) -> dict[str, str]:
        return {k: v[1] for k, v in self._services.items()}

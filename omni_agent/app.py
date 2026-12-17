"""Assemble a kernel from a preset.

A preset is a YAML file with an optional ``extends`` (another preset), an optional ``remove`` (plugin ids to drop
from the parent), an optional top-level ``lang`` and a list of ``plugins`` ({id, config, class}). A plugin entry
whose id already exists in the parent replaces the parent's entry (config included) and moves to the end of the
list. ``class`` ("package.module:ClassName") loads a plugin that is not built in.
"""
from __future__ import annotations

import importlib
from pathlib import Path

import yaml

from .base.base_tools import BaseToolsPlugin
from .base.image_window import ImageWindowPlugin
from .base.llm import LLMPlugin
from .base.loop import LoopPlugin
from .base.retry import RetryPlugin
from .base.sandbox import SandboxPlugin
from .base.session import SessionPlugin
from .base.spill import SpillPlugin
from .base.tools import ToolsPlugin
from .i18n import check_lang
from .kernel.kernel import Kernel
from .mind.crosscheck import CrosscheckPlugin
from .sense.cards import CardsPlugin
from .sense.engine import SeriesEnginePlugin
from .sense.experts import ExpertsPlugin
from .sense.perceive import PerceivePlugin

PKG_ROOT = Path(__file__).resolve().parent
PRESETS_DIR = PKG_ROOT / "presets"

PLUGINS = {
    "session": SessionPlugin,
    "llm": LLMPlugin,
    "tools": ToolsPlugin,
    "base_tools": BaseToolsPlugin,
    "retry": RetryPlugin,
    "spill": SpillPlugin,
    "sandbox": SandboxPlugin,
    "image_window": ImageWindowPlugin,
    "loop": LoopPlugin,
    "cards": CardsPlugin,
    "engine": SeriesEnginePlugin,
    "perceive": PerceivePlugin,
    "experts": ExpertsPlugin,
    "mind": CrosscheckPlugin,
}


def preset_path(name_or_path: str | Path) -> Path:
    p = Path(name_or_path)
    if p.suffix in (".yaml", ".yml"):
        return p
    q = PRESETS_DIR / f"{name_or_path}.yaml"
    if not q.is_file():
        raise FileNotFoundError(f"no preset named {str(name_or_path)!r}; available: {list_presets()}")
    return q


def list_presets() -> list[str]:
    return sorted(p.stem for p in PRESETS_DIR.glob("*.yaml"))


def load_preset(name_or_path: str | Path) -> dict:
    """Resolve ``extends`` and ``remove``; returns ``{"lang": str | None, "plugins": [{"id", "config"}]}``."""
    p = preset_path(name_or_path)
    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if cfg.get("extends"):
        parent = Path(cfg["extends"])
        if parent.suffix in (".yaml", ".yml") and not parent.is_absolute():
            parent = p.parent / parent
        base = load_preset(parent if parent.suffix else cfg["extends"])
    else:
        base = {"lang": None, "plugins": []}
    removed = set(cfg.get("remove", []))
    items = [it for it in base["plugins"] if it["id"] not in removed]
    for it in cfg.get("plugins", []):
        it = {"id": it["id"], "config": dict(it.get("config") or {}), **({"class": it["class"]} if it.get("class") else {})}
        items = [x for x in items if x["id"] != it["id"]] + [it]
    return {"lang": cfg.get("lang", base["lang"]), "plugins": items}


def import_plugin(spec: str):
    """``"package.module:ClassName"`` -> the class."""
    mod, _, name = spec.partition(":")
    if not name:
        raise ValueError(f"plugin class must look like package.module:ClassName, got {spec!r}")
    return getattr(importlib.import_module(mod), name)


def build(preset: str | Path, run_dir: str | Path, overrides: dict | None = None,
          extra_plugins: dict | None = None, lang: str | None = None) -> Kernel:
    """Build and start a kernel.

    overrides: ``{plugin_id: {key: value}}`` merged over the preset's config of that plugin (plugins that are not
    in the preset are ignored). extra_plugins: ``{plugin_id: class or instance}`` added to or replacing ``PLUGINS``
    (used by tests to plug in a fake model). lang: ``en`` or ``zh``; defaults to the preset's ``lang``, then ``en``.
    """
    spec = load_preset(preset)
    lang = check_lang(lang or spec["lang"])
    table = {**PLUGINS, **{it["id"]: import_plugin(it["class"]) for it in spec["plugins"] if it.get("class")},
             **(extra_plugins or {})}
    run_dir = Path(run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    k = Kernel()
    k.meta = {"preset": str(preset), "lang": lang, "extra_plugins": extra_plugins}
    for it in spec["plugins"]:
        if it["id"] not in table:
            raise KeyError(f"preset plugin {it['id']!r} does not exist; available: {sorted(table)}")
        conf = {**it["config"], **(overrides or {}).get(it["id"], {}), "run_dir": str(run_dir), "lang": lang}
        k.use(table[it["id"]], conf)
    k.start()
    return k

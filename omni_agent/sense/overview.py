"""Open files with Sense without a model: the format card plus the perception card and overview images.

Used by ``omni-agent open`` and by the MCP tool ``sense_open``.
"""
from __future__ import annotations

from pathlib import Path

from ..base.tools import ToolsPlugin
from ..i18n import check_lang
from ..kernel.kernel import Kernel
from .cards import run_cards
from .perceive import PerceivePlugin


def overview(perceive: PerceivePlugin, path: str | Path, python: str | None = None, lang: str = "en",
             detail: bool = False) -> tuple[str, list[str]]:
    """Cards and perception of ``path`` (file or directory). Returns the text and the overview images, with paths
    relative to the plugin's run directory."""
    p = Path(path).expanduser().resolve()
    cards = run_cards(python or perceive.python, p, detail=detail, lang=lang)
    texts, images = perceive.perceive_all(p)
    return "\n\n".join([cards, *texts]), images


class Opener:
    """A small kernel with only the perception adapter, rooted at ``out_dir`` (views go to ``out_dir/work/views``)."""

    def __init__(self, out_dir: str | Path, lang: str | None = None, python: str | None = None):
        self.out_dir = Path(out_dir).resolve()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.lang = check_lang(lang)
        self.python = python
        common = {"run_dir": str(self.out_dir), "lang": self.lang}
        k = Kernel()
        k.use(ToolsPlugin, {**common, "parallel": 1})
        k.use(PerceivePlugin, {**common, "auto": False, "python": python})
        k.start()
        self.kernel = k

    def open(self, path: str | Path, detail: bool = False) -> tuple[str, list[Path]]:
        p = Path(path).expanduser()
        if not p.exists():
            raise FileNotFoundError(f"input not found: {path}")
        text, images = overview(self.kernel.plugins["perceive"], p, self.python, self.lang, detail)
        return text, [self.out_dir / i for i in images if (self.out_dir / i).is_file()]

    def close(self) -> None:
        self.kernel.shutdown()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

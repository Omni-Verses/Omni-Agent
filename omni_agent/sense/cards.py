"""Structure cards plugin: at the start of a turn, dump the structure and metadata of every input file
(``cards_worker.py``, run with the tool interpreter) and append the cards to the first message."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin

WORKER = Path(__file__).resolve().parent / "cards_worker.py"

T = Text({
    "en": {
        "note": "[Data cards] The following was read by a program from the file contents (magic numbers, container "
                "structure) and contains only the structure and metadata actually present in the files; information not "
                "listed is not declared in the files.\n",
        "failed": "(card generation failed: {err})",
        "timeout": "(card generation timed out)",
    },
    "zh": {
        "note": "【数据卡片】以下由程序按文件内容（魔数、容器结构）读出，只含文件里实际存在的结构与元数据；没有列出的信息即文件未声明。\n",
        "failed": "（卡片生成失败：{err}）",
        "timeout": "（卡片生成超时）",
    },
})


def run_cards(python: str, path: Path, detail: bool = False, timeout: int = 90, lang: str = "en") -> str:
    cmd = [python, "-I", str(WORKER), str(path), "--lang", lang] + (["--detail"] if detail else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() or T(lang, "failed", err=r.stderr.strip()[-300:])
    except subprocess.TimeoutExpired:
        return T(lang, "timeout")


class CardsPlugin(Plugin):
    name = "cards"
    options = {
        "python": (None, "interpreter that runs the card worker (default: the interpreter running omni-agent)"),
        "timeout_s": (90, "time limit for generating all cards"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.run_dir = Path(c["run_dir"])
        self.python = c["python"] or sys.executable
        self.timeout = int(c["timeout_s"])
        ctx.on("turn.start", self._inject, order=10)

    def _inject(self, p):
        inputs = self.run_dir / "inputs"
        if not inputs.is_dir() or not any(f.is_file() for f in inputs.rglob("*")):
            return None
        cards = run_cards(self.python, inputs, timeout=self.timeout, lang=self.lang)
        return {"notes": tuple(p["notes"]) + (T(self.lang, "note") + cards,)}

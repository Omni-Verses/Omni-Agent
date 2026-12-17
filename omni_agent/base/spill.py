"""Spill plugin: when a tool result is too long, show the model its head and tail and save the full text
under ``artifacts/``. Runs on ``tool.after`` so individual tools need not limit their output."""
import dataclasses
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin

T = Text({
    "en": {"short": "{head}\n\n... ({n} characters in total, middle omitted; the full text is in {rel} and can be "
                    "read by line with read_text) ...\n\n{tail}"},
    "zh": {"short": "{head}\n\n……（共 {n} 字符，中间已省略；全文在 {rel}，可以用 read_text 按行读取）……\n\n{tail}"},
})


class SpillPlugin(Plugin):
    name = "spill"
    options = {
        "max_chars": (8000, "results longer than this are spilled"),
        "head_chars": (6000, "characters kept from the start"),
        "tail_chars": (1500, "characters kept from the end"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.dir = Path(c["run_dir"]) / "artifacts"
        self.max_chars, self.head, self.tail = c["max_chars"], c["head_chars"], c["tail_chars"]
        ctx.on("tool.after", self.check, order=10)

    def check(self, p):
        r = p["result"]
        text = r.summary if r.ok else (r.error or "")
        if len(text) <= self.max_chars:
            return None
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.dir / f"{p['call'].id}.txt"
        path.write_text(text, encoding="utf-8")
        rel = f"artifacts/{path.name}"
        short = T(self.lang, "short", head=text[:self.head], n=len(text), rel=rel, tail=text[-self.tail:])
        new = dataclasses.replace(r, summary=short, spill=rel) if r.ok else dataclasses.replace(r, error=short, spill=rel)
        return {"result": new}

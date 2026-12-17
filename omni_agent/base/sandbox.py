"""Sandbox plugin: blocks tool calls that reach outside the run directory (on ``tool.before``).

1. Arguments named like paths (path, file, files) must resolve inside ``run_dir``.
2. ``run_python`` code must not mention the home directory or absolute local paths.

This is a guard against accidental access, not a security boundary.
"""
import re
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import Block

PATH_KEYS = ("path", "file", "files")
CODE_PATTERNS = [
    (r"(?<![\w.])~[/\\]", "home"),
    (r"expanduser|Path\.home|os\.environ.{0,8}HOME|getenv\(.HOME", "home_lookup"),
    (r"['\"](/Users/|/home/|/root/|/etc/|/private/|/var/|[A-Za-z]:\\\\)", "abs_path"),
]

T = Text({
    "en": {
        "path": "{path!r} is outside the run directory. Only files under inputs/, work/ and artifacts/ can be accessed.",
        "code": "The code contains {what}; locations outside the run directory may not be accessed. "
                "Use ../inputs/<file name> for the question's files.",
        "home": "a home-directory path ~/",
        "home_lookup": "a home-directory lookup",
        "abs_path": "an absolute local path",
    },
    "zh": {
        "path": "{path!r} 在运行目录之外。只能访问 inputs/、work/、artifacts/ 下的文件。",
        "code": "代码里出现了{what}，不允许访问运行目录以外的位置。题目文件请用 ../inputs/<文件名>。",
        "home": "家目录 ~/",
        "home_lookup": "读取家目录",
        "abs_path": "本机绝对路径",
    },
})


class SandboxPlugin(Plugin):
    name = "sandbox"
    options = {}

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.root = Path(c["run_dir"]).resolve()
        ctx.on("tool.before", self.check, order=0)

    def _inside(self, path: str) -> bool:
        p = (self.root / path).resolve()
        return p == self.root or self.root in p.parents

    def check(self, p):
        call = p["call"]
        for k in PATH_KEYS:
            v = call.args.get(k)
            for path in (v if isinstance(v, list) else [v]):
                if isinstance(path, str) and not self._inside(path):
                    return Block(T(self.lang, "path", path=path))
        code = call.args.get("code")
        if isinstance(code, str):
            for pat, what in CODE_PATTERNS:
                if re.search(pat, code):
                    return Block(T(self.lang, "code", what=T(self.lang, what)))
        return None

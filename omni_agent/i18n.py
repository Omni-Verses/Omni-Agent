"""Model-facing text tables.

Every string the model can see (tool descriptions, tool results, error messages, notes) lives in a
``Text`` table with an ``en`` and a ``zh`` entry. ``zh`` holds the exact text of the evaluated research
system; ``en`` is the default.
"""
from __future__ import annotations

LANGS = ("en", "zh")
DEFAULT_LANG = "en"


def check_lang(lang: str | None) -> str:
    lang = lang or DEFAULT_LANG
    if lang not in LANGS:
        raise ValueError(f"unsupported lang {lang!r}; choose one of {LANGS}")
    return lang


class Text:
    def __init__(self, table: dict[str, dict[str, str]]):
        missing = set(table["en"]) ^ set(table["zh"])
        if missing:
            raise KeyError(f"text keys present in only one language: {sorted(missing)}")
        self.table = table

    def __call__(self, lang: str, key: str, **kw) -> str:
        s = self.table.get(lang, self.table[DEFAULT_LANG])[key]
        return s.format(**kw) if kw else s

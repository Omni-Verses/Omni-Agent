"""Task specifications.

A task directory holds ``question.zh.md`` (the evaluated question), ``question.en.md`` (a machine translation,
not used for the paper's numbers), ``truth.json`` (scored items and metadata, in English), an optional
``labels.zh.json`` (the original Chinese answer labels of choice items) and ``inputs/`` (fetched separately).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

LANGS = ("zh", "en")
PARTS = ("synthetic", "real", "hard")
SPLITS = ("dev", "test")


@dataclass(frozen=True)
class Task:
    id: str
    dir: Path

    @property
    def inputs(self) -> Path:
        return self.dir / "inputs"

    def question(self, lang: str = "zh") -> str:
        if lang not in LANGS:
            raise ValueError(f"lang must be one of {LANGS}, got {lang!r}")
        return (self.dir / f"question.{lang}.md").read_text(encoding="utf-8")

    def truth(self, lang: str = "zh") -> dict:
        return load_truth(self.dir, lang)

    def input_files(self) -> list[Path]:
        return sorted(p for p in self.inputs.rglob("*") if p.is_file())


def load_truth(task_dir: str | Path, lang: str = "zh") -> dict:
    """Read ``truth.json``; with ``lang="zh"`` the answer labels of choice items are the original Chinese labels
    (``labels.zh.json``), so that questions, extraction and comparison match the evaluated version."""
    task_dir = Path(task_dir)
    truth = json.loads((task_dir / "truth.json").read_text(encoding="utf-8"))
    over = task_dir / "labels.zh.json"
    if lang == "zh" and over.is_file():
        labels = json.loads(over.read_text(encoding="utf-8"))
        for it in truth["items"]:
            if it["key"] in labels:
                it.update(labels[it["key"]])
    return truth


def tasks_root(bench_dir: str | Path) -> Path:
    root = Path(bench_dir) / "tasks"
    if not root.is_dir():
        raise FileNotFoundError(f"no tasks directory at {root}; pass --bench-dir or set OMNI_BENCH_DIR")
    return root


def list_tasks(bench_dir: str | Path, split: str | None = None, part: str | None = None,
               ids: list[str] | None = None) -> list[Task]:
    """Tasks under ``bench_dir/tasks``, filtered by split (``dev``/``test``/``all``), part and explicit ids."""
    root = tasks_root(bench_dir)
    out = []
    for d in sorted(p for p in root.iterdir() if (p / "truth.json").is_file()):
        if ids and d.name not in ids:
            continue
        if split not in (None, "all") or part:
            t = json.loads((d / "truth.json").read_text(encoding="utf-8"))
            if split not in (None, "all") and t.get("split") != split:
                continue
            if part and t.get("part") != part:
                continue
        out.append(Task(d.name, d))
    if ids:
        missing = sorted(set(ids) - {t.id for t in out})
        if missing and split in (None, "all") and not part:
            raise KeyError(f"unknown task ids: {missing}")
    return out

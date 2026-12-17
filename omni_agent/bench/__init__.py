"""OmniSense-Bench: tasks, input data, runners, scorer and report.

    omni-agent bench fetch                      # download and verify the input files
    omni-agent bench run --split test --preset omni --model gpt-5.5 --runs 3
    omni-agent bench score bench_runs/test_zh
    omni-agent bench report bench_runs/test_zh/items.csv

See docs/bench.md.
"""
from __future__ import annotations

import os
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def default_bench_dir() -> Path:
    """``$OMNI_BENCH_DIR``, else ``bench/`` of a source checkout, else ``./bench``."""
    env = os.environ.get("OMNI_BENCH_DIR")
    if env:
        return Path(env).expanduser()
    repo = PKG_ROOT.parent / "bench"
    if (repo / "tasks").is_dir():
        return repo
    return Path.cwd() / "bench"

import shutil
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "examples" / "data"


@pytest.fixture
def run_dir(tmp_path):
    d = tmp_path / "run"
    (d / "inputs").mkdir(parents=True)
    return d


def stage(run_dir: Path, *names: str) -> list[str]:
    for n in names:
        shutil.copy2(DATA / n, run_dir / "inputs" / n)
    return [f"inputs/{n}" for n in names]

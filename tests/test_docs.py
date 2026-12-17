import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_configuration_reference_is_current():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "gen_config_docs.py"), "--check"], cwd=ROOT)
    assert r.returncode == 0, "docs/configuration.md is out of date: run python scripts/gen_config_docs.py"

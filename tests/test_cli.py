import os
import subprocess
import sys

import pytest

from omni_agent.cli import main, parse_sets


def test_parse_sets():
    assert parse_sets(["mind.replicas=3", "loop.system_prompt=[system]", "llm.model=gpt-5.5"]) == {
        "mind": {"replicas": 3}, "loop": {"system_prompt": ["system"]}, "llm": {"model": "gpt-5.5"}}
    with pytest.raises(SystemExit):
        parse_sets(["replicas=3"])


def test_presets_command(capsys):
    assert main(["presets"]) == 0
    out = capsys.readouterr().out
    assert "omni" in out and "mind" in out


def test_run_rejects_unknown_set_plugin(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="not in preset"):
        main(["run", "q", "--preset", "tools", "--set", "mind.replicas=1"])


def test_doctor_never_prints_the_key(tmp_path):
    env = {**os.environ, "OPENAI_API_KEY": "dummy-key-should-not-appear"}
    r = subprocess.run([sys.executable, "-m", "omni_agent", "doctor"], capture_output=True, text=True, cwd=tmp_path, env=env,
                       timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "dummy-key-should-not-appear" not in r.stdout + r.stderr
    assert "[ok] OPENAI_API_KEY: set" in r.stdout

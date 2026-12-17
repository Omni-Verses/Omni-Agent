import json
import shlex
import sys

import pytest

from omni_agent.cli import main
from omni_agent.mcp import config as mc


@pytest.fixture(autouse=True)
def _no_experts_env(monkeypatch):
    monkeypatch.delenv("OMNI_AGENT_EXPERTS_PYTHON", raising=False)


def test_server_command_is_absolute():
    cmd = mc.server_command()
    assert cmd[-1] == "mcp"
    assert cmd[0].startswith("/") or cmd[0][1:3] == ":\\"


def test_json_and_cursor(monkeypatch):
    for client in ("json", "cursor"):
        d = json.loads(mc.render(client, experts_python="/opt/experts/bin/python"))
        e = d["mcpServers"]["omni-agent"]
        assert e["args"][-1] == "mcp"
        assert e["env"] == {"OMNI_AGENT_EXPERTS_PYTHON": "/opt/experts/bin/python", "OPENAI_API_KEY": mc.KEY_PLACEHOLDER}
    d = json.loads(mc.render("json", key=False))
    assert "env" not in d["mcpServers"]["omni-agent"]


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib needs Python 3.11")
def test_codex_toml():
    import tomllib
    d = tomllib.loads(mc.render("codex", name="omni", experts_python="C:\\envs\\experts\\python.exe"))
    s = d["mcp_servers"]["omni"]
    assert s["args"][-1] == "mcp"
    assert s["env"]["OMNI_AGENT_EXPERTS_PYTHON"] == "C:\\envs\\experts\\python.exe"


def test_claude_command_shape():
    out = mc.render("claude", experts_python="/opt/my experts/python")
    words = shlex.split(out)
    assert words[:6] == ["claude", "mcp", "add", "--scope", "user", "omni-agent"]
    assert words.index("--") > words.index("omni-agent")
    assert "OMNI_AGENT_EXPERTS_PYTHON=/opt/my experts/python" in words
    assert 'OPENAI_API_KEY="$OPENAI_API_KEY"' in out
    assert words[-1] == "mcp"


def test_no_secret_is_printed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-should-not-appear")
    for client in mc.CLIENTS:
        assert "sk-test-should-not-appear" not in mc.render(client)


def test_cli_prints_config(capsys):
    assert main(["mcp", "config", "json", "--no-key", "--name", "sense"]) == 0
    out, err = capsys.readouterr()
    assert "sense" in json.loads(out)["mcpServers"]
    assert "note:" in err


def test_unknown_client():
    with pytest.raises(ValueError):
        mc.render("vim")


def test_plain_mcp_still_serves(monkeypatch):
    server = pytest.importorskip("omni_agent.mcp.server")
    seen = {}
    monkeypatch.setattr(server, "serve", lambda **kw: seen.update(kw))
    assert main(["mcp", "--lang", "zh"]) == 0
    assert seen["lang"] == "zh"

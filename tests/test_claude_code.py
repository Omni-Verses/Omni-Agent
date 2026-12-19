"""Claude Code runner: command line, plugin configuration and cleanup, with a fake ``claude`` (no API call)."""
import json
import subprocess
from types import SimpleNamespace as NS

from omni_agent.bench import claude_code as cc
from omni_agent.bench.tasks import Task


def _task(tmp_path):
    d = tmp_path / "tasks" / "H01"
    (d / "inputs").mkdir(parents=True)
    (d / "inputs" / "a.csv").write_text("t,x\n0,1\n")
    (d / "question.zh.md").write_text("问题")
    return Task("H01", d)


def _fake_run(seen):
    def run(cmd, cwd, env, **kw):
        i = cmd.index("--mcp-config")
        seen.update(cmd=cmd, cwd=cwd, env=env, conf=json.loads(open(cmd[i + 1]).read()),
                    skill=(cwd / ".claude" / "skills" / "omni-sense" / "SKILL.md").is_file())
        out = [{"type": "system", "subtype": "init", "apiKeySource": "none"},
               {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "mcp__omni-agent__sense_open"}]}},
               {"type": "result", "result": "(1) 42", "usage": {"input_tokens": 10, "output_tokens": 5},
                "num_turns": 2, "total_cost_usd": 0.01, "modelUsage": {"claude-opus-5": {}}}]
        return NS(stdout="\n".join(json.dumps(e) for e in out), stderr="", returncode=0)
    return run


def test_baseline_has_no_mcp_servers(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(subprocess, "run", _fake_run(seen))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    m = cc.run_claude_task(_task(tmp_path), 1, tmp_path / "out", work_root=tmp_path / "w")
    assert m["status"] == "ok" and m["preset"] == "claude_code" and "mcp_tool_calls" not in m
    assert seen["conf"] == {"mcpServers": {}} and not seen["skill"]
    assert "mcp__omni-agent" not in seen["cmd"] and "ANTHROPIC_API_KEY" not in seen["env"]


def test_plugin_run_gets_server_and_skill(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(subprocess, "run", _fake_run(seen))
    env = tmp_path / "k.env"
    env.write_text("OPENAI_API_KEY=dummy-test-key\n")
    m = cc.run_claude_task(_task(tmp_path), 1, tmp_path / "out", model="claude-opus-5", work_root=tmp_path / "w",
                           plugin=True, plugin_env=str(env), experts_python="/opt/experts/bin/python")
    srv = seen["conf"]["mcpServers"]["omni-agent"]
    assert srv["args"][-2:] == ["--env", str(env.resolve())] and "--lang" in srv["args"]
    assert "--experts-python" in srv["args"] and "env" not in srv
    assert "dummy-test-key" not in json.dumps(seen["conf"]) and seen["skill"]
    allowed = seen["cmd"][seen["cmd"].index("--allowedTools") + 1: seen["cmd"].index("--disallowedTools")]
    assert "mcp__omni-agent" in allowed and "Skill" in allowed
    assert "mcp__omni-agent__omni_ask" in seen["cmd"]
    assert m["preset"] == "claude_code_plugin" and m["mcp_tool_calls"] == 1
    assert (tmp_path / "out" / "H01" / "claude_code_plugin_zh_claude-opus-5_r1" / "answer.md").read_text() == "(1) 42"
    assert not any((tmp_path / "w" / "H01").iterdir())

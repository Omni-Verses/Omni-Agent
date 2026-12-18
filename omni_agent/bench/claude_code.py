"""Claude Code in headless mode (``claude -p``): baseline A1 with its own tools only, and A1 + the Omni-Agent plugin.

Each run gets a fresh directory that holds only ``inputs/``; web tools and subagents are disabled and only
project-level settings are read, so the user's own CLAUDE.md, hooks and plugins are not used. ``python`` on PATH
is the interpreter given with ``--python``. The model actually used is recorded from the result's ``modelUsage``.
Needs the ``claude`` CLI.

With ``plugin=True`` (preset ``claude_code_plugin``) the run also gets what the Omni-Agent Claude Code plugin
provides: the ``omni-agent`` MCP server (started with this installation, ``--lang`` of the run) and the
``omni-sense`` skill. ``omni_ask`` is disallowed, so no other agent answers for Claude. listen and transcribe
need an OpenAI-compatible key: ``plugin_env`` is a .env file that the server loads itself, so the key is never
written into the run's configuration.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .. import __version__
from ..mcp.config import server_command
from .runner import run_tag
from .tasks import Task
from .texts import CLAUDE

SKILL = Path(__file__).resolve().parents[2] / "skills" / "omni-sense" / "SKILL.md"


def plugin_config(lang: str, mcp_dir: Path, python: str | None = None, experts_python: str | None = None,
                  plugin_env: str | None = None) -> dict:
    """mcpServers entry of the Omni-Agent server for one run (no secrets: the key stays in ``plugin_env``)."""
    cmd = server_command()
    args = cmd[1:] + ["--lang", lang, "--workdir", str(mcp_dir)]
    if python:
        args += ["--python", python]
    if experts_python or os.environ.get("OMNI_AGENT_EXPERTS_PYTHON"):
        args += ["--experts-python", experts_python or os.environ["OMNI_AGENT_EXPERTS_PYTHON"]]
    if plugin_env:
        args += ["--env", str(Path(plugin_env).expanduser().resolve())]
    return {"mcpServers": {"omni-agent": {"command": cmd[0], "args": args}}}


def run_claude_task(task: Task, i: int, out: Path, lang: str = "zh", model: str | None = None,
                    timeout_s: int = 1500, python: str | None = None, api_key: str | None = None,
                    work_root: Path | None = None, plugin: bool = False, plugin_env: str | None = None,
                    experts_python: str | None = None) -> dict:
    preset = "claude_code_plugin" if plugin else "claude_code"
    tag = run_tag(preset, lang, model or "default", i)
    wd = Path(work_root or Path(tempfile.gettempdir()) / "omni-bench-cc") / task.id / tag
    mcp_dir = wd.with_name(wd.name + "-mcp")
    shutil.rmtree(wd, ignore_errors=True)
    shutil.rmtree(mcp_dir, ignore_errors=True)
    shutil.copytree(task.inputs, wd / "inputs")
    conf = {"mcpServers": {}}
    allowed = ["Bash", "Read", "Glob", "Grep", "Write", "Edit"]
    disallowed = ["WebFetch", "WebSearch", "Agent"]
    if plugin:
        if not SKILL.is_file():
            raise FileNotFoundError(f"{SKILL} not found: claude_code_plugin runs from a checkout of the repository")
        conf = plugin_config(lang, mcp_dir, python, experts_python, plugin_env)
        (wd / ".claude" / "skills" / "omni-sense").mkdir(parents=True)
        shutil.copy(SKILL, wd / ".claude" / "skills" / "omni-sense" / "SKILL.md")
        allowed += ["Skill", "mcp__omni-agent"]
        disallowed += ["mcp__omni-agent__omni_ask"]
    mcp_json = wd.with_name(wd.name + "-mcp.json")
    mcp_json.write_text(json.dumps(conf), encoding="utf-8")
    prompt = task.question(lang) + "\n\n" + CLAUDE(lang, "hint")
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--allowedTools", *allowed, "--disallowedTools", *disallowed,
           "--strict-mcp-config", "--mcp-config", str(mcp_json), "--setting-sources", "project"]
    if model:
        cmd += ["--model", model]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    if python:
        env["PATH"] = str(Path(python).parent) + os.pathsep + os.environ.get("PATH", "")
    if api_key:
        env["ANTHROPIC_API_KEY"] = api_key
    t0 = time.time()
    status, err, ans, usage, turns, cost, used, key_src = "ok", None, "", {}, None, None, None, None
    lines = []
    try:
        p = subprocess.run(cmd, cwd=wd, env=env, capture_output=True, text=True, timeout=timeout_s)
        lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
        res = None
        for ln in lines:
            try:
                e = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "result":
                res = e
            elif e.get("type") == "system" and e.get("subtype") == "init":
                key_src = e.get("apiKeySource")
        if res is None:
            status, err = "infra_fail", (p.stderr or p.stdout)[-300:]
        else:
            ans = res.get("result") or ""
            usage = res.get("usage") or {}
            turns, cost = res.get("num_turns"), res.get("total_cost_usd")
            used = ",".join((res.get("modelUsage") or {}).keys()) or None
            if res.get("is_error"):
                status, err = "infra_fail", str(res.get("subtype"))
    except subprocess.TimeoutExpired:
        status, err = "budget_stop", f"timeout {timeout_s}s"
    dst = out / task.id / tag
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    (dst / "answer.md").write_text(ans, encoding="utf-8")
    (dst / "stream.jsonl").write_text("\n".join(lines), encoding="utf-8")
    n_tools = sum(1 for ln in lines if '"type":"tool_use"' in ln.replace(" ", ""))
    tin = (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0) + \
          (usage.get("cache_creation_input_tokens") or 0)
    meta = {"task": task.id, "preset": preset, "model": model or "default", "lang": lang, "run": i,
            "status": status, "error": err, "wall_s": round(time.time() - t0, 1), "tokens_in": tin,
            "tokens_out": usage.get("output_tokens"), "steps": turns, "tool_calls": n_tools, "cost_usd": cost,
            "model_used": used, "api_key_source": key_src, "omni_agent": __version__}
    (dst / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")
    mcp_calls = sum(1 for ln in lines if '"name":"mcp__omni-agent__' in ln.replace(" ", ""))
    if plugin:
        meta["mcp_tool_calls"] = mcp_calls
        (dst / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")
    shutil.rmtree(wd, ignore_errors=True)
    shutil.rmtree(mcp_dir, ignore_errors=True)
    mcp_json.unlink(missing_ok=True)
    proj = Path.home() / ".claude" / "projects" / ("-" + str(wd).strip("/").replace("/", "-").replace("_", "-"))
    if proj.is_dir() and not any(p.is_file() for p in proj.rglob("*")):
        shutil.rmtree(proj, ignore_errors=True)
    return meta

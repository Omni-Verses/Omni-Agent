"""Optional baseline A1: Claude Code in headless mode (``claude -p``) with its own tools and none of ours.

Each run gets a fresh directory that holds only ``inputs/``; web tools and subagents are disabled, no MCP
servers are loaded and only project-level settings are read (the work directory has none), so the user's own
CLAUDE.md, hooks and plugins are not used. ``python`` on PATH is the interpreter given with ``--python``.
The model actually used is recorded from the result's ``modelUsage``. Needs the ``claude`` CLI.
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
from .runner import run_tag
from .tasks import Task
from .texts import CLAUDE


def run_claude_task(task: Task, i: int, out: Path, lang: str = "zh", model: str | None = None,
                    timeout_s: int = 1500, python: str | None = None, api_key: str | None = None,
                    work_root: Path | None = None) -> dict:
    tag = run_tag("claude_code", lang, model or "default", i)
    wd = Path(work_root or Path(tempfile.gettempdir()) / "omni-bench-cc") / task.id / tag
    shutil.rmtree(wd, ignore_errors=True)
    shutil.copytree(task.inputs, wd / "inputs")
    (wd / "mcp.json").write_text('{"mcpServers": {}}')
    prompt = task.question(lang) + "\n\n" + CLAUDE(lang, "hint")
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--allowedTools", "Bash", "Read", "Glob", "Grep", "Write", "Edit",
           "--disallowedTools", "WebFetch", "WebSearch", "Agent",
           "--strict-mcp-config", "--mcp-config", str(wd / "mcp.json"), "--setting-sources", "project"]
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
    meta = {"task": task.id, "preset": "claude_code", "model": model or "default", "lang": lang, "run": i,
            "status": status, "error": err, "wall_s": round(time.time() - t0, 1), "tokens_in": tin,
            "tokens_out": usage.get("output_tokens"), "steps": turns, "tool_calls": n_tools, "cost_usd": cost,
            "model_used": used, "api_key_source": key_src, "omni_agent": __version__}
    (dst / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, default=str), encoding="utf-8")
    shutil.rmtree(wd, ignore_errors=True)
    proj = Path.home() / ".claude" / "projects" / ("-" + str(wd).strip("/").replace("/", "-").replace("_", "-"))
    if proj.is_dir() and not any(p.is_file() for p in proj.rglob("*")):
        shutil.rmtree(proj, ignore_errors=True)
    return meta

"""Ready-to-paste MCP client configuration for ``omni-agent mcp`` (``omni-agent mcp config CLIENT``).

Does not import the ``mcp`` package, so it works before the MCP extra is installed (and says so).
"""
from __future__ import annotations

import importlib.util
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

CLIENTS = ("claude", "codex", "cursor", "json")
KEY_PLACEHOLDER = "<your API key>"


def server_command() -> list[str]:
    """Absolute command that starts the MCP server with the current installation."""
    argv0 = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    if argv0 is not None and argv0.name.startswith("omni-agent") and argv0.exists():
        return [str(argv0.resolve()), "mcp"]
    found = shutil.which("omni-agent")
    if found:
        return [str(Path(found).resolve()), "mcp"]
    return [sys.executable, "-m", "omni_agent", "mcp"]


def server_env(experts_python: str | None = None, key: bool = True) -> dict[str, str]:
    env = {}
    ep = experts_python or os.environ.get("OMNI_AGENT_EXPERTS_PYTHON")
    if ep:
        env["OMNI_AGENT_EXPERTS_PYTHON"] = ep
    if key:
        env["OPENAI_API_KEY"] = KEY_PLACEHOLDER
    return env


def render(client: str, name: str = "omni-agent", experts_python: str | None = None, key: bool = True,
           scope: str = "user") -> str:
    if client not in CLIENTS:
        raise ValueError(f"unknown client {client!r}; choose one of {', '.join(CLIENTS)}")
    cmd = server_command()
    env = server_env(experts_python, key)
    if client == "claude":
        q = shlex.quote
        # the name goes before --env: the CLI reads every following word up to "--" as KEY=value pairs
        parts = ["claude", "mcp", "add", "--scope", q(scope), q(name)]
        for k, v in env.items():
            # the key is read from the shell when the command runs, so no secret is printed here
            parts += ["--env", 'OPENAI_API_KEY="$OPENAI_API_KEY"' if k == "OPENAI_API_KEY" else q(f"{k}={v}")]
        parts += ["--"] + [q(c) for c in cmd]
        return " ".join(parts)
    if client == "codex":
        lines = [f"[mcp_servers.{name}]", f"command = {json.dumps(cmd[0])}",
                 f"args = {json.dumps(cmd[1:])}"]
        if env:
            lines += ["", f"[mcp_servers.{name}.env]"] + [f"{k} = {json.dumps(v)}" for k, v in env.items()]
        return "\n".join(lines)
    entry: dict = {"command": cmd[0], "args": cmd[1:]}
    if env:
        entry["env"] = env
    return json.dumps({"mcpServers": {name: entry}}, indent=2)


HINTS = {
    "claude": "Run this command once in a shell (with OPENAI_API_KEY exported if you use listen, transcribe or "
              "omni_ask); --scope user makes the server available in every project. Or install the Claude Code "
              "plugin instead: see docs/coding-agents.md.",
    "codex": "Append this to ~/.codex/config.toml.",
    "cursor": "Put this in .cursor/mcp.json (one project) or ~/.cursor/mcp.json (all projects); merge it into "
              "an existing mcpServers object.",
    "json": "The mcpServers format used by most MCP clients; merge it into the client's configuration file.",
}


def notes(client: str, key: bool = True, experts_python: str | None = None) -> list[str]:
    out = [HINTS[client]]
    if key and client != "claude":
        out.append(f"Replace {KEY_PLACEHOLDER} with your key, or delete that line if you only use the Sense tools "
                   "(only listen, transcribe and omni_ask call a model).")
    if not (experts_python or os.environ.get("OMNI_AGENT_EXPERTS_PYTHON")):
        out.append("OMNI_AGENT_EXPERTS_PYTHON is not set, so the expert tools (audio_events, diarize, ocr, track) "
                   "will report that the experts environment is missing; see scripts/setup_experts.sh.")
    if importlib.util.find_spec("mcp") is None:
        out.append("The mcp package is not installed in this environment: pip install 'omni-agent-harness[mcp]'.")
    return out

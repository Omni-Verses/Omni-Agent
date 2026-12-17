# MCP server

`omni-agent mcp` serves the Sense tools over the Model Context Protocol (stdio), so other agents (Claude Code,
Codex, Cursor, ...) can open and inspect files of any modality.

```bash
pip install "omni-agent[mcp,perception]"
omni-agent mcp            # normally started by the client, not by hand
```

Options: `--workdir DIR` (views, plots and runs; default `$OMNI_AGENT_MCP_DIR` or
`~/.cache/omni-agent/mcp/<time>-<pid>`), `--lang en|zh`, `--python` (tool interpreter for the workers),
`--experts-python`, `--model` (for `omni_ask`, `listen`, `transcribe`). A `.env` in the server's working
directory is loaded.

## Tools

| tool | arguments | returns |
|---|---|---|
| `sense_open` | `path` (file or directory) | format card + perception card, overview images |
| `perceive`, `look` | `path`, look options (`at`, `range`, `region`, `index`, `axis`, `window`, `view`, `n`, `pages`) | card text and images |
| `listen`, `transcribe` | `path`, `start`, `end`, `question` / `language` | expert text (needs a model API key) |
| `series_open` ... `series_onsets` | `path` then `handle` | text; plots are written under the work directory |
| `sense_verify_timebase`, `sense_verify_layout` | `path` | check result |
| `audio_events`, `diarize`, `ocr`, `track` | `path`, options | expert text (needs the experts environment) |
| `omni_ask` | `question`, `paths`, `preset` (`tools`, `sense` (default), `omni`) | the answer of a complete Omni-Agent run, with its run directory |

Paths are absolute (relative paths are resolved against the server's working directory). Images are returned as
MCP image content. Errors (missing file, missing key, expert failure) are returned as tool errors with a message
the calling model can act on. `omni_ask` is slow and spends tokens. It uses `sense` by default; with `omni` it runs three agents and costs about three times as much.

## Claude Code

```bash
claude mcp add omni-agent -- omni-agent mcp
# with the experts environment and a key for listen/transcribe/omni_ask:
claude mcp add omni-agent \
  -e OMNI_AGENT_EXPERTS_PYTHON=/path/to/experts/bin/python \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -- omni-agent mcp
```

Use `--scope user` to make it available in every project. If `omni-agent` is not on the `PATH` of the client,
use the absolute path of the executable (`which omni-agent`).

## Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.omni-agent]
command = "omni-agent"
args = ["mcp"]

[mcp_servers.omni-agent.env]
OMNI_AGENT_EXPERTS_PYTHON = "/path/to/experts/bin/python"
OPENAI_API_KEY = "<your key>"
```

## Cursor

`.cursor/mcp.json` in a project, or `~/.cursor/mcp.json` for all projects:

```json
{
  "mcpServers": {
    "omni-agent": {
      "command": "omni-agent",
      "args": ["mcp"],
      "env": {"OMNI_AGENT_EXPERTS_PYTHON": "/path/to/experts/bin/python"}
    }
  }
}
```

## Other clients

Any MCP client that can start a stdio server works: the command is `omni-agent mcp` (or
`python -m omni_agent mcp`).

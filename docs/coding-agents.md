# Use Omni-Agent from a coding agent

Your coding agent (Claude Code, Codex, Cursor, ...) keeps its own loop and gains the Sense tools: `sense_open`
opens any file with a format card, a perception card and overview images; `look`, `listen` and `transcribe`
inspect parts of it; `series_*` computes on signals and tables; `audio_events`, `diarize`, `ocr` and `track`
run perception experts; `omni_ask` runs a complete Omni-Agent on a question. The tool reference is in
[mcp.md](mcp.md).

Every route has three steps: install the package, register the server, check it with one prompt.

## Step 1: install the package (all clients)

```bash
pipx install "omni-agent-harness[perception,mcp]"     # or: uv tool install "omni-agent-harness[perception,mcp]"
omni-agent doctor
```

The package is `omni-agent-harness`; the command is `omni-agent`. ffmpeg is needed for audio and video,
tesseract for `ocr`, and the experts environment for the four expert tools ([install.md](install.md)). Only
`listen`, `transcribe` and `omni_ask` call a model, so they need `OPENAI_API_KEY` (or another provider, see the
[user guide](guide.md#3-model-backend)); every other tool works without a key.

`omni-agent mcp config CLIENT` prints the configuration for step 2 with the absolute path of your
installation filled in, so it works even when the client does not see your shell's `PATH`:

```bash
omni-agent mcp config claude      # a `claude mcp add` command
omni-agent mcp config codex       # TOML for ~/.codex/config.toml
omni-agent mcp config cursor      # JSON for .cursor/mcp.json
omni-agent mcp config json        # the mcpServers JSON most other clients use
```

Options: `--experts-python PATH` (default: `$OMNI_AGENT_EXPERTS_PYTHON` if set), `--no-key` (leave out
`OPENAI_API_KEY`), `--name NAME`, `--scope user|project|local` (Claude Code). The key is never printed: the
Claude Code command reads it from your shell, and the other formats contain a placeholder to replace.

## Claude Code

**Route A: the plugin (recommended).** The plugin registers the server and adds the `omni-sense` skill, which
tells Claude Code when to use the tools: open non-text files with `sense_open` first, check the metadata that
changes the numbers (sampling rate, units, orientation, byte order), compute with `series_*`, and verify
expert outputs. In Claude Code:

```text
/plugin marketplace add Omni-Verses/Omni-Agent
/plugin install omni-agent@omni-verses
```

or from a shell: `claude plugin marketplace add Omni-Verses/Omni-Agent`, then
`claude plugin install omni-agent@omni-verses`. Restart Claude Code to load the server; `/mcp` lists it. The
server inherits the environment of Claude Code, so export `OPENAI_API_KEY` and `OMNI_AGENT_EXPERTS_PYTHON`
before starting it. If `omni-agent` is not on the `PATH` of Claude Code (for example when it was installed in a
conda environment), set `OMNI_AGENT_BIN` to the output of `which omni-agent`.

**Route B: the MCP server only.** Run the command printed by `omni-agent mcp config claude`, for example:

```bash
claude mcp add --scope user omni-agent --env OPENAI_API_KEY="$OPENAI_API_KEY" -- /path/to/bin/omni-agent mcp
claude mcp list                   # omni-agent: ... ✔ Connected
```

Route B has no skill, so mention the tools in your prompt or add the skill by hand
(`skills/omni-sense/` of the repository into `~/.claude/skills/`).

## Codex

1. Append the output of `omni-agent mcp config codex` to `~/.codex/config.toml` and replace the key
   placeholder (or remove that line).
2. Optional: add the skill. Codex reads skills from `~/.agents/skills` (all repositories) or `.agents/skills`
   inside a repository:

   ```bash
   mkdir -p ~/.agents/skills/omni-sense
   curl -L -o ~/.agents/skills/omni-sense/SKILL.md \
     https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/skills/omni-sense/SKILL.md
   ```

3. Start a new Codex session; the tools appear under the server name `omni-agent`.

## Cursor

Put the output of `omni-agent mcp config cursor` in `.cursor/mcp.json` (one project) or `~/.cursor/mcp.json`
(all projects), merging it into an existing `mcpServers` object, then enable the server in Cursor's MCP
settings.

## Other MCP clients

Any client that starts stdio servers works. Use `omni-agent mcp config json`, or configure the command by hand:
`/path/to/bin/omni-agent mcp` (or `python -m omni_agent mcp` with the interpreter of the installation). With
Docker, the client can start `docker run --rm -i -v /your/files:/your/files ghcr.io/omni-verses/omni-agent mcp`;
mount the files at the same path so that the paths the agent sends are valid inside the container.

## Step 3: check it

Get a small test file (or use one of your own):

```bash
curl -LO https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/examples/data/tones.wav
```

Then ask your coding agent:

> Open /absolute/path/to/tones.wav with sense_open and tell me the sampling rate, the duration, and how many
> tone bursts it contains with their start times.

The expected answer: 16 kHz, 6 s, five bursts starting at 0.5, 1.5, 2.5, 3.5 and 4.5 s (440, 660, 880, 660 and
440 Hz). If the agent answers without calling `sense_open`, the server is not loaded.

## Troubleshooting

| symptom | cause and fix |
|---|---|
| the server is listed as failed or the tools are missing | the client cannot start `omni-agent`: use the absolute path from `omni-agent mcp config ...`, or set `OMNI_AGENT_BIN` for the plugin |
| `the MCP server needs the mcp package` | install the extra: `pip install "omni-agent-harness[mcp]"` (or reinstall with pipx/uv including `[mcp]`) |
| `listen`, `transcribe` or `omni_ask` report a missing key | the server did not get `OPENAI_API_KEY`; set it in the client configuration or in the environment that starts the client |
| expert tools report that the experts environment is missing | run the experts setup ([install.md](install.md#perception-experts)) and pass `OMNI_AGENT_EXPERTS_PYTHON` |
| `sense_open` cannot read a video or audio file | ffmpeg is not installed or not on the `PATH` of the server |
| relative paths point to the wrong place | send absolute paths; relative paths are resolved against the server's working directory |

`omni-agent doctor` shows what the server's environment provides. Views, plots and `omni_ask` runs are written
under `~/.cache/omni-agent/mcp/` (or `--workdir`).

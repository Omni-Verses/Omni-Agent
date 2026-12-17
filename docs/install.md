# Install

The package on PyPI is **`omni-agent-harness`**; the command it installs is **`omni-agent`**, and the Python
import is `omni_agent`. Python 3.10 or newer.

## Quick install

As a command-line tool in its own environment (recommended for the CLI, the web UI and the MCP server):

```bash
pipx install "omni-agent-harness[perception,mcp]"
# or
uv tool install "omni-agent-harness[perception,mcp]"
```

Then:

```bash
omni-agent doctor                 # what is installed, which programs and models are found
omni-agent web                    # the web UI at http://127.0.0.1:3080
```

As a library in an existing environment:

```bash
pip install "omni-agent-harness[perception,mcp]"
```

System programs: `ffmpeg` (audio and video) and, for the OCR expert, `tesseract`:

```bash
brew install ffmpeg tesseract                     # macOS
sudo apt-get install ffmpeg tesseract-ocr         # Debian / Ubuntu
```

## Extras

| install | adds |
|---|---|
| `omni-agent-harness` | the agent (`run`, `chat`, `web`), the `tools` preset, format cards for text, CSV, JSON, XML, SQLite, ZIP and binary files, the series engine for text and npy data |
| `[perception]` | readers for audio, video, 3D, NIfTI/DICOM, HDF5/NetCDF, FITS, EDF, miniSEED, LAS, TIFF and PDF, and the perception adapter (`perceive`, `look`) |
| `[mcp]` | `omni-agent mcp`, the server used by Claude Code, Codex, Cursor and other MCP clients |
| `[all]` | `[perception,mcp]` |
| `[dev]` | pytest and ruff (development) |
| experts | not a pip extra: a separate environment with torch and the models of `audio_events`, `diarize`, `ocr` and `track`, see below |

## Perception experts

The experts run in their own interpreter, so torch stays out of the main environment. The setup script is in
the repository ([scripts/setup_experts.sh](../scripts/setup_experts.sh)); it creates a conda environment
`omni-experts` (or a venv when conda is missing), downloads about 0.4 GB of models into `~/.cache/omni-agent`
and prints the interpreter to use:

```bash
curl -LO https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/scripts/setup_experts.sh   # without a checkout
bash setup_experts.sh
export OMNI_AGENT_EXPERTS_PYTHON=/path/printed/by/the/script
omni-agent doctor
```

Without the experts, every other tool works and the expert tools return an error that the model can read.

## Docker

Two images on the GitHub container registry:

| image | contents | platforms |
|---|---|---|
| `ghcr.io/omni-verses/omni-agent:latest` (and `:X.Y.Z`) | the package with `[perception,mcp]`, ffmpeg, tesseract | linux/amd64, linux/arm64 |
| `ghcr.io/omni-verses/omni-agent:full` (and `:X.Y.Z-full`) | the same plus the experts environment and its models (several GB larger: CPU torch and the expert models) | linux/amd64 |

The default command starts the web UI on port 3080. Mount the directory with your files at `/data`; runs are
written to `/data/runs`.

```bash
docker run --rm -p 3080:3080 -e OPENAI_API_KEY -v "$PWD:/data" ghcr.io/omni-verses/omni-agent:latest
```

Inside the container the server listens on all interfaces, so it asks for an access token: set
`-e OMNI_AGENT_WEB_TOKEN=...`, or read the generated token from the URL it prints at start-up. Keep the port
mapped to localhost (`-p 127.0.0.1:3080:3080`) unless other machines should reach it.

Any other command works as well:

```bash
docker run --rm -v "$PWD:/data" ghcr.io/omni-verses/omni-agent open /data/recording.wav
docker run --rm -e OPENAI_API_KEY -v "$PWD:/data" ghcr.io/omni-verses/omni-agent \
  run "What is the sampling rate and the dominant frequency?" -i /data/recording.wav --preset sense
```

Pass the model endpoint with `-e OPENAI_BASE_URL=...` (or `-e DEEPSEEK_API_KEY` and `--provider deepseek`, and
so on). To use the MCP server of the image from a coding agent, the client starts
`docker run --rm -i -v /your/files:/your/files ghcr.io/omni-verses/omni-agent mcp`; file paths must then be
the same inside and outside the container, which is why the volume is mounted at the same path.

Build locally:

```bash
docker build -t omni-agent .
docker build -f Dockerfile.full -t omni-agent:full .
```

## From source

For development, the benchmark (`omni-agent bench` reads `bench/` of the checkout) and the examples:

```bash
git clone https://github.com/Omni-Verses/Omni-Agent.git
cd Omni-Agent
pip install -e ".[dev,perception,mcp]"
pytest
```

## Upgrade and remove

```bash
pipx upgrade omni-agent-harness        # uv tool upgrade omni-agent-harness / pip install -U omni-agent-harness
pipx uninstall omni-agent-harness
```

The model cache (`~/.cache/omni-agent`, or `$OMNI_AGENT_CACHE`) and the run directories are not removed.

## Next

- [Use it from a coding agent](coding-agents.md): Claude Code, Codex, Cursor and other MCP clients.
- [User guide](guide.md): backends, commands, presets and cost, the run directory.

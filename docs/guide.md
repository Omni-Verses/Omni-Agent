# User guide

This guide covers installation, the model backend, every command, the presets and their cost, the run
directory, the file formats Sense reads, privacy, and common problems. The reference pages go deeper:
[configuration](configuration.md) (every option), [Sense](sense.md), [Mind](mind.md), [MCP](mcp.md),
[architecture](architecture.md), [extending](extending.md) and [OmniSense-Bench](bench.md).

## 1. What Omni-Agent is

Omni-Agent is an agent harness: a small kernel with plugins that wraps an unmodified LLM. The model decides
what to do; the harness gives it tools to read files of any modality (**Sense**) and an optional cross-check of
its answers (**Mind**). The same Python package can be used in three ways.

| form | how | what you get |
|---|---|---|
| standalone agent | `omni-agent run`, `omni-agent chat`, `omni-agent open`, `omni-agent web` | a complete agent that answers questions about your files through any OpenAI-compatible model API |
| tools for a coding agent | the Claude Code plugin, or `omni-agent mcp` for Codex, Cursor and other MCP clients | your coding agent keeps its own loop and gains the Sense tools; `omni_ask` runs a full Omni-Agent on request |
| Python library | `Agent(...).ask(...)`, `Agent(...).conversation(...)`, custom presets and plugins | the agent inside your own scripts, pipelines and batch jobs |

The standalone agent copies your files into a run directory, writes and runs Python there, and returns an
answer together with a complete log of the run. Its tools act only inside that run directory (see
[Privacy and sandbox](#8-privacy-and-sandbox)).

## 2. Install

The package on PyPI is `omni-agent-harness`; the command is `omni-agent`. The quickest install puts the
command in its own environment:

```bash
pipx install "omni-agent-harness[perception,mcp]"     # or: uv tool install "omni-agent-harness[perception,mcp]"
```

`pip install "omni-agent-harness[perception,mcp]"` installs it into the current environment. For development,
the benchmark and the examples, clone the repository and run `pip install -e ".[dev,perception,mcp]"`. Docker
images (`ghcr.io/omni-verses/omni-agent`) and every option are described in [install.md](install.md); to use the
tools from Claude Code, Codex or Cursor, see [coding-agents.md](coding-agents.md).

Requirements: Python 3.10 or newer; `ffmpeg` on the `PATH` for audio and video; `tesseract` for the OCR
expert (`brew install ffmpeg tesseract`, `apt-get install ffmpeg tesseract-ocr`).

| tier | install | adds |
|---|---|---|
| core | `omni-agent-harness` | the agent, tools preset, format cards for text, CSV, JSON, XML, SQLite, ZIP and binary files, the series engine for text and npy data |
| perception | `[perception]` | readers for audio, video, 3D, NIfTI/DICOM, HDF5/NetCDF, FITS, EDF, miniSEED, LAS, TIFF and PDF, and the perception adapter (`perceive`, `look`) |
| MCP | `[mcp]` | `omni-agent mcp` and the Claude Code plugin's server |
| experts | `scripts/setup_experts.sh` | a separate environment with torch and the expert models for `audio_events`, `diarize`, `ocr` and `track` |
| development | `[dev]` (in a checkout) | pytest and ruff |

The experts run in their own interpreter, so torch and the expert models stay out of the main environment.
The script creates a conda environment `omni-experts` (or a venv when conda is missing), downloads
about 0.4 GB of models into `~/.cache/omni-agent`, and prints the interpreter path:

```bash
scripts/setup_experts.sh
export OMNI_AGENT_EXPERTS_PYTHON=/path/printed/by/the/script
```

Without the experts environment, the other tools work and the expert tools return an error the model can read.

Check what is available:

```bash
omni-agent doctor
```

`doctor` lists the core, perception and expert packages, the `ffmpeg`, `ffprobe`, `tesseract` and `file`
programs, the expert models in the cache and whether an API key is set (it never prints the key).

## 3. Model backend

The agent talks to any server that implements the OpenAI Chat Completions or Responses API and supports tool
(function) calling.

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://your-endpoint/v1     # optional; default: the official OpenAI API
```

A `.env` file in the working directory is read as well (`--env FILE` names another one).

| provider | option | key variable | endpoint |
|---|---|---|---|
| OpenAI or any OpenAI-compatible server | `--provider openai` (default) | `OPENAI_API_KEY` | `$OPENAI_BASE_URL`, `--base-url`, or the official API |
| DeepSeek | `--provider deepseek` | `DEEPSEEK_API_KEY` | built in |
| DashScope (Qwen) | `--provider dashscope` | `DASHSCOPE_API_KEY` | built in |
| OpenRouter | `--provider openrouter` | `OPENROUTER_API_KEY` | built in |

Local servers such as vLLM or Ollama expose an OpenAI-compatible endpoint; use the default provider with
`--base-url`, for example `--base-url http://localhost:8000/v1` (vLLM) or `--base-url http://localhost:11434/v1`
(Ollama). A key is always required by the client, so set `OPENAI_API_KEY` to any placeholder when the server
does not check it.

**Model choice.** `--model` sets the model; the default is `$OMNI_AGENT_MODEL`, then the preset's model
(`gpt-5.5`). `--api auto` (default) uses the Responses API for `gpt-6*` and `gpt-5.6*` models and Chat
Completions otherwise; `--api chat` or `--api responses` forces one.

**Images.** Sense attaches overview images to the first message, and `look`, `perceive` and `view_image` return
images, so the `sense` and `omni` presets expect a model that accepts image input. A server that does not accept
images usually rejects such a request, and the run ends with status `infra_fail`. To run with a text-only
model, turn off the automatic overview images and drop images from the history:

```bash
omni-agent run "..." -i FILE --preset sense --set perceive.auto=false --set image_window.keep_last=0
```

The agent then works from the cards and the text outputs of the tools. This configuration was not evaluated in
the technical report.

**Audio models.** `listen` and `transcribe` call `gpt-audio` and `whisper-1` on the same endpoint. Change them
with `--set perceive.audio_model=...` and `--set perceive.transcribe_model=...`; on a backend without audio
models these two tools return an error and the rest of Sense works.

## 4. Commands

### `omni-agent run`: one question

```bash
omni-agent run "How many tone bursts are there? Give the start time and frequency of each." \
  -i examples/data/tones.wav --preset sense --model gpt-5.5
```

The answer goes to stdout; the status, run directory, steps and token counts go to stderr. `-i` is repeatable
and takes files or directories (a DICOM series: its directory). `-` as the question reads it from stdin.
`--json` prints answer, status, error, statistics and run directory as JSON. The exit code is 0 when the
status is `ok`.

Options shared by `run` and `chat`: `--preset`, `--model`, `--lang en|zh` (language of the prompts and tool
texts), `--provider`, `--base-url`, `--api`, `--python` (interpreter for `run_python` and the Sense workers;
it needs numpy, scipy and the perception packages), `--experts-python`, `--max-steps`, `--set PLUGIN.KEY=VALUE`
(any preset option, repeatable, values are YAML), `--run-dir`, `--runs-dir` (default `./runs`) and `--env`.

### `omni-agent chat`: several questions in one conversation

```bash
omni-agent chat -i examples/data/sensor.csv
```

```
> At what times does accel_z exceed 2 g?
...
> /add examples/data/shapes.mp4
added: inputs/shapes.mp4
> Does the video show anything at those times?
```

All questions share one kernel and one run directory: the model sees the earlier questions, answers and tool
results, and series handles stay open. Files given with `-i` or added with `/add` are copied into `inputs/`;
the next question lists the new files, and Sense opens only those. Commands: `/add PATH ...`, `/files`, `/run`
(print the run directory), `/help`, `/exit` (or Ctrl-D).

`chat` defaults to the `sense` preset. With `--preset omni`, Mind cross-checks the first question only; later
questions are answered by the main agent alone. The history grows with every question, so later questions cost
more input tokens than the same question asked with `run`. `--max-steps` applies to each question.

### `omni-agent open`: cards without a model

```bash
omni-agent open examples/data/tones.wav examples/data/shapes.mp4
```

Prints the format card and the perception card of each file or directory and writes the overview images
(`--out DIR`, default a new directory under `./runs`). No model is called and no API key is needed, so this is
also a quick way to see what the agent will see. `--detail` adds header fields that the default card leaves
out (for example the NIfTI orientation codes and the EDF calibration ranges); `--lang zh` prints the cards in
Chinese.

### `omni-agent web`: the agent in a browser

```bash
omni-agent web
```

Starts a local web interface at <http://127.0.0.1:3080> and opens it: add files or folders by drag and drop,
open them with Sense, ask questions in a conversation, and follow each step with its code, output and images.
It uses the same backend settings as the other commands; the API key can also be entered in the page and stays
on the server. Use `--host` and `--token` for access from other machines. See [Web interface](web.md).

![The web interface](assets/web_ui.png)

### `omni-agent doctor`, `omni-agent presets`

`doctor` reports the installed parts (see [Install](#2-install)). `presets` lists each preset and its
plugins.

### `omni-agent mcp`: Sense tools for other agents

Serves `sense_open`, `look`, `perceive`, `listen`, `transcribe`, the `series_*` and `sense_verify_*` tools, the
experts and `omni_ask` over MCP (stdio). It is normally started by the client. See [MCP](mcp.md) for Claude
Code (plugin or `claude mcp add`), Codex and Cursor.

### `omni-agent bench`: OmniSense-Bench

`list`, `fetch`, `verify`, `run`, `score`, `report` and `pack` reproduce the benchmark of the technical report.
They need the `bench/` directory of a checkout (or `$OMNI_BENCH_DIR`). See [OmniSense-Bench](bench.md).

## 5. Presets and cost

| preset | adds | agents per question |
|---|---|---|
| `tools` | the base tools: `run_python`, `read_text`, `list_files`, `view_image`, `todo` | 1 |
| `sense` | format cards, series engine, perception adapter, perception experts | 1 |
| `omni` | Mind: two blind replicas, a comparison, and a judge on disagreement | 3, plus a judge when needed |

`run` uses `omni` by default; `chat` and the MCP tool `omni_ask` use `sense`.

On the OmniSense-Bench test split (mean of three runs), perception accuracy with GPT-5.5 is 92.6 for `tools`,
94.9 for `sense` and 95.9 for `omni`; with GPT-5.4-mini it is 65.8, 67.0 and 84.0 (the Mind comparison and
judge used GPT-5.5). Sense+Mind costs about three to eight times the tokens of Sense. We recommend `sense` for
strong models and `omni` for weaker models or when errors are costly. With a weaker main model, a stronger
model for the comparison and judge helps: `--set mind.aux_model=gpt-5.5`. `--set mind.replicas=N` changes
the number of replicas.

A preset is a YAML file; `--preset path/to/my.yaml` loads your own, which can extend a built-in preset, remove
plugins and change options (see [configuration](configuration.md) and [extending](extending.md)).

## 6. The run directory

Each question (`run`) or conversation (`chat`) writes one directory under `--runs-dir`:

| path | content |
|---|---|
| `inputs/` | copies of the input files |
| `work/` | the agent's working directory: `run_python` cells (`_cell_*.py`), plots, `work/views/` (overview images and `look` views) |
| `artifacts/` | full tool outputs that were too long for the history (the history keeps the head and tail) |
| `events.jsonl` | every event in order: user messages, model replies with token usage, tool calls and results, hook changes, retries |
| `result.json` | question, answer, status, error, preset, model, plugins and statistics (steps, model calls, tool calls, tokens, time) |
| `perceive.json`, `experts.json` | the perception adapter and expert calls |
| `replicas.json`, `gate.json` | Mind: replica and judge runs, the comparison and the decision |
| `todo.json` | the agent's task list, when it used the `todo` tool |

`status` is `ok`, `budget_stop` (the step or token budget ran out and the model answered without more tools)
or `infra_fail` (the model backend failed after the retries, for example a wrong key or endpoint). Mind runs
the replicas and the judge in sibling directories (`<run>__rep1`, ...) and removes them when the run or
conversation ends; their records stay in `replicas.json`. In `chat`, `result.json` holds the last question and the statistics of the whole
conversation, and `turns` counts the questions.

## 7. What Sense reads

**Format cards** (every file, at the start of a turn and in `sense_open` / `open`). The card worker identifies
a file by its content (magic numbers and container structure) and by a few suffixes, then reports the
structure and metadata that the file declares, plus statistics of the actual values where it can:

- by suffix: miniSEED, NIfTI, EDF/EDF+, FITS, MATLAB `.mat`, NumPy `.npy`, PLY;
- by content: HDF5 (also NetCDF-4 and MAT v7.3 files), NetCDF-3, DICOM, GRIB, FCS, PCAP/PCAPNG, gzip, ZIP,
  SQLite, XML, JSON and text (delimited tables with per-column statistics);
- any other file: the `file` command's description and a printable prefix of the bytes.

Readers that need an optional package report the missing package in the card.

**Perception adapter** (`perceive`, `look`, automatic overview at the start of a turn): video (mp4, mov, avi,
mkv, webm and other ffmpeg containers), audio (wav, mp3, flac, ogg, m4a, aac, opus, aiff, wma, au), 3D meshes and
point clouds (ply, obj, stl, off, glb/gltf, pcd, xyz, pts, las/laz), volumes (NIfTI, NRRD, MHA/MHD, MGZ, DICOM
files and series), images (png, jpeg, tiff, bmp, gif, webp, jp2, pgm, ppm) and PDF. Up to 8 files are
perceived automatically; the agent opens the others with `perceive`.

**Series engine** (`series_*`): one-dimensional numeric series from CSV/TXT columns, npy, miniSEED, EDF, a MAT
variable or raw binary, with overview, window statistics, peaks, STA/LTA onsets and spectra.
`sense_verify_timebase` and `sense_verify_layout` check a time column and the layout of a headerless binary file.

**Experts**: `audio_events` (AudioSet sound events), `diarize` (speaker counting and segments), `ocr`
(Tesseract) and `track` (YOLOv8n detection and tracking). Their outputs are evidence the agent is told to check.

For other formats the agent writes Python in `run_python`, starting from what the card reported.
[Sense](sense.md) describes each component.

## 8. Privacy and sandbox

- **What leaves the machine.** Everything the model reads goes to the configured model endpoint: the question,
  the cards, tool outputs and the images it views (which can be input images themselves); `listen` and
  `transcribe` send the audio segment they are given. Other input files are not uploaded as files. With a
  local server everything stays on the machine.
- **Run directory.** The agent works on copies of the inputs. Tool calls whose path arguments resolve outside
  the run directory are blocked, and `run_python` code that mentions the home directory or absolute local
  paths is blocked. This guards against accidental access and is no security boundary: run untrusted inputs
  in a container or virtual machine.
- **Network.** In the presets, `run_python` runs without network access (macOS `sandbox-exec`, or
  `unshare -rn` on Linux where the kernel permits it). Where neither is available, the code runs with network
  access. `--set base_tools.network=true` allows network access on purpose.
- **Keys.** Keys are read from the environment or a `.env` file; `result.json` does not record them.

## 9. Troubleshooting

| symptom | cause and fix |
|---|---|
| `error: no API key found` | set `OPENAI_API_KEY` (or the provider's variable) or put it in `.env`; for a local server any placeholder works |
| status `infra_fail` | the endpoint, key or model name is wrong, or the server rejected the request; see `events.jsonl` (`llm_error`) for the message. For servers without image input, see [Images](#3-model-backend) |
| status `budget_stop` | the step budget ran out; raise `--max-steps` |
| audio or video cards say a package or ffmpeg is missing | install `.[perception]` and `ffmpeg`; check with `omni-agent doctor` |
| expert tools return an error | run `scripts/setup_experts.sh` and set `OMNI_AGENT_EXPERTS_PYTHON`; OCR also needs `tesseract` |
| `run_python` cannot import a package | the code runs with `--python` (default: the interpreter running omni-agent); install the package there or point `--python` to another environment |
| the MCP server does not start in a client | the client cannot find `omni-agent`; use the absolute path of the executable (`which omni-agent`), or for the Claude Code plugin set `OMNI_AGENT_BIN` |
| prompts in the wrong language | `--lang zh` switches the system prompts and tool texts to Chinese (the evaluated Chinese prompts of the benchmark); `--lang en` is the default |

Report problems at <https://github.com/Omni-Verses/Omni-Agent/issues> with the `result.json` and, if you can
share it, the `events.jsonl` of the run.

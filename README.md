# Omni-Agent

Omni-Agent is an agent harness that lets a language model work with files of any modality: numeric signals and
tables, audio, video, 3D meshes and point clouds, medical volumes (NIfTI, DICOM), images and PDFs. It adds two
layers on top of a standard tool-using agent:

- **Sense** perceives the inputs before the model starts: format cards (structure and metadata read from the
  file contents), perception cards with overview images (frame sheets, spectrograms, orthographic views,
  orthogonal slices, rendered pages), tools to look closer (`look`, `listen`, `transcribe`, `series_*`) and
  perception experts (sound events, speaker diarization, OCR, object tracking).
- **Mind** checks the answer: two independent replica agents solve the same task in the background; when one
  reaches a different conclusion, an adjudicator verifies against the files and the main agent revises once.

Everything is a plugin on a small kernel and is selected by a YAML preset. The backend is any OpenAI-compatible
endpoint. Prompts and tool texts are in English by default; the Chinese texts of the evaluated research system
are available with `--lang zh`.

## Install

Python 3.10 or newer, and ffmpeg for audio and video.

```bash
git clone https://github.com/Omni-Verses/Omni-Agent.git
cd Omni-Agent
pip install -e ".[perception]"          # core + readers for audio, video, 3D, volumes, PDF, ...
pip install -e ".[perception,mcp]"      # also the MCP server
```

The perception experts (`audio_events`, `diarize`, `ocr`, `track`) run in a separate environment with torch:

```bash
scripts/setup_experts.sh                # conda env "omni-experts" + models in ~/.cache/omni-agent (~0.4 GB)
export OMNI_AGENT_EXPERTS_PYTHON=...    # printed by the script
```

`tesseract` (for OCR) comes from your package manager (`brew install tesseract`, `apt-get install
tesseract-ocr`). Check what is available with:

```bash
omni-agent doctor
```

## Model backend

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://your-endpoint/v1     # optional: any OpenAI-compatible server
```

A `.env` file in the working directory is read as well. Other providers: `--provider deepseek | dashscope |
openrouter` (keys in `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `OPENROUTER_API_KEY`). `--api auto` (default)
uses the Responses API for `gpt-6*` and `gpt-5.6*` models and Chat Completions otherwise.
`listen` and `transcribe` call `gpt-audio` and `whisper-1` on the same endpoint.

## Quickstart

The examples use small synthetic inputs in `examples/data/` (regenerate them with `python examples/make_data.py`).

```bash
omni-agent run "How many tone bursts are in this recording? Give the start time (s) and frequency (Hz) of each." \
  -i examples/data/tones.wav --model gpt-5.5
```

The answer goes to stdout; the run directory and a summary go to stderr, for example:

```
[ok] run dir: runs/20261217-113128-omni-8e8d
steps 6 | llm calls 6 | tool calls 4 (errors 1) | tokens in 31938 (cached 26496) out 743 | 102.182 s | replicas+judge tokens in 110574 out 4369
```

Common options: `-i` (repeatable, files or directories), `--preset tools|sense|omni`, `--model`, `--lang en|zh`,
`--python` (interpreter for `run_python` and the Sense workers), `--set plugin.key=value` (any preset option,
e.g. `--set mind.aux_model=gpt-5.5`), `--json`.

From Python:

```python
from omni_agent import Agent

agent = Agent(preset="omni", model="gpt-5.5")
r = agent.ask("At what times does accel_z exceed 2 g?", ["examples/data/sensor.csv"])
print(r.answer)
print(r.status, r.stats["steps"], r.stats["tokens_in"], r.run_dir)
```

See `examples/quickstart.py`.

## Presets

| preset | plugins | use |
|---|---|---|
| `tools` | session, llm, tools, base tools (`run_python`, `read_text`, `list_files`, `view_image`, `todo`), retry, spill, sandbox, image window, loop | a plain tool-using agent |
| `sense` | `tools` + cards, series engine, perception adapter, perception experts | one agent with Sense |
| `omni` (default) | `sense` + Mind crosscheck (2 replicas, adjudicator) | Sense and Mind; about three times the tokens of `sense` |

Defaults follow the evaluated configuration: 40 steps per agent (30 for replicas and the adjudicator),
`run_python` without network access and with a 120 s limit, long tool outputs spilled to files above 8000
characters, the last 3 viewed images kept in the history. `omni-agent presets` lists the plugins of each preset;
[docs/configuration.md](docs/configuration.md) lists every option.

Each run writes a directory with the inputs, the work files, `events.jsonl` (every message, tool call and hook
change) and `result.json` (answer, status, token and step counts).

## MCP server

```bash
claude mcp add omni-agent -- omni-agent mcp
```

exposes the Sense tools (`sense_open`, `look`, `listen`, `transcribe`, `series_*`, the experts, and `omni_ask`
for a complete run) to Claude Code, Codex, Cursor and other MCP clients. See [docs/mcp.md](docs/mcp.md).

## Documentation

- [Architecture](docs/architecture.md): kernel, plugins, hooks, run directory
- [Sense](docs/sense.md): cards, series engine, perception adapter, experts, tool list
- [Mind](docs/mind.md): replication, comparison and adjudication
- [Configuration](docs/configuration.md): presets, options, environment variables
- [MCP](docs/mcp.md): server and client registration
- [Extending](docs/extending.md): writing plugins and presets

## Development

```bash
pip install -e ".[dev,mcp,perception]"
pytest                 # offline; expert tests run when OMNI_AGENT_EXPERTS_PYTHON is set
ruff check .
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Acknowledgements

The kernel, plugin and hook design is inspired by [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)
(MIT). Omni-Agent is an independent Python implementation and contains no code from it. The perception experts
use [AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593),
[ECAPA-TDNN (SpeechBrain)](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [webrtcvad](https://github.com/wiseman/py-webrtcvad),
[Tesseract](https://github.com/tesseract-ocr/tesseract) and [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics);
their licenses apply to the models and libraries (YOLOv8 is AGPL-3.0).

## License

MIT, see [LICENSE](LICENSE).

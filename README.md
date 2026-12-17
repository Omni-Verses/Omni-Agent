<div align="center">

# Omni-Agent

**An open harness that lets LLM agents perceive any modality**

[Technical report](#citation) · [Quickstart](#quickstart) · [OmniSense-Bench](#omnisense-bench) · [Docs](docs/) · [MCP](#use-it-from-claude-code-codex-or-cursor)

![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green) ![backend](https://img.shields.io/badge/backend-any%20OpenAI--compatible%20LLM-1757AC)

</div>

<p align="center"><img src="docs/assets/teaser.png" width="100%" alt="Omni-Agent at a glance"></p>

People hand LLMs the files they actually hold: a phone video of a lab procedure, a stereo field recording, a stack of DICOM slices, an overnight EEG in EDF, a LiDAR scan, a seismogram in miniSEED. Omni-modal models ingest only text, images, audio and video, which is 15 of the 126 modalities in our atlas. Coding agents open almost any file, but opening a file is not the same as reading it correctly: a wrong time base, unit or byte layout still yields plausible numbers, and nothing tells the agent.

**Omni-Agent** wraps any OpenAI-compatible LLM with two layers:

- **Sense** opens and perceives the inputs. *Structure cards* report each file's format and metadata, read from the bytes, before the model starts. A *signal engine* queries long numeric series without loading them into the context. *Perception tools* let the model look at frames, slices and views and listen to segments. *Perception experts* detect sound events, count speakers, read text and track objects. The components are organized by eleven data forms, so they apply across modalities.
- **Mind** cross-checks the answer. Two blind replicas solve the task independently; when they disagree with the main agent, a judge in a fresh context re-checks the disputed items on the files, and the main agent revises once.

Everything is a plugin on a small kernel, selected by a YAML preset. Use it from the command line, from Python, or as an MCP server inside Claude Code, Codex or Cursor.

## Results

OmniSense-Bench test split, 150 tasks, mean of three runs. Perception accuracy (%) on all tasks and on the hard tier, which requires content perception that metadata or a few lines of code cannot provide.

| System | GPT-5.4-mini | GPT-5.5 | GPT-6.2-sol | hard: 5.4-mini | hard: 5.5 | hard: 6.2-sol |
|---|---:|---:|---:|---:|---:|---:|
| Native LLM (no tools) | 17.0 | 32.6 | 31.0 | 13.5 | 23.3 | 21.9 |
| Tools-only agent (`--preset tools`) | 65.8 | 92.6 | **98.1** | 45.1 | 76.4 | 94.8 |
| Omni-Agent, Sense (`--preset sense`) | 67.0 | 94.9 | **98.1** | 49.0 | 85.1 | 96.2 |
| Omni-Agent, Sense+Mind (`--preset omni`) | **84.0** | **95.9** | **98.1** | **67.7** | **88.5** | **96.9** |

For reference, a single Claude Code run on Claude Opus 5 reaches 96.2 overall and 84.4 on the hard tier. With GPT-5.4-mini, the Mind comparison and judge used GPT-5.5 (`--set mind.aux_model=gpt-5.5`). Sense+Mind costs about three to eight times the tokens of Sense; we recommend `sense` for strong backbones and `omni` for weaker backbones or when errors are costly. Full tables, per-modality results and the cost analysis are in the technical report.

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

`tesseract` (for OCR) comes from your package manager (`brew install tesseract`, `apt-get install tesseract-ocr`). Check what is available with `omni-agent doctor`.

## Model backend

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://your-endpoint/v1     # optional: any OpenAI-compatible server
```

A `.env` file in the working directory is read as well. Other providers: `--provider deepseek | dashscope | openrouter` (keys in `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `OPENROUTER_API_KEY`). `--api auto` (default) uses the Responses API for `gpt-6*` and `gpt-5.6*` models and Chat Completions otherwise. `listen` and `transcribe` call `gpt-audio` and `whisper-1` on the same endpoint.

## Quickstart

The examples use small synthetic inputs in `examples/data/` (regenerate them with `python examples/make_data.py`).

```bash
omni-agent run "How many tone bursts are in this recording? Give the start time (s) and frequency (Hz) of each." \
  -i examples/data/tones.wav --model gpt-5.5
```

The answer goes to stdout; the run directory and a summary go to stderr.

Common options: `-i` (repeatable, files or directories), `--preset tools|sense|omni`, `--model`, `--lang en|zh`, `--python` (interpreter for `run_python` and the Sense workers), `--set plugin.key=value` (any preset option), `--json`.

From Python:

```python
from omni_agent import Agent

agent = Agent(preset="sense", model="gpt-5.5")
r = agent.ask("At what times does accel_z exceed 2 g?", ["examples/data/sensor.csv"])
print(r.answer)
print(r.status, r.stats["steps"], r.stats["tokens_in"], r.run_dir)
```

See `examples/quickstart.py`.

## Ways to use Omni-Agent

One package, four ways in. The [user guide](docs/guide.md) covers each in detail.

**Standalone agent (command line).** `run` answers one question (above), `chat` keeps a conversation over the same files, and `open` shows what Sense sees without calling a model:

```bash
omni-agent chat -i examples/data/sensor.csv        # follow-up questions; /add more files, /files, /run, /exit
omni-agent open examples/data/shapes.mp4           # format and perception cards + overview images, no API key
```

**Python library.** `Agent.ask` for one question, `Agent.conversation` for several:

```python
with agent.conversation(["examples/data/sensor.csv"]) as c:
    c.ask("At what times does accel_z exceed 2 g?")
    c.ask("How long does each event last?")
```

**Claude Code plugin.** With the package installed (`pip install -e ".[mcp,perception]"`), run in Claude Code:

```text
/plugin marketplace add Omni-Verses/Omni-Agent
/plugin install omni-agent@omni-verses
```

The plugin starts the Sense MCP server and adds a skill that tells Claude Code to open non-text files with `sense_open`, check their metadata, compute with the `series_*` tools and verify expert outputs.

**MCP server for other clients.** `omni-agent mcp` serves the Sense tools (`sense_open`, `look`, `listen`, `transcribe`, `series_*`, the experts) and `omni_ask` for a complete run over stdio, for Codex, Cursor or `claude mcp add omni-agent -- omni-agent mcp`. Client configuration is in [docs/mcp.md](docs/mcp.md). In this mode the calling agent keeps its own loop, so Mind is available only through `omni_ask` with the `omni` preset.

## Presets

| preset | plugins | use |
|---|---|---|
| `tools` | session, llm, tools, base tools (`run_python`, `read_text`, `list_files`, `view_image`, `todo`), retry, spill, sandbox, image window, loop | a plain tool-using agent (the baseline in the report) |
| `sense` | `tools` + cards, series engine, perception adapter, perception experts | one agent with Sense |
| `omni` (default) | `sense` + Mind crosscheck (2 replicas, judge) | Sense and Mind |

Defaults follow the evaluated configuration: 40 steps per agent (30 for replicas and the judge), `run_python` without network access and with a 120 s limit, long tool outputs spilled to files above 8000 characters, the last 3 viewed images kept in the history. `omni-agent presets` lists the plugins of each preset; [docs/configuration.md](docs/configuration.md) lists every option.

Each run writes a directory with the inputs, the work files, `events.jsonl` (every message, tool call and hook change) and `result.json` (answer, status, token and step counts).

## The omni-modality atlas

<p align="center"><img src="docs/assets/atlas.png" width="100%" alt="126 modalities in nine families"></p>

We describe data at three levels: the *modality* (what is measured), the *form* (its axis structure) and the *format* (how the bytes are stored). The atlas lists 126 modalities in nine families, from human senses and instruments to biomedicine, earth observation, motion, astronomy and materials. Every modality maps to one of eleven forms or to a container of them, and Sense is built at the level of forms. Saturated tiles are exercised by OmniSense-Bench.

## OmniSense-Bench

OmniSense-Bench is the benchmark behind the results above: 238 tasks (88 dev, 150 test) over 17 categories and more than 100 file extensions, from video, audio and 3D to medical volumes, physiological and seismic signals, satellite imagery, industrial logs and multi-file combinations. About half of the test tasks use real recordings from public datasets, and a hard tier of 32 test tasks demands content perception. Each task is split into scored items: perception items (S1 structure, S2 values, S3 content, S4 cross-modal alignment) and answer items (M1–M3, plus M4 for questions the data cannot answer). A GPT-5.5 extractor reads the final answer and Python compares it with the truth under a stated tolerance.

```bash
omni-agent bench fetch                                                    # all inputs from Hugging Face (~690 MB), sha256-checked
omni-agent bench run --split test --preset omni --model gpt-5.5 --runs 3   # also: tools, sense, native
omni-agent bench score bench_runs/test_zh                                 # GPT-5.5 extracts, Python compares
omni-agent bench report bench_runs/test_zh/items.csv
```

The questions were written and evaluated in Chinese (`question.zh.md`); English translations (`question.en.md`, `--lang en`) are provided for convenience and were not used for the reported numbers. We checked the released runner, scorer and report against the runs behind the technical report: they reproduce every number of its main table. See [docs/bench.md](docs/bench.md) for the task format, metrics and paper settings, and [bench/DATA_CARD.md](bench/DATA_CARD.md) and [bench/LICENSES.md](bench/LICENSES.md) for provenance and licenses. The inputs of all 238 tasks are on Hugging Face at [Omni-Verses/OmniSense-Bench](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench), released for non-commercial research use (CC BY-NC 4.0); third-party files keep the terms of their sources.

## Documentation

- [User guide](docs/guide.md): install, backends, commands, presets and cost, run directory, troubleshooting
- [Architecture](docs/architecture.md): kernel, plugins, hooks, run directory
- [Sense](docs/sense.md): cards, series engine, perception adapter, experts, tool list
- [Mind](docs/mind.md): replication, comparison and judging
- [Configuration](docs/configuration.md): presets, options, environment variables
- [MCP](docs/mcp.md): server and client registration
- [Extending](docs/extending.md): writing plugins and presets
- [OmniSense-Bench](docs/bench.md): tasks, data, running and scoring

## Development

```bash
pip install -e ".[dev,mcp,perception]"
pytest                 # offline; expert tests run when OMNI_AGENT_EXPERTS_PYTHON is set
ruff check .
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Citation

```bibtex
@article{omniagent2026,
  title   = {Omni-Agent: An Open Harness that Lets LLM Agents Perceive Any Modality},
  author  = {Omni-Verses Team},
  journal = {arXiv preprint},
  year    = {2026}
}
```

## Acknowledgements

The kernel, plugin and hook design is inspired by [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) (MIT). Omni-Agent is an independent Python implementation and contains no code from it. The perception experts use [AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593), [ECAPA-TDNN (SpeechBrain)](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [webrtcvad](https://github.com/wiseman/py-webrtcvad), [Tesseract](https://github.com/tesseract-ocr/tesseract) and [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics); their licenses apply to the models and libraries (YOLOv8 is AGPL-3.0).

## License

Code: MIT, see [LICENSE](LICENSE). OmniSense-Bench task specifications and synthetic inputs: CC BY 4.0. The inputs archive as a whole: CC BY-NC 4.0 (non-commercial research use), with each third-party file under the terms of its source; see [bench/LICENSES.md](bench/LICENSES.md).

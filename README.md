<div align="center">

# Omni-Agent

**Scaling LLM agents to any modality**

[Project page](https://omni-verses.github.io/Omni-Agent) · Technical report (coming soon) · [OmniSense-Bench](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench) · [User guide](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/guide.md)

[![PyPI](https://img.shields.io/pypi/v/omni-agent-harness?color=1757AC)](https://pypi.org/project/omni-agent-harness/) ![python](https://img.shields.io/badge/python-3.10%2B-blue) [![docker](https://img.shields.io/badge/docker-ghcr.io%2Fomni--verses%2Fomni--agent-1757AC)](https://github.com/Omni-Verses/Omni-Agent/pkgs/container/omni-agent) [![dataset](https://img.shields.io/badge/%F0%9F%A4%97%20dataset-OmniSense--Bench-yellow)](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench) ![license](https://img.shields.io/badge/license-MIT-green)

</div>

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/teaser.png" width="100%" alt="Omni-Agent at a glance"></p>

People hand LLMs the files they actually hold: a phone video of a lab procedure, a stereo field recording, a stack of DICOM slices, an overnight EEG in EDF, a LiDAR scan, a seismogram in miniSEED. Omni-modal models ingest only text, images, audio and video, which is 15 of the 126 modalities in our atlas. Coding agents open almost any file, but opening a file is not the same as reading it correctly: a wrong time base, unit or byte layout still yields plausible numbers, and nothing tells the agent.

**Omni-Agent** wraps any OpenAI-compatible LLM with a perception layer (**Sense**) and a cross-checking layer (**Mind**), so the model reads files of any modality correctly before it reasons about them. Use it as a web app, from the command line, from Python, or inside Claude Code, Codex and Cursor.

## Quick start

**1. Install.** Python 3.10 or newer; `ffmpeg` for audio and video. The PyPI package is `omni-agent-harness`, the command is `omni-agent`.

```bash
pipx install "omni-agent-harness[perception,mcp]"    # or: uv tool install "omni-agent-harness[perception,mcp]"
omni-agent doctor                                     # what is installed and found
```

Or with Docker, which includes ffmpeg and tesseract (`:full` adds the perception experts):

```bash
docker run --rm -p 127.0.0.1:3080:3080 -e OPENAI_API_KEY -v "$PWD:/data" ghcr.io/omni-verses/omni-agent:latest
```

**2. Add a model key.** Any OpenAI-compatible API works; a `.env` file in the working directory is read too.

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=http://localhost:8000/v1    # optional: vLLM, Ollama or any OpenAI-compatible server
```

**3. Ask about your files.**

```bash
omni-agent web                                                       # web app at http://127.0.0.1:3080
omni-agent run "How many tone bursts are there, and at what times?" -i recording.wav
omni-agent open scan.nii.gz                                          # what Sense reads, no model call
```

More install options (pip, extras, the perception experts, from source): [docs/install.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/install.md).

## Ways to use it

### Web app

```bash
omni-agent web          # http://127.0.0.1:3080, opens your browser
```

Drop files or folders onto the page and check what Sense reads with *Open with Sense*, which calls no model. Then ask questions in a conversation and follow each step with its code, output and plots. The key comes from the environment or `.env`, or is entered in Settings, where it stays on the server. For access from another machine, `omni-agent web --host 0.0.0.0` generates and prints a token. See [docs/web.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/web.md).

<table>
<tr>
<td width="50%"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/usage_2_open.png" alt="Open with Sense: format cards and overview images"></td>
<td width="50%"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/usage_3_run.png" alt="A run in progress: the steps, the views and the code"></td>
</tr>
<tr>
<td align="center"><sub>Open with Sense: format cards and overview images, no model call</sub></td>
<td align="center"><sub>A run in progress: each step with its view, code and output</sub></td>
</tr>
<tr>
<td width="50%"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/web_ui.png" alt="An answer with the plot the agent made, and a follow-up question"></td>
<td width="50%"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/usage_1_settings.png" alt="Settings: provider, model, key, preset and language"></td>
</tr>
<tr>
<td align="center"><sub>The answer with the agent's plot, then a follow-up in the same conversation</sub></td>
<td align="center"><sub>Settings: provider, model, key, preset, language</sub></td>
</tr>
</table>

### Command line

`run` answers one question, `chat` keeps a conversation over the same files, and `open` shows what Sense sees without calling a model. The examples use the small inputs in [`examples/data/`](https://github.com/Omni-Verses/Omni-Agent/tree/main/examples/data).

```bash
omni-agent run "How many tone bursts are in this recording? Give the start time (s) and frequency (Hz) of each." \
  -i examples/data/tones.wav --preset sense --model gpt-5.5
omni-agent chat -i examples/data/sensor.csv        # follow-up questions; /add more files, /files, /run, /exit
omni-agent open examples/data/shapes.mp4           # format and perception cards + overview images
```

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/usage_6_cli_run.png" width="85%" alt="omni-agent run on tones.wav"></p>

The answer goes to stdout; the run directory and a summary go to stderr. Common options: `-i` (repeatable, files or directories), `--preset tools|sense|omni`, `--model`, `--lang en|zh`, `--set plugin.key=value` (any preset option), `--json`.

### Python

```python
from omni_agent import Agent

agent = Agent(preset="sense", model="gpt-5.5")
r = agent.ask("At what times does accel_z exceed 2 g?", ["examples/data/sensor.csv"])
print(r.answer, r.stats["steps"], r.stats["tokens_in"], r.run_dir)

with agent.conversation(["examples/data/sensor.csv"]) as c:      # several questions on the same files
    c.ask("At what times does accel_z exceed 2 g?")
    c.ask("How long does each event last?")
```

### Inside a coding agent

The Sense tools (`sense_open`, `look`, `listen`, `transcribe`, `series_*`, the experts) and `omni_ask`, a complete Omni-Agent run, are served over MCP by `omni-agent mcp`.

**Claude Code plugin**, which also adds a skill telling Claude Code to open non-text files with `sense_open`, check their metadata, compute with the `series_*` tools and verify expert outputs:

```text
/plugin marketplace add Omni-Verses/Omni-Agent
/plugin install omni-agent@omni-verses
```

**Codex, Cursor and other MCP clients:** `omni-agent mcp config claude|codex|cursor|json` prints a ready-to-paste configuration with the path of your installation. Step-by-step instructions and a one-line check for each client: [docs/coding-agents.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/coding-agents.md). In this mode the calling agent keeps its own loop, so Mind is available only through `omni_ask` with the `omni` preset.

## How it works

- **Sense** opens and perceives the inputs. *Structure cards* report each file's format and metadata, read from the bytes, before the model starts. A *signal engine* queries long numeric series without loading them into the context. *Perception tools* let the model look at frames, slices and views and listen to segments. *Perception experts* detect sound events, count speakers, read text and track objects. The components are organized by eleven data forms, so they apply across modalities.
- **Mind** cross-checks the answer. Two blind replicas solve the task independently; when they disagree with the main agent, a judge in a fresh context re-checks the disputed items on the files, and the main agent revises once.

Everything is a plugin on a small kernel, selected by a YAML preset, so new formats, experts or checks are added without changing the core ([docs/extending.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/extending.md)).

| preset | what it adds | use |
|---|---|---|
| `tools` | a plain tool-using agent: `run_python`, `read_text`, `list_files`, `view_image`, `todo`, sandbox | the baseline in the report |
| `sense` | `tools` + structure cards, signal engine, perception tools and experts | the default for strong models |
| `omni` | `sense` + Mind (2 replicas and a judge), about 3 to 8 times the tokens of `sense` | weaker models, or when errors are costly |

Each run writes a directory with the inputs, the work files, `events.jsonl` (every message, tool call and hook change) and `result.json` (answer, status, token and step counts).

## Results

OmniSense-Bench test split, 150 tasks, mean of three runs. Perception accuracy (%) on all tasks and on the hard tier, which requires content perception that metadata or a few lines of code cannot provide.

| System | GPT-5.4-mini | GPT-5.5 | GPT-6.2-sol | hard: 5.4-mini | hard: 5.5 | hard: 6.2-sol |
|---|---:|---:|---:|---:|---:|---:|
| Native LLM (no tools) | 17.0 | 32.6 | 31.0 | 13.5 | 23.3 | 21.9 |
| Tools-only agent (`--preset tools`) | 65.8 | 92.6 | **98.1** | 45.1 | 76.4 | 94.8 |
| Omni-Agent, Sense (`--preset sense`) | 67.0 | 94.9 | **98.1** | 49.0 | 85.1 | 96.2 |
| Omni-Agent, Sense+Mind (`--preset omni`) | **84.0** | **95.9** | **98.1** | **67.7** | **88.5** | **96.9** |

For reference, a single Claude Code run on Claude Opus 5 reaches 96.2 overall and 84.4 on the hard tier. With GPT-5.4-mini, the Mind comparison and judge used GPT-5.5 (`--set mind.aux_model=gpt-5.5`). Full tables, per-modality results and the cost analysis are in the technical report.

## Model backend

`--provider openai` (default, `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`), `deepseek`, `dashscope` or `openrouter` (keys in `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `OPENROUTER_API_KEY`). `--api auto` (default) uses the Responses API for `gpt-6*` and `gpt-5.6*` models and Chat Completions otherwise. `listen` and `transcribe` call `gpt-audio` and `whisper-1` on the same endpoint.

## The omni-modality atlas

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/atlas.png" width="100%" alt="126 modalities in nine families"></p>

We describe data at three levels: the *modality* (what is measured), the *form* (its axis structure) and the *format* (how the bytes are stored). The atlas lists 126 modalities in nine families, from human senses and instruments to biomedicine, earth observation, motion, astronomy and materials. Every modality maps to one of eleven forms or to a container of them, and Sense is built at the level of forms. Saturated tiles are exercised by OmniSense-Bench. An interactive version is on the [project page](https://omni-verses.github.io/Omni-Agent).

## OmniSense-Bench

OmniSense-Bench is the benchmark behind the results above: 238 tasks (88 dev, 150 test) over 17 categories and more than 100 file extensions, from video, audio and 3D to medical volumes, physiological and seismic signals, satellite imagery, industrial logs and multi-file combinations. About half of the test tasks use real recordings from public datasets, and a hard tier of 32 test tasks demands content perception. Each task is split into scored items: perception items (S1 structure, S2 values, S3 content, S4 cross-modal alignment) and answer items (M1–M3, plus M4 for questions the data cannot answer). A GPT-5.5 extractor reads the final answer and Python compares it with the truth under a stated tolerance.

The benchmark commands run from a source checkout (`git clone` and `pip install -e ".[perception]"`):

```bash
omni-agent bench fetch                                                    # all inputs from Hugging Face (~690 MB), sha256-checked
omni-agent bench run --split test --preset omni --model gpt-5.5 --runs 3   # also: tools, sense, native
omni-agent bench score bench_runs/test_zh                                 # GPT-5.5 extracts, Python compares
omni-agent bench report bench_runs/test_zh/items.csv
```

The questions were written and evaluated in Chinese (`question.zh.md`); English translations (`question.en.md`, `--lang en`) are provided for convenience and were not used for the reported numbers. We checked the released runner, scorer and report against the runs behind the technical report: they reproduce every number of its main table. See [docs/bench.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/bench.md) for the task format, metrics and paper settings, and [bench/DATA_CARD.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/DATA_CARD.md) and [bench/LICENSES.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/LICENSES.md) for provenance and licenses. The inputs of all 238 tasks are on Hugging Face at [Omni-Verses/OmniSense-Bench](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench), released for non-commercial research use (CC BY-NC 4.0); third-party files keep the terms of their sources.

## Documentation

- [Install](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/install.md): pipx, uv, pip, Docker, extras, the perception experts, from source
- [User guide](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/guide.md): backends, commands, presets and cost, run directory, troubleshooting
- [Web app](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/web.md): features, settings, remote use and security
- [Coding agents](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/coding-agents.md): Claude Code, Codex, Cursor and other MCP clients, step by step
- [MCP](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/mcp.md): server options and tools
- [Sense](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/sense.md) and [Mind](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/mind.md): components and tool list
- [Architecture](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/architecture.md), [Configuration](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/configuration.md), [Extending](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/extending.md): kernel, plugins, hooks, every option, writing plugins
- [OmniSense-Bench](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/bench.md): tasks, data, running and scoring

## Development

```bash
git clone https://github.com/Omni-Verses/Omni-Agent.git && cd Omni-Agent
pip install -e ".[dev,mcp,perception]"
pytest                 # offline; expert tests run when OMNI_AGENT_EXPERTS_PYTHON is set
ruff check .
```

See [CONTRIBUTING.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/CONTRIBUTING.md).

## Citation

```bibtex
@article{omniagent2026,
  title   = {Omni-Agent: Scaling LLM Agents to Any Modality},
  author  = {Wu, Shengqiong and Hao, Mingyang and Fei, Hao},
  journal = {arXiv preprint},
  year    = {2026}
}
```

## Acknowledgements

The kernel, plugin and hook design is inspired by [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) (MIT). Omni-Agent is an independent Python implementation and contains no code from it. The perception experts use [AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593), [ECAPA-TDNN (SpeechBrain)](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [webrtcvad](https://github.com/wiseman/py-webrtcvad), [Tesseract](https://github.com/tesseract-ocr/tesseract) and [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics); their licenses apply to the models and libraries (YOLOv8 is AGPL-3.0).

## License

Code: MIT, see [LICENSE](https://github.com/Omni-Verses/Omni-Agent/blob/main/LICENSE). OmniSense-Bench task specifications and synthetic inputs: CC BY 4.0. The inputs archive as a whole: CC BY-NC 4.0 (non-commercial research use), with each third-party file under the terms of its source; see [bench/LICENSES.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/LICENSES.md).

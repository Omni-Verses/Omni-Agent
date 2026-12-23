<div align="center">

# Omni-Agent: Harnessing Agents for Any Modality

[Project page](https://omni-verses.github.io/Omni-Agent) · [Paper](https://arxiv.org/abs/2612.35524) · [OmniSense-Bench](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench) · [User guide](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/guide.md)

[![arXiv](https://img.shields.io/badge/arXiv-2612.35524-B04448)](https://arxiv.org/abs/2612.35524) [![PyPI](https://img.shields.io/pypi/v/omni-agent-harness?color=8A2D3B)](https://pypi.org/project/omni-agent-harness/) ![python](https://img.shields.io/badge/python-3.10%2B-B04448) [![docker](https://img.shields.io/badge/docker-ghcr.io%2Fomni--verses%2Fomni--agent-8A2D3B)](https://github.com/Omni-Verses/Omni-Agent/pkgs/container/omni-agent) [![dataset](https://img.shields.io/badge/%F0%9F%A4%97%20dataset-OmniSense--Bench-E5A548)](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench) ![license](https://img.shields.io/badge/license-MIT-2F7F7A)

</div>

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/teaser.png" width="100%" alt="126 modalities, one agent: Omni-Agent brings omni-modality to any LLM"></p>

The data that people and instruments produce extend far beyond text, images, audio and video: medical volumes, physiological and seismic signals, radar, 3D scans, and their combinations. Native omni-modal models ingest only 15 of the 126 modalities in our atlas, and coding agents open almost any file yet often misread its content: a wrong time base, unit or byte layout still yields plausible numbers.

**Omni-Agent** is an open-source agent harness that lets any OpenAI-compatible LLM perceive, understand and reason over arbitrary modalities without training.

- **Sense** perceives any modality. Modalities form an open set, whereas the data forms that carry them are closed, so Sense attaches its operators to eleven forms.
- **Mind** verifies the answer. Independent trajectories solve the question, and wherever they disagree, the files are measured again.
- **Gains on all ten backbones** we evaluate, GPT and open-weight from 9B to 552B parameters: +10.1 points in hard-tier perception and +8.8 points in overall answer accuracy on average over a tools-only agent.

Use it as a web app, from the command line, from Python, or inside Claude Code, Codex and Cursor.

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

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/architecture.png" width="100%" alt="Architecture: Sense turns files of any form into measurements, an unmodified LLM queries them, and Mind verifies the answer"></p>

- **Sense** converts files of any modality into bounded, verified measurements through four groups of operators. *Structure cards and verified decoding* report each file's format and metadata and test an undeclared layout on the bytes. The *signal engine* keeps long series behind handles that the model queries. *Coarse-to-fine perception* starts from an overview and then looks at regions, slices, frames and views at full resolution and listens to segments. *Perception experts* return evidence on sound events, speakers, text and object tracks.
- **Mind** turns disagreement into new evidence. Two replicas solve the task independently; when they disagree with the main agent, a judge in a fresh context measures the disputed items again on the files, and the main agent revises once.

Everything is a plugin on a small kernel, selected by a YAML preset, so new formats, experts or checks are added without changing the core ([docs/extending.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/extending.md)).

| preset | what it adds | use |
|---|---|---|
| `tools` | a plain tool-using agent: `run_python`, `read_text`, `list_files`, `view_image`, `todo`, sandbox | the baseline |
| `sense` | `tools` + structure cards, signal engine, perception tools and experts | the default for strong backbones |
| `omni` | `sense` + Mind (2 replicas and a judge), about 3 to 8 times the tokens of `sense` | smaller backbones, or when errors are costly |

Each run writes a directory with the inputs, the work files, `events.jsonl` (every message, tool call and hook change) and `result.json` (answer, status, token and step counts).

## Results

Accuracy (%) on the 150 test tasks of OmniSense-Bench. The hard tier requires content perception beyond metadata and simple code. Omni-Agent: `--preset omni` (Sense+Mind).

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/backbones.png" width="100%" alt="Omni-Agent improves perception, hard-tier perception and answer accuracy on ten backbones"></p>

Each cell gives native LLM / tools-only agent / Omni-Agent.

| Backbone | Size (active) | Perception | Hard perception | Answers |
|---|---|:---:|:---:|:---:|
| GPT-5.4-mini |  | 17.0 / 65.8 / **84.0** | 13.5 / 45.1 / **67.7** | 5.7 / 29.4 / **64.6** |
| GPT-5.5 |  | 32.6 / 92.6 / **95.9** | 23.3 / 76.4 / **88.5** | 18.3 / 85.6 / **90.6** |
| GPT-6.2-sol |  | 31.0 / **98.1** / **98.1** | 21.9 / 94.8 / **96.9** | 20.2 / 93.5 / **95.4** |
| DeepSeek-V4.1-Flash | 552B (16B) | 28.7 / 91.0 / **92.6** | 17.7 / 71.9 / **82.3** | 14.3 / 77.4 / **83.4** |
| Qwen3.5-122B-A10B | 122B (10B) | 21.1 / 68.0 / **75.0** | 12.5 / 53.1 / **62.5** | 7.7 / 37.4 / **50.8** |
| GLM-4.6V | 106B (12B) | 15.6 / 39.0 / **46.3** | 6.2 / 34.4 / **39.6** | 6.7 / 16.0 / **18.0** |
| Qwen4-35B-A3B | 35B (3B) | 20.7 / 75.5 / **78.6** | 15.3 / 62.2 / **71.2** | 9.9 / 53.0 / **57.0** |
| Gemma-4-31B | 31B | 13.0 / 64.9 / **72.1** | 7.6 / 47.9 / **56.9** | 5.4 / 32.9 / **44.9** |
| GLM-4.6V-Flash | 9B | 12.7 / 19.7 / **31.1** | 7.3 / 24.7 / **37.5** | 5.3 / 4.2 / **10.3** |
| Qwen3.5-9B | 9B | 16.7 / 51.1 / **52.9** | 12.8 / 39.2 / **47.6** | 5.8 / 18.1 / **20.7** |

With GPT-6.2-sol, Omni-Agent reaches 98.1% perception accuracy and surpasses Claude Code with Claude Opus 5 by 12.5 points in hard-tier perception (96.9% against 84.4%), with 147k input tokens per task against 420k. With GPT-5.4-mini, the Mind comparison and judge use GPT-5.5 (`--set mind.aux_model=gpt-5.5`). Results by modality and system are on the [project page](https://omni-verses.github.io/Omni-Agent/#results).

## Model backend

`--provider openai` (default, `OPENAI_API_KEY`, optional `OPENAI_BASE_URL`), `deepseek`, `dashscope` or `openrouter` (keys in `DEEPSEEK_API_KEY`, `DASHSCOPE_API_KEY`, `OPENROUTER_API_KEY`). `--api auto` (default) uses the Responses API for `gpt-6*` and `gpt-5.6*` models and Chat Completions otherwise. `listen` and `transcribe` call `gpt-audio` and `whisper-1` on the same endpoint.

## The omni-modality atlas

<p align="center"><img src="https://raw.githubusercontent.com/Omni-Verses/Omni-Agent/main/docs/assets/atlas.png" width="80%" alt="The omni-modality atlas: 126 modalities in nine families"></p>

We define *modality* (what is measured, on which object, by which principle), *form* (the axis structure of the data) and *format* (the byte layout) as separate levels of description. The atlas lists 126 modalities in nine families, from human senses and instruments to biomedicine, earth observation, motion, astronomy and materials, and each one maps to one of eleven forms. Each cell shows a typical view, either rendered from an OmniSense-Bench recording or illustrative. Gold outlines mark the 15 multimedia modalities that omni-modal LLMs ingest natively, and gold dots the 86 modalities exercised in the evaluation. An interactive version is on the [project page](https://omni-verses.github.io/Omni-Agent/#atlas).

## OmniSense-Bench

The results above are measured on OmniSense-Bench: 238 tasks (88 dev, 150 test) with 999 scored items over 17 categories and 106 file extensions. It scores the perception of a signal (S1 structure, S2 values, S3 content, S4 cross-modal alignment) separately from the reasoning built on it (M1 to M3, plus M4 for questions the data cannot answer). A GPT-5.5 extractor reads the final answer and Python compares it with the truth under a stated tolerance.

The benchmark commands run from a source checkout (`git clone` and `pip install -e ".[perception]"`):

```bash
omni-agent bench fetch                                                    # all inputs from Hugging Face (~690 MB), sha256-checked
omni-agent bench run --split test --preset omni --model gpt-5.5            # also: tools, sense, native
omni-agent bench score bench_runs/test_zh                                 # GPT-5.5 extracts, Python compares
omni-agent bench report bench_runs/test_zh/items.csv
```

The evaluation uses the Chinese questions (`question.zh.md`); English translations are in `question.en.md` (`--lang en`). The released runner, scorer and report reproduce the numbers of the main table of the paper. See [docs/bench.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/docs/bench.md) for the task format, metrics and paper settings, and [bench/DATA_CARD.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/DATA_CARD.md) and [bench/LICENSES.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/LICENSES.md) for provenance and licenses. The inputs of all 238 tasks are on Hugging Face at [Omni-Verses/OmniSense-Bench](https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench), released for non-commercial research use (CC BY-NC 4.0); third-party files keep the terms of their sources.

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

## Authors and contact

Hao Fei<sup>1</sup>, Mingyang Hao<sup>2</sup>, Tianjie Ju<sup>2</sup>, Bobo Li<sup>2</sup>, Shengqiong Wu<sup>1</sup><br>
<sup>1</sup>University of Oxford, <sup>2</sup>National University of Singapore

Contact: [Hao Fei](https://haofei.vip/), [haofei7419@gmail.com](mailto:haofei7419@gmail.com)

## Citation

```bibtex
@article{omniagent2026,
  title   = {Omni-Agent: Harnessing Agents for Any Modality},
  author  = {Fei, Hao and Hao, Mingyang and Ju, Tianjie and Li, Bobo and Wu, Shengqiong},
  journal = {arXiv preprint arXiv:2612.35524},
  year    = {2026}
}
```

## Acknowledgements

The kernel, plugin and hook design is inspired by [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) (MIT). Omni-Agent is an independent Python implementation and contains no code from it. The perception experts use [AST](https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593), [ECAPA-TDNN (SpeechBrain)](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [webrtcvad](https://github.com/wiseman/py-webrtcvad), [Tesseract](https://github.com/tesseract-ocr/tesseract) and [Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics); their licenses apply to the models and libraries (YOLOv8 is AGPL-3.0).

## License

Code: MIT, see [LICENSE](https://github.com/Omni-Verses/Omni-Agent/blob/main/LICENSE). OmniSense-Bench task specifications and synthetic inputs: CC BY 4.0. The inputs archive as a whole: CC BY-NC 4.0 (non-commercial research use), with each third-party file under the terms of its source; see [bench/LICENSES.md](https://github.com/Omni-Verses/Omni-Agent/blob/main/bench/LICENSES.md).

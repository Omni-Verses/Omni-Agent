# Changelog

## 0.3.0 (2026-12-19)

- Web interface in the warm Omni palette with the Omni mark, in light and dark; plots that an answer
  refers to appear at their place in the text; long conversation titles end with an ellipsis.
- Self-hosted models: `listen` and `transcribe` can use their own endpoints (`audio_base_url`,
  `transcribe_base_url` and key variables), for example a local vLLM server; `max_images` caps the images per
  request; a run that exceeds the context window ends with the status `context_limit`.
- `omni-agent bench`: several processes can share one output directory (one lock file per run); the
  `claude_code_plugin` preset runs Claude Code with the Omni-Agent plugin; `OMNI_AGENT_NATIVE_TIMEOUT_S` sets the
  timeout of native requests; an empty answer scores 0 on every item, and extractor replies without items are
  retried.
- New project page: a 3D wall of modalities to drag, an explorable atlas, and figures and result charts drawn in
  the browser. README and screenshots updated.

## 0.2.0 (2026-12-18)

First release on PyPI, as `omni-agent-harness` (the command stays `omni-agent`, the import `omni_agent`).

- `omni-agent web`: local web interface (standard library server, no external assets). Conversations with
  drag-and-drop upload of files and folders, *Open with Sense* without a model call, live steps with code,
  outputs and images, stop, settings with the API key kept on the server, English and Chinese, light and dark
  theme. Loopback by default; a token is required on other addresses. See docs/web.md.
- OmniSense-Bench (`bench/`, `omni-agent bench`): 238 task specifications (the evaluated Chinese questions,
  English translations, English truth files with the original Chinese answer labels kept separately), the input
  manifest, `fetch` / `verify` / `pack` for the input archive, runners for the presets and the native and Claude
  Code baselines, the scorer (extraction + comparison) and the report. On the stored runs of the paper the scorer
  and report reproduce the item scores and the test table exactly. See docs/bench.md.
- `omni-agent chat` and `Agent.conversation`: several questions on one kernel and one run directory; later turns
  get cards and perception only for newly added files. With `omni`, Mind cross-checks the first question.
- `omni-agent open`: format and perception cards and overview images of files, without a model or API key.
- Claude Code plugin and marketplace (`.claude-plugin/`) with the `omni-sense` skill (`skills/omni-sense/`), also
  usable as a Codex skill.
- `docs/guide.md`: user guide (install tiers, backends, commands, presets and cost, run directory, formats,
  privacy, troubleshooting).
- PyPI package `omni-agent-harness` with the extras `perception`, `mcp`, `all` and `dev`; quick install with
  `pipx` or `uv tool`; the version is read from `omni_agent.__version__`.
- Docker images `ghcr.io/omni-verses/omni-agent` (`latest`: package, ffmpeg, tesseract, amd64 and arm64;
  `full`: also the perception experts and their models, amd64); the default command starts the web UI.
- `omni-agent mcp config claude|codex|cursor|json`: prints a ready-to-paste client configuration with the
  absolute path of the installation and no secrets.
- `docs/install.md` (pipx/uv, pip, extras, experts, Docker, source) and `docs/coding-agents.md` (step-by-step
  setup in Claude Code, Codex, Cursor and other MCP clients, with a check prompt and troubleshooting).
- GitHub Actions: CI (ruff, tests on Python 3.10 to 3.12, build check), PyPI publishing on tags (Trusted
  Publishing), Docker images on tags.

## 0.1.0 (2026-12-17)

First public release.

- Kernel with plugins, services and a hook bus; YAML presets with `extends`, `remove`, `lang` and `class`.
- Base plugins: event-log session, OpenAI-compatible backend (Chat Completions and Responses API, named
  providers, image re-encoding and a per-request image budget), tool registry with parallel calls, generic tools,
  retry, spill, sandbox, image window, agent loop.
- Sense: format cards, series engine, perception adapter (video, audio, 3D, volumes, DICOM, images, PDF;
  `perceive`, `look`, `listen`, `transcribe`) and perception experts (`audio_events`, `diarize`, `ocr`, `track`).
- Mind: independent replicas, auxiliary-model comparison and a one-time adjudicator verdict.
- Presets `tools`, `sense`, `omni` (default), `replica`, `judge` with the evaluated defaults.
- English model-facing texts by default; the evaluated Chinese texts with `lang: zh`.
- CLI (`omni-agent run | doctor | mcp | presets`), Python API (`Agent.ask`), MCP server (stdio).
- `scripts/setup_experts.sh` for the experts environment and model cache; offline test suite.

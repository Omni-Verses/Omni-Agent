# Changelog

## Unreleased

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

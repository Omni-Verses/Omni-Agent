# OmniSense-Bench

OmniSense-Bench has 238 tasks (88 dev, 150 test) that ask questions about data files of many modalities. Each
task has 2 to 6 scored items: perception items (S) about the signal itself and reasoning items (M) built on it.
The tasks, their format and their sources are described in the [data card](../bench/DATA_CARD.md); licenses in
[bench/LICENSES.md](../bench/LICENSES.md).

```bash
omni-agent bench fetch                                            # inputs: ~690 MB download, 852 MB on disk
omni-agent bench run --split test --preset omni --model gpt-5.5 --runs 3
omni-agent bench score bench_runs/test_zh                         # GPT-5.5 extracts the final values
omni-agent bench report bench_runs/test_zh/items.csv              # tables with 95% intervals
```

## Layers and metrics

| layer | sub | asks for |
|---|---|---|
| S (perception) | S1 | structure and metadata: sampling rate, duration, channels, size, voxel spacing, frame rate, point count, units, coordinate reference |
| | S2 | numeric reading: specific decoded values |
| | S3 | content perception: what is seen or heard, how many, where, when |
| | S4 | cross-modal alignment: correspondence between modalities |
| M (reasoning) | M1 | one-step computation |
| | M2 | multi-step or cross-modal reasoning |
| | M3 | domain judgement |
| | M4 | the information is insufficient: the correct answer is not to commit to a value |

Each item scores 0 or 1. Every metric is averaged within a run, then over the runs of a task, then over tasks,
so every task has the same weight.

- **support**: per run, the best S1 score (did the system read the files at all).
- **perception**: mean of the S items (S1-S4).
- **answer M1-3**: mean of the M1-M3 items. M4 is reported separately as **M4 recall**.
- `report --summary` also gives S1-S4, answer given that all S items of the run are correct / not all correct,
  and over-reservation (share of M1-M3 items without a definitive answer).
- Intervals: 95% bootstrap over tasks (2000 resamples, seed 0, drawn in table order). Differences between
  systems are paired: both systems are resampled on the same tasks.

The main table reports, per part (synthetic, real, hard perception, all), support, perception, answer M1-3, M4
recall and the median input tokens per task (including replicas and adjudicator), then the differences of
`sense` and `omni` against `tools` on the same backbone, then the run status counts.

## Scoring

Scoring has two steps, so that the language model never sees the truth:

1. **Extraction** (`omni-agent bench score`): an extraction model (default and paper: `gpt-5.5`, JSON mode)
   reads the question, the list of item keys with their kind (number, choice, list, time format, and the
   choices) and the agent's final answer (first 20000 characters). For every key it returns the value the agent
   gave as its final answer converted to the unit in the key name, whether the answer was definitive, the
   candidate values of a conditional answer, and whether the agent said it could not open the file. The result
   is stored as `extract.json` next to the answer; existing extractions are reused (`--redo` repeats them).
   Runs with the Chinese questions use the extraction prompt of the paper; runs with `--lang en` use its English
   translation.
2. **Comparison** (Python, no model): `numeric` within `abs X` or `rel X` of the truth; `time` as seconds,
   time of day (`HH:MM:SS`), date or ISO 8601, with tolerances in s, min, h or d; `label` by exact match after
   lower-casing and collapsing spaces (ordered lists element by element; booleans as true/false);
   `insufficient` is correct when the answer is not definitive. A run that ends with an empty answer scores 0 on
   every item. Only a definitive value counts, except for items
   with `accept_conditional`, where any value of a conditional answer within tolerance counts.

`score` writes `items.csv` with one row per (run, item): task, part, origin, category, split, model, preset,
lang, run, key, type, layer, sub, difficulty, score, definitive, cannot_open, value, status, steps, tool calls
and tokens (`tok_in_all` adds the replicas and the adjudicator). Runs with status `infra_fail` are not scored;
rerunning `bench run` with the same output directory retries them. Several `bench run` processes can share one output directory on one
machine, for example one per model server (`--set llm.base_url=...`): each run is taken with a lock file next to
its directory, so no run is done twice.

## Running

`omni-agent bench run` runs one system on the tasks of a split (`--split dev|test|all`, `--part
synthetic|real|hard`, `--tasks R101 X203 ...`). Results go to `--out` (default `bench_runs/<split>_<lang>`),
one directory per task and run (`<preset>_<lang>_<model>_r<i>`) with `answer.md`, `meta.json`, the event log,
`result.json` and, for `omni`, `replicas.json` and `gate.json`. Finished runs are skipped, so an interrupted
command can be repeated. Each run works in a fresh directory under `--work-dir` (default: the system temp
directory) that is deleted afterwards (`--keep-work` keeps it).

| `--preset` | system in the paper | what it is |
|---|---|---|
| `native` | A0 | one request, no tools (see below) |
| `claude_code` | A1 | Claude Code in headless mode with its own tools (optional, needs the `claude` CLI) |
| `claude_code_plugin` | A1 + plugin | the same, with the Omni-Agent Claude Code plugin (MCP server and `omni-sense` skill) |
| `tools` | A2 | tool-using agent with a disclosure prompt, no perception layer |
| `sense` | B | `tools` + Sense |
| `omni` | C | `sense` + Mind crosscheck |

Paper settings, which are the preset defaults: 40 steps for the main agent and 30 for replicas and adjudicator,
up to 3 `continue_with` notes per turn (`max_continue`, Mind's verdict), two replicas, `run_python` without
network and with a 120 s limit, long tool outputs spilled above 8000 characters, the last 3 images kept in the
history. `gpt-6*` and `gpt-5.6*` models use the Responses API with medium reasoning effort; other models use
Chat Completions. The questions and all model-facing texts were Chinese (`--lang zh`, the default of
`bench run`).

**Auxiliary model.** Mind uses an auxiliary model to compare the main answer with the replicas and to run the
adjudicator. In the paper this was `gpt-5.5` when the main model was `gpt-5.4-mini`, and the main model itself
otherwise. `--aux-model auto` (default) does the same; `--aux-model none` always uses the main model;
`--aux-model <name>` sets it (`--set mind.aux_model=...` with `omni-agent run`). The extraction model of the
scorer is set separately (`score --extractor-model`, paper: `gpt-5.5` for every system).

**Environment.** `--python` is the interpreter for `run_python` and the Sense workers; it needs the
`perception` extras (`pip install -e ".[perception]"`). `--experts-python` (or `$OMNI_AGENT_EXPERTS_PYTHON`) is
the experts environment from `scripts/setup_experts.sh`. ffmpeg and ffprobe must be on PATH. `omni-agent doctor`
checks all of this. The API key and endpoint come from `OPENAI_API_KEY` and `OPENAI_BASE_URL` (or a `.env` file
in the working directory, or `--env FILE`).

**Native baseline** (`--preset native`): the system prompt asks for one answer line per sub-question. Text files
are inlined (at most 300k characters per file and 600k in total), PNG/JPEG/GIF/WEBP images up to 20 MB are
attached, every other file is listed by name and size only. Audio files are attached only when the model name
contains `audio` (other containers are converted to WAV with ffmpeg). When a request exceeds the context, it is
retried with half the text budget and the status `input_too_large`. The request timeout is 600 s; set `OMNI_AGENT_NATIVE_TIMEOUT_S`
for slower self-hosted servers.

**Claude Code baseline** (`--preset claude_code`, optional): each run copies the inputs to a fresh directory and
calls `claude -p` with the question and a short hint (files are in `inputs/`, no network, state assumptions,
one line per sub-question). Allowed tools: Bash, Read, Glob, Grep, Write, Edit; WebFetch, WebSearch and Agent
are disabled; no MCP servers; only project settings are read, so the user's CLAUDE.md, hooks and plugins are not
used. `--model` is passed to the CLI, `--python` is put first on PATH, `--timeout` (default 1500 s) ends a run
with status `budget_stop`. The paper ran it once per task with Claude Opus 5 (1M context; Claude Code also
used Claude Haiku 4.5 for its own side requests). The environment variables starting with `CLAUDE` or
`ANTHROPIC` are removed for the run; `--api-key-file` passes an API key, otherwise the CLI's own login is used.

**Claude Code with the plugin** (`--preset claude_code_plugin`, optional): the same runs, plus what the Omni-Agent
plugin provides: the `omni-agent` MCP server of this installation (with the run's `--lang`, `--python` and
`--experts-python`) and the `omni-sense` skill in the run directory's `.claude/skills/`. The MCP tools and the Skill
tool are allowed; `omni_ask` is disallowed, so no other agent answers for Claude. listen and transcribe call an
OpenAI-compatible endpoint: `--plugin-env FILE` names a .env file that the MCP server loads itself, so the key is
not written into the run configuration. Needs a checkout of the repository (for the skill file).

### Reproducing the paper

```bash
for m in gpt-5.4-mini gpt-5.5 gpt-6.2-sol; do
  omni-agent bench run --split test --preset native --model $m --runs 3 --parallel 6
  for p in tools sense omni; do
    omni-agent bench run --split test --preset $p --model $m --runs 3 --parallel 5 \
      --python ~/envs/omni-tools/bin/python --experts-python ~/envs/omni-experts/bin/python
  done
done
omni-agent bench run --split test --preset claude_code --model "claude-opus-5[1m]" --runs 1 --parallel 3   # optional
omni-agent bench score bench_runs/test_zh
omni-agent bench report bench_runs/test_zh/items.csv --out results.md
```

Results on the test split (150 tasks, Chinese questions, 3 runs; Claude Code 1 run):

| system | backbone | support | perception | answer M1-3 | M4 recall | tokens (median) |
|---|---|---|---|---|---|---|
| A0 native | gpt-5.4-mini | 0.19 [0.13, 0.26] | 0.17 [0.13, 0.21] | 0.06 [0.03, 0.09] | 0.79 [0.71, 0.87] | 0k |
| A0 native | gpt-5.5 | 0.38 [0.30, 0.46] | 0.33 [0.27, 0.39] | 0.18 [0.13, 0.24] | 0.89 [0.82, 0.95] | 0k |
| A0 native | gpt-6.2-sol | 0.36 [0.29, 0.44] | 0.31 [0.25, 0.37] | 0.20 [0.14, 0.27] | 0.96 [0.91, 1.00] | 0k |
| A1 Claude Code | claude-opus-5 | 0.98 [0.95, 1.00] | 0.96 [0.94, 0.98] | 0.94 [0.90, 0.97] | 0.33 [0.22, 0.45] | 420k |
| A2 tools | gpt-5.4-mini | 0.90 [0.86, 0.94] | 0.66 [0.62, 0.70] | 0.29 [0.24, 0.35] | 0.34 [0.25, 0.43] | 36k |
| A2 tools | gpt-5.5 | 1.00 [1.00, 1.00] | 0.93 [0.90, 0.95] | 0.86 [0.81, 0.90] | 0.34 [0.24, 0.44] | 85k |
| A2 tools | gpt-6.2-sol | 1.00 [1.00, 1.00] | 0.98 [0.97, 0.99] | 0.93 [0.90, 0.96] | 0.76 [0.67, 0.85] | 35k |
| B sense | gpt-5.4-mini | 0.90 [0.85, 0.94] | 0.67 [0.62, 0.72] | 0.34 [0.28, 0.40] | 0.32 [0.23, 0.41] | 53k |
| B sense | gpt-5.5 | 1.00 [1.00, 1.00] | 0.95 [0.92, 0.97] | 0.89 [0.85, 0.93] | 0.38 [0.29, 0.48] | 94k |
| B sense | gpt-6.2-sol | 1.00 [1.00, 1.00] | 0.98 [0.97, 0.99] | 0.95 [0.92, 0.97] | 0.78 [0.70, 0.87] | 48k |
| C omni | gpt-5.4-mini | 0.97 [0.94, 0.99] | 0.84 [0.80, 0.87] | 0.65 [0.59, 0.70] | 0.34 [0.25, 0.43] | 440k |
| C omni | gpt-5.5 | 1.00 [1.00, 1.00] | 0.96 [0.94, 0.98] | 0.91 [0.86, 0.95] | 0.43 [0.34, 0.53] | 333k |
| C omni | gpt-6.2-sol | 1.00 [0.99, 1.00] | 0.98 [0.97, 0.99] | 0.95 [0.93, 0.98] | 0.79 [0.71, 0.87] | 147k |

The released scorer and report reproduce these numbers exactly from the stored runs of the paper (item scores
of all 24299 test (run, item) rows, every cell of the per-part tables including intervals and token medians).
New runs vary from run to run; compare systems with the paired differences rather than with single numbers.

**Cost.** Input tokens include cached tokens. One run over the 150 test tasks used about 92M input and 4.6M
output tokens for `omni` with gpt-5.5 (also about 92M input with gpt-5.4-mini, 48M with gpt-6.2-sol), about 29M
input for `sense` and 24M for `tools` with gpt-5.5, and about 5M for `native`. Extraction costs one gpt-5.5 request per
run (a few thousand tokens). The median run took about 3 minutes for `omni` and 2.5 minutes for `sense` with
gpt-5.5; `--parallel` sets how many tasks run at once.

### English questions

`--lang en` runs the English translation with English prompts and tool texts, and the scorer then uses the
English extraction prompt and answer labels. The translation was made with GPT-5.5 and checked automatically
(numbers, file names, units, enumeration markers and answer labels must carry over), but it was not used for the
paper's numbers; results on it are not comparable with the table above.

## Data

The inputs are not in git. `omni-agent bench fetch` downloads one tar.gz archive (`--url`, or
`$OMNI_BENCH_DATA_URL`; the default points to the published dataset), keeps it in
`$OMNI_AGENT_CACHE/bench/`, and unpacks only the files listed in `bench/manifest.json` into
`bench/tasks/<ID>/inputs/`, checking the sha256 of each file before moving it into place. `--archive FILE` uses
a local copy; `--tasks` limits the download to some tasks' files (the archive is still downloaded whole).
`omni-agent bench verify` checks the files on disk (`--quick`: sizes only).

The benchmark directory is `bench/` of the source checkout; `--bench-dir` or `$OMNI_BENCH_DIR` points elsewhere.

Maintainers build the archive and the manifest from a tasks tree that has the inputs:

```bash
omni-agent bench pack --src /path/to/tasks --out /path/outside/the/repo
```

The archive is deterministic (sorted members, zero timestamps and owners), so packing the same files again gives
the same sha256.

## Differences from the research scripts

The runners and the scorer follow the research scripts of the paper. Verified offline on the stored runs: the
extraction requests are byte-identical for all 5550 test runs, the item scores are identical for all 24299 rows,
the report reproduces every number of the paper's table, the native baseline builds identical requests, and the
agent sees the same file list for all 238 tasks. Changes:

- Preset names: `tools`, `sense`, `omni` instead of the research names; `report` maps the research names when it
  reads old CSV files.
- `truth.json` is in English; the original Chinese answer labels are in `labels.zh.json` and are used for
  `--lang zh`, so extraction and comparison are unchanged. The `set` column is replaced by `part`, and
  `items.csv` gains a `lang` column.
- Endpoints and keys come from the environment instead of a fixed `.env` path; the extraction model is an option.
- Run directories keep `result.json` in addition to the research files and include the language in their name.
- The aggregation does not need pandas.

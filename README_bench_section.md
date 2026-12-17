<!-- Proposed README section for OmniSense-Bench. Insert after "MCP server" and add
     "- [OmniSense-Bench](docs/bench.md): tasks, data, running and scoring" to the Documentation list. -->

## OmniSense-Bench

OmniSense-Bench is the benchmark used to evaluate Omni-Agent: 238 tasks (88 dev, 150 test) with questions about
files of many modalities (signals, audio, video, 3D, medical volumes, geoscience, industrial logs, documents),
each scored on perception items (structure, values, content, cross-modal alignment) and reasoning items.

```bash
omni-agent bench fetch                                                   # input files (~690 MB), sha256-checked
omni-agent bench run --split test --preset omni --model gpt-5.5 --runs 3  # also: tools, sense, native
omni-agent bench score bench_runs/test_zh                                # GPT-5.5 extracts, Python compares
omni-agent bench report bench_runs/test_zh/items.csv
```

On the test split with gpt-5.5, `omni` reaches 0.96 perception and 0.91 answer accuracy, against 0.93 and 0.86
for the same model with plain tools; with gpt-5.4-mini the gains are 0.18 (perception) and 0.35 (answer). See
[docs/bench.md](docs/bench.md) for the metrics, the paper settings and the full table, and
[bench/DATA_CARD.md](bench/DATA_CARD.md) and [bench/LICENSES.md](bench/LICENSES.md) for the data. Some inputs
are licensed for non-commercial use only.

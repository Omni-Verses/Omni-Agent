# Mind: crosscheck

Mind targets answer correctness. A single agent run on a perception-heavy task can misread a format, a unit or
a frame and still answer confidently; independent runs of the same agent rarely make the same mistake. Mind
(plugin `mind`, in the `omni` preset) turns that into a check:

```
turn.start ─┬─ main agent ─────────────────────────────── first final answer ─┐
            ├─ replica 1 (preset replica, own dir, no access to the main run) ┤
            └─ replica 2                                                       ┤
                                                                               v
                         auxiliary model compares the final conclusions per sub-question
                                     │ all agree / no comparable answer   │ a replica gives a different clear conclusion
                                     v                                    v
                               answer accepted            adjudicator (preset judge, fresh context) gets the question,
                                                          every side's answer and run_python code, verifies against
                                                          the files and writes a verdict
                                                                          │
                                                          verdict -> main agent (continue_with), which keeps its
                                                          answer only if it can show a concrete error in the verdict
```

Details:

- Replicas start at `turn.start` in background threads, in `<run>__rep1`, `<run>__rep2` with a copy of
  `inputs/`. They are full Sense agents with a step budget of `replica_max_steps` (30).
- At the main agent's first final answer, Mind waits for the replicas (at most `replica_wait_s`), then asks the
  auxiliary model (`aux_model`, default: the main model) for a JSON comparison. Numbers agree within 2% (or
  the precision the question asks for; counts must match), categories, names and orders must match, and a
  missing conclusion on one side counts as a disagreement only when the other side has a clear one.
- On disagreement, the adjudicator runs in `<run>__judge` with `work/main_code.py`, `work/replica1_code.py`,
  ... and the same tools. It decides by verification, not by majority. Its model is `aux_model` unless
  `judge_self` is set.
- The verdict is returned once as `continue_with`; the main agent then gives its final answer again. There is
  no second round.
- Children inherit the main agent's model endpoint and settings, `lang`, the tool and experts interpreters, the
  perception models, and run `run_python` without network access unless `network: true`.

Files: `replicas.json` (status, answer, stats and wall time of each replica and of the adjudicator),
`gate.json` (comparison items and the decision). `result.json` reports the token usage of the children under
`stats.children`.

Cost: the `omni` preset runs three agents in parallel, plus the comparison and, on disagreement, the
adjudicator. Use the `sense` preset when a single agent is enough.

| option | default | meaning |
|---|---|---|
| `replicas` | 2 | number of replicas (0 disables Mind) |
| `replica_preset`, `judge_preset` | `replica`, `judge` | presets of the child agents |
| `replica_max_steps`, `judge_max_steps` | 30, 30 | step budgets |
| `replica_wait_s` | 1800 | maximum wait for the replicas |
| `aux_model` | main model | model for the comparison and the adjudicator |
| `judge_self` | false | adjudicate with the main model even if `aux_model` is set |
| `python` | main `base_tools.python` | tool interpreter of the children |
| `network` | false | network access in the children's `run_python` |

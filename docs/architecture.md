# Architecture

For installation and day-to-day use, see the [user guide](guide.md).

Omni-Agent is a small kernel plus plugins. The kernel knows nothing about models, tools or modalities; every
feature (the model backend, the agent loop, the tools, Sense, Mind) is a plugin selected by a YAML preset.

```
omni-agent run / chat / Agent.ask / Agent.conversation / MCP omni_ask
        |
        v
app.build(preset, run_dir, overrides, lang)
        |  resolves extends/remove, injects run_dir and lang into every plugin config
        v
Kernel ── services:  session  llm  tools  loop
       ── hooks:     turn.start  request.before  tool.before  tool.after  turn.end.before  turn.end ...
       ── plugins:   session llm tools base_tools retry spill sandbox image_window
                     cards engine perceive experts            (Sense)
                     mind                                     (Mind)
                     loop
```

## Kernel

- `Kernel.use(PluginClass, config)` registers a plugin; `start()` runs `setup()` in dependency order
  (`requires`), keeping preset order among independent plugins; `shutdown()` calls `dispose()` in reverse order.
- Services: a plugin publishes an object with `ctx.provide(name, obj)`; others fetch it with `ctx.get(name)`.
  Plugins never import each other.
- Hooks: `ctx.on(hook, fn, order)`. Notify hooks only observe. Intercept hooks receive a read-only payload and
  may return a dict replacing the fields the hook declares mutable, or `Block(reason)` where blocking is allowed.
  Callbacks run in ascending `order`; every change is traced into the event log.
- `Plugin.options` maps each config key to `(default, help)`; `settings(ctx)` fills defaults and rejects unknown
  keys. The [configuration reference](configuration.md) is generated from these tables.

## Hooks

| hook | kind | mutable | when |
|---|---|---|---|
| `turn.start` | intercept | files, notes | question and files arrived; notes are appended to the first message |
| `step.start` | notify | | start of every step |
| `request.before` | intercept | messages, tools | before each model request |
| `request.after` | notify | | after a model response |
| `request.error` | intercept | action, wait_s | after a failed request (retry or abort) |
| `tool.before` | intercept, can block | call | before each tool call |
| `tool.progress` | notify | | while a long tool call runs |
| `tool.after` | intercept | result | after each tool call |
| `turn.end.before` | intercept | answer, continue_with | the model gave a final answer; `continue_with` asks for more steps |
| `turn.end` | notify | | the turn ended |
| `subagent.spawn`, `subagent.done` | notify | | reserved for plugins that run sub-agents (not fired by the built-in plugins) |

Built-in handlers, in firing order:

| hook | order | plugin | effect |
|---|---|---|---|
| `turn.start` | 10 | cards | appends the format cards of `inputs/` |
| `turn.start` | 15 | perceive | appends perception cards, remembers overview images |
| `turn.start` | 50, 60 | mind | records the question; launches the replicas |
| `request.before` | 50 | image_window | keeps the last `keep_last` viewed images, replaces older ones by a note |
| `request.before` | 60 | perceive | attaches the overview images to the first user message |
| `request.error` | | retry | exponential back-off for rate-limit, server, timeout and network errors |
| `tool.before` | 0 | sandbox | blocks paths and code that reach outside the run directory |
| `tool.after` | 10 | spill | writes long results to `artifacts/` and keeps head and tail |
| `turn.end.before` | 50 | mind | compares with the replicas, runs the adjudicator, returns `continue_with` once |
| `turn.end` | 50, 61, 62 | mind, perceive, experts | write `replicas.json`/`gate.json`, `perceive.json`, `experts.json` |

## One turn

1. `turn.start`: the first user message is the question, the list of input files and the notes added by plugins.
2. Each step: `request.before` -> model request (with retries) -> tool calls run in parallel (up to
   `tools.parallel`), each through `tool.before` / `tool.after` -> results go back to the model. Images that a
   tool returns (`view_image`, `look`, `perceive`, plots) are attached to the next user message.
3. When the model answers without tool calls, `turn.end.before` may return `continue_with` (at most
   `loop.max_continue` times per turn); the text is added as a harness note and the loop continues.
4. At `loop.max_steps` (or `max_tokens_total`) the model is asked once more, without tools, for a final answer
   (`status: budget_stop`).

## Run directory

```
runs/<time>-<preset>-<id>/
  inputs/          copies of the input files
  work/            working directory of run_python; views/ holds overview images and look results
  artifacts/       full text of spilled tool results
  home/            HOME of run_python
  events.jsonl     the event log (every message, tool call, hook change, error)
  result.json      answer, status, stats (tokens, steps, tool calls), preset, model
  perceive.json, experts.json, replicas.json, gate.json
```

Mind creates temporary sibling directories `<run>__rep1`, `<run>__rep2` and `<run>__judge`; they are removed at
shutdown, and their results are kept in `replicas.json`.

## Language

`lang` (`en` default, `zh`) is a preset key, a `build()` argument and a CLI option. It selects
`prompts/<lang>/` and every model-facing string (tool descriptions, tool results, notes, worker output). The
`zh` texts are those of the evaluated research system; `en` is a faithful translation. Mind passes `lang` to the
replica and adjudicator agents.

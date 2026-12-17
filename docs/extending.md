# Extending

Everything is a plugin, so extending Omni-Agent means writing a plugin and adding it to a preset.

## A plugin

```python
# my_ext/units.py
from omni_agent.base.tools import Tool, ToolError
from omni_agent.kernel import Plugin


class UnitsPlugin(Plugin):
    name = "units"
    requires = ("tools",)
    options = {"note": (True, "remind the model to state units")}

    def setup(self, ctx):
        c = self.settings(ctx)                      # defaults filled in, unknown keys rejected
        ctx.get("tools").register(Tool(
            "convert", "Convert a value between units, e.g. value=3, src='ft', dst='m'.",
            {"type": "object", "properties": {"value": {"type": "number"}, "src": {"type": "string"},
                                              "dst": {"type": "string"}},
             "required": ["value", "src", "dst"]},
            self.convert))
        if c["note"]:
            ctx.on("turn.start", lambda p: {"notes": p["notes"] + ("State the unit of every number.",)})

    def convert(self, args, tctx):
        table = {("ft", "m"): 0.3048, ("m", "ft"): 1 / 0.3048}
        f = table.get((args["src"], args["dst"]))
        if f is None:
            raise ToolError(f"cannot convert {args['src']} to {args['dst']}; supported: {sorted(table)}")
        return f"{args['value'] * f:.6g} {args['dst']}"
```

- `setup()` gets a `Context`: `ctx.config` (the plugin's config, plus `run_dir` and `lang`), `ctx.get(service)`,
  `ctx.provide(name, obj)`, `ctx.on(hook, fn, order)`.
- A tool function takes `(args, tool_context)` and returns a string, a dict or a `ToolResult`. Raise
  `ToolError` with a message that tells the model how to fix the call. To show images, return
  `ToolResult(call_id, True, text, data={"attach_images": ["work/plot.png"]})` with paths relative to `run_dir`.
- Hook callbacks return `None` (no change) or a dict with the mutable fields to replace (see
  [architecture.md](architecture.md) for the hook list); `tool.before` callbacks may return `Block(reason)`.
- `dispose()` is called at shutdown.

## Adding it to a preset

```yaml
# my_preset.yaml
extends: sense
plugins:
  - id: units
    class: my_ext.units:UnitsPlugin
    config: {note: true}
  - id: loop                       # re-list loop so it stays last; its config is replaced as a whole
    config:
      system_prompt: [system, disclose, sense_engine, sense_perceive, sense_experts, ./my_prompt.md]
      max_steps: 40
```

```bash
omni-agent run "..." -i data/ --preset my_preset.yaml
```

or, from Python, without a `class` entry: `Agent("my_preset.yaml", plugins={"units": UnitsPlugin})`.

A plugin id that already exists in the parent replaces that plugin, which is how the built-in plugins are
swapped (for example a different `llm` backend). `remove: [experts]` drops a parent plugin.

## Prompts

`loop.system_prompt` is a list of prompt names (looked up in `omni_agent/prompts/<lang>/<name>.md`) or paths to
`.md` files (relative to the working directory), joined in order.

## Model-facing text and languages

Built-in plugins keep every string the model can see in a `Text` table (`omni_agent/i18n.py`) with `en` and
`zh` entries; `Text` refuses tables whose languages have different keys. New plugins can do the same and pick
the language from `ctx.config["lang"]`.

## Testing

`tests/fake_llm.py` provides a scripted fake model. Build a kernel with
`build(preset, run_dir, extra_plugins={"llm": FakeLLMPlugin(FakeLLM([...]))})` and run a turn without network
access; see `tests/test_loop.py` and `tests/test_e2e.py`.

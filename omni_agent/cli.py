"""Command line interface.

    omni-agent run "How many tone bursts are there?" -i examples/data/tones.wav
    omni-agent run "..." -i data_dir --preset sense --model gpt-5.5 --lang en
    omni-agent doctor
    omni-agent mcp
    omni-agent presets
    omni-agent bench run --split test --preset omni --model gpt-5.5     (see docs/bench.md)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from . import Agent, __version__
from .base.llm import LLMError, load_dotenv


def parse_sets(items: list[str]) -> dict:
    """``["mind.replicas=3", "loop.max_steps=20"]`` -> ``{"mind": {"replicas": 3}, "loop": {"max_steps": 20}}``."""
    out: dict[str, dict] = {}
    for s in items or []:
        key, sep, val = s.partition("=")
        pid, dot, opt = key.partition(".")
        if not sep or not dot or not pid or not opt:
            raise SystemExit(f"--set expects plugin.key=value, got {s!r}")
        out.setdefault(pid, {})[opt] = yaml.safe_load(val)
    return out


def _env(a) -> None:
    if a.env:
        if not load_dotenv(a.env):
            raise SystemExit(f"env file not found: {a.env}")
    else:
        load_dotenv(Path.cwd() / ".env")


def cmd_run(a) -> int:
    from .app import load_preset
    _env(a)
    question = sys.stdin.read() if a.question == "-" else a.question
    overrides = parse_sets(a.set)
    present = {it["id"] for it in load_preset(a.preset)["plugins"]}
    unknown = sorted(set(overrides) - present)
    if unknown:
        raise SystemExit(f"--set names plugins that are not in preset {a.preset!r}: {unknown}")
    agent = Agent(a.preset, model=a.model, lang=a.lang, provider=a.provider, base_url=a.base_url, api=a.api,
                  python=a.python, experts_python=a.experts_python, max_steps=a.max_steps, runs_dir=a.runs_dir,
                  overrides=overrides)
    r = agent.ask(question, a.input, run_dir=a.run_dir)
    if a.json:
        print(json.dumps({"answer": r.answer, "status": r.status, "error": r.error, "stats": r.stats,
                          "run_dir": str(r.run_dir)}, ensure_ascii=False, indent=1, default=str))
    else:
        st = r.stats
        print(r.answer)
        print(f"\n[{r.status}] run dir: {r.run_dir}\nsteps {st.get('steps')} | llm calls {st.get('llm_calls')} | "
              f"tool calls {st.get('tool_calls')} (errors {st.get('tool_errors')}) | tokens in {st.get('tokens_in')} "
              f"(cached {st.get('tokens_cached')}) out {st.get('tokens_out')} | {st.get('wall_s')} s"
              + (f" | replicas+judge tokens in {st['children']['tokens_in']} out {st['children']['tokens_out']}"
                 if st.get("children") else ""), file=sys.stderr)
        if r.error:
            print(f"error: {r.error}", file=sys.stderr)
    return 0 if r.status == "ok" else 1


def cmd_doctor(a) -> int:
    from .doctor import run
    _env(a)
    return run(a.python, a.experts_python)


def cmd_mcp(a) -> int:
    _env(a)
    try:
        from .mcp.server import serve
    except ImportError as e:
        raise SystemExit(f"the MCP server needs the mcp package: pip install 'omni-agent[mcp]' ({e})") from None
    serve(workdir=a.workdir, lang=a.lang, python=a.python, experts_python=a.experts_python, model=a.model)
    return 0


def cmd_presets(a) -> int:
    from .app import list_presets, load_preset
    for name in list_presets():
        spec = load_preset(name)
        print(f"{name:8s} " + " ".join(it["id"] for it in spec["plugins"]))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="omni-agent", description="Omni-Agent: perceive any modality, answer, cross-check.")
    p.add_argument("--version", action="version", version=f"omni-agent {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="answer one question about some files")
    r.add_argument("question", help="the question; '-' reads it from stdin")
    r.add_argument("-i", "--input", action="append", default=[], metavar="PATH",
                   help="input file or directory, copied into the run's inputs/ (repeatable)")
    r.add_argument("--preset", default="omni", help="tools | sense | omni (default) | path to a preset YAML")
    r.add_argument("--model", help="model name (default: $OMNI_AGENT_MODEL, then the preset's model)")
    r.add_argument("--lang", choices=["en", "zh"], help="language of prompts and tool texts (default: en)")
    r.add_argument("--provider", help="openai | deepseek | dashscope | openrouter")
    r.add_argument("--base-url", help="OpenAI-compatible endpoint (default: $OPENAI_BASE_URL)")
    r.add_argument("--api", choices=["chat", "responses", "auto"], help="API flavour (default: auto)")
    r.add_argument("--python", help="interpreter for run_python and the Sense workers (default: this interpreter)")
    r.add_argument("--experts-python", help="interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON)")
    r.add_argument("--max-steps", type=int, help="step budget of the main agent")
    r.add_argument("--set", action="append", default=[], metavar="PLUGIN.KEY=VALUE",
                   help="override any preset option, e.g. --set mind.replicas=3 (repeatable; YAML values)")
    r.add_argument("--run-dir", help="run directory (default: a new directory under --runs-dir)")
    r.add_argument("--runs-dir", default="runs", help="parent of new run directories (default: ./runs)")
    r.add_argument("--env", help=".env file to load (default: ./.env if present)")
    r.add_argument("--json", action="store_true", help="print the result as JSON")
    r.set_defaults(fn=cmd_run)

    d = sub.add_parser("doctor", help="check dependencies, expert models and API configuration")
    d.add_argument("--python", help="tool interpreter to check (default: this interpreter)")
    d.add_argument("--experts-python", help="experts interpreter to check (default: $OMNI_AGENT_EXPERTS_PYTHON)")
    d.add_argument("--env", help=".env file to load (default: ./.env if present)")
    d.set_defaults(fn=cmd_doctor)

    m = sub.add_parser("mcp", help="serve the Sense tools over MCP (stdio)")
    m.add_argument("--workdir", help="directory for views and run files (default: under $OMNI_AGENT_CACHE)")
    m.add_argument("--lang", choices=["en", "zh"], help="language of tool texts (default: en)")
    m.add_argument("--python", help="interpreter for the Sense workers (default: this interpreter)")
    m.add_argument("--experts-python", help="interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON)")
    m.add_argument("--model", help="model for omni_ask, listen and transcribe (default: $OMNI_AGENT_MODEL, then gpt-5.5)")
    m.add_argument("--env", help=".env file to load (default: ./.env if present)")
    m.set_defaults(fn=cmd_mcp)

    ps = sub.add_parser("presets", help="list presets and their plugins")
    ps.set_defaults(fn=cmd_presets)

    from .bench.cli import add_parser as add_bench_parser
    add_bench_parser(sub)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except (FileNotFoundError, KeyError, ValueError, LLMError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

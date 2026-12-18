"""Command line interface.

    omni-agent run "How many tone bursts are there?" -i examples/data/tones.wav
    omni-agent run "..." -i data_dir --preset sense --model gpt-5.5 --lang en
    omni-agent chat -i examples/data/sensor.csv          (several questions, one history)
    omni-agent open examples/data/tones.wav              (cards and overview images, no model call)
    omni-agent web                                       (local web UI at http://127.0.0.1:3080)
    omni-agent doctor
    omni-agent mcp
    omni-agent presets
    omni-agent bench run --split test --preset omni --model gpt-5.5     (see docs/bench.md)
"""
from __future__ import annotations

import argparse
import json
import shlex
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


def _agent(a) -> Agent:
    from .app import load_preset
    overrides = parse_sets(a.set)
    present = {it["id"] for it in load_preset(a.preset)["plugins"]}
    unknown = sorted(set(overrides) - present)
    if unknown:
        raise SystemExit(f"--set names plugins that are not in preset {a.preset!r}: {unknown}")
    return Agent(a.preset, model=a.model, lang=a.lang, provider=a.provider, base_url=a.base_url, api=a.api,
                 python=a.python, experts_python=a.experts_python, max_steps=a.max_steps, runs_dir=a.runs_dir,
                 overrides=overrides)


def _stats_line(st: dict) -> str:
    return (f"steps {st.get('steps')} | llm calls {st.get('llm_calls')} | tool calls {st.get('tool_calls')} "
            f"(errors {st.get('tool_errors')}) | tokens in {st.get('tokens_in')} (cached {st.get('tokens_cached')}) "
            f"out {st.get('tokens_out')} | {st.get('wall_s')} s"
            + (f" | replicas+judge tokens in {st['children']['tokens_in']} out {st['children']['tokens_out']}"
               if st.get("children") else ""))


def cmd_run(a) -> int:
    _env(a)
    question = sys.stdin.read() if a.question == "-" else a.question
    agent = _agent(a)
    r = agent.ask(question, a.input, run_dir=a.run_dir)
    if a.json:
        print(json.dumps({"answer": r.answer, "status": r.status, "error": r.error, "stats": r.stats,
                          "run_dir": str(r.run_dir)}, ensure_ascii=False, indent=1, default=str))
    else:
        print(r.answer)
        print(f"\n[{r.status}] run dir: {r.run_dir}\n{_stats_line(r.stats)}", file=sys.stderr)
        if r.error:
            print(f"error: {r.error}", file=sys.stderr)
    return 0 if r.status == "ok" else 1


CHAT_HELP = """Type a question and press Enter. Commands:
  /add PATH [PATH ...]   copy more files or directories into the conversation
  /files                 list the files the agent can read
  /run                   print the run directory
  /help                  show this help
  /exit                  end the conversation (also Ctrl-D)"""


def cmd_chat(a) -> int:
    _env(a)
    try:
        import readline  # noqa: F401  (line editing and history for input())
    except ImportError:
        pass
    conv = _agent(a).conversation(a.input, run_dir=a.run_dir)
    print(f"Omni-Agent {__version__} chat | preset {a.preset} | run dir {conv.run_dir}\n{CHAT_HELP}", file=sys.stderr)
    if conv.files:
        print("files: " + ", ".join(conv.files), file=sys.stderr)
    status = 0
    try:
        while True:
            try:
                line = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                print(file=sys.stderr)
                break
            if not line:
                continue
            word, _, rest = line.partition(" ")
            if word in ("/exit", "/quit"):
                break
            if word == "/help":
                print(CHAT_HELP, file=sys.stderr)
                continue
            if word == "/run":
                print(conv.run_dir)
                continue
            if word == "/files":
                print("\n".join(conv.files) or "(no files)")
                continue
            if word == "/add":
                try:
                    new = conv.add(shlex.split(rest))
                except (FileNotFoundError, ValueError) as e:
                    print(f"error: {e}", file=sys.stderr)
                    continue
                print("added: " + (", ".join(new) or "(nothing new)"), file=sys.stderr)
                continue
            try:
                r = conv.ask(line)
            except KeyboardInterrupt:
                print("\ninterrupted; the conversation ends here (run dir kept)", file=sys.stderr)
                status = 130
                break
            print(r.answer)
            print(f"\n[{r.status}] turn {conv.turns} | conversation so far: {_stats_line(r.stats)}", file=sys.stderr)
            if r.error:
                print(f"error: {r.error}", file=sys.stderr)
    finally:
        conv.close()
    print(f"run dir: {conv.run_dir}", file=sys.stderr)
    return status


def cmd_open(a) -> int:
    from . import new_run_dir
    from .sense.overview import Opener
    missing = [p for p in a.path if not Path(p).expanduser().exists()]
    if missing:
        raise FileNotFoundError(f"input not found: {', '.join(missing)}")
    out = Path(a.out) if a.out else new_run_dir(a.runs_dir, "open")
    with Opener(out, lang=a.lang, python=a.python) as op:
        for i, p in enumerate(a.path):
            text, images = op.open(p, detail=a.detail)
            if i:
                print("\n" + "-" * 72 + "\n")
            print(text)
            if images:
                print(f"\noverview images ({len(images)}):\n" + "\n".join(f"  {x}" for x in images))
    print(f"\nviews and plots written under {op.out_dir}", file=sys.stderr)
    return 0


def cmd_doctor(a) -> int:
    from .doctor import run
    _env(a)
    return run(a.python, a.experts_python)


def cmd_mcp(a) -> int:
    if getattr(a, "mcp_cmd", None) == "config":
        from .mcp.config import notes, render
        print(render(a.client, name=a.name, experts_python=a.experts_python, key=not a.no_key, scope=a.scope))
        for n in notes(a.client, key=not a.no_key, experts_python=a.experts_python):
            print(f"note: {n}", file=sys.stderr)
        return 0
    _env(a)
    try:
        from .mcp.server import serve
    except ImportError as e:
        raise SystemExit(f"the MCP server needs the mcp package: pip install 'omni-agent-harness[mcp]' ({e})") from None
    serve(workdir=a.workdir, lang=a.lang, python=a.python, experts_python=a.experts_python, model=a.model)
    return 0


def cmd_web(a) -> int:
    import os

    from .web import serve
    _env(a)
    token = a.token or os.environ.get("OMNI_AGENT_WEB_TOKEN") or None
    try:
        serve(host=a.host, port=a.port, open_browser=not a.no_open, runs_dir=a.runs_dir, lang=a.lang, python=a.python,
              experts_python=a.experts_python, token=token, max_upload_mb=a.max_upload_mb, verbose=a.verbose)
    except OSError as e:
        raise SystemExit(f"error: could not start the web server on {a.host}:{a.port} ({e})") from None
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

    def agent_args(q, default_preset: str):
        q.add_argument("-i", "--input", action="append", default=[], metavar="PATH",
                       help="input file or directory, copied into the run's inputs/ (repeatable)")
        q.add_argument("--preset", default=default_preset,
                       help=f"tools | sense | omni | path to a preset YAML (default: {default_preset})")
        q.add_argument("--model", help="model name (default: $OMNI_AGENT_MODEL, then the preset's model)")
        q.add_argument("--lang", choices=["en", "zh"], help="language of prompts and tool texts (default: en)")
        q.add_argument("--provider", help="openai | deepseek | dashscope | openrouter")
        q.add_argument("--base-url", help="OpenAI-compatible endpoint (default: $OPENAI_BASE_URL)")
        q.add_argument("--api", choices=["chat", "responses", "auto"], help="API flavour (default: auto)")
        q.add_argument("--python", help="interpreter for run_python and the Sense workers (default: this interpreter)")
        q.add_argument("--experts-python", help="interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON)")
        q.add_argument("--max-steps", type=int, help="step budget of the main agent (per question in chat)")
        q.add_argument("--set", action="append", default=[], metavar="PLUGIN.KEY=VALUE",
                       help="override any preset option, e.g. --set mind.replicas=3 (repeatable; YAML values)")
        q.add_argument("--run-dir", help="run directory (default: a new directory under --runs-dir)")
        q.add_argument("--runs-dir", default="runs", help="parent of new run directories (default: ./runs)")
        q.add_argument("--env", help=".env file to load (default: ./.env if present)")

    r = sub.add_parser("run", help="answer one question about some files")
    r.add_argument("question", help="the question; '-' reads it from stdin")
    agent_args(r, "omni")
    r.add_argument("--json", action="store_true", help="print the result as JSON")
    r.set_defaults(fn=cmd_run)

    c = sub.add_parser("chat", help="ask several questions about some files in one conversation")
    agent_args(c, "sense")
    c.set_defaults(fn=cmd_chat)

    o = sub.add_parser("open", help="print the format and perception cards of files and write overview images "
                                    "(no model call, no API key)")
    o.add_argument("path", nargs="+", help="file or directory (a DICOM series: its directory)")
    o.add_argument("--detail", action="store_true", help="longer format cards (more rows, attributes and fields)")
    o.add_argument("--out", help="directory for the overview images (default: a new directory under --runs-dir)")
    o.add_argument("--runs-dir", default="runs", help="parent of new output directories (default: ./runs)")
    o.add_argument("--lang", choices=["en", "zh"], help="language of the cards (default: en)")
    o.add_argument("--python", help="interpreter for the Sense workers (default: this interpreter)")
    o.set_defaults(fn=cmd_open)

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
    msub = m.add_subparsers(dest="mcp_cmd", metavar="{config}")
    mc = msub.add_parser("config", help="print a ready-to-paste client configuration for this installation")
    mc.add_argument("client", choices=["claude", "codex", "cursor", "json"],
                    help="claude: a `claude mcp add` command; codex: TOML for ~/.codex/config.toml; "
                         "cursor / json: an mcpServers JSON object")
    mc.add_argument("--name", default="omni-agent", help="server name in the client (default: omni-agent)")
    mc.add_argument("--experts-python", help="experts interpreter to put in the config "
                                             "(default: $OMNI_AGENT_EXPERTS_PYTHON if set)")
    mc.add_argument("--no-key", action="store_true", help="leave out OPENAI_API_KEY (only listen, transcribe and "
                                                          "omni_ask need it)")
    mc.add_argument("--scope", default="user", choices=["user", "project", "local"],
                    help="Claude Code scope (default: user, every project)")
    mc.set_defaults(fn=cmd_mcp)

    w = sub.add_parser("web", help="local web interface: upload files, open them with Sense, chat with the agent")
    w.add_argument("--host", default="127.0.0.1", help="address to bind (default: 127.0.0.1; other addresses need a token)")
    w.add_argument("--port", type=int, default=3080, help="port (default: 3080)")
    w.add_argument("--no-open", action="store_true", help="do not open a browser")
    w.add_argument("--token", help="access token (default: $OMNI_AGENT_WEB_TOKEN; generated on non-loopback addresses)")
    w.add_argument("--runs-dir", default="runs", help="where conversations are saved (default: ./runs)")
    w.add_argument("--lang", choices=["en", "zh"], help="default language of the interface and the prompts (default: en)")
    w.add_argument("--python", help="interpreter for run_python and the Sense workers (default: this interpreter)")
    w.add_argument("--experts-python", help="interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON)")
    w.add_argument("--max-upload-mb", type=int, default=1024, help="largest accepted file in MB (default: 1024)")
    w.add_argument("--env", help=".env file to load (default: ./.env if present)")
    w.add_argument("--verbose", action="store_true", help="log every HTTP request")
    w.set_defaults(fn=cmd_web)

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

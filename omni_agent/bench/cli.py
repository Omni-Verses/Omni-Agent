"""``omni-agent bench ...`` subcommands."""
from __future__ import annotations

import sys
from pathlib import Path

from . import default_bench_dir


def _bench_dir(a) -> Path:
    return Path(a.bench_dir).expanduser() if a.bench_dir else default_bench_dir()


def _manifest(a):
    from .data import load_manifest
    return load_manifest(Path(a.manifest) if a.manifest else _bench_dir(a) / "manifest.json")


def _tasks(a):
    from .tasks import list_tasks
    return list_tasks(_bench_dir(a), split=getattr(a, "split", None), part=getattr(a, "part", None),
                      ids=getattr(a, "tasks", None) or None)


def _env(a) -> None:
    from ..base.llm import load_dotenv
    if getattr(a, "env", None):
        if not load_dotenv(a.env):
            raise SystemExit(f"env file not found: {a.env}")
    else:
        load_dotenv(Path.cwd() / ".env")


def cmd_list(a) -> int:
    for t in _tasks(a):
        tr = t.truth("en")
        have = t.inputs.is_dir() and any(t.inputs.iterdir())
        print(f"{t.id:6s} {tr.get('split', ''):5s} {tr.get('part', ''):9s} {tr.get('category', ''):11s} "
              f"items={len(tr['items'])} inputs={'yes' if have else 'no'}")
    return 0


def cmd_fetch(a) -> int:
    from .data import fetch
    tasks = set(a.tasks) if a.tasks else None
    r = fetch(_bench_dir(a), _manifest(a), url=a.url, archive=a.archive, cache_dir=a.cache_dir, force=a.force, tasks=tasks)
    print(f"ok {len(r['ok'])}, missing {len(r['missing'])}, bad {len(r['bad'])}")
    for n in (r["missing"] + r["bad"])[:20]:
        print("  ", n)
    return 0 if not r["missing"] and not r["bad"] else 1


def cmd_verify(a) -> int:
    from .data import verify
    r = verify(_bench_dir(a), _manifest(a), set(a.tasks) if a.tasks else None, quick=a.quick)
    print(f"ok {len(r['ok'])}, missing {len(r['missing'])}, bad {len(r['bad'])}")
    for n in (r["missing"] + r["bad"])[:20]:
        print("  ", n)
    return 0 if not r["missing"] and not r["bad"] else 1


def cmd_pack(a) -> int:
    from .data import pack, write_manifest
    ids = [t.id for t in _tasks(a)]
    m = pack(a.src, a.out, ids)
    write_manifest(m, Path(a.manifest) if a.manifest else _bench_dir(a) / "manifest.json")
    print(f"{m['n_files']} files, {m['total_size'] / 2**20:.0f} MB -> {Path(a.out) / m['archive']['file']} "
          f"({m['archive']['size'] / 2**20:.0f} MB, sha256 {m['archive']['sha256']})")
    return 0


def cmd_run(a) -> int:
    from ..cli import parse_sets
    from .runner import paper_aux_model, run_all
    _env(a)
    tasks = _tasks(a)
    if a.lang == "en":
        print("note: the English questions are machine translations; the paper's numbers use --lang zh", file=sys.stderr)
    out = Path(a.out or f"bench_runs/{a.split or 'all'}_{a.lang}")
    kw = {}
    if a.preset in ("claude_code", "claude_code_plugin"):
        key = Path(a.api_key_file).expanduser().read_text().strip() if a.api_key_file else None
        kw = {"timeout_s": a.timeout, "python": a.python, "api_key": key,
              "work_root": Path(a.work_dir) if a.work_dir else None}
        if a.preset == "claude_code_plugin":
            kw.update(plugin_env=a.plugin_env, experts_python=a.experts_python)
    elif a.preset != "native":
        aux = paper_aux_model(a.model) if a.aux_model == "auto" else None if a.aux_model == "none" else a.aux_model
        kw = {"aux_model": aux, "python": a.python, "experts_python": a.experts_python, "overrides": parse_sets(a.set),
              "work_root": Path(a.work_dir) if a.work_dir else None, "keep_work": a.keep_work}
    done = run_all(tasks, a.preset, a.model, a.runs, out, lang=a.lang, parallel=a.parallel, **kw)
    print(f"{len(done)} runs written to {out}")
    return 0


def cmd_score(a) -> int:
    from .score import extract_all, score_runs, write_csv
    from .tasks import tasks_root
    _env(a)
    tdir = tasks_root(_bench_dir(a))
    if not a.no_extract:
        extract_all(a.runs_dir, tdir, model=a.extractor_model, redo=a.redo, parallel=a.parallel)
    rows = score_runs(a.runs_dir, tdir)
    if not rows:
        print("no scored runs (missing extract.json?)", file=sys.stderr)
        return 1
    out = Path(a.out or Path(a.runs_dir) / "items.csv")
    write_csv(rows, out)
    print(f"{len(rows)} item rows -> {out}")
    return 0


def cmd_report(a) -> int:
    from .report import read_rows, summary_table, table
    rows = read_rows(a.csv)
    split = None if a.split == "all" else a.split
    if a.tasks:
        rows = [r for r in rows if r["task"] in set(a.tasks)]
    text = summary_table(rows, split, a.by) if (a.summary or a.by) else table(rows, split)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


def add_parser(sub) -> None:
    b = sub.add_parser("bench", help="OmniSense-Bench: fetch data, run, score, report (see docs/bench.md)")
    bs = b.add_subparsers(dest="bench_cmd", required=True)

    def common(p, tasks=True):
        p.add_argument("--bench-dir", help="benchmark directory with tasks/ and manifest.json "
                                           "(default: $OMNI_BENCH_DIR, else bench/ of the checkout)")
        if tasks:
            p.add_argument("--tasks", nargs="+", help="task ids (default: all tasks of the split)")
        return p

    p = common(bs.add_parser("list", help="list tasks"))
    p.add_argument("--split", choices=["dev", "test", "all"], default="all")
    p.add_argument("--part", choices=["synthetic", "real", "hard"])
    p.set_defaults(fn=cmd_list)

    p = common(bs.add_parser("fetch", help="download the input files and verify them against the manifest"))
    p.add_argument("--url", help="archive URL (default: $OMNI_BENCH_DATA_URL, else the published dataset)")
    p.add_argument("--archive", help="use a local archive instead of downloading")
    p.add_argument("--cache-dir", help="where the downloaded archive is kept (default: $OMNI_AGENT_CACHE/bench)")
    p.add_argument("--manifest", help="manifest file (default: <bench-dir>/manifest.json)")
    p.add_argument("--force", action="store_true", help="re-extract files that are already present and correct")
    p.set_defaults(fn=cmd_fetch)

    p = common(bs.add_parser("verify", help="check the input files against the manifest"))
    p.add_argument("--manifest", help="manifest file (default: <bench-dir>/manifest.json)")
    p.add_argument("--quick", action="store_true", help="compare sizes only")
    p.set_defaults(fn=cmd_verify)

    p = common(bs.add_parser("run", help="run a system on the tasks"))
    p.add_argument("--split", choices=["dev", "test", "all"], default="test")
    p.add_argument("--part", choices=["synthetic", "real", "hard"])
    p.add_argument("--preset", default="omni",
                   help="tools | sense | omni (default) | a preset YAML | native (no tools) | claude_code (Claude Code CLI) | "
                        "claude_code_plugin (Claude Code CLI with the Omni-Agent plugin)")
    p.add_argument("--model", default="gpt-5.5")
    p.add_argument("--runs", type=int, default=1, help="repetitions per task (the paper used 3)")
    p.add_argument("--lang", choices=["zh", "en"], default="zh",
                   help="question and prompt language (zh: as evaluated in the paper; en: machine translation)")
    p.add_argument("--parallel", type=int, default=4)
    p.add_argument("--out", help="runs directory (default: bench_runs/<split>_<lang>)")
    p.add_argument("--aux-model", default="auto",
                   help="model for Mind's comparison and adjudicator: auto (paper setting: gpt-5.5 when --model is "
                        "gpt-5.4-mini, else the main model) | none (the main model) | a model name")
    p.add_argument("--python", help="interpreter for run_python and the Sense workers")
    p.add_argument("--experts-python", help="interpreter of the experts environment (default: $OMNI_AGENT_EXPERTS_PYTHON)")
    p.add_argument("--set", action="append", default=[], metavar="PLUGIN.KEY=VALUE", help="override a preset option")
    p.add_argument("--work-dir", help="where run directories are created during a run (default: system temp)")
    p.add_argument("--keep-work", action="store_true", help="keep the full run directories (inputs and work files)")
    p.add_argument("--timeout", type=int, default=1500, help="claude_code only: time limit per run in seconds")
    p.add_argument("--api-key-file", help="claude_code only: file with an Anthropic API key (default: the CLI's login)")
    p.add_argument("--plugin-env", help="claude_code_plugin only: .env file the Omni-Agent MCP server loads for "
                                        "listen / transcribe (the key is not copied anywhere)")
    p.add_argument("--env", help=".env file to load (default: ./.env if present)")
    p.set_defaults(fn=cmd_run)

    p = common(bs.add_parser("score", help="extract the final values of every run and score them"), tasks=False)
    p.add_argument("runs_dir")
    p.add_argument("--extractor-model", default="gpt-5.5", help="extraction model (the paper used gpt-5.5)")
    p.add_argument("--redo", action="store_true", help="extract again even when extract.json exists")
    p.add_argument("--no-extract", action="store_true", help="only compare existing extract.json files")
    p.add_argument("--parallel", type=int, default=12)
    p.add_argument("--out", help="CSV of item rows (default: <runs_dir>/items.csv)")
    p.add_argument("--env", help=".env file to load (default: ./.env if present)")
    p.set_defaults(fn=cmd_score)

    p = bs.add_parser("report", help="result tables from item CSVs")
    p.add_argument("csv", nargs="+")
    p.add_argument("--split", choices=["dev", "test", "all"], default="test")
    p.add_argument("--tasks", nargs="+", help="only these tasks")
    p.add_argument("--summary", action="store_true", help="plain aggregate metrics instead of the paper table")
    p.add_argument("--by", help="with --summary: group by a column (part, category, difficulty, origin)")
    p.add_argument("--out", help="also write the markdown to this file")
    p.set_defaults(fn=cmd_report)

    p = common(bs.add_parser("pack", help="maintainers: build the inputs archive and manifest from a tasks tree"))
    p.add_argument("--src", required=True, help="tasks directory that has <task>/inputs/")
    p.add_argument("--out", required=True, help="output directory for the archive (outside the repository)")
    p.add_argument("--manifest", help="where to write the manifest (default: <bench-dir>/manifest.json)")
    p.set_defaults(fn=cmd_pack, split=None, part=None)


"""Metrics and result tables from item rows (``items.csv`` written by ``omni-agent bench score``).

Every metric is averaged within a run, then over the runs of a task, then over tasks (each task has the same
weight):

- support: S1 items, best score per run (1 if the system read any structural fact of the files)
- perception: S items (S1-S4)
- answer: M1-M3 items (M4, the "information is insufficient" items, is reported separately as M4 recall)
- answer | perception all correct / with errors: M1-M3 restricted to runs whose S items are all / not all correct
- over-reservation: share of M1-M3 items without a definitive answer (mean over item rows)

95% intervals bootstrap the tasks (2000 resamples, numpy ``default_rng(0)`` drawn in table order); paired
differences resample the same tasks for both systems.
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict

import numpy as np

PART_ORDER = [("synthetic", "Synthetic"), ("real", "Real"), ("hard", "Hard perception"), (None, "All")]
SYSTEM_ORDER = ["native", "claude_code", "claude_code_plugin", "tools", "sense", "omni"]
SYSTEM_NAME = {"native": "A0 native", "claude_code": "A1 Claude Code", "claude_code_plugin": "A1 + Omni-Agent plugin",
               "tools": "A2 tools", "sense": "B sense", "omni": "C omni"}
RESEARCH_PRESETS = {"bare_hint": "tools", "sense_v51": "sense", "omni_v11": "omni"}
BACKBONE_ORDER = ["gpt-5.4-mini", "gpt-5.5", "gpt-6.2-sol", "claude-opus-5"]
B = 2000


def read_rows(paths) -> list[dict]:
    rows = []
    for p in paths:
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["score"] = float(r["score"])
                r["definitive"] = int(float(r["definitive"] or 0))
                r["preset"] = RESEARCH_PRESETS.get(r["preset"], r["preset"])
                r.setdefault("lang", "zh")
                r["lang"] = r["lang"] or "zh"
                if not r.get("part") and r.get("set"):
                    from .score import PART_OF_SET
                    r["part"] = PART_OF_SET.get(r["set"])
                rows.append(r)
    return rows


def _mean(xs):
    return sum(xs) / len(xs) if xs else math.nan


def per_task(rows, select, reduce="mean") -> dict[str, float]:
    """``{task: value}``: rows passing ``select`` reduced per (task, run) by mean or max, then averaged per task."""
    g = defaultdict(list)
    for r in rows:
        if select(r):
            g[(r["task"], r["run"])].append(r["score"])
    t = defaultdict(list)
    for (task, _), v in sorted(g.items()):
        t[task].append(max(v) if reduce == "max" else _mean(v))
    return {k: _mean(v) for k, v in t.items()}


METRICS = {
    "support": (lambda r: r["layer"] == "S" and r["sub"] == "S1", "max"),
    "perception": (lambda r: r["layer"] == "S", "mean"),
    "answer": (lambda r: r["layer"] == "M" and r["sub"] != "M4", "mean"),
    "m4": (lambda r: r["layer"] == "M" and r["sub"] == "M4", "mean"),
}


def metric(rows, name) -> dict[str, float]:
    sel, red = METRICS[name]
    return per_task(rows, sel, red)


def summary(rows) -> dict:
    """The aggregate metrics of one system (no intervals)."""
    out = {}
    pt = lambda d: (_mean(list(d.values())), len(d))
    out["support"] = pt(metric(rows, "support"))[0]
    out["perception"], out["n_tasks"] = pt(metric(rows, "perception"))
    for k in ("S1", "S2", "S3", "S4"):
        out[k] = pt(per_task(rows, lambda r, k=k: r["layer"] == "S" and r["sub"] == k))[0]
    out["answer"] = pt(metric(rows, "answer"))[0]
    s_all = defaultdict(lambda: 1.0)
    for r in rows:
        if r["layer"] == "S":
            s_all[(r["task"], r["run"])] = min(s_all[(r["task"], r["run"])], r["score"])
    has_s = {(r["task"], r["run"]) for r in rows if r["layer"] == "S"}
    ans = [r for r in rows if r["layer"] == "M" and r["sub"] != "M4" and (r["task"], r["run"]) in has_s]
    out["answer|S all correct"] = pt(per_task([r for r in ans if s_all[(r["task"], r["run"])] == 1], lambda r: True))[0]
    out["answer|S with errors"] = pt(per_task([r for r in ans if s_all[(r["task"], r["run"])] < 1], lambda r: True))[0]
    out["m4"] = pt(metric(rows, "m4"))[0]
    m = [r for r in rows if r["layer"] == "M" and r["sub"] != "M4"]
    out["over_reservation"] = _mean([1 - r["definitive"] for r in m])
    return out


class Bootstrap:
    def __init__(self, seed: int = 0, n: int = B):
        self.rng, self.n = np.random.default_rng(seed), n

    def ci(self, v):
        v = np.asarray(list(v), dtype=float)
        if len(v) == 0:
            return math.nan, math.nan, math.nan
        bs = v[self.rng.integers(0, len(v), (self.n, len(v)))].mean(1)
        return v.mean(), *np.percentile(bs, [2.5, 97.5])


def fmt(m, lo, hi):
    return "–" if math.isnan(m) else f"{m:.2f} [{lo:.2f}, {hi:.2f}]"


def system_key(r) -> tuple[str, str, str]:
    bb = "claude-opus-5" if r["preset"] in ("claude_code", "claude_code_plugin") and r["model"] in ("default", "opus") else r["model"]
    return r["preset"], bb, r["lang"]


def _order(keys):
    def k(x):
        s, b, lang = x
        si = SYSTEM_ORDER.index(s) if s in SYSTEM_ORDER else len(SYSTEM_ORDER)
        bi = BACKBONE_ORDER.index(b) if b in BACKBONE_ORDER else len(BACKBONE_ORDER)
        return si, s, lang != "zh", lang, bi, b
    return sorted(keys, key=k)


def _label(key):
    s, b, lang = key
    return SYSTEM_NAME.get(s, s) + ("" if lang == "zh" else f" ({lang})")


def table(rows, split: str | None = "test", title: str = "OmniSense-Bench results") -> str:
    """Markdown tables per part (synthetic, real, hard perception, all): support, perception, answer M1-3, M4
    recall and the median input tokens per task (main agent plus replicas and adjudicator), with 95% intervals;
    then the paired differences of sense and omni against tools on the same backbone; then run status counts."""
    if split:
        rows = [r for r in rows if r["split"] == split]
    boot = Bootstrap()
    by_sys = defaultdict(list)
    for r in rows:
        by_sys[system_key(r)].append(r)
    systems = _order(by_sys)
    out = [f"# {title}", "",
           "Task means with 95% bootstrap intervals over tasks. Answer counts M1-M3; M4 (saying that the information "
           "is insufficient) is reported separately. Tokens: median over tasks of the input tokens per run, including "
           "replicas and adjudicator.", ""]
    for part, pname in PART_ORDER:
        sub = rows if part is None else [r for r in rows if r["part"] == part]
        n = len({r["task"] for r in sub})
        out += [f"## {pname} ({n} tasks)", "",
                "| system | backbone | runs | support | perception | answer M1-3 | M4 recall | tokens (median) |",
                "|---|---|---|---|---|---|---|---|"]
        for key in systems:
            g = [r for r in sub if system_key(r) == key]
            first = {}
            for r in g:
                first.setdefault((r["task"], r["run"]), float(r["tok_in_all"] or 0))
            per = defaultdict(list)
            for (t, _), v in first.items():
                per[t].append(v)
            tok = float(np.median([_mean(v) for v in per.values()])) if per else math.nan
            nruns = len({r["run"] for r in g})
            cells = [fmt(*boot.ci(metric(g, k).values())) for k in ("support", "perception", "answer", "m4")]
            out.append(f"| {_label(key)} | {key[1]} | {nruns} | " + " | ".join(cells) +
                       f" | {'–' if math.isnan(tok) else f'{tok / 1000:.0f}k'} |")
        out += ["", "Paired differences against A2 tools (same backbone, same tasks):", "",
                "| comparison | backbone | Δ perception | Δ answer M1-3 |", "|---|---|---|---|"]
        for key in systems:
            s, b, lang = key
            base = ("tools", b, lang)
            if s not in ("sense", "omni") or base not in by_sys:
                continue
            row = []
            for k in ("perception", "answer"):
                x = metric([r for r in sub if system_key(r) == key], k)
                y = metric([r for r in sub if system_key(r) == base], k)
                j = sorted(set(x) & set(y))
                row.append(fmt(*boot.ci([x[t] - y[t] for t in j])))
            out.append(f"| {_label(key)} − A2 tools | {b} | " + " | ".join(row) + " |")
        out.append("")
    status = defaultdict(lambda: defaultdict(set))
    for r in rows:
        status[system_key(r)][r["status"]].add((r["task"], r["run"]))
    names = sorted({s for v in status.values() for s in v})
    out += ["## Run status (task x run counts)", "", "| system | backbone | " + " | ".join(names) + " |",
            "|---|---|" + "---|" * len(names)]
    for key in systems:
        out.append(f"| {_label(key)} | {key[1]} | " + " | ".join(str(len(status[key].get(s, ()))) for s in names) + " |")
    return "\n".join(out) + "\n"


def summary_table(rows, split: str | None = None, by: str | None = None) -> str:
    """Plain aggregate metrics per system (optionally per value of a column such as part or difficulty)."""
    if split:
        rows = [r for r in rows if r["split"] == split]
    cols = ["support", "perception", "n_tasks", "S1", "S2", "S3", "S4", "answer", "answer|S all correct",
            "answer|S with errors", "m4", "over_reservation"]
    groups = [None] if not by else sorted({r[by] for r in rows if r.get(by)})
    out = []
    for gv in groups:
        sub = rows if gv is None else [r for r in rows if r[by] == gv]
        by_sys = defaultdict(list)
        for r in sub:
            by_sys[system_key(r)].append(r)
        out += [f"## {by}={gv}" if gv is not None else "## all", "",
                "| system | backbone | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        for key in _order(by_sys):
            s = summary(by_sys[key])
            out.append(f"| {_label(key)} | {key[1]} | " + " | ".join(
                str(s[c]) if c == "n_tasks" else ("–" if math.isnan(s[c]) else f"{s[c]:.2f}") for c in cols) + " |")
        out.append("")
    return "\n".join(out)

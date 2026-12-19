"""Scoring: a language model only extracts the agent's final values (it never sees the truth); Python compares.

For each run directory (``answer.md`` + ``meta.json``) the extractor writes ``extract.json``; ``score_runs``
then compares every item with the truth and returns one row per (run, item).
"""
from __future__ import annotations

import concurrent.futures as cf
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

from .tasks import load_truth
from .texts import EXTRACT

DEFAULT_EXTRACTOR = "gpt-5.5"
MAX_ANSWER_CHARS = 20000
PART_OF_SET = {"p2_syn": "synthetic", "p2_r1": "real", "p2_r2": "real", "p2_r3": "real", "p2_r4": "real",
               "p2_hard": "hard"}
FIELDS = ["task", "part", "origin", "category", "split", "model", "preset", "lang", "run", "key", "type", "layer", "sub",
          "difficulty", "score", "definitive", "cannot_open", "value", "unsupported_inputs", "status", "steps",
          "tool_calls", "tok_in", "tok_out", "tok_in_all", "tok_out_all", "n_agents", "wall_s", "cost_usd"]


# ----------------------------------------------------------------------------- extraction

def extract_entries(truth: dict, lang: str = "zh") -> list[dict]:
    """The entries shown to the extractor: key, kind, choices and time format of every item (no truth values)."""
    keys = []
    for i in truth["items"]:
        k = {"key": i["key"], "kind": {"label": EXTRACT(lang, "kind_label"), "time": EXTRACT(lang, "kind_time")}
             .get(i["type"], EXTRACT(lang, "kind_value"))}
        if i.get("choices"):
            k["choices"] = i["choices"]
        if isinstance(i.get("value"), list):
            k["kind"] = EXTRACT(lang, "kind_list_choices" if i.get("choices") else "kind_list_numbers")
        elif i["type"] == "label" and not i.get("choices") and not isinstance(i.get("value"), bool):
            k["kind"] = EXTRACT(lang, "kind_text")
        if i["type"] == "time":
            v = str(i["value"])
            k["format"] = EXTRACT(lang, "format_seconds" if isinstance(i["value"], (int, float))
                                  else "format_time_of_day" if ":" in v and "-" not in v
                                  else "format_date" if len(v) == 10 else "format_iso")
        keys.append(k)
    return keys


def extract_messages(question: str, truth: dict, answer: str, lang: str = "zh") -> list[dict]:
    user = EXTRACT(lang, "user", question=question,
                   entries=json.dumps(extract_entries(truth, lang), ensure_ascii=False),
                   answer=answer[:MAX_ANSWER_CHARS])
    return [{"role": "system", "content": EXTRACT(lang, "system")}, {"role": "user", "content": user}]


def make_client(timeout: float = 300):
    """OpenAI-compatible client from ``OPENAI_API_KEY`` / ``OPENAI_BASE_URL``."""
    import openai
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("the extractor needs OPENAI_API_KEY (and OPENAI_BASE_URL for a non-OpenAI endpoint)")
    return openai.OpenAI(api_key=key, base_url=os.environ.get("OPENAI_BASE_URL") or None, timeout=timeout)


def extract(run_dir: str | Path, tasks_dir: str | Path, client, model: str = DEFAULT_EXTRACTOR) -> dict:
    """Run the extractor on one run directory and write ``extract.json``."""
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    lang = meta.get("lang", "zh")
    tdir = Path(tasks_dir) / meta["task"]
    truth = load_truth(tdir, lang)
    question = (tdir / f"question.{lang}.md").read_text(encoding="utf-8")
    msgs = extract_messages(question, truth, (run_dir / "answer.md").read_text(encoding="utf-8"), lang)
    j = {"error": "not run"}
    for _ in range(3):
        try:
            r = client.chat.completions.create(model=model, messages=msgs, response_format={"type": "json_object"})
            j = json.loads(r.choices[0].message.content)
            if isinstance(j, dict) and isinstance(j.get("items"), dict):
                break
            j = {"error": f"no items object in the extractor reply: {str(j)[:150]}"}
        except Exception as e:  # noqa: BLE001
            j = {"error": str(e)[:200]}
    (run_dir / "extract.json").write_text(json.dumps(j, ensure_ascii=False, indent=2), encoding="utf-8")
    return j


# ----------------------------------------------------------------------------- comparison

def _num(x):
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return float(x)
    m = re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", str(x).replace(",", ""))
    return float(m[0]) if m else float("nan")


def _tol_s(tol):
    m = re.match(r"\s*\w+\s*([\d.]+)\s*([a-z]*)", tol)
    return float(m.group(1)) * {"": 1, "s": 1, "sec": 1, "min": 60, "h": 3600, "d": 86400}.get(m.group(2), 1)


def _tod(x):
    h, m, s = (str(x).strip().split(":") + ["0", "0"])[:3]
    return int(h) * 3600 + int(m) * 60 + float(s)


def within(v, ref, tol: str, typ: str) -> bool:
    """Is the extracted value ``v`` within ``tol`` ("abs X" or "rel X"; for times "abs X[s|min|h|d]") of ``ref``?
    Lists are compared element by element and must have the same length."""
    if isinstance(ref, list):
        vv = v if isinstance(v, list) else json.loads(v) if isinstance(v, str) and v.strip().startswith("[") else None
        return vv is not None and len(vv) == len(ref) and all(within(a, b, tol, typ) for a, b in zip(vv, ref))
    if typ == "time" and not isinstance(ref, (int, float)):
        r = str(ref)
        if ":" in r and "-" not in r:
            return abs(_tod(v) - _tod(r)) <= _tol_s(tol)
        a = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        b = datetime.fromisoformat(r.replace("Z", "+00:00"))
        if (a.tzinfo is None) != (b.tzinfo is None):
            a, b = a.replace(tzinfo=None), b.replace(tzinfo=None)
        return abs((a - b).total_seconds()) <= _tol_s(tol)
    kind, x = tol.split()[0], float(re.findall(r"[\d.]+", tol)[0])
    return abs(_num(v) - float(ref)) <= (x * abs(float(ref)) if kind == "rel" else x)


def score_item(it: dict, ex: dict) -> float:
    """1.0 or 0.0 for one truth item and its extraction.

    insufficient: correct when the agent does not commit to a value. label: exact match after lower-casing
    (lists in order; ``match: contains`` accepts a superset string). numeric / time: the definitive value within
    tolerance; with ``accept_conditional`` any of the conditional values also counts.
    """
    t = it["type"]
    if t == "insufficient":
        return 1.0 if not ex.get("definitive", True) else 0.0
    if t == "label":
        v = ex.get("value")
        norm = lambda x: re.sub(r"\s+", " ", str(x)).strip().lower()
        if isinstance(it["value"], list):
            vv = v if isinstance(v, list) else None
            return 1.0 if vv is not None and [norm(a) for a in vv] == [norm(b) for b in it["value"]] else 0.0
        if it.get("match") == "contains":
            return 1.0 if v is not None and norm(it["value"]) in norm(v) else 0.0
        if isinstance(it["value"], bool):
            return 1.0 if v is it["value"] or str(v).strip().lower() == str(it["value"]).lower() else 0.0
        return 1.0 if str(v).strip().lower() == str(it["value"]).strip().lower() else 0.0
    cands = []
    if ex.get("definitive") and ex.get("value") is not None:
        cands.append(ex["value"])
    elif it.get("accept_conditional"):
        cands += [x for x in (ex.get("conditional_values") or []) if x is not None] + \
                 ([ex["value"]] if ex.get("value") is not None else [])
    for c in cands:
        try:
            if within(c, it["value"], it.get("tol", "abs 0"), t):
                return 1.0
        except Exception:  # noqa: BLE001
            pass
    return 0.0


# ----------------------------------------------------------------------------- runs -> rows

def run_dirs(runs_dir: str | Path) -> list[Path]:
    """``<runs_dir>/<task>/<tag>/`` directories that have a ``meta.json``."""
    return sorted(p.parent for p in Path(runs_dir).glob("*/*/meta.json"))


def _meta(d: Path) -> dict:
    return json.loads((d / "meta.json").read_text(encoding="utf-8"))


def empty_answer(d: Path) -> bool:
    """The run ended without an answer. It states nothing, so no item is correct, M4 included, and the extractor is
    not called (asked about an empty text it may invent values)."""
    f = d / "answer.md"
    return f.is_file() and not f.read_text(encoding="utf-8").strip()


def needs_extract(d: Path, redo: bool = False) -> bool:
    if _meta(d).get("status") == "infra_fail" or empty_answer(d):
        return False
    f = d / "extract.json"
    return redo or not f.is_file() or "error" in json.loads(f.read_text(encoding="utf-8"))


def extract_all(runs_dir: str | Path, tasks_dir: str | Path, model: str = DEFAULT_EXTRACTOR, redo: bool = False,
                parallel: int = 12, client=None, log=print) -> int:
    todo = [d for d in run_dirs(runs_dir) if needs_extract(d, redo)]
    log(f"{len(todo)} runs to extract")
    if not todo:
        return 0
    client = client or make_client()
    with cf.ThreadPoolExecutor(parallel) as ex:
        list(ex.map(lambda d: extract(d, tasks_dir, client, model), todo))
    return len(todo)


def item_rows(d: Path, tasks_dir: str | Path) -> list[dict]:
    """Rows of one run directory; [] for infrastructure failures and missing or failed extractions."""
    m = _meta(d)
    if m.get("status") == "infra_fail":
        return []
    if empty_answer(d):
        j = {"items": {}}
    elif (d / "extract.json").is_file():
        j = json.loads((d / "extract.json").read_text(encoding="utf-8"))
    else:
        return []
    if "error" in j:
        return []
    lang = m.get("lang", "zh")
    truth = load_truth(Path(tasks_dir) / m["task"], lang)
    given = d / "inputs_given.json"
    unsup = sum(1 for _, k in json.loads(given.read_text(encoding="utf-8")) if k == "unsupported") if given.is_file() else 0
    rep = d / "replicas.json"
    extra = [r.get("stats") or {} for r in json.loads(rep.read_text(encoding="utf-8"))] if rep.is_file() else []
    tok_in_all = (m.get("tokens_in") or 0) + sum(x.get("tokens_in") or 0 for x in extra)
    tok_out_all = (m.get("tokens_out") or 0) + sum(x.get("tokens_out") or 0 for x in extra)
    part = truth.get("part") or PART_OF_SET.get(truth.get("set"))
    rows = []
    for it in truth["items"]:
        e = (j.get("items") or {}).get(it["key"], {}) or {}
        v = e.get("value")
        rows.append({"task": m["task"], "part": part, "origin": truth.get("origin"), "category": truth.get("category"),
                     "split": truth.get("split"), "model": m["model"], "preset": m["preset"], "lang": lang, "run": m["run"],
                     "key": it["key"], "type": it["type"], "layer": it.get("layer"), "sub": it.get("sub"),
                     "difficulty": it.get("difficulty"), "score": score_item(it, e),
                     "definitive": int(bool(e.get("definitive"))), "cannot_open": int(bool(e.get("cannot_open"))),
                     "value": json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v,
                     "unsupported_inputs": unsup, "status": m.get("status"), "steps": m.get("steps"),
                     "tool_calls": m.get("tool_calls"), "tok_in": m.get("tokens_in"), "tok_out": m.get("tokens_out"),
                     "tok_in_all": tok_in_all, "tok_out_all": tok_out_all, "n_agents": 1 + len(extra),
                     "wall_s": m.get("wall_s"), "cost_usd": m.get("cost_usd")})
    return rows


def score_runs(runs_dir: str | Path, tasks_dir: str | Path) -> list[dict]:
    return [r for d in run_dirs(runs_dir) for r in item_rows(d, tasks_dir)]


def write_csv(rows: list[dict], path: str | Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

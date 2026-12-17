"""Generic tools available to every preset: list_files, read_text, run_python, view_image, todo.

Run directory layout (all paths are relative to ``run_dir``):
  inputs/   the question's files
  work/     working directory of run_python; intermediate files go here
  home/     empty HOME for run_python, so scripts do not read the host's user configuration
"""
from __future__ import annotations

import functools
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import ToolResult
from .tools import Tool, ToolContext, ToolError

MAX_READ_CHARS = 20_000
MAX_LINE_CHARS = 400
MAX_STDOUT_CHARS = 200_000
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
NO_NET_PROFILE = "(version 1)(allow default)(deny network*)(allow network* (local unix))(allow network* (remote unix))"

T = Text({
    "en": {
        "outside": "Path {path!r} is outside the run directory and cannot be accessed. Only files under inputs/ and work/ can be used.",
        "not_dir": "{path} is not a directory",
        "too_many": "... (more than 500 files, truncated; specify a subdirectory)",
        "empty": "(empty)",
        "not_found": "File not found: {path}",
        "binary": "This is a binary file and cannot be read as text. Parse it with run_python.",
        "long_line": "{head} ... (this line has {n} characters and was truncated; read the full line with run_python)",
        "read_trunc": "\n... (truncated; narrow the line range)",
        "read_head": "{path} has {n} lines; lines {start}–{end}:\n{text}",
        "py_timeout": "The code ran for more than {t:g} s and was terminated. Narrow the data range, downsample, or process in steps.",
        "stdout_trunc": "\n... (stdout has {n} characters and was truncated; write large results to a file under work/)",
        "py_error": "Exit code {code}\nstdout:\n{out}\nstderr:\n{err}",
        "no_output": "(no output; remember to print the result)",
        "not_image": "{suffix} is not a supported image format. For other data, plot it with run_python, save it as PNG, then view it.",
        "image_attached": "Image {rel} will be attached to the next message.",
        "bad_status": "status must be one of pending / in_progress / done / dropped",
        "plan_empty": "(the plan is empty)",
        "d_list_files": "List the files and their sizes under the run directory. The question's files are in inputs/.",
        "p_list_path": "Subdirectory; defaults to the whole run directory",
        "d_read_text": "Read a text file by line range (csv, txt, json, documentation, long results spilled to artifacts/, etc.), "
                       "at most 200 lines per call. Use run_python for binary files.",
        "p_start_line": "1-based; default 1",
        "d_run_python": "Run a Python script in the work/ directory and return its stdout. Each call is a new process and "
                        "variables are not kept; save intermediate results to files. Access the question's files with the "
                        "relative path ../inputs/<file name>. numpy, scipy, pandas, matplotlib, etc. are available. "
                        "Scripts running longer than {t:g} s are terminated.",
        "d_view_image": "View an image (png, jpg, etc.). The image is attached to the next message for you to see. "
                        "For non-image data, plot it with run_python, save it as a PNG under work/, then view it.",
        "d_todo": "Read or write the plan for this question. Passing items overwrites the whole list; omitting it only reads. "
                  "For complex tasks, write a plan at the start and update it each time an item is done.",
    },
    "zh": {
        "outside": "路径 {path!r} 在运行目录之外，不能访问。只能用 inputs/ 和 work/ 下的文件。",
        "not_dir": "{path} 不是目录",
        "too_many": "……（超过 500 个，已截断；请指定子目录）",
        "empty": "（空）",
        "not_found": "文件不存在：{path}",
        "binary": "这是二进制文件，不能按文本读。请用 run_python 解析。",
        "long_line": "{head} ……（本行共 {n} 字符，已截断；整行数据请用 run_python 读取）",
        "read_trunc": "\n……（已截断，请缩小行范围）",
        "read_head": "{path} 共 {n} 行，以下为第 {start}–{end} 行：\n{text}",
        "py_timeout": "代码运行超过 {t:g} 秒被终止。请缩小数据范围、降采样，或分步处理。",
        "stdout_trunc": "\n……（stdout 共 {n} 字符，已截断；大结果请写到 work/ 下的文件）",
        "py_error": "退出码 {code}\nstdout:\n{out}\nstderr:\n{err}",
        "no_output": "（没有输出；记得 print 结果）",
        "not_image": "{suffix} 不是支持的图片格式。其他数据可先用 run_python 画图保存成 png 再看。",
        "image_attached": "图片 {rel} 将附在下一条消息里。",
        "bad_status": "status 只能是 pending / in_progress / done / dropped",
        "plan_empty": "（计划为空）",
        "d_list_files": "列出运行目录下的文件和大小。题目文件在 inputs/。",
        "p_list_path": "子目录，默认整个运行目录",
        "d_read_text": "按行读取文本文件（csv、txt、json、说明文档、artifacts/ 下转存的长结果等），每次最多 200 行。二进制文件请用 run_python。",
        "p_start_line": "从 1 开始，默认 1",
        "d_run_python": "在 work/ 目录里执行一段 Python 脚本并返回 stdout。每次是新进程，变量不保留；中间结果请存成文件。"
                        "题目文件用相对路径 ../inputs/<文件名> 访问。可用 numpy、scipy、pandas、matplotlib 等。"
                        "超过 {t:g} 秒会被终止。",
        "d_view_image": "查看一张图片（png、jpg 等）。图片会附在下一条消息里给你看。非图片数据可以先用 run_python 画成 png 存到 work/ 再看。",
        "d_todo": "读写本题的计划清单。传 items 表示用新列表整体覆盖；不传则只读。复杂任务开始时先列计划，完成一项更新一次。",
    },
})


def _resolve(ctx: ToolContext, path: str) -> Path:
    p = (ctx.run_dir / path).resolve()
    root = ctx.run_dir.resolve()
    if p != root and root not in p.parents:
        raise ToolError(T(ctx.lang, "outside", path=path))
    return p


def _rel(ctx: ToolContext, p: Path) -> str:
    return str(p.resolve().relative_to(ctx.run_dir.resolve()))


def list_files(args: dict, ctx: ToolContext):
    base = _resolve(ctx, args.get("path", "."))
    if not base.is_dir():
        raise ToolError(T(ctx.lang, "not_dir", path=args.get("path")))
    rows = []
    for p in sorted(base.rglob("*")):
        rel = _rel(ctx, p)
        if rel.startswith("home"):
            continue
        if p.is_file():
            rows.append(f"{rel}\t{p.stat().st_size} B")
        if len(rows) >= 500:
            rows.append(T(ctx.lang, "too_many"))
            break
    return "\n".join(rows) or T(ctx.lang, "empty")


def read_text(args: dict, ctx: ToolContext):
    p = _resolve(ctx, args["path"])
    if not p.is_file():
        raise ToolError(T(ctx.lang, "not_found", path=args["path"]))
    raw = p.read_bytes()
    if b"\x00" in raw[:4096]:
        raise ToolError(T(ctx.lang, "binary"))
    lines = raw.decode("utf-8", errors="replace").splitlines()
    start = max(1, int(args.get("start_line", 1)))
    end = min(len(lines), int(args.get("end_line", start + 199)))

    def show(line: str) -> str:
        if len(line) <= MAX_LINE_CHARS:
            return line
        return T(ctx.lang, "long_line", head=line[:MAX_LINE_CHARS], n=len(line))
    text = "\n".join(f"{i}\t{show(lines[i - 1])}" for i in range(start, end + 1))
    if len(text) > MAX_READ_CHARS:
        text = text[:MAX_READ_CHARS] + T(ctx.lang, "read_trunc")
    return T(ctx.lang, "read_head", path=args["path"], n=len(lines), start=start, end=end, text=text)


@functools.cache
def no_network_prefix() -> tuple[str, ...] | None:
    """Command prefix that runs a child process without network access, or None if unavailable."""
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
        return ("/usr/bin/sandbox-exec", "-p", NO_NET_PROFILE)
    unshare = shutil.which("unshare")
    if unshare:
        try:
            if subprocess.run([unshare, "-rn", "true"], capture_output=True, timeout=10).returncode == 0:
                return (unshare, "-rn")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def make_run_python(python: str | None = None, timeout_s: float = 60, network: bool = True):
    """``python`` is the interpreter for the code (it needs numpy, scipy, ...). With ``network=False`` the
    child process gets no network access (macOS sandbox-exec, or ``unshare -rn`` on Linux when permitted)."""
    exe = python or sys.executable

    def run_python(args: dict, ctx: ToolContext):
        work = ctx.run_dir / "work"
        home = ctx.run_dir / "home"
        work.mkdir(exist_ok=True)
        home.mkdir(exist_ok=True)
        script = work / f"_cell_{ctx.step:02d}_{ctx.call_id[-6:]}.py"
        script.write_text(args["code"], encoding="utf-8")
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "PYTHONIOENCODING": "utf-8",
               "MPLBACKEND": "Agg", "LANG": os.environ.get("LANG", "en_US.UTF-8")}
        prefix = () if network else (no_network_prefix() or ())
        try:
            r = subprocess.run([*prefix, exe, script.name], cwd=work, env=env, capture_output=True,
                               text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            raise ToolError(T(ctx.lang, "py_timeout", t=timeout_s)) from None
        out = r.stdout
        if len(out) > MAX_STDOUT_CHARS:
            out = out[:MAX_STDOUT_CHARS] + T(ctx.lang, "stdout_trunc", n=len(r.stdout))
        err = r.stderr[-3000:]
        if r.returncode != 0:
            raise ToolError(T(ctx.lang, "py_error", code=r.returncode, out=out, err=err))
        return out + (f"\nstderr:\n{err}" if err.strip() else "") or T(ctx.lang, "no_output")

    return run_python


def view_image(args: dict, ctx: ToolContext):
    p = _resolve(ctx, args["path"])
    if not p.is_file():
        raise ToolError(T(ctx.lang, "not_found", path=args["path"]))
    if p.suffix.lower() not in IMAGE_EXT:
        raise ToolError(T(ctx.lang, "not_image", suffix=p.suffix))
    rel = _rel(ctx, p)
    return ToolResult(ctx.call_id, True, T(ctx.lang, "image_attached", rel=rel), data={"attach_images": [rel]})


def todo(args: dict, ctx: ToolContext):
    path = ctx.run_dir / "todo.json"
    if args.get("items") is not None:
        items = args["items"]
        for it in items:
            if it.get("status") not in ("pending", "in_progress", "done", "dropped"):
                raise ToolError(T(ctx.lang, "bad_status"))
        path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    items = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    mark = {"pending": "[ ]", "in_progress": "[>]", "done": "[x]", "dropped": "[-]"}
    return "\n".join(f"{mark[i['status']]} {i['content']}" for i in items) or T(ctx.lang, "plan_empty")


def base_tools(python: str | None = None, run_python_timeout_s: float = 60, network: bool = True,
               lang: str = "en") -> list[Tool]:
    return [
        Tool("list_files", T(lang, "d_list_files"),
             {"type": "object", "properties": {"path": {"type": "string", "description": T(lang, "p_list_path")}}},
             list_files),
        Tool("read_text", T(lang, "d_read_text"),
             {"type": "object", "properties": {
                 "path": {"type": "string"},
                 "start_line": {"type": "integer", "description": T(lang, "p_start_line")},
                 "end_line": {"type": "integer"}}, "required": ["path"]},
             read_text),
        Tool("run_python", T(lang, "d_run_python", t=run_python_timeout_s),
             {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
             make_run_python(python, run_python_timeout_s, network), timeout_s=run_python_timeout_s + 5),
        Tool("view_image", T(lang, "d_view_image"),
             {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
             view_image),
        Tool("todo", T(lang, "d_todo"),
             {"type": "object", "properties": {"items": {"type": "array", "items": {
                 "type": "object", "properties": {
                     "content": {"type": "string"},
                     "status": {"type": "string", "enum": ["pending", "in_progress", "done", "dropped"]}},
                 "required": ["content", "status"]}}}},
             todo),
    ]


class BaseToolsPlugin(Plugin):
    """Registers the generic tools."""
    name = "base_tools"
    requires = ("tools",)
    options = {
        "python": (None, "interpreter for run_python (default: the interpreter running omni-agent)"),
        "run_python_timeout_s": (60, "run_python time limit in seconds"),
        "network": (True, "allow network access from run_python (false: macOS sandbox-exec / Linux unshare)"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        reg = ctx.get("tools")
        for t in base_tools(c["python"], c["run_python_timeout_s"], c["network"], c.get("lang", "en")):
            reg.register(t)

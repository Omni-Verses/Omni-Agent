"""Agent loop. A turn goes from one question to a final answer; a step is one model request plus the tools
it asks for.

The model decides what to do next; the loop does no planning. It only derives the history from the session
log, calls the model, runs tools, fires hooks at fixed points (see ``kernel/hooks.py``), enforces the step
and token budgets, and writes ``result.json`` at the end.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import ToolCall, to_dict
from .llm import LLMError

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"

T = Text({
    "en": {
        "files_header": "\n\nFiles attached to the question (paths relative to the run directory):\n",
        "filtered": "The previous reply was blocked by the server's content filter. Please rephrase and continue the task.",
        "nudge": "You neither called a tool nor gave an answer. Please continue the task, or give your final answer.",
        "budget": "The budget is used up and no more tools can be called. Give your final answer directly from the results "
                  "obtained so far, and state which parts were not verified.",
        "tool_error": "Error: {error}",
    },
    "zh": {
        "files_header": "\n\n题目附带的文件（路径相对运行目录）：\n",
        "filtered": "上一条回复被服务端内容审核拦下了。请换一种表述继续完成任务。",
        "nudge": "你没有调用工具，也没有给出回答。请继续完成任务，或给出最终回答。",
        "budget": "预算已用完，不能再调用工具。请根据已经得到的结果直接给出最终回答，并说明哪些部分没有核实。",
        "tool_error": "错误：{error}",
    },
})


class InfraFail(Exception):
    """Infrastructure failure (quota, auth, retries exhausted); not a wrong answer."""


class ContextLimit(InfraFail):
    """The request no longer fits the model's context window; the turn ends without an answer. Counted as the
    model's own limit (status ``context_limit``), not as an infrastructure failure."""


@dataclass
class LoopConfig:
    max_steps: int = 40
    max_tokens_total: int | None = None
    nudge_empty: int = 1
    filter_retry: int = 1
    max_continue: int = 3


@dataclass
class TurnResult:
    answer: str
    status: str
    stats: dict = field(default_factory=dict)
    error: str | None = None


def load_prompt(names: str | list[str], lang: str) -> str:
    """Join prompt files. A bare name is looked up in ``prompts/<lang>/<name>.md``; anything with a ``.md``
    suffix or a path separator is read as a file path."""
    names = [names] if isinstance(names, str) else list(names)
    parts = []
    for n in names:
        p = Path(n).expanduser() if (n.endswith(".md") or "/" in n) else PROMPTS_DIR / lang / f"{n}.md"
        if not p.is_file():
            raise FileNotFoundError(f"prompt {n!r} not found (looked at {p})")
        parts.append(p.read_text(encoding="utf-8").strip())
    return "\n\n".join(parts)


class AgentLoop:
    def __init__(self, ctx, system_prompt: str, config: LoopConfig, lang: str = "en"):
        self.ctx = ctx
        self.system_prompt = system_prompt
        self.cfg = config
        self.lang = lang
        self.extras: dict = {}

    @property
    def session(self):
        return self.ctx.get("session")

    def run_turn(self, question: str, files: list[str] = ()) -> TurnResult:
        s, llm, tools = self.session, self.ctx.get("llm"), self.ctx.get("tools")

        p = self.ctx.chain("turn.start", question=question, files=tuple(files), notes=())
        files, notes = list(p["files"]), list(p["notes"])
        s.append("user", {"text": self._user_text(question, files, notes), "question": question, "files": files})

        answer, status, error = "", "ok", None
        counters = {"nudge": 0, "filter": 0, "continue": 0}
        step = 0
        try:
            for step in range(1, self.cfg.max_steps + 1):
                self.ctx.emit("step.start", step=step, stats=s.stats())
                if self._over_budget():
                    status = "budget_stop"
                    s.append("budget_stop", {"reason": "token budget exceeded"}, step=step)
                    answer = self._final_without_tools(step)
                    break

                messages = [{"role": "system", "content": self.system_prompt}] + s.derive_messages()
                p = self.ctx.chain("request.before", step=step, messages=messages, tools=tools.schemas())
                resp, ms = self._call_llm(llm, p["messages"], p["tools"], step)
                self.ctx.emit("request.after", step=step, response=resp, ms=ms)
                s.append("assistant", {"text": resp.text,
                                       "tool_calls": [to_dict(c) for c in resp.tool_calls],
                                       "finish_reason": resp.finish_reason, "filtered": resp.filtered,
                                       "raw_id": resp.raw_id},
                         step=step, usage=resp.usage, dur_ms=ms)

                if resp.tool_calls:
                    self._run_tools(tools, list(resp.tool_calls), step)
                    continue

                if resp.filtered and counters["filter"] < self.cfg.filter_retry:
                    counters["filter"] += 1
                    self._note(T(self.lang, "filtered"), step)
                    continue
                if not resp.text.strip() and counters["nudge"] < self.cfg.nudge_empty:
                    counters["nudge"] += 1
                    self._note(T(self.lang, "nudge"), step)
                    continue
                p = self.ctx.chain("turn.end.before", step=step, answer=resp.text, continue_with=None)
                if p["continue_with"] and counters["continue"] < self.cfg.max_continue:
                    counters["continue"] += 1
                    self._note(p["continue_with"], step)
                    continue
                answer = p["answer"]
                break
            else:
                status = "budget_stop"
                s.append("budget_stop", {"reason": f"reached max_steps {self.cfg.max_steps}"}, step=step)
                answer = self._final_without_tools(step)
        except ContextLimit as e:
            status, error = "context_limit", str(e)
        except InfraFail as e:
            status, error = "infra_fail", str(e)

        stats = s.stats()
        self.ctx.emit("turn.end", answer=answer, status=status, stats=stats)
        s.append("final", {"answer": answer, "status": status, "error": error})
        result = TurnResult(answer=answer, status=status, stats=stats, error=error)
        (s.run_dir / "result.json").write_text(
            json.dumps({"question": question, "files": files, **to_dict(result), **self.extras},
                       ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return result

    def _user_text(self, question: str, files, notes) -> str:
        text = question
        if files:
            text += T(self.lang, "files_header") + "\n".join(f"- {f}" for f in files)
        for n in notes:
            text += "\n\n" + n
        return text

    def _note(self, text: str, step: int):
        self.session.append("system_note", {"text": text}, step=step)

    def _over_budget(self) -> bool:
        if self.cfg.max_tokens_total is None:
            return False
        st = self.session.stats()
        return st["tokens_in"] + st["tokens_out"] >= self.cfg.max_tokens_total

    def _call_llm(self, llm, messages, tools, step):
        """Call the model; on failure fire ``request.error`` and let plugins (retry) decide."""
        attempt = 0
        while True:
            try:
                return llm.complete(messages, tools)
            except LLMError as e:
                self.session.append("llm_error", {"kind": e.kind, "status": e.status, "message": e.message[:500],
                                                  "attempt": attempt}, step=step)
                p = self.ctx.chain("request.error", step=step, error=e, attempt=attempt, action="abort", wait_s=0.0)
                if p["action"] != "retry":
                    if e.kind == "context":
                        raise ContextLimit(f"request exceeds the model's context window: {e.message[:200]}") from e
                    raise InfraFail(f"model request failed ({e.kind}): {e.message[:200]}") from e
                attempt += 1
                self.session.append("retry", {"attempt": attempt, "wait_s": p["wait_s"]}, step=step)
                time.sleep(p["wait_s"])

    def _run_tools(self, tools, calls: list[ToolCall], step: int):
        s = self.session
        for c in calls:
            s.append("tool_call", {"call_id": c.id, "name": c.name, "args": c.args}, step=step)
        for c, (r, ms) in zip(calls, tools.run_parallel(calls, step)):
            content = r.summary if r.ok else T(self.lang, "tool_error", error=r.error)
            data = {"call_id": c.id, "name": c.name, "ok": r.ok, "content": content}
            if r.spill:
                data["spill"] = r.spill
            if isinstance(r.data, dict) and r.data.get("attach_images"):
                data["attach_images"] = r.data["attach_images"]
            s.append("tool_result", data, step=step, dur_ms=ms)

    def _final_without_tools(self, step: int) -> str:
        """Out of budget: ask for an answer without tools, reusing the last step number."""
        s = self.session
        self._note(T(self.lang, "budget"), step)
        messages = [{"role": "system", "content": self.system_prompt}] + s.derive_messages()
        resp, ms = self._call_llm(self.ctx.get("llm"), messages, None, step)
        s.append("assistant", {"text": resp.text, "tool_calls": [], "finish_reason": resp.finish_reason,
                               "forced_final": True}, step=step, usage=resp.usage, dur_ms=ms)
        return resp.text


class LoopPlugin(Plugin):
    """Provides the ``loop`` service."""
    name = "loop"
    requires = ("session", "llm", "tools")
    options = {
        "system_prompt": (["system"], "prompt names (prompts/<lang>/<name>.md) or .md file paths, joined in order"),
        "max_steps": (40, "maximum steps per turn; then the model must answer without tools"),
        "max_tokens_total": (None, "token budget per turn (input + output); null for no limit"),
        "nudge_empty": (1, "times to nudge the model when it returns neither text nor tool calls"),
        "filter_retry": (1, "times to ask for a rephrase after a content-filter block"),
        "max_continue": (3, "maximum continue_with requests from turn.end.before hooks per turn"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        lang = c.get("lang", "en")
        prompt = load_prompt(c["system_prompt"], lang)
        cfg = LoopConfig(max_steps=c["max_steps"], max_tokens_total=c["max_tokens_total"], nudge_empty=c["nudge_empty"],
                         filter_retry=c["filter_retry"], max_continue=c["max_continue"])
        ctx.provide("loop", AgentLoop(ctx, prompt, cfg, lang))

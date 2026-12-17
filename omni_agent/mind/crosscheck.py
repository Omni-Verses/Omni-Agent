"""Mind: independent replication and adjudication ("crosscheck").

Flow:
  1. At ``turn.start`` the plugin launches ``replicas`` background agents (preset ``replica_preset``), each in its
     own sibling directory ``<run_dir>__rep{i}`` with a copy of ``inputs/``. They never see the main agent.
  2. When the main agent gives its first final answer (``turn.end.before``), the plugin waits for the replicas and
     asks the auxiliary model to compare the main answer with each replica, sub-question by sub-question.
  3. If any replica reaches a clear conclusion that differs from the main answer, a fresh adjudicator agent
     (preset ``judge_preset``) receives the question, every side's answer and every side's ``run_python`` code,
     goes back to the files to verify, and writes a verdict. The verdict is returned to the main agent as
     ``continue_with``, and the main agent gives its final answer again. This happens at most once.

Replica and adjudicator runs are recorded in ``replicas.json``; the comparison and decision in ``gate.json``.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin

T = Text({
    "en": {
        "compare_sys": (
            "You compare several independent solutions to the same task. You are given the task, a main solution and "
            "several replica solutions.\n"
            "For each sub-question in the task, find the final conclusion of the main solution and of each replica "
            "solution (numbers with units, categories, names, times, orders, etc.).\n"
            "Judge agree: after converting numbers to the same unit, the relative difference is at most 2% (or they are "
            "equal within the precision the task asks for; counts must be equal); categories, names, orders and yes/no "
            "judgments are the same; times differ by no more than the task's precision.\n"
            "If a solution gives no clear conclusion for a sub-question (says it cannot be determined, gives only a "
            "conditional answer, or does not answer), record it as none. If the main solution is none and a replica "
            "gives a clear conclusion, that also counts as disagreement.\n"
            "Output only JSON: {\"items\":[{\"q\":\"number\",\"main\":\"main conclusion or none\",\"replicas\":"
            "[\"replica 1 conclusion or none\",...],\"agree\":true|false}]}, "
            "where agree is false if and only if at least one replica gives a clear conclusion that differs from the "
            "main solution."),
        "compare_user": "## Task\n{question}\n## Main solution\n{answer}\n",
        "compare_rep": "## Replica {i}\n{answer}\n",
        "q_sep": ", ",
        "continue": (
            "[Independent replication and adjudication] Other agents, without seeing your process, independently solved "
            "the same task and reached conclusions different from yours on sub-questions {qs}. An independent "
            "adjudicator read every side's answer and code, went back to the files to verify, and concluded:\n"
            "{verdict}\nUpdate your answer accordingly: if you can find a concrete error in the adjudicator's "
            "conclusion in the files (verified by running code or inspecting the data), explain where it is wrong and "
            "keep your conclusion; otherwise adopt the adjudicator's conclusion. Do not change the other sub-questions. "
            "Then give the complete final answer again."),
        "code_sep": "\n\n# ---- next block ----\n",
        "line": "- sub-question ({q}): main concludes {main}; ",
        "line_rep": "replica{i} concludes {v}",
        "line_sep": "; ",
        "answer": "### {name}'s answer (excerpt)\n{answer}",
        "names_sep": ", ",
        "no_code": "(none)",
        "judge": (
            "You are the adjudicator. Independent agents ({sides}) solved the same task and reached different "
            "conclusions on some sub-questions. Your job is to decide which conclusion is correct for each sub-question "
            "where they disagree.\n"
            "## Task\n{question}\n## Sub-questions in disagreement\n{lines}\n## Answers\n{answers}\n"
            "## Code\nIn work/: {names} (the working directory of run_python is work/; the input files are in "
            "../inputs/).\n"
            "## Requirements\nFor each sub-question in disagreement: first find the concrete differences between the "
            "sides in how the data was read (format decoding, scale and offset, units, axis order, coordinates and "
            "spacing, time base), in perceptual judgments (what was seen or heard, counts, times, recognition), and in "
            "the parameters and formulas used; check each difference against the files: run code to verify, or use the "
            "perception tools (look, listen, etc.) to inspect the relevant frames, slices or segments yourself. Go by "
            "the files and the verification results, not by majority, and do not favour any side. If every side is "
            "wrong, give the value you verified.\n"
            "Finally output one line per sub-question in the format `(number) Conclusion: … | Basis: which side is "
            "right, what the key difference is, what you verified`."),
    },
    "zh": {
        "compare_sys": (
            "你比较同一道题的几份独立解答。给你题目、主解答和若干份复算解答。\n"
            "对题目里的每个小问，找出主解答和各份复算解答的最终结论（数值连同单位、类别、名称、时刻、顺序等）。\n"
            "判定 agree：数值换算到同一单位后相对差不超过 2%（或在题目要求的精度内相同；计数必须相同）；类别、名称、顺序、是否判断相同；时刻相差不超过题目精度。\n"
            "某份解答没有给出该小问的明确结论（说无法确定、只给条件式、没回答）时记为 none。主解答为 none 而复算给出了明确结论，也算不一致。\n"
            "只输出 JSON：{\"items\":[{\"q\":\"编号\",\"main\":\"主解答结论或none\",\"replicas\":[\"复算1结论或none\",...],\"agree\":true|false}]}，"
            "agree 为 false 当且仅当至少一份复算给出了与主解答不同的明确结论。"),
        "compare_user": "## 题目\n{question}\n## 主解答\n{answer}\n",
        "compare_rep": "## 复算 {i}\n{answer}\n",
        "q_sep": "、",
        "continue": (
            "【独立复算与裁决】另有两个 agent 在看不到你过程的情况下独立做了同一道题，在小问 {qs} 上与你的结论不同。"
            "一个独立的裁决员读了各方的回答和代码，回到文件做了验证，结论如下：\n"
            "{verdict}\n请据此更新答案：如果你能在文件里找到裁决结论的具体错误（运行代码或查看数据验证），说明错在哪里并保留你的结论；"
            "否则采用裁决结论。其他小问不要改动。然后重新给出完整的最终答案。"),
        "code_sep": "\n\n# ---- 下一段 ----\n",
        "line": "- 小问 ({q})：main 的结论 {main}；",
        "line_rep": "replica{i} 的结论 {v}",
        "line_sep": "；",
        "answer": "### {name} 的回答（节选）\n{answer}",
        "names_sep": "、",
        "no_code": "（无）",
        "judge": (
            "你是裁决员。三个互相独立的 agent（main、replica1、replica2）做了同一道题，在部分小问上结论不同。你的任务是判断每个不一致的小问哪个结论对。\n"
            "## 原题\n{question}\n## 不一致的小问\n{lines}\n## 各方回答\n{answers}\n"
            "## 各方代码\nwork/ 下：{names}（run_python 的当前目录就是 work/，输入文件在 ../inputs/）。\n"
            "## 要求\n逐个不一致的小问：先找出各方在读取方式（格式解码、缩放与偏移、单位、轴顺序、坐标与间距、时间基准）、"
            "感知判断（看到或听到了什么、计数、时刻、识别）、所用参数和公式上的具体差别；对每处差别回到文件核对："
            "运行代码验证，或用感知工具（look、listen 等）亲自查看相关的帧、切片、片段。以文件和验证结果为准，不按多数，不偏向任何一方。"
            "三方都错时给出你验证过的值。\n"
            "最后输出：每个小问一行，格式为 `(编号) 结论：… ｜依据：哪一方对、关键差别是什么、你做了什么验证`。"),
    },
})


def run_python_code(run_dir: Path) -> list[str]:
    """The ``code`` argument of every ``run_python`` call recorded in ``run_dir/events.jsonl``."""
    out = []
    f = Path(run_dir) / "events.jsonl"
    if not f.exists():
        return out
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") != "assistant":
            continue
        for tc in e.get("data", {}).get("tool_calls", []) or []:
            if tc.get("name") == "run_python" and isinstance(tc.get("args"), dict):
                out.append(str(tc["args"].get("code", "")))
    return out


class CrosscheckPlugin(Plugin):
    name = "mind"
    options = {
        "replicas": (2, "number of independent replica agents"),
        "replica_preset": ("replica", "preset of the replica agents"),
        "judge_preset": ("judge", "preset of the adjudicator agent"),
        "replica_max_steps": (30, "step budget of each replica"),
        "judge_max_steps": (30, "step budget of the adjudicator"),
        "replica_wait_s": (1800, "how long the main agent waits for the replicas at its first final answer"),
        "aux_model": (None, "model for the comparison and the adjudicator (default: the main model)"),
        "judge_self": (False, "run the adjudicator with the main model even when aux_model is set"),
        "python": (None, "tool interpreter for replicas and adjudicator (default: the main agent's base_tools python)"),
        "network": (False, "allow network access in the replicas' and adjudicator's run_python"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.ctx = ctx
        self.lang = c.get("lang", "en")
        self.run_dir = Path(c["run_dir"])
        self.question = ""
        self.log: list[dict] = []
        self.aux_model = c["aux_model"]
        self.python = c["python"]
        self.k_rep = int(c["replicas"])
        self.rep_preset = c["replica_preset"]
        self.judge_preset = c["judge_preset"]
        self.rep_steps = int(c["replica_max_steps"])
        self.judge_steps = int(c["judge_max_steps"])
        self.rep_wait_s = float(c["replica_wait_s"])
        self.judge_self = bool(c["judge_self"])
        self.network = bool(c["network"])
        self.adjudicated = False
        self._last_answer = ""
        self._threads: list[threading.Thread] = []
        self._reps: list[dict] = []
        self._rep_dirs: list[Path] = []
        self._kernels: list = []
        ctx.on("turn.start", self._capture, order=50)
        ctx.on("turn.start", self._launch, order=60)
        ctx.on("turn.end.before", self._gate, order=50)
        ctx.on("turn.end", self._dump, order=50)

    # ------------------------------------------------------------------ children
    def _llm(self, model: str | None = None):
        llm = self.ctx.get("llm")
        return llm.with_model(model) if model and hasattr(llm, "with_model") else llm

    def _child_over(self, model: str | None, steps: int) -> dict:
        llm = self._llm(model)
        configs = self.ctx.kernel.configs
        over: dict[str, dict] = {"llm": dict(getattr(llm, "settings", None) or {}), "loop": {"max_steps": steps}}
        py = self.python or configs.get("base_tools", {}).get("python")
        over["base_tools"] = {"python": py, "network": self.network}
        for name, keys in (("cards", ("python",)), ("perceive", ("python", "audio_model", "transcribe_model")),
                           ("experts", ("python",))):
            cfg = configs.get(name, {})
            o = {k: cfg[k] for k in keys if k in cfg}
            if self.python and name in ("cards", "perceive"):
                o["python"] = self.python
            if o:
                over[name] = o
        return over

    def _build(self, preset: str, run_dir: Path, over: dict):
        from ..app import build
        return build(preset, run_dir, over, extra_plugins=self.ctx.kernel.meta.get("extra_plugins"), lang=self.lang)

    def _capture(self, p):
        self.question = p["question"]
        return None

    def _launch(self, p):
        if self.k_rep <= 0 or self._threads:
            return None
        question, files = p["question"], list(p["files"])
        over = self._child_over(None, self.rep_steps)
        for i in range(1, self.k_rep + 1):
            d = self.run_dir.parent / f"{self.run_dir.name}__rep{i}"
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(self.run_dir / "inputs", d / "inputs")
            self._rep_dirs.append(d)
            rec = {"i": i, "status": "running"}
            self._reps.append(rec)
            t = threading.Thread(target=self._run_one, args=(d, question, files, over, rec), daemon=True)
            t.start()
            self._threads.append(t)
        return None

    def _run_one(self, d: Path, question: str, files, over: dict, rec: dict):
        t0 = time.time()
        k = None
        try:
            k = self._build(self.rep_preset, d, over)
            self._kernels.append(k)
            r = k.get("loop").run_turn(question, files)
            rec.update(status=r.status, answer=r.answer or "", stats=dict(r.stats), error=str(r.error) if r.error else None)
        except Exception as e:  # noqa: BLE001
            rec.update(status="error", answer="", error=str(e)[:300])
        finally:
            if k is not None:
                try:
                    k.shutdown()
                except Exception:  # noqa: BLE001
                    pass
            rec["wall_s"] = round(time.time() - t0, 1)
            rec["code"] = run_python_code(d)

    def _wait(self):
        deadline = time.time() + self.rep_wait_s
        for t in self._threads:
            t.join(max(0.0, deadline - time.time()))

    # ------------------------------------------------------------------ adjudication
    def _compare(self, answer: str) -> list[dict]:
        done = [r for r in self._reps if r.get("answer")]
        if not done:
            return []
        L = self.lang
        user = (T(L, "compare_user", question=self.question, answer=answer[-6000:])
                + "".join(T(L, "compare_rep", i=r["i"], answer=r["answer"][-4000:]) for r in done))
        try:
            resp, _ = self._llm(self.aux_model).complete([{"role": "system", "content": T(L, "compare_sys")},
                                                         {"role": "user", "content": user}])
            txt = resp.text[resp.text.find("{"): resp.text.rfind("}") + 1]
            items = json.loads(txt).get("items", [])
        except Exception as e:  # noqa: BLE001
            self.log.append({"compare_error": str(e)[:200]})
            return []
        self.log.append({"compare": items})
        return items

    def _gate(self, p):
        if self.adjudicated or not self._threads:
            return None
        self.adjudicated = True
        self._last_answer = p["answer"]
        self._wait()
        bad = [it for it in self._compare(p["answer"]) if it.get("agree") is False]
        if not bad:
            self.log.append({"adjudicate": "agree"})
            return None
        self.log.append({"adjudicate": "disagree", "items": [it.get("q") for it in bad]})
        verdict = self._run_judge(bad)
        if not verdict.strip():
            return None
        qs = T(self.lang, "q_sep").join(f"({it.get('q')})" for it in bad)
        return {"continue_with": T(self.lang, "continue", qs=qs, verdict=verdict[-3000:])}

    def judge_question(self, bad: list[dict], sides: list[tuple[str, list[str], str]], names: list[str]) -> str:
        L = self.lang
        lines = "\n".join(T(L, "line", q=it.get("q"), main=it.get("main"))
                          + T(L, "line_sep").join(T(L, "line_rep", i=i + 1, v=v) for i, v in enumerate(it.get("replicas", [])))
                          for it in bad)
        answers = "\n\n".join(T(L, "answer", name=nm, answer=ans[-2500:]) for nm, _, ans in sides if ans)
        return T(L, "judge", sides=", ".join(nm for nm, _, _ in sides), question=self.question, lines=lines,
                 answers=answers, names=T(L, "names_sep").join(names) or T(L, "no_code"))

    def _run_judge(self, bad: list[dict]) -> str:
        jm = None if self.judge_self else self.aux_model
        d = self.run_dir.parent / f"{self.run_dir.name}__judge"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(self.run_dir / "inputs", d / "inputs")
        (d / "work").mkdir()
        sides = [("main", run_python_code(self.run_dir), self._last_answer)] + [
            (f"replica{r['i']}", r.get("code", []), r.get("answer", "")) for r in self._reps]
        names = []
        for nm, code, _ in sides:
            if code:
                (d / "work" / f"{nm}_code.py").write_text(T(self.lang, "code_sep").join(code), encoding="utf-8")
                names.append(f"{nm}_code.py")
        q = self.judge_question(bad, sides, names)
        t0 = time.time()
        rec = {"i": "judge", "status": "running"}
        k = None
        try:
            k = self._build(self.judge_preset, d, self._child_over(jm, self.judge_steps))
            files = sorted(f"inputs/{x.relative_to(d / 'inputs')}" for x in (d / "inputs").rglob("*") if x.is_file())
            r = k.get("loop").run_turn(q, files)
            rec.update(status=r.status, answer=r.answer or "", stats=dict(r.stats), error=str(r.error) if r.error else None)
        except Exception as e:  # noqa: BLE001
            rec.update(status="error", answer="", error=str(e)[:300])
        finally:
            if k is not None:
                try:
                    k.shutdown()
                except Exception:  # noqa: BLE001
                    pass
            shutil.rmtree(d, ignore_errors=True)
        rec["wall_s"] = round(time.time() - t0, 1)
        rec["model"] = getattr(self._llm(jm), "model", None)
        self._reps.append(rec)
        return rec.get("answer", "")

    def _dump(self, p=None):
        recs = [{k: v for k, v in r.items() if k != "code"} | {"n_code": len(r.get("code", []))} for r in list(self._reps)]
        (self.run_dir / "replicas.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (self.run_dir / "gate.json").write_text(json.dumps(self.log, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return None

    def dispose(self):
        for k in self._kernels:
            try:
                k.get("loop").cfg.max_tokens_total = 1
            except Exception:  # noqa: BLE001
                pass
        for t in self._threads:
            t.join(120.0)
        if self._reps:
            self._dump()
        for d in self._rep_dirs:
            shutil.rmtree(d, ignore_errors=True)

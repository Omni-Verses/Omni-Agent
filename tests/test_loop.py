"""Main flow: the tools preset with the model replaced by a scripted fake."""
import json

import yaml

from omni_agent.app import build
from omni_agent.base.llm import LLMError
from omni_agent.kernel.kernel import Plugin
from omni_agent.types import LLMResponse, ToolCall
from tests.fake_llm import FakeLLM, FakeLLMPlugin, call, say


def make(tmp_path, script, loop_cfg=None, extra=None, lang=None):
    (tmp_path / "inputs").mkdir(exist_ok=True)
    (tmp_path / "inputs" / "a.csv").write_text("x,y\n1,2\n3,4\n")
    fake = FakeLLM(script)
    k = build("tools", tmp_path, overrides={"retry": {"base_s": 0}, "loop": loop_cfg or {}},
              extra_plugins={"llm": FakeLLMPlugin(fake), **(extra or {})}, lang=lang)
    return k, fake


def events(tmp_path):
    return [json.loads(line) for line in (tmp_path / "events.jsonl").read_text().splitlines()]


def tool_msgs(fake, i):
    return [m for m in fake.seen[i][0] if m["role"] == "tool"]


def test_assembled_from_preset(tmp_path):
    k, _ = make(tmp_path, [])
    assert list(k.plugins)[:3] == ["session", "llm", "tools"]
    assert k.services()["loop"] == "loop"
    assert {t.name for t in k.get("tools").visible()} == {"list_files", "read_text", "run_python", "view_image", "todo"}


def test_direct_answer(tmp_path):
    k, fake = make(tmp_path, [say("42")])
    r = k.get("loop").run_turn("question", ["inputs/a.csv"])
    assert r.answer == "42" and r.status == "ok"
    assert r.stats["llm_calls"] == 1 and r.stats["tool_calls"] == 0
    assert fake.seen[0][0][0]["role"] == "system"
    assert "inputs/a.csv" in fake.seen[0][0][1]["content"]
    assert json.loads((tmp_path / "result.json").read_text())["answer"] == "42"


def test_tool_then_answer(tmp_path):
    code = "import csv; print(sum(int(r['y']) for r in csv.DictReader(open('../inputs/a.csv'))))"
    k, fake = make(tmp_path, [call(("c1", "run_python", {"code": code})), say("the sum is 6")])
    r = k.get("loop").run_turn("sum of y?", ["inputs/a.csv"])
    assert r.answer == "the sum is 6"
    assert tool_msgs(fake, 1)[0]["content"].strip() == "6"


def test_parallel_keeps_order(tmp_path):
    k, fake = make(tmp_path, [call(("a", "run_python", {"code": "import time; time.sleep(0.3); print('A')"}),
                                   ("b", "run_python", {"code": "print('B')"})),
                              say("ok")])
    k.get("loop").run_turn("q")
    assert [(m["tool_call_id"], m["content"].strip()) for m in tool_msgs(fake, 1)] == [("a", "A"), ("b", "B")]


def test_view_image_attached_after_tool_messages(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "view_image", {"path": "inputs/p.png"})), say("seen")])
    (tmp_path / "inputs" / "p.png").write_bytes(b"\x89PNG fake")
    k.get("loop").run_turn("q")
    msgs = fake.seen[1][0]
    assert msgs[-2]["role"] == "tool"
    assert msgs[-1]["role"] == "user" and msgs[-1]["content"][1] == {"type": "image_path", "path": "inputs/p.png"}


def test_tool_errors_go_back_to_model(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "read_text", {"path": "inputs/missing.csv"})),
                              call(("c2", "read_text", {"path": "../../etc/passwd"})),
                              call(("c3", "no_such_tool", {})),
                              call(("c4", "run_python", {"code": "open('/Users/x/.codex/config')"})),
                              LLMResponse(text="", tool_calls=(ToolCall("c5", "todo", {"_raw": "{bad"}),)),
                              say("give up")])
    r = k.get("loop").run_turn("q")
    msgs = tool_msgs(fake, 5)
    assert "File not found" in msgs[0]["content"]
    assert "Call blocked" in msgs[1]["content"] and "outside the run directory" in msgs[1]["content"]
    assert "No tool named" in msgs[2]["content"]
    assert "Call blocked" in msgs[3]["content"] and "absolute local path" in msgs[3]["content"]
    assert "not a valid JSON object" in msgs[4]["content"]
    assert r.stats["tool_errors"] == 5


def test_long_output_spilled(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "run_python", {"code": "print('x' * 20000)"})), say("ok")])
    k.get("loop").run_turn("q")
    content = tool_msgs(fake, 1)[0]["content"]
    assert len(content) < 9000 and "artifacts/c1.txt" in content
    assert len((tmp_path / "artifacts" / "c1.txt").read_text()) > 20000
    assert any(e["type"] == "hook" and e["data"]["owner"] == "spill" for e in events(tmp_path))


def test_retry_then_success(tmp_path):
    k, fake = make(tmp_path, [LLMError("rate_limit", "429"), LLMError("server", "502"), say("done")])
    r = k.get("loop").run_turn("q")
    assert r.answer == "done" and r.stats["llm_errors"] == 2 and r.stats["retries"] == 2
    assert all(m["role"] != "assistant" for m in fake.seen[2][0])


def test_quota_aborts_without_retry(tmp_path):
    k, fake = make(tmp_path, [LLMError("quota", "user quota is not enough")])
    r = k.get("loop").run_turn("q")
    assert r.status == "infra_fail" and len(fake.seen) == 1


def test_without_retry_plugin_aborts(tmp_path):
    (tmp_path / "inputs").mkdir()
    fake = FakeLLM([LLMError("rate_limit", "429")])
    pre = tmp_path / "noretry.yaml"
    pre.write_text(yaml.safe_dump({"extends": "tools", "remove": ["retry"]}))
    k = build(pre, tmp_path, extra_plugins={"llm": FakeLLMPlugin(fake)})
    assert "retry" not in k.plugins
    assert k.get("loop").run_turn("q").status == "infra_fail"


def test_content_filter_retried_once(tmp_path):
    k, fake = make(tmp_path, [say("sorry", filtered=True), say("answer")])
    r = k.get("loop").run_turn("q")
    assert r.answer == "answer" and "content filter" in fake.seen[1][0][-1]["content"]


def test_max_steps_then_forced_answer(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "todo", {})), call(("c2", "todo", {})), say("that's it")],
                   loop_cfg={"max_steps": 2})
    r = k.get("loop").run_turn("q")
    assert r.status == "budget_stop" and r.answer == "that's it"
    assert fake.seen[2][1] is None and "budget is used up" in fake.seen[2][0][-1]["content"]
    assert r.stats["steps"] == 2


def test_empty_reply_nudged_once(tmp_path):
    k, fake = make(tmp_path, [say(""), say("answer")])
    assert k.get("loop").run_turn("q").answer == "answer"
    assert "[harness note]" in fake.seen[1][0][-1]["content"]


class Probe(Plugin):
    """Adds a note at turn.start, asks for one more step at turn.end.before, adds to the result at turn.end."""
    name = "probe"
    requires = ("loop",)

    def setup(self, ctx):
        self.asked = 0
        ctx.on("turn.start", lambda p: {"notes": p["notes"] + ("[Data card] f1: csv, 2 rows x 2 columns",)})
        ctx.on("turn.end.before", self.check)
        ctx.on("turn.end", lambda p: ctx.get("loop").extras.update(probe="visited"))

    def check(self, p):
        if self.asked == 0:
            self.asked += 1
            return {"continue_with": "The number in the answer has no evidence; take one more step."}


def test_hooks_drive_main_flow(tmp_path):
    k, fake = make(tmp_path, [say("first answer"), say("completed")])
    k.use(Probe)
    r = k.get("loop").run_turn("q", ["inputs/a.csv"])
    assert "[Data card]" in fake.seen[0][0][1]["content"]
    assert "no evidence" in fake.seen[1][0][-1]["content"]
    assert r.answer == "completed"
    assert json.loads((tmp_path / "result.json").read_text())["probe"] == "visited"


def test_read_text_truncates_wide_lines(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "read_text", {"path": "inputs/wide.csv"})), say("ok")])
    (tmp_path / "inputs" / "wide.csv").write_text("\n".join(",".join(["1.569126e+01"] * 320) for _ in range(3)))
    k.get("loop").run_turn("q")
    content = tool_msgs(fake, 1)[0]["content"]
    assert "this line has 4159 characters" in content and len(content) < 2000


def test_image_window_keeps_last_three(tmp_path):
    shots = [call((f"c{i}", "view_image", {"path": f"inputs/p{i}.png"})) for i in range(5)]
    k, fake = make(tmp_path, shots + [say("ok")])
    for i in range(5):
        (tmp_path / "inputs" / f"p{i}.png").write_bytes(b"\x89PNG")
    k.get("loop").run_turn("q")
    msgs = fake.seen[5][0]
    kept = [x["path"] for m in msgs if isinstance(m["content"], list) for x in m["content"] if x["type"] == "image_path"]
    dropped = [x["text"] for m in msgs if isinstance(m["content"], list) for x in m["content"]
               if x["type"] == "text" and "omitted from history" in x["text"]]
    assert kept == ["inputs/p2.png", "inputs/p3.png", "inputs/p4.png"]
    assert len(dropped) == 2 and "inputs/p0.png" in dropped[0]
    assert sum(1 for e in events(tmp_path) if e["type"] == "tool_result" and e["data"].get("attach_images")) == 5


def test_zh_language_reaches_model_texts(tmp_path):
    from omni_agent.base.base_tools import T as BASE_T
    from omni_agent.base.loop import load_prompt
    from omni_agent.base.session import T as SESSION_T
    k, fake = make(tmp_path, [call(("c1", "read_text", {"path": "inputs/missing.csv"})), say(""), say("ok")], lang="zh")
    k.get("loop").run_turn("q", ["inputs/a.csv"])
    assert fake.seen[0][0][0]["content"] == load_prompt(["system", "disclose"], "zh")
    assert BASE_T("zh", "not_found", path="inputs/missing.csv") in tool_msgs(fake, 1)[0]["content"]
    assert SESSION_T("zh", "note", text="")[:8] in fake.seen[2][0][-1]["content"]
    descs = {t["function"]["name"]: t["function"]["description"] for t in fake.seen[0][1]}
    assert descs["list_files"] == BASE_T("zh", "d_list_files")


def test_context_window_full_ends_turn_as_context_limit(tmp_path):
    k, fake = make(tmp_path, [call(("c1", "run_python", {"code": "print(1)"})),
                              LLMError("context", "This model's maximum context length is 131072 tokens")])
    r = k.get("loop").run_turn("q")
    assert r.status == "context_limit" and r.answer == "" and len(fake.seen) == 2
    assert "context window" in r.error

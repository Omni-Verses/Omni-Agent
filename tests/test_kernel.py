import pytest

from omni_agent.kernel.hooks import HookBus
from omni_agent.kernel.kernel import Kernel, Plugin
from omni_agent.types import Block

ORDER = []


def mk(name, requires=(), provide=None):
    class P(Plugin):
        def setup(self, ctx):
            ORDER.append(name)
            if provide:
                ctx.provide(provide, f"<{name}>")
    P.name, P.requires = name, tuple(requires)
    return P


def test_toposort_and_services():
    ORDER.clear()
    k = Kernel()
    k.use(mk("loop", ["llm", "session"], "loop"))
    k.use(mk("llm", [], "llm"))
    k.use(mk("session", [], "session"))
    k.start()
    assert ORDER.index("llm") < ORDER.index("loop") and ORDER.index("session") < ORDER.index("loop")
    assert k.get("llm") == "<llm>" and k.services()["loop"] == "loop"


def test_missing_and_cycle():
    k = Kernel()
    k.use(mk("a", ["not_installed"]))
    with pytest.raises(LookupError):
        k.start()
    k = Kernel()
    k.use(mk("a", ["b"]))
    k.use(mk("b", ["a"]))
    with pytest.raises(RuntimeError, match="dependency cycle"):
        k.start()


def test_duplicate_service():
    k = Kernel()
    k.use(mk("a", [], "x"))
    k.use(mk("b", [], "x"))
    with pytest.raises(ValueError, match="already provided by plugin a"):
        k.start()


def test_remove_revokes_services_and_hooks():
    class G(Plugin):
        name = "guard"

        def setup(self, ctx):
            ctx.provide("guard", 1)
            ctx.on("tool.after", lambda p: {"result": "changed"})

    k = Kernel()
    k.use(G)
    k.start()
    assert k.hooks.chain("tool.after", step=1, call=None, result="orig")["result"] == "changed"
    k.remove("guard")
    assert not k.has("guard")
    assert k.hooks.chain("tool.after", step=1, call=None, result="orig")["result"] == "orig"


def test_remove_blocked_by_dependents():
    k = Kernel()
    k.use(mk("llm", [], "llm"))
    k.use(mk("loop", ["llm"]))
    k.start()
    with pytest.raises(RuntimeError, match="depend on it"):
        k.remove("llm")


def test_settings_fill_defaults_and_reject_unknown_keys():
    class P(Plugin):
        name = "p"
        options = {"a": (1, "help"), "b": ([], "help")}

        def setup(self, ctx):
            self.c = self.settings(ctx)

    k = Kernel()
    p = P()
    k.use(p, {"a": 2, "run_dir": "x", "lang": "en"})
    k.start()
    assert p.c == {"a": 2, "b": [], "run_dir": "x", "lang": "en"}
    k = Kernel()
    k.use(P, {"typo": 1})
    with pytest.raises(KeyError, match="unknown config keys"):
        k.start()


def test_chain_order_modify_and_trace():
    traces = []
    bus = HookBus(on_trace=traces.append)
    bus.on("request.before", lambda p: {"tools": p["tools"] + ["b"]}, owner="second", order=10)
    bus.on("request.before", lambda p: {"tools": p["tools"] + ["a"]}, owner="first", order=0)
    out = bus.chain("request.before", step=1, messages=[], tools=[])
    assert out["tools"] == ["a", "b"]
    assert [t["owner"] for t in traces] == ["first", "second"]


def test_chain_rejects_forbidden_field_and_readonly_payload():
    bus = HookBus()
    bus.on("request.before", lambda p: {"step": 99}, owner="bad")
    with pytest.raises(PermissionError, match="tried to modify"):
        bus.chain("request.before", step=1, messages=[], tools=[])
    bus = HookBus()

    def mutate(p):
        p["tools"] = []
    traces = []
    bus.on_trace = traces.append
    bus.on("request.before", mutate, owner="sneaky")
    out = bus.chain("request.before", step=1, messages=[], tools=["x"])
    assert out["tools"] == ["x"] and traces[0]["kind"] == "error"


def test_block():
    bus = HookBus()
    bus.on("tool.before", lambda p: Block("outside"), owner="sandbox")
    bus.on("tool.before", lambda p: pytest.fail("must not run after a Block"), owner="later", order=5)
    assert bus.chain("tool.before", step=1, call="c") == Block("outside")
    bus = HookBus()
    bus.on("request.before", lambda p: Block("x"), owner="bad")
    with pytest.raises(TypeError, match="cannot block"):
        bus.chain("request.before", step=1, messages=[], tools=[])


def test_hook_list_and_payload_checked():
    bus = HookBus()
    with pytest.raises(KeyError):
        bus.on("no.such.hook", print, owner="x")
    with pytest.raises(ValueError, match="expects parameters"):
        bus.chain("tool.after", step=1, call=None)
    with pytest.raises(TypeError, match="use chain"):
        bus.emit("tool.after", step=1, call=None, result=None)


def test_notify_error_does_not_break():
    traces = []
    bus = HookBus(on_trace=traces.append)
    seen = []
    bus.on("step.start", lambda p: 1 / 0, owner="buggy")
    bus.on("step.start", lambda p: seen.append(p["step"]), owner="ok", order=1)
    bus.emit("step.start", step=3, stats={})
    assert seen == [3] and traces[0]["owner"] == "buggy"

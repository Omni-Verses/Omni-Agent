import hashlib

import pytest
import yaml

from omni_agent.app import PKG_ROOT, PLUGINS, build, list_presets, load_preset
from omni_agent.kernel.kernel import Plugin
from tests.fake_llm import FakeLLM, FakeLLMPlugin, say

BASE = ["session", "llm", "tools", "base_tools", "retry", "spill", "sandbox", "image_window"]
SENSE = BASE + ["cards", "engine", "perceive", "experts"]
ZH_PROMPTS_MD5 = {
    "system": "285c9c8ee09061d85f3d557c41b2f894",
    "disclose": "0f2e27ce578ee7fd340159d5ba487dda",
    "sense_engine": "67eb04fa26e5af690e447afcf90e598f",
    "sense_perceive": "dc407e73610f86f01340d9cdbf74075c",
    "sense_experts": "4dcf13656df95b6ec55cff5d4e8ea84f",
}


def cfg(preset):
    return {it["id"]: it["config"] for it in load_preset(preset)["plugins"]}


def test_preset_plugin_order():
    assert list_presets() == ["judge", "omni", "replica", "sense", "tools"]
    assert [it["id"] for it in load_preset("tools")["plugins"]] == BASE + ["loop"]
    assert [it["id"] for it in load_preset("sense")["plugins"]] == SENSE + ["loop"]
    assert [it["id"] for it in load_preset("omni")["plugins"]] == SENSE + ["mind", "loop"]
    assert {it["id"] for it in load_preset("omni")["plugins"]} <= set(PLUGINS)


def test_evaluated_defaults():
    c = cfg("omni")
    assert c["loop"]["max_steps"] == 40 and c["loop"]["max_continue"] == 3
    assert c["loop"]["system_prompt"] == ["system", "disclose", "sense_engine", "sense_perceive", "sense_experts"]
    assert c["mind"] == {"replicas": 2, "replica_preset": "replica", "judge_preset": "judge"}
    assert c["base_tools"] == {"run_python_timeout_s": 120, "network": False}
    assert c["retry"] == {"max_retries": 4, "base_s": 3}
    assert c["spill"]["max_chars"] == 8000 and c["image_window"]["keep_last"] == 3 and c["tools"]["parallel"] == 10
    assert c["experts"]["timeout_s"] == 600
    assert cfg("replica")["loop"]["max_steps"] == 30
    assert cfg("judge")["loop"] == {"system_prompt": ["system", "sense_engine", "sense_perceive", "sense_experts"], "max_steps": 30}
    from omni_agent.mind.crosscheck import CrosscheckPlugin
    from omni_agent.sense.perceive import PerceivePlugin
    o = {k: v[0] for k, v in CrosscheckPlugin.options.items()}
    assert o["replica_max_steps"] == 30 and o["judge_max_steps"] == 30 and o["replica_wait_s"] == 1800 and o["network"] is False
    p = {k: v[0] for k, v in PerceivePlugin.options.items()}
    assert p["max_auto_files"] == 8 and p["max_auto_images"] == 8 and p["timeout_s"] == 240


def test_zh_prompts_are_the_evaluated_ones():
    for name, md5 in ZH_PROMPTS_MD5.items():
        assert hashlib.md5((PKG_ROOT / "prompts" / "zh" / f"{name}.md").read_bytes()).hexdigest() == md5
    assert {p.name for p in (PKG_ROOT / "prompts" / "en").glob("*.md")} == {p.name for p in (PKG_ROOT / "prompts" / "zh").glob("*.md")}


@pytest.mark.parametrize("preset", ["tools", "sense", "omni", "replica", "judge"])
def test_every_preset_builds(tmp_path, preset):
    k = build(preset, tmp_path, extra_plugins={"llm": FakeLLMPlugin(FakeLLM([]))})
    try:
        assert k.has("loop") and k.meta["lang"] == "en"
        assert all(k.configs[n]["lang"] == "en" and k.configs[n]["run_dir"] == str(tmp_path) for n in k.configs)
    finally:
        k.shutdown()


def test_custom_preset_extends_removes_and_sets_lang(tmp_path):
    (tmp_path / "base.yaml").write_text(yaml.safe_dump({"extends": "sense", "remove": ["experts"]}))
    (tmp_path / "mine.yaml").write_text(yaml.safe_dump({"extends": "base.yaml", "lang": "zh",
                                                        "plugins": [{"id": "loop", "config": {"max_steps": 5}}]}))
    spec = load_preset(tmp_path / "mine.yaml")
    assert spec["lang"] == "zh" and "experts" not in [it["id"] for it in spec["plugins"]]
    k = build(tmp_path / "mine.yaml", tmp_path / "run", extra_plugins={"llm": FakeLLMPlugin(FakeLLM([]))})
    assert k.meta["lang"] == "zh" and k.get("loop").cfg.max_steps == 5
    k.shutdown()


def test_bad_inputs(tmp_path):
    with pytest.raises(FileNotFoundError, match="no preset named"):
        load_preset("nope")
    with pytest.raises(ValueError, match="unsupported lang"):
        build("tools", tmp_path, lang="fr", extra_plugins={"llm": FakeLLMPlugin(FakeLLM([]))})
    with pytest.raises(KeyError, match="unknown config keys"):
        build("tools", tmp_path, overrides={"loop": {"max_step": 3}}, extra_plugins={"llm": FakeLLMPlugin(FakeLLM([]))})



class NoteProbe(Plugin):
    name = "note"
    options = {"text": ("hello", "note appended to the first message")}

    def setup(self, ctx):
        c = self.settings(ctx)
        ctx.on("turn.start", lambda p: {"notes": p["notes"] + (c["text"],)})


def test_preset_loads_plugin_class(tmp_path):
    (tmp_path / "p.yaml").write_text(yaml.safe_dump({"extends": "tools", "plugins": [
        {"id": "note", "class": "tests.test_app:NoteProbe", "config": {"text": "[custom note]"}}]}))
    fake = FakeLLM([say("ok")])
    k = build(tmp_path / "p.yaml", tmp_path / "run", extra_plugins={"llm": FakeLLMPlugin(fake)})
    k.get("loop").run_turn("q")
    k.shutdown()
    assert "[custom note]" in fake.seen[0][0][1]["content"]

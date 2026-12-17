"""End-to-end runs of each preset with a scripted fake model (no network)."""
import json

import pytest

from omni_agent import Agent
from omni_agent.app import build
from omni_agent.base.loop import load_prompt
from omni_agent.mind.crosscheck import T as MIND_T
from tests.conftest import DATA, stage
from tests.fake_llm import FakeLLM, FakeLLMPlugin, call, routed, say

SENSE_TOOLS = {"list_files", "read_text", "run_python", "view_image", "todo",
               "series_open", "series_overview", "series_spectrum", "series_window_stats", "series_peaks", "series_onsets",
               "sense_verify_timebase", "sense_verify_layout", "perceive", "look", "listen", "transcribe",
               "audio_events", "diarize", "ocr", "track"}
SENSE_PROMPTS = ["system", "disclose", "sense_engine", "sense_perceive", "sense_experts"]


def test_tools_preset_via_agent(tmp_path):
    fake = FakeLLM([call(("c1", "run_python", {"code": "import csv; print(len(list(csv.reader(open('../inputs/sensor.csv')))))"})),
                    say("1201 lines")])
    r = Agent("tools", runs_dir=tmp_path / "runs", plugins={"llm": FakeLLMPlugin(fake)}).ask("How many lines?", [DATA / "sensor.csv"])
    assert r.status == "ok" and r.answer == "1201 lines" and r.stats["tool_calls"] == 1
    assert "1201" in [m for m in fake.seen[1][0] if m["role"] == "tool"][0]["content"]
    saved = json.loads((r.run_dir / "result.json").read_text())
    assert saved["preset"] == "tools" and saved["answer"] == "1201 lines" and "api_key" not in json.dumps(saved)
    assert fake.seen[0][0][0]["content"] == load_prompt(["system", "disclose"], "en")


def test_sense_preset_cards_perception_and_engine(run_dir):
    pytest.importorskip("librosa")
    pytest.importorskip("av")
    files = stage(run_dir, "sensor.csv", "tones.wav", "shapes.mp4")
    fake = FakeLLM([call(("c1", "series_open", {"path": "inputs/sensor.csv", "column": "accel_z_g"}),
                         ("c2", "look", {"path": "inputs/shapes.mp4", "at": [1.0, 3.0]})),
                    call(("c3", "series_peaks", {"handle": "S1"})),
                    say("three shocks")])
    k = build("sense", run_dir, overrides={"retry": {"base_s": 0}}, extra_plugins={"llm": FakeLLMPlugin(fake)})
    try:
        r = k.get("loop").run_turn("When does accel_z spike?", files)
    finally:
        k.shutdown()
    assert r.status == "ok" and r.answer == "three shocks"
    assert {t["function"]["name"] for t in fake.seen[0][1]} == SENSE_TOOLS
    assert fake.seen[0][0][0]["content"] == load_prompt(SENSE_PROMPTS, "en")
    first = fake.seen[0][0][1]["content"]
    text = first[0]["text"]
    assert "[Data cards]" in text and "[Perception cards]" in text and "accel_z_g" in text
    assert {p["path"] for p in first[1:]} >= {"work/views/audio_overview.png", "work/views/video_sheet.png"}
    tools = [m for m in fake.seen[1][0] if m["role"] == "tool"]
    assert tools[0]["content"].startswith("Handle S1") and "work/views/" in tools[1]["content"]
    assert (run_dir / "perceive.json").exists() and (run_dir / "experts.json").exists()


def _omni(run_dir, fakes, lang=None):
    files = stage(run_dir, "sensor.csv")
    k = build("omni", run_dir, overrides={"retry": {"base_s": 0}}, extra_plugins={"llm": routed(fakes)}, lang=lang)
    try:
        return k.get("loop").run_turn("(1) How many shocks are in accel_z?", files)
    finally:
        k.shutdown()


def compare(*agree):
    items = [{"q": "1", "main": "3", "replicas": ["3", "4"], "agree": a} for a in agree]
    return say(json.dumps({"items": items}))


def test_omni_agree_needs_no_judge(run_dir):
    fakes = {"main": FakeLLM([say("(1) 3"), compare(True)]), "rep1": FakeLLM([say("(1) 3")]),
             "rep2": FakeLLM([say("(1) 3")])}
    r = _omni(run_dir, fakes)
    assert r.answer == "(1) 3"
    gate = json.loads((run_dir / "gate.json").read_text())
    assert gate[-1] == {"adjudicate": "agree"}
    reps = json.loads((run_dir / "replicas.json").read_text())
    assert [x["i"] for x in reps] == [1, 2] and all(x["status"] == "ok" for x in reps)
    assert not (run_dir.parent / "run__rep1").exists()
    assert fakes["rep1"].seen[0][0][0]["content"] == load_prompt(SENSE_PROMPTS, "en")


def test_omni_disagree_goes_to_judge(run_dir):
    fakes = {
        "main": FakeLLM([call(("m1", "run_python", {"code": "print(3)"})), say("(1) 3"), compare(False),
                         say("(1) 3, confirmed")]),
        "rep1": FakeLLM([say("(1) 3")]),
        "rep2": FakeLLM([call(("r1", "run_python", {"code": "print(4)"})), say("(1) 4")]),
        "judge": FakeLLM([call(("j1", "list_files", {"path": "work"})), say("(1) Conclusion: 3 | Basis: main is right")]),
    }
    r = _omni(run_dir, fakes)
    assert r.answer == "(1) 3, confirmed"
    jq = fakes["judge"].seen[0][0][1]["content"]
    assert jq.startswith("You are the adjudicator") and "main_code.py" in jq and "replica2_code.py" in jq
    listing = [m for m in fakes["judge"].seen[1][0] if m["role"] == "tool"][0]["content"]
    assert "main_code.py" in listing and "replica2_code.py" in listing
    cont = fakes["main"].seen[3][0][-1]["content"]
    assert "[Independent replication and adjudication]" in cont and "main is right" in cont
    reps = json.loads((run_dir / "replicas.json").read_text())
    assert [x["i"] for x in reps] == [1, 2, "judge"] and reps[2]["status"] == "ok"
    gate = json.loads((run_dir / "gate.json").read_text())
    assert {"adjudicate": "disagree", "items": ["1"]} in gate
    assert not (run_dir.parent / "run__judge").exists()


def test_omni_zh_propagates_to_children(run_dir):
    fakes = {"main": FakeLLM([say("(1) 3"), compare(False), say("(1) 3")]), "rep1": FakeLLM([say("(1) 3")]),
             "rep2": FakeLLM([say("(1) 4")]), "judge": FakeLLM([say("(1) 3")])}
    _omni(run_dir, fakes, lang="zh")
    assert fakes["main"].seen[0][0][0]["content"] == load_prompt(SENSE_PROMPTS, "zh")
    assert fakes["rep2"].seen[0][0][0]["content"] == load_prompt(SENSE_PROMPTS, "zh")
    assert fakes["judge"].seen[0][0][0]["content"] == load_prompt(["system", "sense_engine", "sense_perceive", "sense_experts"], "zh")
    assert fakes["main"].seen[1][0][0]["content"] == MIND_T("zh", "compare_sys")
    jq = fakes["judge"].seen[0][0][1]["content"]
    assert jq.startswith(MIND_T("zh", "judge").split("{", 1)[0])


def test_relative_runs_dir_keeps_image_paths_relative(tmp_path, monkeypatch):
    pytest.importorskip("av")
    monkeypatch.chdir(tmp_path)
    fake = FakeLLM([call(("c1", "look", {"path": "inputs/shapes.mp4", "at": [1.0]})), say("ok")])
    r = Agent("sense", runs_dir="runs", plugins={"llm": FakeLLMPlugin(fake)}).ask("q", [DATA / "shapes.mp4"])
    first = fake.seen[0][0][1]["content"]
    assert [p["path"] for p in first[1:]] == ["work/views/video_sheet.png", "work/views/video_motion.png"]
    tool = [m for m in fake.seen[1][0] if m["role"] == "tool"][0]["content"]
    assert "work/views/video_frame.png" in tool and "runs/" not in tool
    assert fake.seen[1][0][-1]["content"][1] == {"type": "image_path", "path": "work/views/video_frame.png"}
    assert (r.run_dir / "work" / "views" / "video_frame.png").is_file()

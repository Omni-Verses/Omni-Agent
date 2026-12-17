"""Multi-turn conversations (Agent.conversation, omni-agent chat) and omni-agent open, with a scripted fake model."""
import json

import pytest

import omni_agent.cli as cli
from omni_agent import Agent
from tests.conftest import DATA
from tests.fake_llm import FakeLLM, FakeLLMPlugin, call, routed, say


def _agent(tmp_path, preset, fake, **kw):
    llm = fake if isinstance(fake, type) else FakeLLMPlugin(fake)
    return Agent(preset, runs_dir=tmp_path / "runs", plugins={"llm": llm}, overrides={"retry": {"base_s": 0}}, **kw)


def _users(messages):
    return [m for m in messages if m["role"] == "user"]


def _text(m):
    c = m["content"]
    return c if isinstance(c, str) else c[0]["text"]


def test_follow_up_keeps_history_and_run_dir(tmp_path):
    fake = FakeLLM([call(("c1", "read_text", {"path": "inputs/sensor.csv", "max_lines": 2})), say("1201 lines"),
                    say("three columns")])
    with _agent(tmp_path, "tools", fake).conversation([DATA / "sensor.csv"]) as c:
        r1 = c.ask("How many lines?")
        r2 = c.ask("And how many columns?")
    assert (r1.answer, r2.answer) == ("1201 lines", "three columns")
    assert r1.run_dir == r2.run_dir and c.turns == 2 and c.files == ["inputs/sensor.csv"]
    second = fake.seen[2][0]
    users = _users(second)
    assert "How many lines?" in _text(users[0]) and "inputs/sensor.csv" in _text(users[0])
    assert users[-1]["content"] == "And how many columns?"
    assert any(m["role"] == "assistant" and m["content"] == "1201 lines" for m in second)
    assert any(m["role"] == "tool" for m in second)
    saved = json.loads((r2.run_dir / "result.json").read_text())
    assert saved["question"] == "And how many columns?" and saved["turns"] == 2 and saved["preset"] == "tools"
    with pytest.raises(RuntimeError):
        c.ask("closed?")


@pytest.mark.parametrize("preset", ["tools", "sense"])
def test_one_turn_conversation_sends_the_same_requests_as_ask(tmp_path, preset):
    script = [call(("c1", "list_files", {})), say("done")]
    a, b = FakeLLM(list(script)), FakeLLM(list(script))
    _agent(tmp_path / "a", preset, a).ask("What is in the files?", [DATA / "sensor.csv"])
    with _agent(tmp_path / "b", preset, b).conversation([DATA / "sensor.csv"]) as c:
        c.ask("What is in the files?")
    assert json.dumps(a.seen, default=str) == json.dumps(b.seen, default=str)


def test_sense_cards_and_perception_only_for_new_files(tmp_path):
    pytest.importorskip("librosa")
    pytest.importorskip("av")
    fake = FakeLLM([say("a"), say("b"), say("c")])
    with _agent(tmp_path, "sense", fake).conversation([DATA / "sensor.csv"]) as c:
        c.ask("Describe the table.")
        assert c.add(DATA / "tones.wav") == ["inputs/tones.wav"]
        c.ask("And the recording?")
        c.ask("Anything else?")
    first = _users(fake.seen[0][0])[0]
    assert "[Data cards]" in _text(first) and "sensor.csv" in _text(first)
    msgs = fake.seen[1][0]
    q2 = [m for m in _users(msgs) if "And the recording?" in _text(m)][0]
    t2 = _text(q2)
    assert "inputs/tones.wav" in t2 and "[Data cards]" in t2 and "[Perception cards]" in t2 and "sensor.csv" not in t2
    assert [p["path"] for p in q2["content"][1:]] == ["work/views/audio_overview.png"]
    assert isinstance(_users(msgs)[0]["content"], str)
    q3 = _users(fake.seen[2][0])[-1]
    assert q3["content"] == "Anything else?"
    q2_again = [m for m in _users(fake.seen[2][0]) if "And the recording?" in _text(m)][0]
    assert q2_again["content"][1:] == q2["content"][1:]


def test_omni_conversation_cross_checks_the_first_turn_only(tmp_path):
    fakes = {"main": FakeLLM([say("(1) 3"), say(json.dumps({"items": [{"q": "1", "main": "3", "replicas": ["3", "3"],
                                                                         "agree": True}]})), say("follow-up")]),
             "rep1": FakeLLM([say("(1) 3")]), "rep2": FakeLLM([say("(1) 3")])}
    with _agent(tmp_path, "omni", routed(fakes)).conversation([DATA / "sensor.csv"]) as c:
        assert c.ask("(1) How many shocks are in accel_z?").answer == "(1) 3"
        assert c.ask("Which one is the largest?").answer == "follow-up"
        run_dir = c.run_dir
    reps = json.loads((run_dir / "replicas.json").read_text())
    assert [x["i"] for x in reps] == [1, 2]
    assert not fakes["main"].script and not fakes["rep1"].script


def test_open_command_needs_no_model(tmp_path, capsys, monkeypatch):
    for k in ("OPENAI_API_KEY", "OPENAI_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    assert cli.main(["open", str(DATA / "sensor.csv"), "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "sensor.csv" in out and "time_s" in out and "monotonically increasing" in out
    assert cli.main(["open", str(tmp_path / "nope.csv")]) == 2


def test_open_command_writes_overview_images(tmp_path, capsys):
    pytest.importorskip("librosa")
    assert cli.main(["open", str(DATA / "tones.wav"), "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "[audio] tones.wav" in out and "sample_rate=16000" in out
    assert (tmp_path / "o" / "work" / "views" / "audio_overview.png").is_file()
    assert str(tmp_path / "o" / "work" / "views" / "audio_overview.png") in out


def test_chat_command(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake = FakeLLM([say("1201 lines"), say("now two files")])
    monkeypatch.setattr(cli, "_agent", lambda a: _agent(tmp_path, a.preset, fake))
    lines = iter(["/files", "How many lines?", f"/add {DATA / 'tones.wav'}", "/add /does/not/exist", "/files",
                  "And now?", "/run", "/exit"])

    def fake_input(prompt=""):
        return next(lines)

    monkeypatch.setattr("builtins.input", fake_input)
    assert cli.main(["chat", "-i", str(DATA / "sensor.csv"), "--preset", "tools"]) == 0
    cap = capsys.readouterr()
    assert "1201 lines" in cap.out and "now two files" in cap.out
    assert cap.out.count("inputs/sensor.csv") == 2 and "inputs/tones.wav" in cap.out
    assert "added: inputs/tones.wav" in cap.err and "input not found" in cap.err and "turn 2" in cap.err
    last = _users(fake.seen[1][0])[-1]
    assert "And now?" in last["content"] and "inputs/tones.wav" in last["content"]
    assert "inputs/sensor.csv" not in last["content"]


def test_chat_ends_on_eof(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "_agent", lambda a: _agent(tmp_path, a.preset, FakeLLM([])))

    def eof(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert cli.main(["chat", "--preset", "tools"]) == 0
    assert "run dir:" in capsys.readouterr().err


def test_text_only_configuration_sends_no_images(tmp_path):
    pytest.importorskip("librosa")
    fake = FakeLLM([call(("c1", "look", {"path": "inputs/tones.wav", "range": [0, 2]})), say("done")])
    agent = Agent("sense", runs_dir=tmp_path / "runs", plugins={"llm": FakeLLMPlugin(fake)},
                  overrides={"retry": {"base_s": 0}, "perceive": {"auto": False}, "image_window": {"keep_last": 0}})
    r = agent.ask("Describe the recording.", [DATA / "tones.wav"])
    assert r.status == "ok"
    parts = [p for msgs, _ in fake.seen for m in msgs if isinstance(m.get("content"), list) for p in m["content"]]
    assert parts and not [p for p in parts if p.get("type") == "image_path"]
    assert "[Data cards]" in _text(_users(fake.seen[0][0])[0])

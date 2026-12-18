"""listen and transcribe can use their own OpenAI-compatible endpoints (e.g. local vLLM servers)."""
from omni_agent.app import build
from tests.fake_llm import FakeLLM, FakeLLMPlugin


def _perceive(tmp_path, overrides):
    (tmp_path / "inputs").mkdir(exist_ok=True)
    k = build("sense", tmp_path, overrides={"perceive": {"auto": False, **overrides}},
              extra_plugins={"llm": FakeLLMPlugin(FakeLLM([]))})
    return k.plugins["perceive"]


def test_separate_audio_endpoints(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    p = _perceive(tmp_path, {"audio_base_url": "http://localhost:8101/v1",
                             "transcribe_base_url": "http://localhost:8102/v1",
                             "audio_model": "qwen3-omni", "transcribe_model": "whisper-large-v3"})
    listen, tr = p._client("listen"), p._client("transcribe")
    assert str(listen.base_url).startswith("http://localhost:8101/v1")
    assert str(tr.base_url).startswith("http://localhost:8102/v1")
    assert p._client("listen") is listen


def test_default_uses_backbone_client(tmp_path):
    p = _perceive(tmp_path, {})
    assert p.endpoints["listen"] == (None, None) and p.endpoints["transcribe"] == (None, None)

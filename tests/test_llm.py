import base64
from types import SimpleNamespace as NS

import pytest
from PIL import Image

from omni_agent.base import llm as L
from omni_agent.base.llm import LLMError, OpenAIChat, _image_to_data_url, _to_wire, load_dotenv, parse_response, resolve_api


def test_parse_response_with_fake_sdk_object():
    r = NS(id="r1", usage=NS(prompt_tokens=1200, completion_tokens=30, prompt_tokens_details=NS(cached_tokens=1000)),
           choices=[NS(finish_reason="tool_calls", content_filter_results={"hate": {"filtered": False}},
                       message=NS(content=None, tool_calls=[
                           NS(id="c1", function=NS(name="run_python", arguments='{"code": "print(1)"}')),
                           NS(id="c2", function=NS(name="todo", arguments="{bad json"))]))])
    x = parse_response(r)
    assert x.usage.input == 1200 and x.usage.cached == 1000 and x.usage.output == 30
    assert x.tool_calls[0].args == {"code": "print(1)"} and x.tool_calls[1].args == {"_raw": "{bad json"}
    assert x.filtered is False and x.text == ""


def test_filtered_detected():
    r = NS(id="r2", usage=None, choices=[NS(finish_reason="content_filter", message=NS(content="", tool_calls=None))])
    assert parse_response(r).filtered


def _png(path, size=(8, 8), mode="RGB"):
    Image.new(mode, size, 128).save(path)


def test_image_path_to_data_url(tmp_path):
    _png(tmp_path / "p.png")
    out = _to_wire([{"role": "user", "content": [{"type": "image_path", "path": "p.png"}]}], tmp_path)
    url = out[0]["content"][0]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")
    assert base64.b64decode(url.split(",", 1)[1]) == (tmp_path / "p.png").read_bytes()


def test_image_reencoded_by_real_format(tmp_path):
    Image.new("RGB", (8, 8), 50).save(tmp_path / "x.png", format="JPEG")
    assert _image_to_data_url(str(tmp_path / "x.png")).startswith("data:image/jpeg;base64,")
    Image.new("I;16", (8, 8), 1000).save(tmp_path / "d.tif")
    assert _image_to_data_url(str(tmp_path / "d.tif")).startswith("data:image/png;base64,")


def test_invalid_image_becomes_placeholder(tmp_path):
    (tmp_path / "bad.png").write_bytes(b"\x89PNG not really")
    out = _to_wire([{"role": "user", "content": [{"type": "text", "text": "look"},
                                                 {"type": "image_path", "path": "bad.png"}]}], tmp_path)
    assert out[0]["content"][1] == {"type": "text", "text": L.T("en", "unreadable", path="bad.png")}
    out = _to_wire([{"role": "user", "content": [{"type": "image_path", "path": "bad.png"}]}], tmp_path, "zh")
    assert out[0]["content"][0]["text"] == L.T("zh", "unreadable", path="bad.png")


def test_image_budget_keeps_newest(tmp_path, monkeypatch):
    for i in range(3):
        _png(tmp_path / f"p{i}.png")
    size = len(_image_to_data_url(str(tmp_path / "p0.png")))
    monkeypatch.setattr(L, "_IMG_BUDGET", 2 * size)
    msgs = [{"role": "user", "content": [{"type": "image_path", "path": f"p{i}.png"}]} for i in range(3)]
    out = _to_wire(msgs, tmp_path)
    assert out[0]["content"][0]["type"] == "text" and "p0.png" in out[0]["content"][0]["text"]
    assert out[1]["content"][0]["type"] == "image_url" and out[2]["content"][0]["type"] == "image_url"


def test_image_count_limit_keeps_newest(tmp_path):
    for i in range(3):
        _png(tmp_path / f"p{i}.png")
    msgs = [{"role": "user", "content": [{"type": "image_path", "path": f"p{i}.png"}]} for i in range(3)]
    out = _to_wire(msgs, tmp_path, max_images=2)
    assert [m["content"][0]["type"] for m in out] == ["text", "image_url", "image_url"]
    assert all(m["content"][0]["type"] == "image_url" for m in _to_wire(msgs, tmp_path))


def test_resolve_api():
    assert resolve_api("auto", "gpt-5.5") == "chat"
    assert resolve_api("auto", "gpt-6") == "responses" and resolve_api("auto", "gpt-5.6-mini") == "responses"
    assert resolve_api("chat", "gpt-6") == "chat"
    with pytest.raises(ValueError):
        resolve_api("other", "x")


def test_client_config_from_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:9999/v1")
    c = OpenAIChat("gpt-6")
    assert c.api == "responses" and c.reasoning_effort == "medium"
    assert str(c.client.base_url).startswith("http://localhost:9999/v1")
    a = c.with_model("gpt-5.5")
    assert a.api == "chat" and a.reasoning_effort is None and a.settings["model"] == "gpt-5.5"
    monkeypatch.setenv("DEEPSEEK_API_KEY", "dummy-ds-key")
    assert "deepseek" in str(OpenAIChat("deepseek-chat", provider="deepseek").client.base_url)
    monkeypatch.delenv("OPENAI_API_KEY")
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        OpenAIChat("gpt-5.5")


def test_load_dotenv_does_not_override(tmp_path, monkeypatch):
    monkeypatch.setenv("OMNI_TEST_A", "keep")
    monkeypatch.delenv("OMNI_TEST_B", raising=False)
    (tmp_path / ".env").write_text("# comment\nOMNI_TEST_A=new\nexport OMNI_TEST_B='quoted'\n")
    assert load_dotenv(tmp_path / ".env")
    import os
    assert os.environ["OMNI_TEST_A"] == "keep" and os.environ["OMNI_TEST_B"] == "quoted"
    monkeypatch.delenv("OMNI_TEST_B")
    assert not load_dotenv(tmp_path / "missing.env")


def test_context_overflow_classified():
    import openai

    def bad(msg):  # a BadRequestError without an HTTP response object
        e = openai.BadRequestError.__new__(openai.BadRequestError)
        Exception.__init__(e, msg)
        e.status_code = 400
        return e
    assert L._classify(bad("This model's maximum context length is 131072 tokens. However, you requested 140000"
                           )).kind == "context"
    assert L._classify(bad("Invalid value for tool_choice")).kind == "bad_request"

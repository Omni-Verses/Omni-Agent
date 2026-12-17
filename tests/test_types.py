import dataclasses
import json

import pytest

from omni_agent.types import Block, Event, LLMResponse, ToolCall, ToolResult, Usage, to_dict


def roundtrip(obj):
    return type(obj).from_dict(json.loads(json.dumps(to_dict(obj))))


def test_frozen():
    c = ToolCall("c1", "run_python", {"code": "1"})
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.name = "x"


def test_tool_result_roundtrip():
    r = ToolResult(call_id="c1", ok=True, summary="peak at 161.7 Hz", data={"peaks": [161.7]})
    assert roundtrip(r) == r


def test_llm_response_roundtrip():
    r = LLMResponse(text="", tool_calls=(ToolCall("c1", "read_text", {"path": "inputs/a.csv"}),),
                    usage=Usage(1000, 800, 50), finish_reason="tool_calls", raw_id="x")
    assert roundtrip(r) == r


def test_event():
    e = Event(seq=1, t="2026-11-23T08:00:00.000Z", agent="main", type="assistant",
              data={"text": "hi"}, step=1, usage=Usage(10, 0, 2), dur_ms=800)
    assert roundtrip(e) == e
    with pytest.raises(ValueError):
        Event(seq=2, t="", agent="main", type="no_such_type")


def test_block():
    assert Block("outside the run directory").reason == "outside the run directory"

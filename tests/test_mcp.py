"""MCP contract: start the server over stdio, list the tools and call a few of them."""
import asyncio
import os
import sys

import pytest

from tests.conftest import DATA

pytest.importorskip("mcp")
from mcp.client import Client  # noqa: E402
from mcp.client.stdio import StdioServerParameters  # noqa: E402

EXPECTED = {"sense_open", "omni_ask", "series_open", "series_overview", "series_spectrum", "series_window_stats",
            "series_peaks", "series_onsets", "sense_verify_timebase", "sense_verify_layout", "perceive", "look", "listen",
            "transcribe", "audio_events", "diarize", "ocr", "track"}


def text(r):
    return "\n".join(c.text for c in r.content if getattr(c, "text", None))


def test_stdio_contract(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    params = StdioServerParameters(command=sys.executable, args=["-m", "omni_agent", "mcp", "--workdir", str(tmp_path)],
                                   env=env, cwd=str(tmp_path))

    async def run():
        async with Client(params) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert set(tools) == EXPECTED
            assert tools["look"].input_schema["required"] == ["path"]
            assert "absolute path" in tools["look"].input_schema["properties"]["path"]["description"]

            r = await c.call_tool("sense_open", {"path": str(DATA / "sensor.csv")})
            assert not r.is_error and "accel_z_g" in text(r)
            r = await c.call_tool("series_open", {"path": str(DATA / "sensor.csv"), "column": "accel_z_g"})
            assert not r.is_error and text(r).startswith("Handle S1")
            r = await c.call_tool("series_peaks", {"handle": "S1"})
            assert not r.is_error
            r = await c.call_tool("look", {"path": str(tmp_path / "missing.wav")})
            assert r.is_error and "File not found" in text(r)
            r = await c.call_tool("listen", {"path": str(DATA / "tones.wav")})
            assert r.is_error and "OPENAI_API_KEY" in text(r)
            r = await c.call_tool("omni_ask", {"question": "q", "paths": [str(DATA / "sensor.csv")]})
            assert r.is_error

            if _has("librosa"):
                r = await c.call_tool("sense_open", {"path": str(DATA / "tones.wav")})
                assert not r.is_error and any(x.type == "image" for x in r.content)

    asyncio.run(run())


def _has(mod):
    import importlib.util
    return importlib.util.find_spec(mod) is not None

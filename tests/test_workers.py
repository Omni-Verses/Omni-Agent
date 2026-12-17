"""Smoke tests of the Sense worker scripts on the demo inputs (skipped when optional dependencies are missing)."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from omni_agent.sense import cards_worker, experts_worker, perceive_worker
from omni_agent.sense.cards import WORKER as CARDS
from omni_agent.sense.experts import EXPERTS_ENV
from omni_agent.sense.experts import WORKER as EXPERTS
from omni_agent.sense.perceive import WORKER as PERCEIVE
from tests.conftest import DATA


def has(*mods):
    return all(importlib.util.find_spec(m) for m in mods)


def perceive(args, tmp_path):
    a = {"out_dir": str(tmp_path / "views"), "lang": "en", **args}
    r = subprocess.run([sys.executable, "-I", str(PERCEIVE), json.dumps(a)], capture_output=True, text=True, timeout=240)
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_cards_worker(lang):
    r = subprocess.run([sys.executable, "-I", str(CARDS), str(DATA), "--lang", lang], capture_output=True, text=True, timeout=90)
    out = r.stdout
    assert r.returncode == 0 and "sensor.csv" in out and "tones.wav" in out and "shapes.mp4" in out
    assert "accel_z_g: min=0.8617 max=3.5376" in out
    assert cards_worker.TEXT[lang]["text_n"].format(n=1201) in out


def test_text_tables_match():
    for mod in (cards_worker, perceive_worker, experts_worker):
        assert set(mod.TEXT["en"]) == set(mod.TEXT["zh"]), mod.__name__


def test_perceive_image_and_unique_names(tmp_path):
    Image.new("RGB", (64, 48), (200, 30, 30)).save(tmp_path / "red.png")
    a = perceive({"op": "perceive", "path": str(tmp_path / "red.png")}, tmp_path)
    b = perceive({"op": "perceive", "path": str(tmp_path / "red.png")}, tmp_path)
    assert a["kind"] == "image" and "64" in a["text"]
    assert a["images"] and b["images"] and a["images"][0] != b["images"][0]
    assert all(Path(p).is_file() for p in a["images"] + b["images"])


@pytest.mark.skipif(not has("librosa", "soundfile"), reason="needs the perception extra")
def test_perceive_audio(tmp_path):
    r = perceive({"op": "perceive", "path": str(DATA / "tones.wav")}, tmp_path)
    assert r["kind"] == "audio" and "duration=6.000s" in r["text"] and r["images"]
    r = perceive({"op": "look", "path": str(DATA / "tones.wav"), "range": [0.4, 1.0]}, tmp_path)
    assert r["images"]


@pytest.mark.skipif(not has("av"), reason="needs the perception extra")
def test_perceive_video(tmp_path):
    r = perceive({"op": "perceive", "path": str(DATA / "shapes.mp4")}, tmp_path)
    assert r["kind"] == "video" and "decoded frames=40" in r["text"] and len(r["images"]) == 2
    r = perceive({"op": "look", "path": str(DATA / "shapes.mp4"), "at": [1.0], "region": [0, 40, 160, 120]}, tmp_path)
    assert len(r["images"]) == 1


def experts_python():
    py = os.environ.get("OMNI_AGENT_EXPERTS_PYTHON")
    if not py:
        return None
    probe = "import torch, transformers, ultralytics, speechbrain, webrtcvad"
    return py if subprocess.run([py, "-c", probe], capture_output=True, timeout=120).returncode == 0 else None


@pytest.mark.skipif(not experts_python(), reason="set OMNI_AGENT_EXPERTS_PYTHON to an environment from scripts/setup_experts.sh")
@pytest.mark.parametrize("op,name,expect", [("audio_events", "tones.wav", "[audio_events"), ("track", "shapes.mp4", "[track")])
def test_experts_worker(op, name, expect):
    a = {"op": op, "path": str(DATA / name), "_lang": "en"}
    r = subprocess.run([experts_python(), "-I", str(EXPERTS), json.dumps(a)], capture_output=True, text=True, timeout=600,
                       env={**os.environ, **EXPERTS_ENV})
    text = json.loads(r.stdout.strip().splitlines()[-1])["text"]
    assert text.startswith(expect) and "expert call failed" not in text

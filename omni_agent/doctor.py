"""``omni-agent doctor``: report which optional parts of the system are available."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__

CORE = ["openai", "yaml", "numpy", "scipy", "matplotlib", "PIL"]
PERCEPTION = ["av", "librosa", "soundfile", "pandas", "h5py", "nibabel", "pydicom", "trimesh", "laspy", "tifffile",
              "pymupdf", "pyedflib", "obspy", "astropy", "netCDF4"]
EXPERTS = ["torch", "transformers", "speechbrain", "ultralytics", "lap", "webrtcvad", "pytesseract", "cv2", "sklearn",
           "librosa", "av"]
KEY_ENVS = ["OPENAI_API_KEY", "DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY", "OPENROUTER_API_KEY"]
AST_REPO = "models--MIT--ast-finetuned-audioset-10-10-0.4593"


def cache_dir() -> Path:
    return Path(os.environ.get("OMNI_AGENT_CACHE") or Path.home() / ".cache" / "omni-agent")


def _probe(python: str, modules: list[str]) -> dict[str, bool] | None:
    code = ("import importlib.util, json, sys; "
            "print(json.dumps({m: importlib.util.find_spec(m) is not None for m in sys.argv[1:]}))")
    try:
        r = subprocess.run([python, "-I", "-c", code, *modules], capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return None


def _line(ok: bool | None, name: str, detail: str = "") -> str:
    mark = {True: "ok", False: "--", None: "!!"}[ok]
    return f"[{mark}] {name}" + (f": {detail}" if detail else "")


def run(python: str | None = None, experts_python: str | None = None) -> int:
    from .base.base_tools import no_network_prefix
    from .sense.experts import default_experts_python

    out, fatal = [], False
    out.append(f"omni-agent {__version__}")
    v = sys.version_info
    py_ok = v >= (3, 10)
    fatal |= not py_ok
    out.append(_line(py_ok, "python", f"{v.major}.{v.minor}.{v.micro} ({sys.executable})"))
    missing = [m for m in CORE if importlib.util.find_spec(m) is None]
    fatal |= bool(missing)
    out.append(_line(not missing, "core packages", "all present" if not missing else "missing " + ", ".join(missing)))

    out.append("\nsystem tools")
    for tool, use in (("ffmpeg", "listen, transcribe, video and audio decoding"), ("ffprobe", "listen"),
                      ("tesseract", "ocr expert"), ("file", "format cards")):
        path = shutil.which(tool)
        out.append(_line(bool(path), tool, path or f"not found (needed for {use})"))
    prefix = no_network_prefix()
    out.append(_line(bool(prefix), "run_python network isolation",
                     prefix[0] if prefix else "unavailable; run_python with network: false will still have network"))

    tool_py = python or sys.executable
    out.append(f"\ntool interpreter: {tool_py}")
    found = _probe(tool_py, CORE[2:] + PERCEPTION)
    if found is None:
        out.append(_line(None, "probe failed", "cannot run this interpreter"))
    else:
        have = [m for m in PERCEPTION if found.get(m)]
        lack = [m for m in PERCEPTION if not found.get(m)]
        out.append(_line(all(found.get(m) for m in CORE[2:]), "numpy / scipy / matplotlib / PIL"))
        out.append(_line(not lack, "perception packages", f"{len(have)}/{len(PERCEPTION)} present"
                         + (f"; missing {', '.join(lack)} (pip install 'omni-agent-harness[perception]')" if lack else "")))

    exp_py = experts_python or default_experts_python()
    out.append(f"\nexperts interpreter: {exp_py}")
    found = _probe(exp_py, EXPERTS)
    if found is None:
        out.append(_line(None, "probe failed", "cannot run this interpreter"))
    else:
        lack = [m for m in EXPERTS if not found.get(m)]
        out.append(_line(not lack, "expert packages", "all present" if not lack else
                         f"missing {', '.join(lack)} (see scripts/setup_experts.sh)"))
    cache = cache_dir()
    hf = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    ast_ok = (cache / "ast" / "config.json").is_file() or (hf / AST_REPO).is_dir()
    out.append(f"model cache: {cache}")
    out.append(_line(ast_ok, "AST audio tagger", "found" if ast_ok else "missing (audio_events)"))
    ecapa_ok = (cache / "ecapa" / "hyperparams.yaml").exists()
    out.append(_line(ecapa_ok, "ECAPA speaker encoder", "found" if ecapa_ok else "missing (diarize)"))
    yolo = Path(os.environ.get("OMNI_AGENT_YOLO_WEIGHTS") or cache / "yolov8n.pt")
    out.append(_line(yolo.is_file(), "YOLOv8n weights", "found" if yolo.is_file() else "missing (track)"))

    out.append("\nmodel backend")
    for k in KEY_ENVS:
        if k == "OPENAI_API_KEY" or os.environ.get(k):
            out.append(_line(bool(os.environ.get(k)), k, "set" if os.environ.get(k) else "not set"))
    out.append(_line(True if os.environ.get("OPENAI_BASE_URL") else False, "OPENAI_BASE_URL",
                     "set" if os.environ.get("OPENAI_BASE_URL") else "not set (official OpenAI endpoint)"))
    out.append(_line(importlib.util.find_spec("mcp") is not None, "mcp package",
                     "present" if importlib.util.find_spec("mcp") else "missing (pip install 'omni-agent-harness[mcp]')"))
    print("\n".join(out))
    return 1 if fatal else 0

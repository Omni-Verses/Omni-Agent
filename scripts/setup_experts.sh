#!/usr/bin/env bash
# Set up the perception experts (audio_events, diarize, ocr, track):
#   1. a separate Python environment with torch, transformers, speechbrain, ultralytics, ...
#   2. the expert models in the model cache (AST audio tagger, ECAPA speaker encoder, YOLOv8n), so the experts
#      run offline afterwards.
#
# usage: scripts/setup_experts.sh [--python PATH] [--env-only | --models-only]
#   --python PATH   install into an existing interpreter instead of creating a conda env or venv
#   --env-only      only create the environment
#   --models-only   only download the models (needs an interpreter from a previous run, via --python)
#
# Environment:
#   OMNI_EXPERTS_ENV   conda env name (default omni-experts)
#   OMNI_AGENT_CACHE   model cache (default ~/.cache/omni-agent)
#   TORCH_INDEX_URL    pip index for torch (default: the CPU wheels on Linux, PyPI on macOS)
#
# Downloads about 1-3 GB in total, models about 0.4 GB (torch is most of it). Python comes from conda (or venv); everything else
# comes from pip, because mixing conda and pip builds of torch / OpenMP makes the expert processes crash.
set -euo pipefail

ENV_NAME="${OMNI_EXPERTS_ENV:-omni-experts}"
CACHE="${OMNI_AGENT_CACHE:-$HOME/.cache/omni-agent}"
PY=""
DO_ENV=1
DO_MODELS=1

while [ $# -gt 0 ]; do
  case "$1" in
    --python) PY="$2"; shift 2 ;;
    --env-only) DO_MODELS=0; shift ;;
    --models-only) DO_ENV=0; shift ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [ -z "$PY" ]; then
  if command -v conda >/dev/null 2>&1; then
    if ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
      echo "==> creating conda env $ENV_NAME (python 3.11)"
      conda create -y -n "$ENV_NAME" python=3.11
    fi
    PY="$(conda run -n "$ENV_NAME" python -c 'import sys; print(sys.executable)')"
  else
    VENV="$CACHE/experts-venv"
    if [ ! -x "$VENV/bin/python" ]; then
      echo "==> conda not found; creating venv $VENV"
      python3 -m venv "$VENV"
    fi
    PY="$VENV/bin/python"
  fi
fi
echo "==> experts interpreter: $PY"

if [ "$DO_ENV" = 1 ]; then
  if [ -z "${TORCH_INDEX_URL:-}" ] && [ "$(uname -s)" = "Linux" ]; then
    TORCH_INDEX_URL="https://download.pytorch.org/whl/cpu"
  fi
  "$PY" -m pip install --upgrade pip
  echo "==> installing torch"
  if [ -n "${TORCH_INDEX_URL:-}" ]; then
    "$PY" -m pip install torch torchaudio --index-url "$TORCH_INDEX_URL"
  else
    "$PY" -m pip install torch torchaudio
  fi
  echo "==> installing the expert packages"
  "$PY" -m pip install numpy scipy scikit-learn librosa soundfile av pillow opencv-python-headless pytesseract \
    webrtcvad-wheels lap transformers speechbrain ultralytics huggingface_hub
fi

if [ "$DO_MODELS" = 1 ]; then
  mkdir -p "$CACHE"
  echo "==> downloading models into $CACHE"
  OMNI_CACHE="$CACHE" KMP_DUPLICATE_LIB_OK=TRUE "$PY" - <<'PYEOF'
import os
import shutil
from pathlib import Path

cache = Path(os.environ["OMNI_CACHE"])

from huggingface_hub import snapshot_download

snapshot_download("MIT/ast-finetuned-audioset-10-10-0.4593", local_dir=str(cache / "ast"),
                  allow_patterns=["*.json", "*.safetensors"])
print("AST audio tagger:", cache / "ast")

from speechbrain.inference.speaker import EncoderClassifier
from speechbrain.utils.fetching import LocalStrategy

EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(cache / "ecapa"),
                               run_opts={"device": "cpu"}, local_strategy=LocalStrategy.COPY)
print("ECAPA speaker encoder:", cache / "ecapa")

from ultralytics import YOLO

weights = cache / "yolov8n.pt"
if not weights.is_file():
    cwd = os.getcwd()
    os.chdir(cache)
    try:
        YOLO("yolov8n.pt")
    finally:
        os.chdir(cwd)
print("YOLOv8n weights:", weights, "ok" if weights.is_file() else "MISSING")
shutil.rmtree(cache / "ast" / ".cache", ignore_errors=True)
PYEOF
fi

if ! command -v tesseract >/dev/null 2>&1; then
  echo "==> tesseract not found (needed by the ocr expert): brew install tesseract  |  apt-get install tesseract-ocr"
fi

echo
echo "Done. Point omni-agent at this environment:"
echo "  export OMNI_AGENT_EXPERTS_PYTHON=\"$PY\""
if [ "$CACHE" != "$HOME/.cache/omni-agent" ]; then
  echo "  export OMNI_AGENT_CACHE=\"$CACHE\""
fi
echo "Then check with: omni-agent doctor"

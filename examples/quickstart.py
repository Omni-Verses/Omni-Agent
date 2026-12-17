"""Ask Omni-Agent about one of the demo inputs.

    export OPENAI_API_KEY=...            # and OPENAI_BASE_URL for another OpenAI-compatible endpoint
    python examples/quickstart.py                       # omni preset, default model
    python examples/quickstart.py --preset sense --model gpt-5.5
"""
import argparse
from pathlib import Path

from omni_agent import Agent

DATA = Path(__file__).resolve().parent / "data"
QUESTIONS = {
    "tones.wav": "How many tone bursts are in this recording? Give the start time (s) and frequency (Hz) of each.",
    "sensor.csv": "At what times does accel_z exceed 2 g, and what is the mean temperature over the log?",
    "shapes.mp4": "Which shapes move in this video, in which direction does each move, and how many frames are there?",
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="omni")
    ap.add_argument("--model")
    ap.add_argument("--file", default="tones.wav", choices=sorted(QUESTIONS))
    a = ap.parse_args()
    agent = Agent(preset=a.preset, model=a.model)
    r = agent.ask(QUESTIONS[a.file], [DATA / a.file])
    print(r.answer)
    st = r.stats
    print(f"\n[{r.status}] {st.get('steps')} steps, {st.get('tokens_in')} input / {st.get('tokens_out')} output tokens; "
          f"run dir {r.run_dir}")

"""Local video-color-profiler entry point."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from color_engine.cli import run

if __name__ == "__main__":
    raise SystemExit(run("video-color-profiler"))

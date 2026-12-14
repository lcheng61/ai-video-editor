"""Local color tools shared by the nine skill entry points."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents/skills"
CACHE = Path(os.environ.get("VIDEO_CACHE") or ROOT / ".cache/video-analysis") / "colors"
os.environ.setdefault("MPLCONFIGDIR", str(CACHE / "matplotlib"))
for name in (
    "ai-video-editor",
    "video-inspector",
    "video-quality",
    "technical-colorist",
):
    sys.path.insert(0, str(SKILLS / name / "scripts"))

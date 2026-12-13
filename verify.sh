#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -x .venv/bin/python3 ]] || { echo "Run ./setup.sh first." >&2; exit 1; }
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
for tool in ffmpeg ffprobe swiftc; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. See README.md." >&2; exit 1; }
done
ffmpeg -hide_banner -encoders 2>/dev/null | grep -w libx264 >/dev/null || {
    echo "Synthetic tests require FFmpeg with libx264." >&2
    exit 1
}
ffprobe -version >/dev/null
ffmpeg -hide_banner -filters 2>/dev/null | grep -w lut3d >/dev/null || {
    echo "Native grading previews require FFmpeg with lut3d." >&2
    exit 1
}
work=$(mktemp -d)
export VIDEO_CACHE="$work/cache"
trap 'rm -rf -- "$work"' EXIT
python3 -m pip --no-cache-dir check
python3 - <<'PY'
from pathlib import Path
import cv2, numpy, scenedetect, yaml

skills = Path(".agents/skills")
for name in ("ai-video-editor", "smart-trim", "video-inspector", "video-quality", "technical-colorist"):
    if not (skills / name / "SKILL.md").is_file():
        raise SystemExit(f"Missing skill: {name}")
for folder in sorted(skills.iterdir()):
    if not folder.is_dir() or folder.name.startswith("."):
        continue
    text = (folder / "SKILL.md").read_text()
    _, marker, body = text.partition("---\n")
    header, end, instructions = body.partition("\n---\n")
    meta = yaml.safe_load(header) or {}
    if not (text.startswith("---\n") and marker and end and instructions.strip()
            and meta.get("name") == folder.name and meta.get("description")):
        raise SystemExit(f"Invalid SKILL.md in {folder}")
print(f"OpenCV {cv2.__version__}, NumPy {numpy.__version__}, PySceneDetect {scenedetect.__version__}")
PY
swiftc -module-cache-path "$PWD/.venv/swift-module-cache" .agents/skills/smart-trim/scripts/Review.swift -o "$work/review"
echo "Review window compiled."
swiftc -module-cache-path "$PWD/.venv/swift-module-cache" .agents/skills/technical-colorist/scripts/Compare.swift -o "$work/compare"
# Standalone SwiftUI playback requires a direct AVKit dependency at runtime.
otool -L "$work/compare" | grep -F "/AVKit.framework/" >/dev/null || { echo "Comparison player missing AVKit" >&2; exit 1; }
swiftc -module-cache-path "$PWD/.venv/swift-module-cache" .agents/skills/technical-colorist/scripts/Scene.swift -o "$work/scene"
for test in .agents/skills/*/scripts/test_*.py; do
    [[ -f "$test" ]] || continue
    python3 "$test" | tail -n 1
done
echo "Local checks passed."

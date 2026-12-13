#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

for tool in ffmpeg ffprobe swiftc; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. See README.md for prerequisites." >&2; exit 1; }
done

if [[ ! -x .venv/bin/python3 ]]; then
    if [[ -e .venv ]]; then
        echo "Existing .venv has no python3. Move it aside before retrying." >&2
        exit 1
    fi
    interpreter=python3
    if command -v python3.12 >/dev/null; then interpreter=python3.12; fi
    "$interpreter" -c 'import sys; sys.version_info >= (3, 10) or sys.exit("Install Python 3.12 first (brew install python@3.12)")'
    "$interpreter" -m venv .venv
fi
.venv/bin/python3 -m pip install --disable-pip-version-check -q -r requirements.txt
echo "Checking all five skills, FFmpeg color filters and native playback support…"
exec ./verify.sh

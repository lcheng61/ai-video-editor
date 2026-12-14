---
name: video-color-profiler
description: Measure footage color and lighting across shots using the local color engine. Use for local clip or directory.
---

# Measure footage color and lighting across shots

Input — Local clip or directory. Output — video_profile.json, sample statistics and palette. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/video-color-profiler/scripts/run.py "$HOME/workplace/videos2" --mode quick --shots
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/video-color-profiler/scripts/test_video_color_profiler.py` for an isolated synthetic test.

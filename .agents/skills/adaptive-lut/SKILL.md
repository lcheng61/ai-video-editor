---
name: adaptive-lut
description: Optimize a look with held-out frames and style constraints using the local color engine. Use for clip or directory and a verified look.
---

# Optimize a look with held-out frames and style constraints

Input — Clip or directory and a verified look. Output — grade.cube, adaptation.json and review.html. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/adaptive-lut/scripts/run.py "$HOME/workplace/videos2" --suffix _D --adaptation faithful
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/adaptive-lut/scripts/test_adaptive_lut.py` for an isolated synthetic test.

For an independent technical screen of a local rendered file use [Video Quality Validator](../video-quality-validator/SKILL.md). For an independent mathematical signature check, keep adaptation.json beside grade.cube and use validate-lut with the same source and original look. A preserved signature does not approve the grade.

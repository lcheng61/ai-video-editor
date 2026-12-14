---
name: color-viewer
description: Compare looks on one local frame using the local color engine. Use for clip or directory and repeated --compare looks.
---

# Compare looks on one local frame

Input — Clip or directory and repeated --compare looks. Output — Local review.html and preview images. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/color-viewer/scripts/run.py "$HOME/workplace/videos2" --compare natural.cube --compare vintage.cube
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/color-viewer/scripts/test_color_viewer.py` for an isolated synthetic test.

For paired local videos use the sibling video-quality-validator with `.venv/bin/python3 -m quality_engine compare original.mp4 graded.mp4 --review`. Open review.html locally. For original and adapted LUTs on one source frame use validate-lut --review with verified recipes. Confirm playback alignment manually and leave preference decisions to the user. See README.md for batch review and limitations.

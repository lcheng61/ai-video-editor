---
name: shot-matching
description: Match clip tone and color strength against an anchor using the local color engine. Use for batch and a reference clip using one look.
---

# Match clip tone and color strength against an anchor

Input — Batch and a reference clip using one look. Output — Per-clip grade.cube, anchor metrics and reviews. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/shot-matching/scripts/run.py "$HOME/workplace/videos2" --reference "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/shot-matching/scripts/test_shot_matching.py` for an isolated synthetic test.

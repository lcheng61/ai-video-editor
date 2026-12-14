---
name: lut-designer
description: Design original display-referred creative LUTs using the local color engine. Use for preset and optional --recipe json.
---

# Design original display-referred creative LUTs

Input — Preset and optional --recipe JSON. Output — Cube, recipe and provenance. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/lut-designer/scripts/run.py --preset teal-orange --size 65
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/lut-designer/scripts/test_lut_designer.py` for an isolated synthetic test.

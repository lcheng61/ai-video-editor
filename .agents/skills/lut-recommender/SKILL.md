---
name: lut-recommender
description: Rank compatible looks for each recording using the local color engine. Use for clip or directory and preferred tags.
---

# Rank compatible looks for each recording

Input — Clip or directory and preferred tags. Output — ranking.json with measured penalties. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/lut-recommender/scripts/run.py "$HOME/workplace/videos2" --tag natural
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/lut-recommender/scripts/test_lut_recommender.py` for an isolated synthetic test.

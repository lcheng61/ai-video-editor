---
name: video-inspector
description: Inspect local video stream metadata, 4K dimensions, frame rate, color tags and likely Resolve Free compatibility without sampling frames.
---

# Video Inspector

Use the [repository environment](../../../README.md) and sibling ai-video-editor metadata reader. From the checkout root run the following with a user-selected file or directory and a new report directory.

```sh
source .venv/bin/activate
python3 .agents/skills/video-inspector/scripts/inspector.py "/local/clips" --out reports/inspection --suffix _D
```

MOV, MP4, M4V and MKV are processed locally. Optional `--recursive`, `--prefix` and `--suffix` filter filename stems case-insensitively. Check batch.json for failures and report.json for each clip. Only return compact metadata to the agent. Never upload media, overwrite originals or infer a DJI camera profile from color tags. Confirm uncertain imports in Resolve Free. Use video-quality to measure frames or technical-colorist for an explicitly confirmed grade.

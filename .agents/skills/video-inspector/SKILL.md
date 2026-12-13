---
name: video-inspector
description: Inspect local video stream metadata, 4K dimensions, frame rate, color tags and likely Resolve Free compatibility or estimate the recording profile from metadata and optional visual sampling.
---

# Video Inspector

Use the [repository environment](../../../README.md) and sibling ai-video-editor metadata reader. From the checkout root run the following with a user-selected file or directory and a new report directory.

```sh
source .venv/bin/activate
python3 .agents/skills/video-inspector/scripts/inspector.py "/local/clips" --out reports/inspection --suffix _D
```

MOV, MP4, M4V and MKV are processed locally. Optional `--recursive`, `--prefix` and `--suffix` filter filename stems case-insensitively. Check batch.json for failures and report.json for each clip. Only return compact metadata to the agent. Never upload media, overwrite originals or infer a DJI camera profile from color tags. Confirm uncertain imports in Resolve Free. Use video-quality to measure frames or technical-colorist for an explicitly confirmed grade.

## Recording mode

Default inspection reads metadata only. Add `--detect-profile --mode balanced` for camera tags and 12 samples via video-quality. Quick and detailed modes use 4 and 30 samples. The report includes a DJI metadata schema name when found. Numeric protobuf fields without verified mappings are deliberately left uninterpreted.

The 0–3 confidence scale ranks evidence, not probabilities. Zero is inconclusive or conflicting. One indicates visual cues only. Two identifies a transfer tag such as HLG or PQ. Three indicates an explicit recognized mode label. Visual cues require agreement among at least 75% of four or more samples. Scene lighting, saturation, filters and previous edits affect the estimate. Never distinguish D-Log from D-Log 2 by appearance. Always confirm the recording profile before grading.

To compare candidates, supply local camera-specific unit-domain cubes with repeated `--compare-lut "/local/candidate.cube"` arguments. This enables detection, then uses technical-colorist and Smart Trim to show the same source excerpt against each candidate in order. Done advances to the next candidate. These temporary previews are deleted on close. Choosing Done never approves grading. Without verified LUTs, report the uncertainty and keep the original unchanged.

## DJI companions

Matching LRF files beside MP4 originals are checked automatically. Read companion for pairing status. The original supplies the camera model, ColorGammaSxS, white balance, tint, lens and timing. A camera gamma tag is stronger evidence than generic BT.709 stream tags. Report the declared gamma without guessing a creative look. Profile sampling may use the companion. Pass `--original` to measure the original instead. Grade comparisons always read the original.

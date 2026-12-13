---
name: ai-video-editor
description: Analyze local DJI Pocket 4 Pro 4K MOV or MP4 footage before editing in DaVinci Resolve Free. Use for metadata, hard cuts, blur, camera shake and exposure screening on Apple Silicon.
---

# Local footage analysis

Input is one local MOV or MP4. Output is one JSON object on stdout. This skill never exports video. For editing the edges of a clip, use the sibling smart-trim skill. Run from the checkout containing this file. If .venv is missing, follow the [repository setup](../../../README.md).

Keep all media on this Mac. Never send video, frames, thumbnails or audio to any AI agent, cloud services or remote tools. Use only compact JSON metadata and numerical results. Keep originals read-only. Do not request visual previews or print raw tool logs.

From the repository root use the existing virtual environment and run only the needed command. Process one clip at a time on the 16 GB M5 Air.

```sh
source .venv/bin/activate
scripts=.agents/skills/ai-video-editor/scripts
python3 "$scripts/metadata.py" "/local/path/clip.MOV"
python3 "$scripts/analyze.py" "/local/path/clip.MOV"
```

The second command includes metadata. It streams 640×360 analysis frames through PySceneDetect and OpenCV using FFmpeg VideoToolbox with software fallback on startup failure. No media files are written. For many cuts, redirect JSON to a new local report and extract only relevant rows with python3. Reuse these scripts across sessions.

## Interpret the rows

- Frame ranges are zero-based and end-exclusive. Start seconds use average fps and are approximate for variable frame rates. Content changes can include flashes and miss gradual transitions.
- Lower mean Laplacian variance suggests blur among similarly textured shots. Mean luma spans 0–255. Dark and bright are fractions at or below 5 and at or above 250. These describe decoded pixels. Log or HDR footage requires separate grading judgment.
- Shake is mean change in consecutive phase-correlation translation vectors in analysis pixels per frame squared. Pairs counts usable comparisons. Null indicates insufficient tracking. Moving subjects can mimic shake. Compare similar frame rates and framing. The analysis stretches non-16:9 sources. Never discard clips based on scores alone.

Treat resolve_free as a screening estimate. [Blackmagic’s Free edition description](https://www.blackmagicdesign.com/products/davinciresolve) covers most 8-bit formats through UHD 3840×2160 at 60 fps. Confirm import and playback locally for check_import, especially 10-bit or high-frame-rate recordings. Analysis requires no Studio features.

Use video-inspector for batch metadata, video-quality for sampled review flags, and technical-colorist for LUTs and grading previews. Preserve original 4K dimensions in any future final render and use only local models.

Run `python3 "$scripts/test_local.py"` for synthetic checks with FFmpeg libx264, FFprobe, OpenCV, NumPy and PySceneDetect 0.7.x.

## DJI companions

When a matching LRF is verified beside an MP4, analyze.py uses it for preliminary scene and quality screening. Read analyzed for the actual file and frame rate. Scene boundaries map back to approximate original frame numbers via timestamps. Motion and sharpness reflect the analyzed stream. Use `--original` to verify fine detail, camera shake and frame positions. Metadata always describes the supplied original.

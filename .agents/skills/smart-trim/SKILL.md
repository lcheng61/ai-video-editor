---
name: smart-trim
description: Trim local DJI MOV or MP4 clips or folders without re-encoding. Use for automatic edge detection, fixed head or tail removal, or keeping a time range, with local playback and per-clip approval or explicit auto mode.
---

# Smart trim

Input is one local MOV or MP4 or a folder. This skill imports the sibling ai-video-editor scripts. Output is a stream of JSON records with one record per line. A successful export also produces a separate video file. Run from the checkout containing this file. If .venv is missing, follow the [repository setup](../../../README.md).

Keep footage, frames, audio and previews on the Mac. Never upload media or use remote playback tools. Return only compact numerical results, filenames and decisions. Work on user-selected local inputs only. Preserve originals.

## Decide before running

Ask “Would you like to review each trim with before-and-after playback, or let me apply trims automatically for this batch?” unless the user already specified the mode for this job. Wait for a clear choice. Smart detection alone does not authorize automatic export. A dry run is safe while waiting.

Use the repository environment and sibling ai-video-editor scripts. From the repository root in Terminal:

```sh
source .venv/bin/activate
trim=.agents/skills/smart-trim/scripts/trim.py
python3 "$trim" --input "/local/raw" --dry-run
python3 "$trim" --input "/local/raw" --mode manual
```

- Omit time options for smart detection. Add `--start 3 --end 5` to remove seconds or `--from 00:15 --to 01:30` to keep a range. Use separate invocations for different ranges. Add `--minimum 15` to skip shorter sources.
- **Manual** starts one native macOS review window per clip. Allow local UI access and use the installed Swift compiler and AVKit. The temporary player is compiled once per batch. Keep the process running for the user's decision. Never simulate approval or switch to auto on failure.
- Before plays the original. After replays the selected range in the same player. Drag yellow start and end handles to keyframes, click or drag the track to scrub the original, and use Reset to restore the suggestion. The two reasons describe the initial recommendation only. Interpret them as possible defects. Changes to the handles update the selected range and duration.
- Only the user's **Approve & Save** click authorizes export of the current selection in manual mode. Skip or window close declines that clip. An unchanged selection cannot be saved. On playback failure, skip and report the problem.
- **Auto** uses `--mode auto` for the agreed inputs only. It skips playback and individual prompts. Without a mode Terminal asks first. A dry run never writes media. It can populate the local suggestion cache.

## Interpret results

The viewer shows clip position, source resolution and frame rate. One worker analyzes upcoming clips while the user reviews in order. A waiting panel shows progress if the next analysis is unfinished. Analysis complete means that scanning finished. Wait for the final JSON record with completed, exports and errors before reporting batch completion. Report verified_resolution for saved clips.

Smart suggestions persist in the ignored .cache/smart-trim directory. Reuse requires matching source identity, size, timestamps, timing and cache version. Cache entries never include frames, audio or user approval. Keyframes and output properties are checked separately.

The script handles direct MOV/MP4 children. Smart mode compares half-second windows against the clip's typical sharpness and checks severe clipping and translation jitter. Only consecutive poor windows touching an edge qualify, up to five seconds or one quarter per side, whichever is smaller. Intentional fades, camera moves or defocus can fool detection. Smart detection skips uncertain frame rates. Manual review permits adjusting a clip even if no defect was detected.

Cuts round outward to keyframes to preserve requested content. Compare requested and proposed times before approval. FFmpeg copies primary video and audio to a sibling such as `DJI_0001_trimmed.MP4`. Existing outputs and inputs ending in `_trimmed` are skipped. Output requires a filesystem supporting hard links. Video codec, dimensions, pixel format and duration are checked. Audio packet boundaries can differ slightly. DJI telemetry and auxiliary tracks are not guaranteed. Verify uncertain codecs locally in Resolve Free. No Studio API is used.

Run `python3 -B .agents/skills/smart-trim/scripts/test_trim.py` for synthetic tests.

## DJI companions

Keep same-stem LRF and MP4 files together. Manual review uses a validated LRF when available. Switch to the original in the viewer to check detail. A proxy can miss short defects. Manual smart suggestions that remove footage are checked on the original. Auto mode, keyframes, trim times and final stream copy always use the original. Add `--original` to disable LRF screening and playback. Cached suggestions are separate for the two files.

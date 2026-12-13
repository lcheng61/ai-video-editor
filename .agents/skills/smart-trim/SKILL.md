---
name: smart-trim
description: Trim local DJI MOV or MP4 clips or folders without re-encoding. Use for automatic edge detection, fixed head or tail removal, or keeping a time range, with local playback and per-clip approval or explicit auto mode.
---

# Smart trim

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
- **Manual** uses an interactive terminal. In Codex run with a PTY and permission for local ffplay windows. Keep the process open. For each proposal ffplay shows Before then Proposed directly from the original, with audio where available. Space pauses and Q closes the current playback. No edited file exists yet.
- At each prompt show the clip name and proposed time range. Ask the user to approve that clip, replay, change the range or skip. Send `approve` plus newline only for explicit approval of this exact proposal. Send `replay` plus newline to watch again or newline alone to skip. For changes, skip and rerun that file with the new range and fresh review. Stop on cancellation. If playback fails or the user cannot see both versions, do not approve. Never switch to auto as a workaround.
- **Auto** uses `--mode auto` for the agreed inputs only. It skips playback and individual prompts. Without a mode Terminal asks first. No files are written with `--dry-run`.

## Interpret results

The script processes direct MOV/MP4 children sequentially. Smart mode compares half-second windows against the clip's typical sharpness and checks severe clipping and translation jitter. Only consecutive poor windows touching an edge qualify, up to five seconds or one quarter per side, whichever is smaller. Intentional fades, camera moves or defocus can fool detection. Uncertain frame rates and unchanged clips are skipped.

Cuts round outward to keyframes to preserve requested content. Compare requested and proposed times before approval. FFmpeg copies primary video and audio into a sibling file under `trimmed/` inside the source folder. Existing files are skipped. Output requires a filesystem supporting hard links. Video codec, dimensions, pixel format and duration are checked. Audio packet boundaries can differ slightly. DJI telemetry and auxiliary tracks are not guaranteed. Verify uncertain codecs locally in Resolve Free. No Studio API is used.

Run `python3 -B .agents/skills/smart-trim/scripts/test_trim.py` for synthetic tests.

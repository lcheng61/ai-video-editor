# Smart Trim

Use `$smart-trim` to remove unwanted beginnings and endings from local MOV or MP4 recordings. FFmpeg copies the original encoded video and audio to a separate file. Cuts are limited to keyframes.

## Review a batch

After [setup](../../../README.md#install-on-macos), run from the project root. The dry run prints proposed ranges and can cache suggestions. It creates no video.

```sh
source .venv/bin/activate
trim=.agents/skills/smart-trim/scripts/trim.py
folder="$HOME/workplace/videos"
python3 "$trim" --input "$folder" --dry-run
python3 "$trim" --input "$folder" --mode manual
```

Use a single file or a folder. The trimmer processes direct children in filename order. It skips existing outputs and stems ending in `_trimmed`. Without a mode, the interactive command asks how to handle approval.

### In the Mac viewer

1. Check the clip number, source resolution and reasons for the proposed cuts. The progress indicator tracks background analysis of upcoming clips.
2. Play **Before**, drag either yellow handle and play **After**. Click the timeline to scrub. **Reset** restores the suggestion.
3. When a verified LRF is available, switch to the original to check detail and timing. Use `--original` to start on the original.
4. **Approve & Save** writes the selected range. **Skip** or closing the window advances without saving. An unchanged selection cannot be saved.

The viewer requires a local macOS desktop. Analysis can finish while clips still await review. The final Terminal record lists the counts for `completed`, `exports` and `errors`.

## Choose the cut

Omit timing options for smart detection. It checks consecutive half-second windows at each edge for severe clipping, low detail or jitter. It considers at most five seconds or a quarter of the duration per side, whichever is shorter. Intentional fades can trigger a suggestion. Smart detection skips uncertain frame rates.

```sh
# Remove three seconds from the start and five from the end of eligible clips.
python3 "$trim" --input "$folder" --start 3 --end 5 --minimum 15 --mode manual

# Keep the interval from 15 seconds to 90 seconds in one clip.
python3 "$trim" --input "$folder/DJI_0001_D.MP4" --from 00:15 --to 01:30 --mode manual
```

Times accept seconds, MM:SS or HH:MM:SS. Use `--from` and `--to` together, separately from `--start` and `--end`. Requested ranges round outward to keyframes. Compare `requested` and `proposed` in the JSON output.

## Automatic export

**This command writes eligible trims without individual approval.** It analyzes the originals. To preview the same source selection first, add `--dry-run`.

```sh
python3 "$trim" --input "$folder" --mode auto
```

A saved copy such as `DJI_0001_D_trimmed.MP4` appears next to the original. The exporter verifies dimensions, codec, pixel format and duration. The destination must support hard links, as APFS does. Audio packet boundaries can differ slightly, and auxiliary tracks or telemetry may be lost. Retain the originals.

[Agent instructions](SKILL.md) · [Trim and batch tests](scripts/test_trim.py) · [Project guide](../../../README.md)

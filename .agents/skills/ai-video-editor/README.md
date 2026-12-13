# AI Video Editor · Scene analysis

Use `$ai-video-editor` to find hard cuts and measure detail, exposure and camera movement across a single local MP4 or MOV. For a folder of clips, start with [Video Inspector](../video-inspector/README.md) or [Video Quality](../video-quality/README.md).

## Analyze one clip

Follow the [project setup](../../../README.md#install-on-macos). Run from the repository root and replace the example path.

```sh
source .venv/bin/activate
tools=.agents/skills/ai-video-editor/scripts
clip="$HOME/workplace/videos/DJI_0001_D.MP4"

python3 "$tools/metadata.py" "$clip"
python3 "$tools/analyze.py" "$clip"
python3 "$tools/analyze.py" "$clip" --original
```

Use the first command for metadata alone. The second already includes metadata and uses a verified LRF when available. The third processes the original frame sequence. All three print JSON to standard output and leave the source untouched.

## Interpret a scene

`metadata` describes the original. `analyzed` names the actual measurement stream. The `columns` string defines the order of values in each `scenes` row.

| Column | Meaning |
| --- | --- |
| `start`, `end_exclusive` | Zero-based source frame range. A row starting at 24 and ending at 48 contains frames 24 through 47. |
| `start_s` | Time in seconds using the analyzed frame rate |
| `lap_var` | Mean Laplacian variance. Compare clips with similar textures and framing. |
| `luma` | Mean decoded brightness on a 0–255 scale |
| `dark`, `bright` | Pixel fractions at or below 5 and at or above 250, averaged across the scene |
| `shake_px`, `pairs` | Mean change in consecutive translation estimates in analysis pixels and count of usable comparisons. Null indicates insufficient tracking. |

PySceneDetect processes frames streamed by FFmpeg at 640 × 360. VideoToolbox decoding has a software fallback at startup. The fixed analysis size stretches non-16:9 footage. Timing assumes a constant frame rate. LRF boundaries map to approximate source frames, so verify critical cuts against the original. Flashes can resemble cuts and gradual transitions may go undetected.

## Ask an agent

> Use $ai-video-editor to find the cuts in DJI_0001_D.MP4. Report scene start times and any unusually shaky sections. Verify those sections on the original.

[Agent instructions](SKILL.md) · [Scene tests](scripts/test_local.py) · [Companion tests](scripts/test_companion.py)

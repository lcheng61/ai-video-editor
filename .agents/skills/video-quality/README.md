# Video Quality

Use `$video-quality` to prioritize clips for review. It checks exposure, detail, camera stability, focus consistency, flicker, noise and color balance. Framing cues flag possible distractions without penalizing creative composition.

See the [quality upgrade and five-clip DJI field test](quality-upgrade.md) for scores from the original recordings and their LRF previews.

## Screen first, then verify

Run these commands from the repository root after [setup](../../../README.md#install-on-macos). Replace the example paths. Each run needs a new output directory.

```sh
source .venv/bin/activate
quality=.agents/skills/video-quality/scripts/quality.py
folder="$HOME/workplace/videos"

python3 "$quality" "$folder" --mode quick --out reports/screen
python3 "$quality" "$folder/DJI_0001_D.MP4" --original --mode detailed \
  --out reports/detail
```

MP4, MOV, M4V and MKV are supported. Add `--recursive` to include subfolders or `--prefix DJI_ --suffix _D` to select matching filename stems. A validated LRF can speed up the first pass. Check `analyzed` for the stream used. Confirm important findings against the original.

| Mode | Windows per clip | Suggested use |
| --- | ---: | --- |
| `quick` | 4 | First look across a folder |
| `balanced` | 12 | Default screening |
| `detailed` | 30 | Closer review |
| `--samples N` | 1–100 | Custom count in place of a mode |

Each window contains up to eight consecutive frames scaled without padding to fit 480 × 480. The first frame supplies spatial measurements. The sequence supplies motion, focus change and flicker estimates. Short clips can have overlapping windows. For continuous scene analysis use [AI Video Editor](../ai-video-editor/README.md).

## Read a report

1. Look at `batch.json` for failures, clip scores and per-dimension scores.
2. Open the selected clip's `report.json`. Use `review` to jump to window start times in seconds. Check `recommendations` and each sample's measurements.
3. Check `dimensions` for weights and the number of usable windows. A null score means there was insufficient evidence.

The technical `score` is the average of weighted window scores. `clean_sample_pct` is the percentage of windows without any warning. `legacy_clean_pct` counts only the original dark, bright and low-detail warnings. See the [scoring guide](scoring.md) for thresholds and units.

A color cast can come from the scene itself. Compare against a neutral object before changing white balance. Check focus and grain at native resolution. A clean sample cannot rule out issues between windows.

## Ask an agent

> Use $video-quality on my DJI folder. List the weakest dimensions and flagged timestamps. Recheck flagged clips with --original and explain which warnings remain.

[Agent instructions](SKILL.md) · [Screening tests](scripts/test_quality.py) · [Dimension tests](scripts/test_dimensions.py)

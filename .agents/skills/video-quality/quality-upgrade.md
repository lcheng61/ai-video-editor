# Video Quality upgrade and DJI field test

We upgraded `$video-quality` with multidimensional scoring and tested it against five DJI Pocket 4P recordings and their matching LRF previews. The old screening method gave every original a 100% pass rate. The new checks identified one moment worth reviewing on the originals, a possible color cast at **01:32.83 in clip 0499**.

## 1. New quality metrics

| Dimension | Weight | What it measures |
| --- | ---: | --- |
| Exposure | 25% | Brightness and the share of pixels near black or white |
| Detail | 20% | Fine image structure that may disappear with blur |
| Stability | 15% | Abrupt changes in estimated frame movement |
| Focus consistency | 10% | Sharpness changes between comparable adjacent frames |
| Flicker | 10% | Repeated brightness reversals across the image |
| Noise | 10% | Residual variation in smooth midtones |
| Color balance | 10% | RGB differences in areas that appear nearly neutral |

Framing is advisory. The tool flags strong edge activity near the border without penalizing composition. Each window uses the available measurements, and the clip score averages the window scores. See the [scoring guide](scoring.md) for thresholds and missing-data handling.

## 2. Five original recordings and their LRF previews

Detailed mode sampled 30 windows per clip. Each original contributed 240 sampled frames. The 3840 × 2160 originals run at 59.94 fps and the 1280 × 720 LRF previews at 29.97 fps. Both passes used unpadded analysis frames scaled to fit 480 × 480.

| Clip | Legacy pass rate (%) | Original score / 100 | LRF score / 100 | Original windows without warnings (%) |
| --- | ---: | ---: | ---: | ---: |
| 0497 | 100 | 99.2 | 99.0 | 100 |
| 0498 | 100 | 98.2 | 96.4 | 100 |
| 0499 | 100 | 97.9 | 94.8 | 97 |
| 0500 | 100 | 99.4 | 98.8 | 100 |
| 0501 | 100 | 99.3 | 96.8 | 100 |

The legacy percentage counted windows without dark, bright or low-detail warnings. The new score measures severity across seven dimensions. A clip can have no warnings and still score below 100.

## 3. Original scores by dimension

| Clip | Exposure | Detail | Stability | Focus | Flicker | Noise | Color balance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0497 | 99.9 | 100.0 | 100.0 | 99.7 | 100.0 | 99.9 | 92.7 |
| 0498 | 99.8 | 100.0 | 100.0 | 98.0 | 100.0 | 100.0 | 84.1 |
| 0499 | 99.7 | 99.9 | 99.7 | 99.5 | 100.0 | 99.8 | 81.1 |
| 0500 | 99.7 | 100.0 | 100.0 | 100.0 | 100.0 | 99.8 | 94.8 |
| 0501 | 98.5 | 99.3 | 99.3 | 99.3 | 100.0 | 100.0 | 100.0 |

## 4. What to review

The LRF scan flagged possible color casts at the start of 0499 and at 01:32.82. The MP4 scan flagged only the window at 01:32.83. A follow-up check found a similar green bias at 01:33.83. The bias fell below the warning threshold by 01:34.83. Review that section against a known neutral object before adjusting white balance. Scene colors can affect the measurement.

Use LRF previews to find moments worth checking, then confirm them on the originals. These five pairs do not establish accuracy for other cameras or lighting conditions. Sampling can miss short events, and downscaling can hide grain or fine focus issues.

## 5. Reproduce the comparison

After [project setup](../../../README.md#install-on-macos), run from the repository root. Keep matching MP4 and LRF files together. Replace the example path and adjust the filename filters to match your originals.

```sh
source .venv/bin/activate
quality=.agents/skills/video-quality/scripts/quality.py
folder="$HOME/workplace/videos"
run="reports/quality-$(date +%Y%m%d-%H%M%S)"
python3 "$quality" "$folder" --prefix DJI_ --suffix _D --mode detailed --out "$run/lrf"
python3 "$quality" "$folder" --prefix DJI_ --suffix _D --mode detailed --original --out "$run/original"
```

Compare the two `batch.json` manifests. Check `analyzed.file` to confirm the first run used the LRF companion. Inspect each clip's `report.json` for review times, measured coverage and recommendations.

The [synthetic tests](scripts/test_dimensions.py) also check jitter versus a smooth pan, flicker versus a fade, focus changes, simulated grain, color casts, framing, missing measurements and cache reuse. Run `./verify.sh` to repeat them without using personal footage.

[Back to Video Quality](README.md)

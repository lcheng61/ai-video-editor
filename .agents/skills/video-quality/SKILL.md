---
name: video-quality
description: Score local video exposure, detail, camera stability, focus changes, flicker, noise and possible color casts. Review framing cues and timestamped warnings on DJI originals or LRF companions.
---

# Video Quality

From the [repository root](../../../README.md), use the sibling video-inspector and ai-video-editor helpers. Process local files only. Never upload footage, audio or images. Return compact numbers, filenames, review times and advice. Leave all media untouched.

```sh
source .venv/bin/activate
python3 .agents/skills/video-quality/scripts/quality.py "/local/clips" --out reports/quality --mode balanced
```

Supply a file or directory and a new output directory. Batch filters are `--recursive`, `--prefix` and `--suffix`. Quick, balanced and detailed modes sample 4, 12 and 30 windows respectively. Use lowercase mode names or specify `--samples 1` through `--samples 100`. Each window starts at the reported time and includes up to eight consecutive frames. Overlapping windows can include the same frames. Analysis uses unpadded frames scaled to fit 480 × 480.

## Review results

Start with batch.json. For weak scores or warnings check the clip's report.json, especially review, recommendations and dimensions. Report the weakest measured dimensions and timestamps. Missing measurements are null. Use measured counts to distinguish limited evidence from a clean result. See [scoring details](scoring.md) for thresholds and caveats.

The score is a weighted technical screening estimate. Do not use it to judge artistic merit, discard clips, or apply corrections automatically. Check likely casts against known neutral objects. Framing is advisory. Log and HDR exposure needs profile-aware review. Use ai-video-editor for continuous motion and scene analysis.

## DJI companions

A verified same-stem LRF is preferred for quick screening. Read analyzed for dimensions, frame rate and pairing status. Confirm findings with `--original` and a new output directory. Proxy cadence, compression and scaling can change results. Use native-resolution playback to check focus and grain. Only numeric summaries and fingerprints are cached.

Use [Video Quality Validator](../video-quality-validator/SKILL.md) for independent original-file decode checks, delivery specifications and comparisons against a master.

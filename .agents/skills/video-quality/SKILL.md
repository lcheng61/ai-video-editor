---
name: video-quality
description: Screen local video samples for dark, bright or low-detail frames and return a numerical review score, flagged timestamps and recommendations.
---

# Video Quality

Use the [repository environment](../../../README.md), video-inspector and ai-video-editor from the checkout root. Keep all footage and images local. Only report compact numbers, filenames and review flags. Never modify originals.

```sh
source .venv/bin/activate
python3 .agents/skills/video-quality/scripts/quality.py "/local/clips" --out reports/quality --mode balanced
```

Use a file or directory and a new output directory. The shared batch options are `--recursive`, `--prefix` and `--suffix`. Quick, balanced and detailed modes sample 4, 12 or 30 timestamps respectively. Use lowercase mode names or specify `--samples 1` through `--samples 100` instead. Cached summaries contain only numeric measurements and source fingerprints.

Inspect batch.json for failures and report.json for sample times, flags and advice. Score is the rounded percentage of samples without flags. Low detail may reflect a flat subject. Dark or bright scenes can be intentional. Log and HDR measurements are encoding dependent. Avoid automatic rejection or correction. Use ai-video-editor for motion, cuts and scene-level analysis.

## DJI companions

A verified same-stem LRF beside an MP4 is preferred for preliminary screening. Read analyzed to identify its dimensions and frame rate. Run with `--original` and a new report directory before making fine-detail or exposure decisions. Grades never reuse LRF measurements.

---
name: clip-advisor
description: Analyse a local video clip and generate professional two-part guidance: (1) how to improve capture technique for the next shoot, and (2) how to compensate the current clip using editing techniques and an adaptive LUT.
---

# Clip Advisor

Analyses one local MOV or MP4 and produces a structured JSON report plus a Markdown summary.
Part 1 gives concrete camera-setting advice per detected signal.
Part 2 gives Resolve-step-level editing fixes and optionally generates a compensating adaptive LUT.

Run from the checkout root with the activated virtual environment:

```sh
source .venv/bin/activate
python3 .agents/skills/clip-advisor/scripts/run.py "/local/clip.MP4" --out reports/advice
```

Add `--compensate --library ~/LUTs --look natural.cube` to also generate a compensating grade.

Outputs `advice.json` and `advice.md` in the report folder.
Optionally outputs `lut/grade.cube` when `--compensate` is passed.

Supported signals and guidance topics:

| Signal | Capture lesson | Editing fix |
|--------|---------------|-------------|
| Highlight clipping | ND filter, EV reduction | Tone curve / adaptive LUT `white` |
| Shadow crush | Expose right, Log profile | Shadow lift / adaptive LUT `black` |
| Colour cast | Grey-card white balance | WB correction / adaptive LUT `blue` |
| Low sharpness | Focus peaking, shutter rule | Sharpen node (minor); optical defocus unrecoverable |
| High noise | Native ISO, ND over ISO | Spatial NR, Neat Video |
| Banding | 10-bit recording | NR + grain overlay; unrecoverable from 8-bit |
| Blocking | Higher bitrate, H.265 | Spatial NR, intermediate codec export |
| Flat contrast | Contrast in-camera or intentional Log | Adaptive LUT `mid` |
| Camera shake | Gimbal/OIS, shutter rule | Resolve Stabilisation |

Run `python3 .agents/skills/clip-advisor/scripts/test_clip_advisor.py` for synthetic checks.

> Note: guidance rules live in `scripts/ca_rules.py` (named to avoid import collision with other skills).

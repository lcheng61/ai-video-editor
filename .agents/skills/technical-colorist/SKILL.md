---
name: technical-colorist
description: Generate a local 33-point color LUT, conservative exposure and optional white balance corrections, and native before/after video previews for a confirmed Rec.709 or Log profile.
---

# Technical Colorist

Use the [repository environment](../../../README.md) with video-quality, video-inspector and ai-video-editor. SwiftUI and AVKit provide local comparison playback. Confirm the source profile with the user before grading. Never infer a Log variant from generic stream tags. Split mixed-profile batches. For confirmed SDR Rec.709 run from the checkout root with a file or directory and a new output directory.

```sh
source .venv/bin/activate
python3 .agents/skills/technical-colorist/scripts/grade.py "/local/clip.MP4" --out reports/grade --profile rec709 --style natural --preview
```

- For confirmed Log use `--profile log --input-lut /local/camera.cube` with the matching camera conversion. Optional `--creative-lut` accepts a Rec.709-to-Rec.709 cube. Only unit-domain 3D cubes are supported. Never double-convert in Resolve.
- Show all looks from [presets.json](scripts/presets.json) and explain conversion, creative LUT, auto exposure and optional WB. Custom `--preset-file` JSON follows [presets.json](scripts/presets.json). White balance requires `--auto-wb` and a compatible preset. Reuse the [quality sampling and batch options](../video-quality/SKILL.md).
- Each report includes grade.cube and local still comparisons. With `--preview`, the native player compares matching silent excerpts up to six seconds long, centered by default or starting at `--at SECONDS`. Before plays on the left and After on the right. Apply & replay rebuilds the current clip with the chosen look, WB and local creative cube. Summarize report.json description including confirmed profile, recorded settings, active LUTs and measured frame changes. Keep missing settings unknown. Done closes the player. No trim is exported.
- Preserve originals. Keep previews, audio and LUTs local. Return only compact metadata and numerical corrections. The LUT is static. Review scopes and actual 4K playback in Resolve Free before final rendering. Preview clips are downscaled and never suitable for the final render.

## DJI companions

Always supply the MP4 original. The colorist samples that file even when an LRF exists. Check the original DJI ColorGammaSxS against the confirmed input profile and resolve any conflict with the user. Rec.709 needs no Log conversion. WhiteBalanceKelvin and WhiteBalanceTintCc describe camera settings, not corrections to apply a second time.

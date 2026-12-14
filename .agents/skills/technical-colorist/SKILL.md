---
name: technical-colorist
description: Analyze single clips or batches with Apple Vision and recommend per-clip grades. Generate a local 33- or 65-point color LUT, conservative exposure and optional white balance corrections, and native before/after video previews with automatic camera profiles and local LUT selection.
---

# Technical Colorist

Use the [repository environment](../../../README.md) with video-quality, video-inspector and ai-video-editor. SwiftUI and AVKit provide local comparison playback. Default auto mode reads explicit recording tags per original, including mixed folders. Never infer a Log variant from generic stream tags. Ask for confirmation when tags are absent or ambiguous. Omit --out for a new timestamped reports directory. For confirmed SDR Rec.709 run from the checkout root with a file or directory and a new output directory.

```sh
source .venv/bin/activate
python3 .agents/skills/technical-colorist/scripts/grade.py "/local/clip.MP4" --out reports/grade --profile rec709 --style natural --preview
```

- For confirmed Log use `--profile log --input-lut /local/camera.cube` with the matching camera conversion. Optional `--creative-lut` accepts a Rec.709-to-Rec.709 cube. Only unit-domain 3D cubes are supported. Never double-convert in Resolve.
- Show all looks from [presets.json](scripts/presets.json) and explain conversion, creative LUT, auto exposure and optional WB. Custom `--preset-file` JSON follows [presets.json](scripts/presets.json). White balance requires `--auto-wb` and a compatible preset. Reuse the [quality sampling and batch options](../video-quality/SKILL.md).
- Each report includes grade.cube and local still comparisons. With `--preview`, the native player compares matching silent excerpts up to six seconds long, centered by default or starting at `--at SECONDS`. Before plays on the left and After on the right. Apply & replay rebuilds the current clip with the chosen look, WB and local creative cube. Summarize report.json description including confirmed profile, recorded settings, active LUTs and measured frame changes. Keep missing settings unknown. Done closes the player. No trim is exported.
- Preserve originals. Keep previews, audio and LUTs local. Return only compact metadata and numerical corrections. The generated LUT uses 65 points per axis for originals with a long edge of at least 3840 pixels. The LUT is static. Review scopes and actual 4K playback in Resolve Free before final rendering. Preview clips are downscaled and never suitable for the final render.

## DJI companions

Always supply the MP4 original. The colorist samples that file even when an LRF exists. Check the original DJI ColorGammaSxS against the confirmed input profile and resolve any conflict with the user. Rec.709 needs no Log conversion. WhiteBalanceKelvin and WhiteBalanceTintCc describe camera settings, not corrections to apply a second time.

## Scene advisor

For analysis only, run from the repository root with automatic profile selection.

```sh
.venv/bin/python3 .agents/skills/technical-colorist/scripts/grade.py "/local/clips" --advise
```

Read batch.json for per-clip advice and failures. Use each report.json for sample evidence. Report measured levels separately from tentative lighting, subject and white balance cues. Missing Vision or camera data is unknown. Check review_seconds before suggesting a static grade. Never guess ISO, skin color or direct sun. Apple Vision runs locally with the installed Swift toolchain. No LLM is required.

Only when grading is requested use `--recommend` instead of `--advise` to write per-clip LUTs and stills. Automatic WB remains opt-in. Omit `--preview` for unattended batches. Preview includes advice and lets the user apply, reset or customize the current clip. Only use --export-10bit for an explicitly requested full-resolution render.

## Camera library

Register only a user-confirmed or manufacturer-verified camera-to-Rec.709 conversion. See [automatic profile setup](README.md#automatic-profiles-and-local-lut-library). Match camera model and exact recording mode. Never substitute another variant or register a creative grade. Report any failed rows in batch.json. Use explicit --profile log and --input-lut only for a confirmed single conversion.

## Central LUT workflow

Follow [the library guide](README.md#central-lut-library). Discover local cubes recursively with `.venv/bin/python3 .agents/skills/technical-colorist/scripts/lut_library.py --list`. Use --lut, repeated --compare-lut, --intensity 0..1 and --selections for per-clip choices. Do not route combined LUTs through the creative slot. Use the exact DJI baseline for Codebater comparisons, with both transforms receiving original D-Log 2. Never conflate camera models or Log variants. Keep unknown licensing explicit. OpenColorIO and FFmpeg run locally without model calls. The optional ProRes output is a separate 10-bit file.

With --preview and auto detection, missing declared Log conversions open original playback and candidate review. Only the user can confirm and store a verified same-profile camera conversion in the viewer. A known camera mismatch is preview-only. Distinguish skipped clips from completed grades in batch.json. Without --preview, preserve missing conversion errors.

Use the [verified Pocket 4P mappings](README.md#verified-pocket-4p-conversions). The DJI D-Log V1.0 checksum is shared by Pocket 4 and PP-041. Do not infer this from names or extend it to another digest. Prefer standard over Vivid for D-Log 2 reference comparisons.

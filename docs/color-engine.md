# Adaptive LUT workflow

Run from the project root on the Mac. After pulling changes, run `./setup.sh` once. Routine processing uses local FFmpeg, NumPy, SciPy, OpenColorIO, OpenCV and Colour Science. No model, remote service or running Resolve session is needed.

## 1. Prepare the library

```sh
source .venv/bin/activate
python3 -m color_engine.cli lut-library --init
python3 -m color_engine.cli lut-library ~/LUTs ~/Downloads .
```

The first command creates 16 original looks if `~/LUTs/Original` is absent. The second audits multiple roots without copying assets. Production commands scan only `~/LUTs` by default. Set `--library` to change that. Symlinks, .git, .cache and .venv descendants are excluded. Every command creates a timestamped folder under reports unless you specify a **new** path with `--out`. Inspect errors in manifest.json. A nonzero exit may indicate partial success.

See [source inventory and rights](lut-sources.md). Keep a matching official conversion for each Log camera and mode. [Technical Colorist](../.agents/skills/technical-colorist/README.md) lists the verified DJI files. Auto reads camera metadata. For confirmed SDR without recording tags use `--profile rec709`. For Log with a verified camera model use `--profile log --log-mode "D-Log" --input-lut "/path/to/verified.cube"` with the actual mode. Conflicting tags, unsupported HDR and unverified camera conversions stop the clip. D-Log, D-Log M and D-Log 2 have separate contracts. Codebater requires full-range PP-041 D-Log 2 plus its standard DJI reference.

## 2. Analyze and preview

```sh
clips="$HOME/workplace/videos2"
python3 -m color_engine.cli lut-analyzer ~/LUTs/Original/natural.cube
python3 -m color_engine.cli video-color-profiler "$clips" --suffix _D --mode adaptive
python3 -m color_engine.cli lut-recommender "$clips" --suffix _D --tag natural
python3 -m color_engine.cli color-viewer "$clips" --suffix _D --compare natural.cube --compare teal-orange.cube --compare vintage.cube
```

Open each local review.html to compare the same frame, optionally selected with `--at 2.5` in seconds. HTML uses reduced 16-bit PNGs with values bounded for display. Browser color management and monitor calibration can affect the result. The existing native playback viewer remains separate. No preview opens automatically.

All video commands accept a file or directory, `--recursive`, `--prefix` and `--suffix`. Quick, balanced and detailed modes target 6, 16 and 40 frames. Use `--shots` for a 4 fps cut scan with extra shot midpoints. Adaptive also samples brightness transitions. Very short cuts can be missed. Use `--samples 20` or `--times 0 1.2 4` for custom sampling. The cap is 100 frames. Each clip receives one static transform. Noise and lighting are estimates. WB confidence reflects neutral coverage and sample count. Scene EV, illuminant temperature and sensor detail cannot be reconstructed from these display measurements.

Ranking filters for profile, output, permissions and camera compatibility. It favors low clipping, small median and chroma displacement, and consistent brightness changes. Dark scenes penalize median changes twice as strongly. Each matching tag adds five points up to ten. Scores are relative heuristics. Inspect the ranking.json paths and checksums before choosing.

## 3. Bake a grade

```sh
python3 -m color_engine.cli adaptive-lut "$clips" --suffix _D --look Original/natural.cube --adaptation faithful
python3 -m color_engine.cli shot-matching "$clips" --suffix _D --reference "$clips/DJI_20261113141601_0352_D.MP4" --look vintage.cube
```

Each skill can also run directly, for example `.venv/bin/python3 .agents/skills/adaptive-lut/scripts/run.py --help`. For different looks per clip pass `--choices choices.json` with a mapping such as `{"DJI_20261113141601_0352_D.MP4":"cinematic.cube"}`. Keys are paths relative to the input folder. Single files use the filename. Unlisted clips use --look. Use a SHA-256 for ambiguous names. Shot matching uses one look and nudges median brightness and average chroma toward the graded anchor. Protected lighting and style limits take priority.

**In Resolve Free** use the LUT folder in Project Settings, Color Management. Copy each grade.cube into its own named subfolder and refresh the LUT list. In a DaVinci YRGB timeline with Rec.709 gamma 2.4 monitoring, apply the corresponding cube once to the original signal with correct data levels. A Log grade includes its camera conversion. Disable additional input transforms, automatic Log normalization and stacked conversion LUTs. Prefer tetrahedral interpolation. Compare with scopes and a calibrated monitor before delivery. Retain adaptation.json and rights notices beside your local project. The engine writes LUT assets only. It never transcodes the source or replaces audio. Render from originals at source resolution, frame rate and depth in your editor.

## 4. Understand acceptance

A display look uses camera conversion, display correction, creative lookup and refinement in order. Combined looks receive raw camera values directly. Strength mixes their output with the matching technical output. All calculations use floats. The engine uses normalized BT.709 display RGB with a gamma 2.4 interpretation. Mid shifts are code-value adjustments. No validated scene-linear inverse is assumed. Original uses the unchanged pipeline. Faithful, balanced and adaptive allow increasing changes. Use --protect for intentional lighting. This suppresses midpoint targeting and WB changes. Other small refinements remain possible.

L-BFGS-B searches bounded offsets on up to 24 sampled frames with 384 pixels per frame. Every third frame is held out. Smaller steps are selected using training data only. The gate checks training and held-out improvement, clipping, isolated style and full pipeline deviation. The default minimum loss reduction is 2% with an absolute floor of 0.0001. A failed gate or insufficient frames yields the original pipeline baked on the output grid. Baking can introduce interpolation differences. Check adaptation.json for decisions, training and validation losses, maximum resampling error and applied parameters. Each loss record contains total, components, isolated style distance and total style distance in that order. An accepted lower loss does not guarantee artistic preference.

For `--adaptation custom --config settings.json` start with

```json
{
  "bounds": {"mid": [-0.03,0.03], "intensity": [-0.08,0]},
  "weights": {"clipping":2, "exposure":1, "balance":0.4, "highlights":0.5, "shadows":0.5, "skin":0.6, "style":2, "temporal":0.4, "adjustment":0.12, "smoothness":0.25},
  "style_limit":0.013, "min_improvement":0.02, "skin_confidence":0
}
```

Intensity is an offset from 1. All bounds must include zero. See [optimizer limits](../color_engine/optimizer.py) for red, blue, tint, highlights, shadows, contrast, compression, saturation, black and white. Skin confidence optionally weights standard skin patches for display looks. There is no face or skin detector. Style distance compares reference ramps, hue and saturation probes, relative separation and neutral tint. It estimates signature preservation without claiming knowledge of creative intent.

## 5. Design, import and validate

```sh
python3 -m color_engine.cli lut-designer --preset cinematic --size 65 --out "$HOME/LUTs/MyCinema"
python3 -m color_engine.cli color-validation "$HOME/LUTs/MyCinema/cinematic.cube"
python3 -m color_engine.cli lut-library
```

Use a new output directory for every design. Add `--recipe recipe.json` to override contrast, saturation, lift, warmth, split, mid or shoulder. For example `{"warmth":0.02,"lift":0.03}`. These are original mathematical interpretations. Print-film is a stylization without measured stock calibration.

For your own verified unit-domain Rec.709 gamma 2.4 creative cube, use `shasum -a 256 My.cube`. Add My.cube.json with `{"role":"creative","input":"Rec.709","source":"My studio","version":"1","license":"My original","sha256":"DIGEST"}` and My.rights.json with `{"sha256":"DIGEST","author":"My studio","url":null,"derivatives":true,"redistribution":false,"notes":{"tags":["travel"]}}`. Substitute actual values and permissions. The engine trusts your declarations. Unknown files remain analysis-only. Use --notes with lut-analyzer for JSON documentation, intended scenes, reference paths or preferences. These notes are retained separately from measurements and inferences.

Standalone 3D domains are supported for analysis. Unsupported 1D or shaper combinations fail closed. Inputs outside declared bounds use constant edge extension. Floating outputs may exceed display range. The 65³ grid for 4K is an output sampling density, independent of camera bit depth and the native grid of the reference LUT. Validation compares OCIO with independent Colour Science interpolation at 2,048 deterministic samples. It cannot prove camera compatibility. Perceptual measurements require a shared display space. For combined looks the closest reachable DJI baseline lattice patches approximate the chart. Without a baseline the combined transformation remains indivisible.

The SQLite catalog and cached profiles live under `.cache/video-analysis/colors` or `$VIDEO_CACHE/colors`. Exact duplicates share a SHA-256. Compatible transforms are compared on a 13³ grid with RMS below 0.002 and maximum error below 0.04, or by verified pack identity. This screening can miss differences between samples. Fingerprints include analyzer version, transform, reference, method and notes in their cache key. Run `./verify.sh` for synthetic checks.

## Validate adaptive grades before use

From the repository root, choose an installed look and a source with a verified profile and matching technical LUT. For a batch run

```bash
source .venv/bin/activate
python3 -m color_engine.cli adaptive-lut "$HOME/workplace/videos2" --suffix _D \
  --look Original/teal-orange.cube --adaptation adaptive \
  --closed-loop --max-attempts 5 --budget-seconds 300
```

For one clip, replace the directory with its path and omit `--suffix _D`. The default cap is five attempts per clip. The 300-second budget limits starting trials after profiling. Full source decoding, active trials and final verification can extend runtime, even in quick mode.

Open each output folder's `validation_decision.md` for the verdict and `validation_decision.json` for sample times, measurements and retry feedback. Batch `ok` indicates completion. Check `accepted` before interpreting the result as an improvement. If evidence is insufficient, `grade.cube` retains the original look with its source conversion. Apply it once to the matching input. Decode failure blocks LUT generation.

These provisional checks evaluate sampled color changes and artistic preservation. Inspect flagged results and validate rendered exports separately. Omitting `--closed-loop` keeps the existing optimizer workflow.

# Technical Colorist

Use `$technical-colorist` to build a 33- or 65-point 3D LUT from an original clip and compare the result in the native Mac player. The tool writes a LUT and preview files. It leaves the original unchanged.

## Central LUT library

Run from the project root after setup. Existing environments need `.venv/bin/python3 -m pip install -r requirements.txt` once. OpenColorIO runs locally on the CPU. Neither cataloging nor grading sends frames, uses an LLM or calls a service.

1. Store cubes anywhere under `~/LUTs/`. List and validate them with the command below. Keys are relative paths, including the extension. Use `--library /other/folder` to override the root. The previous `camera-conversions` registrations are still read.

   ```sh
   scripts=.agents/skills/technical-colorist/scripts
   .venv/bin/python3 "$scripts/lut_library.py" --list
   ```

2. For a **Pocket 4P D-Log 2** original, compare two looks on the same decoded frame. Set `clip` to a matching file. Omit `--at` for the midpoint.

   ```sh
   clip="/path/to/Pocket4P-DLog2.MP4"
   .venv/bin/python3 "$scripts/grade.py" "$clip" --style rec709 --at 2 \
     --compare-lut p4p_luts/P4P_03_Natural_size65.cube \
     --compare-lut p4p_luts/P4P_08_Golden_size33.cube \
     --lut p4p_luts/P4P_03_Natural_size65.cube --intensity 0.6 --preview
   ```

   **Compare** adds or removes candidates. Click **Apply & replay** to refresh the horizontal strip. **Compare stills** switches between the strip and playback. **Library** selects the look for the current clip. The strip shows the original, the reference and each candidate at the selected intensity before extra preset corrections. The strip is saved as a downscaled 16-bit PNG called `looks.png`. Without `--preview`, repeated `--compare-lut` options still generate this file.

3. For a batch, create `choices.json` with paths relative to the input folder. Use exact filenames and matching profiles. The example assumes a tagged D-Log 2 clip and a Rec.709 clip with a creative sidecar. An omitted clip inherits the command defaults.

   ```json
   {
     "day/clip1.MP4": {"lut": "p4p_luts/P4P_03_Natural_size65.cube", "intensity": 0.6,
                       "compare": ["p4p_luts/P4P_08_Golden_size33.cube"]},
     "clip2.mov": {"lut": "creative/soft.cube", "intensity": 0.35}
   }
   ```

   ```sh
   .venv/bin/python3 "$scripts/grade.py" /path/to/clips --recursive --selections choices.json
   ```

4. Review `batch.json` and each `report.json`. They record input and selected LUT provenance, grid size, intensity and checksums. The clip report also records comparison LUTs and frame time. Add `--export-10bit` to render a separate full-resolution 10-bit ProRes 422 HQ `graded.mov` with copied audio. Allow substantial disk space. Apply no further input LUT to this rendered file. Without that option the original is untouched and Resolve can use `grade.cube` once. Playback proxies remain downscaled. For 4K and larger originals (long edge ≥ 3840 pixels), the generated grade always uses a 65-point grid, including portrait footage. Smaller clips retain the 33-point default or the larger grid of a selected LUT. A 33-point camera conversion is sampled onto the finer grid without altering the original LUT.

### LUT metadata and color order

- **Technical** converts the exact source profile to Rec.709. Known DJI transforms are identified by file digest. For D-Log 2, the standard 65-point conversion takes precedence over Vivid. Vivid remains selectable as a combined look. No DJI license file was supplied. Check DJI terms before redistribution.
- **Combined** converts and styles the original Log image. [Codebater/pocket4-luts](https://github.com/Codebater/pocket4-luts) v1.0 cubes are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Codebater, link the source and license and identify your changes. These cubes require full-range Pocket 4P D-Log 2 / D-Gamut 2. Check source range tags. Each receives the original samples independently. Intensity mixes its Rec.709 output with the matching DJI output. Zero keeps the baseline. One uses the community result. No Log conversion is stacked.
- **Creative** operates on Rec.709 after any camera conversion and preset. Strength mixes that result with the pre-look image. Select `--style rec709` for no preset corrections. OpenColorIO and FFmpeg use tetrahedral interpolation.
- **Unknown** entries appear in the catalog but are excluded from the creative picker. For a known Rec.709-to-Rec.709 file named `soft.cube`, create `soft.cube.json` beside it. Use the actual source, version and license. Optionally include `sha256` to pin the file.

```json
{"role":"creative","input":"Rec.709","source":"My studio","version":"1.0","license":"Private"}
```

For a verified DJI conversion of a different version, use `role` of `technical` or `combined`, `source` of `DJI`, `baseline` of `true`, exact camera `model` and exact `input` (`D-Log`, `D-Log M` or `D-Log 2`). Verify the source before marking a baseline. A checksum detects changes, not authenticity. A shared camera mapping applies only to a verified identical file. Without interactive preview a missing baseline fails just that clip.

## Verified Pocket 4P conversions

FFprobe reads `com.dji.camera.CameraModel` and `com.dji.camera.ColorGammaSxS` from each original. A generic BT.709 transfer tag cannot override a declared D-Log recording. For PP-041 and D-Log, place [DJI’s Pocket 4P V1.0 33-point conversion](https://terra-1-g.djicdn.com/851d20f7b9f64838a34cd02351370894/HG224%20LUT/DJI%20OSMO%20Pocket%204P%20D-Log%20to%20Rec.709%20V1.0%20size33.cube) anywhere under `~/LUTs/`. This exact file has SHA-256 `ca8bc7d3bf382512ed9501137c8b88d1829ae9b22a84965d7d2e1339f615de72`. The [Pocket 4 reference](https://github.com/uberadamfor4-ui/dji-pocket4-lut-math-materials) and [pocket-rec709 resource](https://github.com/taliove/pocket-rec709) contain the same bytes. Renamed copies with this digest work automatically for both model tags.

[DJI’s Pocket 4P download center](https://www.dji.com/sg/downloads/products/osmo-pocket-4p?set_region=SG) also lists a distinct D-Log V2.0 transform and separate D-Log 2 conversions. If both standard D-Log versions are present, select one explicitly with `--profile log --input-lut "/path/to/file.cube"`. No rule extends D-Log to D-Log M or D-Log 2.

The [Codebater builder](https://github.com/Codebater/pocket4-luts/blob/main/src/build_luts.py) uses the [standard D-Log 2 reference](https://terra-1-g.djicdn.com/851d20f7b9f64838a34cd02351370894/HG224%20LUT/DJI%20OSMO%20Pocket%204P%20D-Log2%20to%20Rec.709%20V1.0%20size65.cube). The library listing includes the verified download URL and supported models for pinned DJI cubes. Following [Codebater’s validation method](https://github.com/Codebater/pocket4-luts/blob/main/src/validate.py), it reports grid extrema and the largest downward step along a 4,096-sample gray ramp in 10-bit code values. A dip over one code value merits review. The ramp alone cannot establish camera compatibility.

## Automatic profiles and local LUT library

1. Run from the checkout root. The default `--profile auto` reads each original separately. Rec.709 and Normal skip input conversion. D-Log, D-Log M and D-Log 2 each require their own camera-specific conversion. Generic BT.709 stream tags alone cannot select a profile.

   ```sh
   grade=.agents/skills/technical-colorist/scripts/grade.py
   .venv/bin/python3 "$grade" "$HOME/workplace/videos2" --suffix _D --advise
   ```

2. If a conversion is missing, check the model and mode in the error. Obtain the matching camera-to-Rec.709 3D cube from the manufacturer. For the Osmo Pocket 4P see [DJI’s supported LUT list](https://support.dji.com/help/content?customId=01700007105&lang=en&paperDocType=ARTICLE&re=US&spaceId=17). Replace the example path with the extracted file. Register once for each verified pairing.

   ```sh
   .venv/bin/python3 .agents/skills/technical-colorist/scripts/lut_library.py \
     --model PP-041 --mode D-Log "/path/to/verified-camera.cube"
   ```

   The tool validates cube structure and copies the file into `~/LUTs/` with a SHA-256 checksum and a model/profile mapping. Registration records your choice. The checksum detects later changes and cannot certify the manufacturer or color science. Existing mappings are protected. Use `--library /path/to/library` on both commands for a separate collection.

3. Run the batch. Add `--preview` for interactive grading.

   ```sh
   .venv/bin/python3 "$grade" "$HOME/workplace/videos2" --suffix _D --recommend
   ```

4. Open `batch.json` under the printed `reports/color-<timestamp>` directory. Each successful entry lists the detected recording mode, camera model and selected input LUT. Check errors for missing conversions, conflicts, HDR or unknown profiles. Other clips continue. Explicit `--out` paths must be new.

## Read and copy recommendations

**Copy Recommendations** copies the full grade and advice panel as plain text, including offscreen lines and any displayed local LUT paths. For just a passage, select it and press **⌘C**. The panel reflects the last applied settings.

**Library** lists optional looks compatible with the current clip. **None** keeps any required camera conversion active. For D-Log originals, D-Log 2 looks are excluded. Choose a built-in preset under **Look** or add a Rec.709 creative LUT with the metadata described above.

## Preview when a conversion is missing

Run from the repository root with auto detection. `--advise` alone writes reports and never opens a window.

```sh
.venv/bin/python3 .agents/skills/technical-colorist/scripts/grade.py "$HOME/workplace/videos2" --suffix _D --recommend --preview
```

1. When a declared Log profile has no conversion, the viewer plays the original and shows the camera model, recording mode and a warning. Up to three unique technical candidates for that Log variant appear alongside the same original still. Scroll horizontally for more panels.
2. Check candidates and choose **Compare selected** or **Load conversion** to inspect a local cube. Known camera mismatches are preview-only. Different Log variants, creative LUTs and combined looks cannot be substituted. For an unlabelled cube verify the exact camera and input mode with the supplier.
3. Only for a verified match, use **Confirm** then **Save and grade**. This registers the cube for future clips with that model and recording profile and opens the normal controls in the same window. Visual appearance cannot prove compatibility.
4. **Skip clip** or closing the window continues the batch. The report records `status: skipped` and temporary media is removed. No LUT or graded video is written for the skipped clip.

## Confirm the source profile

Run [Video Inspector](../video-inspector/README.md) first. Check DJI ColorGammaSxS and confirm the recording profile. Generic BT.709 stream tags alone cannot identify the camera mode. For a manual override, group clips by matching camera and source profile. If you cannot confirm the mode, compare candidate LUTs in the inspector before creating a grade.

After [setup](../../../README.md#install-on-macos), run from the repository root. Replace the example paths and choose a new output directory for each run.

### Confirmed SDR Rec.709

```sh
source .venv/bin/activate
grade=.agents/skills/technical-colorist/scripts/grade.py
clip="$HOME/workplace/videos/DJI_0001_D.MP4"
python3 "$grade" "$clip" --profile rec709 --style natural --auto-wb \
  --preview --out reports/natural
```

### Confirmed Log

Provide a conversion cube made for the exact camera and recording mode. Use this example only with matching Log footage.

```sh
python3 "$grade" "$HOME/workplace/videos/log-clip.MP4" --profile log \
  --input-lut "$HOME/LUTs/camera-to-rec709.cube" --style rec709 \
  --out reports/conversion
```

The command requires `--input-lut` for Log and rejects it for Rec.709. The optional `--creative-lut` must accept Rec.709 and return Rec.709. Only unit-domain 3D cube files are supported.

## Choose a look

| Style | Contrast | Saturation | Auto exposure | Allows `--auto-wb` |
| --- | ---: | ---: | --- | --- |
| `rec709` | 1.00 | 1.00 | No | No |
| `natural` (default) | 1.00 | 1.00 | Yes | Yes |
| `cinematic` | 1.05 | 0.95 | Yes | Yes |
| `travel_log` | 1.04 | 1.08 | Yes | Yes |
| `night` | 1.02 | 0.95 | No | Yes |
| `golden_hour` | 1.03 | 1.04 | No | No |
| `vivid` | 1.10 | 1.22 | Yes | Yes |
| `pastel` | 0.87 | 0.77 | Yes | Yes |
| `matte` | 0.82 | 0.94 | Yes | Yes |
| `bleach_bypass` | 1.25 | 0.42 | Yes | Yes |
| `monochrome` | 1.10 | 0 | Yes | Yes |
| `noir` | 1.35 | 0 | Yes | Yes |
| `teal_orange` | 1.09 | 1.06 | Yes | Yes |
| `warm_film` | 1.06 | 0.91 | Yes | Yes |
| `cool_film` | 1.04 | 0.93 | Yes | Yes |
| `sepia` | 1.03 | 0 | Yes | Yes |

These original looks approximate common grading styles. No vendor LUTs are bundled. Use **Load creative LUT** or `--creative-lut "$HOME/LUTs/look.cube"` with a creative metadata sidecar to supply your own. Select `rec709` to isolate its effect after any required conversion.

The style name `travel_log` does not set the input profile. White balance is opt-in and needs enough candidate neutral pixels. Recorded Kelvin and tint describe camera settings. Do not reapply those settings as corrections.

For a custom look, pass `--preset-file` with a JSON file containing one preset object from [presets.json](scripts/presets.json). Contrast accepts 0.5–1.5 and saturation accepts 0–1.5. Optional tone accepts teal_orange, warm_film, cool_film or sepia. The two automatic switches take JSON booleans.

## Review the result

- Each clip produces `grade.cube`, `report.json`, `before.png`, `after.png` and `preview.png`. The report records gamma and RGB gains. The run also writes `batch.json`.
- With `--preview`, the player compares matching silent excerpts up to six seconds long. These 24 fps previews fit within 960 × 960. Use `--at 15` to start at 15 seconds. **Done** closes playback. The player uses comparison.mp4 for frame-locked left and right views. Both individual MP4s also remain. **Apply & replay** updates this clip’s generated files and restarts playback in the same window. Done keeps the last applied settings.
- The details show camera tags when available, the active LUT chain and changes at one sampled frame. Shadows and highlights use the 5th and 95th luma percentiles. These percentages describe encoded values. For Log they include the display conversion. RGB gains of one leave white balance unchanged.
- The tool always samples originals, including when an LRF is available. Use `--mode quick`, `balanced` or `detailed` for 4, 12 or 30 samples, or `--samples N` for 1–100.
- For a folder of MOV, MP4, M4V or MKV files, optionally add `--recursive`, `--prefix` or `--suffix`. Keep output folders outside the source tree so future recursive scans exclude previews.

In Resolve, apply the generated cube once to the matching original. It includes any input conversion. Avoid a second conversion in the color management workflow. Review scopes, skin tones and playback at source resolution. A static LUT cannot adapt to changes within a shot or recover clipped detail.

[Agent instructions](SKILL.md) · [Grading tests](scripts/test_grade.py) · [Project guide](../../../README.md)

## Batch scene advisor

For a folder of confirmed Rec.709 originals, start with a report. Run the timestamp line again before repeating a command. Existing output directories are protected. The optional second command generates per-clip grades in a separate new directory.

```sh
grade=.agents/skills/technical-colorist/scripts/grade.py
run="reports/color-$(date +%Y%m%d-%H%M%S)"
.venv/bin/python3 "$grade" "$HOME/workplace/videos" --suffix _D --profile rec709 --advise --out "$run/advice"
.venv/bin/python3 "$grade" "$HOME/workplace/videos" --suffix _D --profile rec709 --recommend --out "$run/recommended"
```

Both commands work on a single file too. For manual Log mode, supply the matching input conversion as above. Advice measures the converted image before creative grading. Recognized profile conflicts fail that clip and processing continues. Check each row in batch.json, including failures. The process returns a nonzero status for any failures. Each report.json contains time-stamped sample measurements. Advice alone produces no LUTs, images or movies.

The advisor processes one clip at a time. Apple Vision checks downscaled samples in memory for people, faces and scene cues. Unavailable Vision results leave numerical analysis active. ISO, shutter and aperture come from explicit tags only. A lens designation does not establish the shooting aperture. Color casts are estimates from low-saturation midtones. Confirm them against a gray reference. Noise at sample resolution can miss fine grain.

A suggested grade uses gamma between 0.96 and 1.04, contrast between 0.97 and 1 and saturation between 0.97 and 1.03. A brightness jump of 15 percentage points or a range of 20 points triggers review and keeps gamma at 1. Inspect nearby frames because composition changes can also affect brightness. Low light alone cannot establish night. Confidence is a heuristic for scene advice. Ranked looks are alternatives to the numerical grade.

Use `--preview` for interactive review. **Apply recommendations** and **Reset to conversion only** clear creative LUT and Auto WB. **Customize** starts from suggested values and replaces the look with gamma, contrast and saturation controls. **Apply & replay** keeps the selected creative LUT and WB request. Changes affect only the current clip. Without preview, `--recommend --auto-wb` explicitly enables neutral-based WB for the batch.

## Build configuration

The Swift build may warn about source file locations when `.py`, `.pyc`, and `__pycache__` files from the Python scripts directory are excluded from compilation. These exclusions are handled automatically at the shell level using find commands to prevent accidental compilation of Python test files. The warning is informational only and does not affect successful builds.

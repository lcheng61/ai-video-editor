# AI Video Editor

Inspect, screen, trim and color-grade DJI footage locally on an Apple Silicon Mac. Run the Python tools from Terminal or ask a coding agent to use them. The tools support individual editing tasks. You still assemble the timeline and render the final master in your editor.

**Start with [Video Inspector](.agents/skills/video-inspector/README.md)** to check what the camera recorded. Use [Video Quality](.agents/skills/video-quality/README.md) to find moments worth reviewing before you cut.

For finishing and delivery, follow the [professional grade review walkthrough](#professional-grade-review) to compare looks, audit grading decisions and check the final export.

For the full skill reference — goals, commands, examples, benchmarks and extension guide — see **[SKILLS.md](SKILLS.md)**.

Read [Algorithms and methodology](ALGORITHMS_AND_METHODOLOGY.md) for the color pipeline, all ten optimization losses, independent validation rules and blind preference study. The [test report](TEST_REPORT.md) records measured results and limitations.

For an independent review, follow the [engineering audit brief](INDEPENDENT_AUDIT.md) to reproduce the baseline, design separate tests and report findings. See the [review response and regression plan](validation/REVIEW_RESPONSE.md) for reproduced issues and remaining work.

## Choose a skill

| Task | Guide | Result |
| --- | --- | --- |
| Check camera metadata, color profile and LRF pairing | [Video Inspector](.agents/skills/video-inspector/README.md) | Per-clip JSON and a batch manifest |
| Check delivery specifications, decoded timestamps, audio and color | [Video Quality Validator](.agents/skills/video-quality-validator/SKILL.md) | Technical screen, native artifact checks and temporal review intervals |
| Find exposure, focus, noise, motion or color problems | [Video Quality](.agents/skills/video-quality/README.md) | Seven technical scores, framing cues and review times |
| Locate cuts and measure each scene in one recording | [AI Video Editor](.agents/skills/ai-video-editor/README.md) | Scene boundaries and measurements in JSON |
| Review or automate cuts at the start and end | [Smart Trim](.agents/skills/smart-trim/README.md) | A separate `_trimmed` copy at source resolution |
| Create a corrective or creative LUT | [Technical Colorist](.agents/skills/technical-colorist/README.md) | Batch scene advice, per-clip 33- or 65-point cubes, 16 looks, custom LUTs and synchronized previews |
| Index local cubes and group equivalent looks | [lut-library](.agents/skills/lut-library/SKILL.md) | SQLite catalog and manifest.json |
| Measure LUT tone and color signatures | [lut-analyzer](.agents/skills/lut-analyzer/SKILL.md) | fingerprint.json, plots and clipping report |
| Design original display-referred creative LUTs | [lut-designer](.agents/skills/lut-designer/SKILL.md) | Cube, recipe and provenance |
| Measure footage color and lighting across shots | [video-color-profiler](.agents/skills/video-color-profiler/SKILL.md) | video_profile.json, sample statistics and palette |
| Rank compatible looks for each recording | [lut-recommender](.agents/skills/lut-recommender/SKILL.md) | ranking.json with measured penalties |
| Optimize a look with held-out frames and style constraints | [adaptive-lut](.agents/skills/adaptive-lut/SKILL.md) | grade.cube, adaptation.json and review.html |
| Interactively review or hand-tune a grade in a browser | [lut-studio](.agents/skills/lut-studio/SKILL.md) | Live WebGL split-view preview, auto-updating metrics, exportable cubes and graded video |
| Match clip tone and color strength against an anchor | [shot-matching](.agents/skills/shot-matching/SKILL.md) | Per-clip grade.cube, anchor metrics and reviews |
| Check cube interpolation against Colour Science | [color-validation](.agents/skills/color-validation/SKILL.md) | validation.json with clipping and quality checks |
| Compare looks on one local frame | [color-viewer](.agents/skills/color-viewer/SKILL.md) | Local review.html and preview images |

Follow the [adaptive grading walkthrough](docs/color-engine.md) for batch commands, Resolve import and validation.

## Install on macOS

Use an Apple Silicon Mac with Git, Homebrew and the Xcode Command Line Tools. If the command line tools are missing, run `xcode-select --install` and finish the installer first. Python 3.12 is the tested interpreter. FFmpeg needs the libx264 encoder and lut3d filter.

```sh
brew install python@3.12 ffmpeg
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
./setup.sh
```

For an existing checkout, run `./setup.sh` from the repository root. Setup creates or reuses `.venv`, installs [Python dependencies](requirements.txt), then runs [verify.sh](verify.sh). Installation can require internet access. Media processing runs locally without a cloud model or a running Resolve session.

Run `./verify.sh` at any time to check the environment, compile the Swift player and run synthetic tests including 4K footage. Verification does not open a playback window or scan personal footage.

## First run

Open Terminal in the repository root. Set `folder` to your local media directory. These commands check metadata, screen technical quality and propose trims without exporting video.

```sh
source .venv/bin/activate
skills=.agents/skills
folder="$HOME/workplace/videos"
run="reports/$(date +%Y%m%d-%H%M%S)"

python3 "$skills/video-inspector/scripts/inspector.py" "$folder" --out "$run/inspect"
python3 "$skills/video-quality/scripts/quality.py" "$folder" --mode quick --out "$run/quality"
python3 "$skills/smart-trim/scripts/trim.py" --input "$folder" --dry-run
```

Open `batch.json` in each report directory for a summary. Follow the output paths to the individual `report.json` files. For interactive review, run the following in the same Terminal session.

```sh
python3 "$skills/smart-trim/scripts/trim.py" --input "$folder" --mode manual
```

Drag the yellow handles, replay the selection with **After**, then choose **Approve & Save** or **Skip**. Closing the window skips the current clip. Only explicit automatic mode bypasses individual approval.

## Compare LUTs locally

Place LUTs under `~/LUTs/` and run `.venv/bin/python3 .agents/skills/technical-colorist/scripts/lut_library.py --list`. The [central library walkthrough](.agents/skills/technical-colorist/README.md#central-lut-library) covers the DJI baseline, Codebater Pocket 4P comparisons, intensity, per-clip selections and optional source-resolution 10-bit ProRes output. Existing environments need `.venv/bin/python3 -m pip install -r requirements.txt` once for OpenColorIO.

## Grade mixed camera profiles automatically

After setup, run this from the checkout root. The grader creates a new timestamped report directory each time. For a report only, replace `--recommend` with `--advise`. Add `--preview` to review grades interactively.

```sh
.venv/bin/python3 .agents/skills/technical-colorist/scripts/grade.py "$HOME/workplace/videos2" --suffix _D --recommend
```

Rec.709 clips need no conversion. DJI Pocket 4P D-Log V1.0 is recognized by [verified checksum](.agents/skills/technical-colorist/README.md#verified-pocket-4p-conversions), even when renamed. For unrecognized Log conversions, [register the matching camera LUT once](.agents/skills/technical-colorist/README.md#automatic-profiles-and-local-lut-library). Auto mode selects the conversion per original. Review failures in `batch.json` for missing or conflicting profiles.

For an original with a missing camera LUT, add `--preview` to the grading command. [Compare candidate conversions](.agents/skills/technical-colorist/README.md#preview-when-a-conversion-is-missing), confirm a verified match or skip the clip. Advice-only runs never open a window.

## Grade a batch step by step

1. **Set up the run.** After [installing the tools](#install-on-macos), open Terminal at the repository root. Run these blocks in the same session. Change the folder as needed. The `_D` filter selects DJI originals whose filenames end in `_D` before the extension. Remove `--suffix _D` from every command for other naming schemes.

   ```sh
   source .venv/bin/activate
   folder="$HOME/workplace/videos"
   grade=.agents/skills/technical-colorist/scripts/grade.py
   run="reports/color-$(date +%Y%m%d-%H%M%S)"
   echo "$run"
   ```

2. **Confirm the recording profile.** Check the camera settings and the inspection reports. Continue with these examples only for confirmed SDR Rec.709 originals. For mixed profiles, use the automatic workflow above. For Log, follow the [camera LUT instructions](.agents/skills/technical-colorist/README.md#confirmed-log).

   ```sh
   python3 .agents/skills/video-inspector/scripts/inspector.py "$folder" --suffix _D --detect-profile --out "$run/inspect"
   ```

3. **Analyze the folder.** This writes reports only. Stop here if you just want recommendations.

   ```sh
   python3 "$grade" "$folder" --suffix _D --profile rec709 --advise --out "$run/advice"
   python3 -m json.tool "$run/advice/batch.json"
   ```

4. **Review the results.** Check each row’s `ok` and `error` fields. Open `report.json` in the listed `output` folder. Read `description` for the suggested changes and `advice.review_seconds` for exposure checks. Times are in seconds from the start of the original. Missing camera tags and uncertain lighting may appear as unknown.

5. **Optionally preview one clip.** Replace the example filename with one from the batch. Add `--at 15` for a clip longer than 15 seconds to start there. Compare the original on the left with the suggested grade on the right. Choose **Customize** and **Apply & replay** to adjust it. **Done** keeps the last applied LUT in the preview folder.

   ```sh
   clip="$folder/DJI_20261115144009_0497_D.MP4"
   python3 "$grade" "$clip" --profile rec709 --recommend --preview --out "$run/preview"
   ```

6. **Generate the batch LUTs.** This calculates a separate grade for each clip without opening windows. Manual preview edits stay in the preview folder. Add `--auto-wb` only if you want automatic white balance across the batch.

   ```sh
   python3 "$grade" "$folder" --suffix _D --profile rec709 --recommend --out "$run/grades"
   ```

7. **Use the results in Resolve.** Match each original to its output folder using `$run/grades/batch.json`. Apply that folder’s `grade.cube` once to the matching clip. For a manually adjusted clip, use the preview LUT instead. Check scopes and playback at source resolution, especially at flagged times. Render the final video from the originals in Resolve.

For another run, repeat step 1 to create a fresh output path. See the [Technical Colorist guide](.agents/skills/technical-colorist/README.md) for all looks, custom LUTs and sampling options.

## Organize footage and outputs

Keep media outside the checkout. Leave each optional DJI preview beside its original with a matching filename stem.

```text
videos/
├── DJI_0001_D.MP4
├── DJI_0001_D.LRF
└── DJI_0002_D.MP4
```

Pass an original or its folder to the tools. LRF files never become separate jobs. Pairing checks timing, duration, geometry, frame rates and available camera tags. Missing or incompatible companions fall back to the original. Check the `analyzed` field for the actual measurement stream.

- LRF screening is useful for speed. A lower frame rate or bit depth can hide defects. Use `--original` for closer review in the scene analyzer, inspector, quality checker and trimmer.
- Smart Trim always uses original keyframes and copies original streams. Technical Colorist always measures the original. Use the original or a verified trim for final rendering.
- Inspector and Quality require a **new** `--out` directory. Colorist creates one automatically when omitted. Their batch commands accept MOV, MP4, M4V and MKV. Use `--recursive` to include subfolders. The optional `--prefix` and `--suffix` filters match filename stems case-insensitively. For the example above, `--suffix _D` excludes previously trimmed copies.
- Analysis caches in `.cache/video-analysis/` and `.cache/smart-trim/` hold metadata, measurements and suggestions. A change to the source invalidates its cached result. The trimmer never caches approval.

## Use a coding agent

Open this checkout as the workspace. Agents with skill discovery can invoke the names in the guides, such as `$video-quality`. If a skill is missing from the menu, provide its instruction path directly.

> Read AGENTS.md and .agents/skills/video-quality/SKILL.md. Screen the original DJI recordings in ~/workplace/videos using their LRF companions where available. Report the flagged timestamps and verify them against the originals. Do not edit any videos.

Keep footage, audio, frames, reports and previews local. Share only compact measurements and metadata with the agent. The [Git exclusions](.gitignore) cover common media and generated outputs. Check staged filenames before publishing.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python cannot import cv2 or scenedetect | Run `./setup.sh` and activate `.venv` in the current shell. |
| Player compilation fails | Check `xcrun --find swiftc`. Interactive review also needs a macOS desktop session. |
| A clip is missing from a batch | Check the extensions, filters, recursion and per-file errors in `batch.json`. Smart Trim scans direct children only. |
| Resolve compatibility says `check_import` | Test the original in the installed Resolve Free version, especially for 10-bit HEVC. |
| An LRF is ignored | Check the pairing reason in the inspector report. Keep both files together and verify their names. |

## Extend the project

Keep the five skill folders together because they share scripts. Follow [AGENTS.md](AGENTS.md) when adding a sibling skill under `.agents/skills/`. Include a user-facing README, agent instructions in SKILL.md and standalone synthetic tests under `scripts/test_*.py`. Add the skill to the table, update [PROGRESS.md](PROGRESS.md) and run `./verify.sh`.

## Validate a video or export locally

1. Run ./setup.sh once. From the repository root activate the environment.
2. Run a quick screen, then a full decode if needed. Each command prints a new report location.
3. Read quality_report.md and issues.json. Check the detailed measurements in quality_report.json. Declare expected delivery changes in [the validation policy format](.agents/skills/video-quality-validator/references/validation-policy.md).

```sh
source .venv/bin/activate
clip="$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
python3 -m quality_engine validate "$clip" --mode quick
python3 -m quality_engine validate "$clip" --checksum
```

For exported files use your own paths. Declare Rec.709 only when independently confirmed.

```sh
python3 -m quality_engine compare original.mov graded.mov --candidate-profile rec709
python3 -m quality_engine validate-export final.mp4 --reference graded_master.mov --profile rec709 --candidate-profile rec709
```

Professional is the default. It checks decoded timing, samples color and inspects native-resolution regions for banding, blocking, halos, softness and noise. The continuous motion scan checks every frame at reduced resolution for possible repeated frames, freezes, abrupt black intervals, brightness or color changes and loss of detail. Use Quick for metadata and sampled color alone.

Open quality_report.md to find review intervals. In quality_report.json, candidate.spatial.boxes lists coded pixel coordinates and candidate.temporal.events contains timestamped evidence. Native screening covers up to three regions per sample. Use --samples 24 for more coverage. Confirm uncertain findings in the editor, especially for grain, intentional motion blur, fades and deliberate lighting changes.

### Measure compression against a matching graded master

Use the next command only when the files contain the same edit and grade, both confirmed limited-range BT.709 SDR. The streams must have matching native resolution and identical planar 4:2:0 pixel formats, either 8-bit or 10-bit. A 4:2:2 ProRes master paired with a 4:2:0 delivery file is currently ineligible. Never substitute ungraded Log footage for the graded master.

```sh
.venv/bin/python3 -m quality_engine validate-export final.mp4 \
  --reference graded-master.mov --same-grade \
  --profile rec709 --candidate-profile rec709
```

Inspect encoding_quality.json for alignment, model version, pooled values, P05/P95 and the worst review intervals. Open encoding_frames.csv for individual frame scores when available. Missing tags, incompatible profiles, different edits or poor alignment suppress scores. The normal compare command never computes compression scores between grades. Reference results cannot approve a creative change.

Reproduce the seven synthetic comparison cases with `.venv/bin/python3 tests/benchmark_encoding.py`. This writes a fresh reports/encoding-benchmark-* directory and cleans up its temporary videos.

See the [audit](ARCHITECTURE.md), [test results](TEST_REPORT.md) and [roadmap](IMPLEMENTATION_PLAN.md).

### Check whether an adaptive LUT preserves the look

Use the source clip and the **original creative or combined LUT** that generated each candidate. Keep grade.cube and adaptation.json together. This example generates three variants locally with the same source sampling strategy. Run once with fresh output folders.

```sh
source .venv/bin/activate
clip="$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
look="$HOME/LUTs/Original/teal-orange.cube"
for mode in faithful balanced adaptive; do
  python3 -m color_engine.cli adaptive-lut "$clip" \
    --look Original/teal-orange.cube --adaptation "$mode" \
    --out "reports/style-$mode"
done
python3 -m quality_engine validate-lut "$clip" --original-lut "$look" \
  --adaptive-lut reports/style-faithful/grade.cube \
  --adaptive-lut reports/style-balanced/grade.cube \
  --adaptive-lut reports/style-adaptive/grade.cube
```

For an existing grade, skip generation and pass its exact path with --adaptive-lut. Use --mode quick for a faster first check. Add --profile rec709 only for a confirmed Rec.709 source without camera tags.

Read the candidate table in quality_report.md and the separate signatures and footage samples in artistic_preservation.json. A preserved signature means the isolated creative adjustments stayed within the provisional limits. It does not prove improved footage. Review deviated or inconclusive candidates against the untouched look. The [validation policy](.agents/skills/video-quality-validator/references/validation-policy.md) explains color domains, recipe checks and limitations.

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

## Preview or hand-tune a grade in the browser (LUT Studio)

`lut_studio.html` is a self-contained browser tool with real WebGL 3D-LUT rendering — it stacks the vendor D-Log-to-Rec.709 LUT, 12 correction sliders and a creative look exactly like the real pipeline, with a live split-view comparison and auto-updating frame metrics. Three ways to open it, from least to most automatic:

**Open it directly.** No Python, no server, nothing to generate first.

```sh
open lut_studio.html
```

Drag a clip onto the drop zone, drag your vendor LUT and a creative look `.cube` onto the LUT panel, then adjust sliders by hand. Export a combined `.cube`, a corrections-only `.cube`, a full vendor+corrections+look `.cube`, or the graded video itself.

**Review a grade right after generating it.** Add `--preview` (alias `--edit`) to the adaptive-lut command. The clip, vendor LUT, creative look and computed correction sliders load automatically — nothing to drag or upload. The command pauses at a prompt until you press Enter, then continues.

```sh
.venv/bin/python3 .agents/skills/adaptive-lut/scripts/run.py "$HOME/workplace/videos2/clip.MOV" \
  --look Original/natural.cube --preview
```

**Reopen a past report folder.** Use the standalone [lut-studio](.agents/skills/lut-studio/SKILL.md) skill with an existing `adaptation.json`, without rerunning the optimizer.

```sh
.venv/bin/python3 .agents/skills/lut-studio/scripts/run.py \
  --video "$HOME/workplace/videos2/clip.MOV" --adaptation reports/adaptive-lut-20261225-120000/adaptation.json
```

Both CLI paths start a local server bound to 127.0.0.1 that serves only the specific clip, LUT and JSON files involved — never a directory listing. Press Ctrl+C to stop the standalone skill's server when done.

## Review a whole project locally

1. From the repository root, activate the environment and choose a fresh report folder. Professional mode checks full decoding, native crops and temporal events. For faster screening add `--mode quick`. Quick mode leaves the clip for human review.

```bash
source .venv/bin/activate
python3 -m quality_engine batch "$HOME/workplace/videos2" \
  --suffix _D --out reports/my-review
open reports/my-review/batch_summary.html
```

2. For subfolders add `--recursive`. Combine `--prefix DJI_` and `--suffix _D` to filter the filename stem. Repeat `--extension mp4 --extension mov` to restrict formats. Stop with Control-C. To resume, repeat the batch command with the same output directory and add `--resume`. Checksums are read even on cache hits. Changed inputs and settings get new report folders. Resume refreshes the summary for the current selection. Use a fresh directory for damaged reports.

3. Read the highest-priority clips first. Each name opens an offline viewer. Review the action and confidence, click an issue to seek, and inspect the contact sheet. Up to nine timestamps receive sampled scopes. The top timestamp also gets a full-resolution decoded PNG where possible. Allow disk space for these stills. Sampled scopes show the candidate video or source baseline, including the verified display conversion when available. Playback and native stills use the video directly. Browser codec support varies. Outliers require at least four usable clips and can reflect intentional lighting.

4. For paired playback, control the left player. The right follows approximately. Use the wipe for aligned footage. For a verified creative LUT comparison, keep adaptation.json beside each grade.cube. Open review.html in the printed output folder.

```bash
python3 -m quality_engine compare original.mp4 graded.mp4 --review
python3 -m quality_engine validate-lut source.MP4 --review \
  --original-lut "$HOME/LUTs/Original/teal-orange.cube" \
  --adaptive-lut faithful/grade.cube --adaptive-lut balanced/grade.cube
```

5. For project LUT comparisons, append `--grades grades.json` to the batch command. Map every selected clip by its path relative to the input directory. LUT paths are absolute or relative to the mapping file. For example, a project with one selected clip can use

```json
{
  "source.MP4": {
    "original": "looks/teal-orange.cube",
    "candidates": ["faithful/grade.cube", "balanced/grade.cube"]
  }
}
```

6. Select a verified candidate to compare its sampled still with the original look. Approve or reject records a personal preference. Use **Export decision** to save JSON because browser storage for local files varies. Preferences never change automated decisions or media. Keep reports private because they contain local paths and extracted images.

The batch also writes batch_summary.csv and batch_summary.json. Exit code 1 indicates at least one rejected or failed item. The remaining clips still run. Exit code 2 indicates a command or configuration failure.

## Optional local aesthetics on Mac

Advanced AI runs the professional screen plus Apple Vision image aesthetics. Use macOS 15 or newer with Swift command line tools. No external weights or PyTorch installation are needed. Professional remains the default.

1. Probe both CPU and automatic scheduling with three synthetic images.

```bash
source .venv/bin/activate
python3 -m quality_engine benchmark
```

Inspect benchmark.json in the printed directory. The first run may take longer while Swift builds modules. A completed probe can report unavailable models. If local Vision services are blocked, run in Terminal with normal Mac access.

2. Validate one clip or a directory. Choose fresh output folders.

```bash
python3 -m quality_engine validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4" \
  --mode advanced_ai --review --out reports/vision-single
open reports/vision-single/review.html

python3 -m quality_engine batch "$HOME/workplace/videos2" --suffix _D \
  --mode advanced_ai --out reports/vision-batch
open reports/vision-batch/batch_summary.html
```

3. Click a Vision sample to seek to its timestamp. Inspect ai_quality.json for individual values, utility flags, revision, elapsed time and limitations. Use `--ai-device cpu` to request CPU processing. Automatic scheduling tries CPU if the Vision request fails. A timeout or missing service leaves the model unavailable. Use a fresh folder to retry unavailable results because batch resume preserves completed technical reports.

The [Apple score](https://developer.apple.com/documentation/vision/imageaestheticsscoresobservation/overallscore) ranges from −1 to 1. It responds to image content and presentation. It cannot establish technical improvement, camera accuracy or artistic intent. With validate-lut the model sees the technically converted source. Use compare on rendered videos for separate reference and candidate measurements. Model outputs have no effect on validation decisions, grading or ranking. For optional noncommercial evaluation see [DOVER, FAST-VQA and MUSIQ](docs/local-vqa.md).

### Run all three isolated models

The separate installation requires explicit selection. The editor's default environment stays unchanged.

```bash
source .venv/bin/activate
python3 -m quality_engine benchmark --models dover fast musiq
python3 -m quality_engine validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4" \
  --mode advanced_ai --models dover fast musiq --review --out reports/three-local
open reports/three-local/review.html
```

Inspect each model's status in ai_quality.json. A successful technical screen does not imply model availability. DOVER technical and FAST-VQA use identical learned weights in this installation. Their different temporal sampling can produce different results. See the [installation, batch commands, licensing and interpretation guide](docs/local-vqa.md).

## AI Judges explainer — step through the full pipeline in a browser

`ai_judges.html` is a self-contained explainer that walks through every stage of the adaptive LUT pipeline with real data from your footage: the 12-parameter optimizer, the VADB aesthetic score, Qwen's natural-language critique, the tournament-style creative LUT selector and the final fusion verdict. All tabs are linked to `ai_judges_assets/clip_data.json` — swap the clip and reload to see numbers specific to your footage.

**Open it directly** (uses the bundled mall sample clip):

```sh
open ai_judges.html
```

**Process a new clip.** Run `regen_assets.sh` from the repository root. It probes the source, calls the adaptive LUT optimizer, renders all comparison and creative LUT videos, generates the correction cubes and writes `clip_data.json`. All long steps print a live progress bar.

```sh
./regen_assets.sh /path/to/your/clip.MP4
```

The script auto-detects the camera log profile from the file's embedded metadata. **Always pass the original camera file** (e.g. the `.MP4` straight off the card). Transcoded copies — including the pre-rendered `mall_dlog.mp4` and `mall_orig.mp4` in `ai_judges_assets/` — have that metadata stripped and will fail with "No recognized camera profile." For the bundled mall sample, use the original source:

```sh
./regen_assets.sh videos/vid_mall_over_sat.MP4
```

Override detection when needed:

```sh
# Force a specific base look
./regen_assets.sh clip.MP4 --look Original/documentary.cube

# Footage already converted to Rec.709 (no camera LUT needed)
./regen_assets.sh clip.MP4 --profile rec709

# Transcoded clip where you know the camera LUT
./regen_assets.sh clip.mp4 --profile log --input-lut ~/LUTs/dlog-to-rec709.cube
```

Reload `ai_judges.html` after the script finishes. The page reads `ai_judges_assets/clip_data.json` on load and updates every video, chart and number to match the new clip. If `clip_data.json` is absent, the bundled sample data is used as a fallback.

**What `regen_assets.sh` produces:**

| File | Description |
|---|---|
| `ai_judges_assets/clip_dlog.mp4` | Raw log footage at 960×540 |
| `ai_judges_assets/clip_orig.mp4` | Camera LUT + neutral-base look applied |
| `ai_judges_assets/clip_cand.mp4` | Full grade.cube applied |
| `ai_judges_assets/lut_videos/*.mp4` | 15 creative LUT videos at 640×360 |
| `ai_judges_assets/cubes/vendor_adaptive.cube` | Combined grade (65³, D-Log input) |
| `ai_judges_assets/cubes/adaptive_only.cube` | Correction-only cube (33³, Rec.709 input) |
| `ai_judges_assets/cubes/full_orig_*.cube` | Vendor + adaptive + creative chain (Original Pack looks) |
| `ai_judges_assets/clip_data.json` | All clip-specific numbers, paths and adaptation results |

`gen_cubes.py` is the Python helper called by the script. Run it directly if you already have `adaptation.json` and just need to regenerate the cube files:

```sh
python3 gen_cubes.py /path/to/adaptation.json ai_judges_assets/cubes ~/LUTs
```

## Professional grade review

Use this workflow to decide whether to keep a proposed grade, identify shots for review and document the decision for the finishing team. **Phase 14** compares two rendered versions of the same edit. **Phase 15** checks how the adaptive LUT was selected. You can run either independently.

Run `./setup.sh` once, then work from the repository root in one Terminal session. Keep reports local. Each run gets its own folder so earlier reviews remain reproducible.

```sh
source .venv/bin/activate
mkdir -p reports
review=$(mktemp -d reports/review-XXXXXX)
echo "$review"
```

For a quick system check without footage or model weights, run the six retry controls.

```sh
python3 -m quality_engine.regression --out "$review/controls.json"
cat "$review/controls.json"
```

Expect `passed` to be true. Some cases deliberately end in rejection. A successful test means the loop handled those cases correctly.

### 1. Prepare the comparison in Resolve

For example, a colorist wants to open up shadow detail on a night street while preserving warm practical lights. Render two versions of the same shot from the same timeline range.

| File | What to render |
|---|---|
| `original.mov` | The approved reference look or original professional LUT |
| `candidate.mov` | The proposed adaptation of that look |

Keep the cut, first and last frames, resolution, frame rate, data levels, output transform and render settings identical. Disable overlays and burn-ins. Check whether each LUT already contains the camera conversion. Apply that conversion once. The example assumes both renders are confirmed Rec.709 SDR. For camera originals, see [profile selection and supported inputs](docs/cinematic-models.md#compare-two-local-files).

### 2. Compare the two grades locally

[Install the optional judges](#install-optional-cinematic-judges) once for the artistic comparison. To run only the motion and display measurements, omit the `--models` line. Missing opinions will appear as unavailable in Phase 14.

```sh
original="$HOME/Movies/original.mov"
candidate="$HOME/Movies/candidate.mov"
python3 -m quality_engine.cinematic "$original" "$candidate" \\
  --same-edit --profile rec709 --candidate-profile rec709 \\
  --models vadb qwen \\
  --intent "Preserve warm practical lights and the darkness of the street" \\
  --out "$review/street-01"
```

Open `street-01/cinematic.json` inside the review folder. Start with `temporal.candidate.events` and compare each flagged interval with the original at the same timestamp. Times are seconds from the clip start. Inspect noise, halos and banding at 100% in Resolve. Check the waveform for crushed shadows and the vectorscope for unwanted color shifts.

The default comparison needs at least 72 frames for three separate 24-frame windows. For shorter shots with at least 36 frames, add `--frames 12`. A detected cut across the final window makes both model judgments unavailable. Choose a continuous shot for a new run. Both judges see only the final window. Qwen compares three sampled images per side in both presentation orders.

### 3. Summarize evaluator agreement in Phase 14

Create a local manifest. Paths in this JSON are relative to the manifest file. For additional shots, repeat step 2 with new output folders and add one entry per pair. Assign the same session ID to related takes, trims and re-encodes. Keep the model versions, prompt and sampling settings fixed.

```sh
cat > "$review/pairs.json" <<'JSON'
[
  {"session":"night-walk-01","report":"street-01/cinematic.json"}
]
JSON
python3 -m quality_engine.tournament "$review/pairs.json" --out "$review/comparison.json"
cat "$review/comparison.json"
```

| Finding | How to use it |
|---|---|
| `coverage` and `decisive_pairs` | Check the denominator first. Ties, abstentions and missing scores are excluded from agreement. |
| Positive `observations[].delta` | VADB rated the candidate higher overall. The value is a score difference, not a percentage. |
| Qwen abstains or the judges disagree | Review the paired shot at normal speed, then inspect the flagged frames. Check whether the intended look explains the difference. |
| `agreement` is 1.0 on one pair | The two judges chose the same side once. Either side could have won. Read `observations[].votes`. |
| `preference` is null | No usable independent human labels were available. Leave this field unscored. |

For a formal preference study, collect blind human choices **before viewing the model results**. Use [the calibration and evaluation procedure](docs/evaluator-comparison.md#optional-calibration-and-locked-evaluation) to freeze weights and test them on separate recording sessions. The combined recommendation remains advisory.

### 4. Audit the adaptive LUT in Phase 15

If the grade came from the closed loop, point the audit at the folder containing `validation_decision.json` and `grade.cube`. If you already have that folder, skip generation and set `grade_dir` to its path. The following example requires a compatible installed look and a source with a recognized recording profile. For a confirmed Rec.709 source without a profile tag, add `--profile rec709`. Keep automatic detection for DJI Log originals.

```sh
grade_dir="$review/grade-01"
python3 -m color_engine.cli adaptive-lut "$HOME/Movies/source.MP4" \\
  --look Original/teal-orange.cube --closed-loop \\
  --max-attempts 5 --budget-seconds 300 --out "$grade_dir"
```

```sh
python3 -m quality_engine.regression "$grade_dir" --out "$review/audit.json"
cat "$review/audit.json"
```

For a batch, supply multiple grade directories before `--out`. The time budget limits when retries can start. It does not interrupt an attempt already running.

**Read the audit and grade decisions separately.** A passing audit with `HUMAN_REVIEW_REQUIRED` means the decision record was consistent and a colorist still needs to review the shot. For `REJECT`, keep the original look. For `ACCEPT_WITH_WARNINGS`, inspect each warning before using the LUT. If the audit exits nonzero, inspect `audits[].issues` and the failed controls before relying on the result. Recorded sample times alone cannot prove which frames the decoder returned.

### 5. Check delivery separately

After choosing a look, compare the final export with a high-quality master of the **same grade and edit**. The two creative alternatives in step 1 are unsuitable for compression scoring.

```sh
python3 -m quality_engine validate-export "$HOME/Movies/final.mp4" \\
  --reference "$HOME/Movies/graded-master.mov" --same-grade \\
  --profile rec709 --candidate-profile rec709 --out "$review/delivery"
```

Review `delivery/quality_report.md` and `delivery/encoding_quality.json`. Keep the report folder with the project, record the chosen version and unresolved timestamps, and leave final approval to the responsible editor.

## Cinematic motion comparison (Phases 11–13)

Compare two local videos with the same edit. Use these explicit overrides only for verified Rec.709 inputs.

```sh
.venv/bin/python3 -m quality_engine.cinematic original.mov graded.mov \
  --same-edit --profile rec709 --candidate-profile rec709 \
  --out reports/motion-01
```

Read `cinematic.json` for matched windows, temporal events and display measurements. See [cinematic comparison and optional judges](docs/cinematic-models.md) for auto-detected camera profiles, VADB and Qwen. Both trained models passed local synthetic smoke tests.

### Install optional cinematic judges

After setup on Apple Silicon, run either or both commands from the repository root. Phase 12 uses VADB (773 MB of weights). Phase 13 uses Qwen3-VL-4B (3.1 GB of weights). Allow additional space for Python dependencies.

```sh
.venv/bin/python3 -m quality_engine.install_judge vadb --install
.venv/bin/python3 -m quality_engine.install_judge qwen --install
```

The installer verifies checksums, reuses matching files and runs a synthetic inference test. Replace `--install` with `--check` to verify offline. Add `--models vadb qwen` to the comparison above with a fresh output directory. Check each model's status in `cinematic.json` before interpreting its results.

## Automated grading benchmark (Phases 9–10)

After setup, run the known-answer synthetic benchmark from the repository root. No footage, AI weights or votes are needed.

```sh
source .venv/bin/activate
python3 -m quality_engine.benchmark --out reports/controls-01
cat reports/controls-01/benchmark.md
```

To include a completed Phase 8 study, run the following with your study directory. You can use the prepared study before anyone votes.

```sh
python3 -m quality_engine.benchmark --study reports/my-study --out reports/assessment-01
cat reports/assessment-01/benchmark.json
```

Use a fresh output path outside the study. To continue after interruption, repeat the same command with `--resume`. A changed study or implementation requires a fresh path. See [benchmark outputs and interpretation](docs/CINEMATIC_BENCHMARK.md#running-phases-9-and-10) and [measured results](TEST_REPORT.md#phases-9-and-10). The separate `python3 -m quality_engine benchmark` command probes optional model availability.

## Phase 8 blind preference study

See the [unattended cinematic benchmark design](docs/CINEMATIC_BENCHMARK.md) for machine assessment, recovery tests and limits on preference claims.

1. Choose independent sets of original clips. Keep takes from the same scene together and avoid trimmed copies. Include similar lighting and camera profiles in both sets when possible. The target is about 20 originals. This example uses two local directories and a single installed look. Choose a fresh output path.

```bash
source .venv/bin/activate
python3 -m color_engine.study prepare \
  --calibration "$HOME/workplace/videos" \
  --evaluation "$HOME/workplace/videos2" \
  --look Original/teal-orange.cube --out reports/my-study
open reports/my-study/calibration.html
```

Each group takes one or more files or directories. The default suffix is _D. Use `--suffix ""` for all supported videos. The default recording profile is auto. Use `--profile rec709` only for confirmed display inputs across both groups. Resume interrupted work by adding `--resume` to the same prepare command. Changed settings require a fresh folder. Content hashes catch exact duplicates. Different encodings or trims of the same footage need manual grouping.

2. On each clip, inspect three timestamps. Choose the option you would keep across the clip or click Skip. Each option uses the same source frames. The viewer groups identical 16-bit preview sets. The number of distinct options can vary. Review every clip and select at least one preference. Click **Export votes**. Keep the machine results and files other than the review pages closed until both stages are complete.

3. Freeze calibration and open the evaluation set. Replace the study folder below if necessary. Use the actual downloaded JSON paths if your browser renamed either file.

```bash
study=reports/my-study
python3 -m color_engine.study freeze "$study" "$HOME/Downloads/calibration-votes.json"
open "$study/evaluation.html"
```

4. Review the remaining clips, export the second vote file, then run

```bash
python3 -m color_engine.study score "$study" "$HOME/Downloads/evaluation-votes.json"
cat "$study/agreement.json"
```

The report compares your selections with three predictions. One is a fixed mode chosen from calibration votes, another is the independent technical and style rule, and the third always retains the original look. Agreement is the fraction of reviewed evaluation clips where the predicted mode produced the chosen preview. Skips are excluded. Each matching mode gets credit when previews coincide. Freeze locks the preference rule. Score writes a single result and refuses to overwrite it. To run a new experiment, use a new folder and reserve new evaluation footage.

This pilot uses stills and in-memory transformations. It does not render final videos, modify defaults, train a neural network, or establish export quality. The look may be an original design rather than a licensed professional reference. All files remain local.

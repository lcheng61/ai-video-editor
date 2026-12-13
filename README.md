# AI Video Editor

Local tools for inspecting, screening, grading and trimming DJI MOV and MP4 footage on Apple Silicon. Each skill can run from Terminal or through a coding agent with access to this Mac. The end-to-end editor is planned.

| Skill | Use it for | Dependencies |
| --- | --- | --- |
| [ai-video-editor](.agents/skills/ai-video-editor/SKILL.md) | Read metadata, detect cuts and measure blur, shake and exposure | FFmpeg, FFprobe, OpenCV, NumPy, PySceneDetect |
| [smart-trim](.agents/skills/smart-trim/SKILL.md) | Suggest, review or apply lossless cuts to a clip or folder | ai-video-editor, plus Swift and AVKit for manual review |
| [video-inspector](.agents/skills/video-inspector/SKILL.md) | Batch metadata and optional recording profile estimates | ai-video-editor, video-quality for sampling |
| [video-quality](.agents/skills/video-quality/SKILL.md) | Score seven technical dimensions and flag framing concerns | video-inspector and OpenCV |
| [technical-colorist](.agents/skills/technical-colorist/SKILL.md) | Generate local LUTs and compare moving previews | video-quality and the Smart Trim player |

Keep all five skill folders together. They share a Python environment, a metadata reader, local cache helpers and a native player. No cloud model, Streamlit server or running Resolve session is required.

## Install on macOS

Use an Apple Silicon Mac with Homebrew, Python 3.12, FFmpeg including libx264 and lut3d and the Xcode Command Line Tools. If needed, run `xcode-select --install` and finish the installer first. With Homebrew installed, run the following to install missing tools and clone the repository.

```sh
brew install python@3.12 ffmpeg
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
./setup.sh
```

For an existing checkout, run `./setup.sh` from its root. It creates or reuses the local `.venv`, installs Python dependencies and runs `./verify.sh`. Package installation may require internet access. Verification compiles the player and runs local synthetic tests including 4K footage. It does not open a playback window or inspect your videos.

Run `./verify.sh` again to check the environment without installing packages. If compilation fails, check `xcrun --find swiftc`. If encoding fails, check that `ffmpeg -encoders` lists libx264.

## Using DJI LRF companions

Keep each original and its camera preview together with the same filename stem, for example `DJI_0497_D.MP4` and `DJI_0497_D.LRF`. Pass the MP4 or its folder to the skills. LRF files never become separate jobs. Pairing checks timing identity, duration within one preview frame, frame rates, geometry, rotation, color tags and available camera settings. Missing, unreadable, ambiguous or mismatched sidecars fall back to the original.

- Inspector reports the MP4's DJI gamma, camera model, lens, white balance and tint where present. The camera's ColorGammaSxS tag takes precedence over visual estimates. Review conflicting evidence before grading.
- Scene and quality screening and optional profile measurements can use paired LRFs. Check `analyzed` for the actual measurement stream. Frame ranges are mapped to approximate original positions. Use `--original` to check motion, focus, exposure or precise cuts at source cadence.
- Manual Smart Trim can screen the LRF first and checks suggested removals against the MP4. Switch to original in the viewer for precise review. Auto mode, keyframes, lossless exports and technical grading always use the original. Use `--original` to bypass LRF playback.
- The LRF has its own cache. A preview may have lower bit depth and frame rate and can miss short events. Never delete the original.

## Run in Terminal

Run from the repository root. Change the sample paths to your own local files.

```sh
source .venv/bin/activate
skills=.agents/skills
clip="$HOME/Downloads/DJI/DJI_0001.MP4"
folder="$HOME/Downloads/DJI"
python3 "$skills/ai-video-editor/scripts/metadata.py" "$clip"
python3 "$skills/ai-video-editor/scripts/analyze.py" "$clip"
trim="$skills/smart-trim/scripts/trim.py"
python3 "$trim" --input "$folder" --dry-run
```

These commands return JSON metadata and measurements. A dry run writes no video. For a folder, only direct MOV and MP4 children are processed, one at a time.

### Review each clip

```sh
python3 "$trim" --input "$folder" --mode manual
```

The viewer shows the clip number, batch bar, source dimensions and frame rate. A single background worker scans upcoming clips in order. If review catches up, a progress panel shows the current analysis percentage. The final JSON summary reports processed files, exports and errors. Each successful save reports verified output dimensions.

Dry runs and reviews share suggestions in `.cache/smart-trim/`. The cache contains file fingerprints, suggested ranges and reasons only. Changed files are reanalyzed. A cache hit skips frame analysis and still requires approval in manual mode.

Use Before and After in the same window. Drag the yellow handles to adjust keyframe boundaries. Click **Approve & Save** to create a copy alongside the original, such as `DJI_0001_trimmed.MP4`. Skip or close to decline that clip. For fixed cuts, append `--start 3 --end 5` to remove seconds from both ends. To keep a specific range, append `--from 00:15 --to 01:30` instead.

### Apply automatically

The following command saves proposed cuts without asking for each clip. Review a dry run first if you are unsure about intentional camera movement, fades or soft focus.

```sh
python3 "$trim" --input "$folder" --mode auto
```

Cuts round outward to keyframes. Stream copy preserves encoded video and resolution. Audio packet boundaries can vary slightly and camera telemetry may not survive. Existing outputs and inputs ending in `_trimmed` are skipped. Use a filesystem supporting hard links, such as APFS. Test playback in Resolve Free before relying on an unfamiliar recording format.

## Inspect, screen and grade

With the same activated environment, select a file or directory. Use a new output directory for each command.

```sh
skills=.agents/skills
folder="$HOME/workplace/videos"
python3 "$skills/video-inspector/scripts/inspector.py" "$folder" --suffix _D --out reports/inspect
python3 "$skills/video-quality/scripts/quality.py" "$folder" --suffix _D --mode balanced --out reports/quality
```

The three new commands support MP4, MOV, M4V and MKV. Optional `--prefix` and `--suffix` match filename stems without regard to case. Use `--recursive` for subfolders. Each run writes batch.json and individual report.json files. Batch errors are recorded and processing continues. A nonzero exit status indicates a failure.

Quality and grading use 4, 12 or 30 samples in quick, balanced or detailed mode. Use `--samples N` instead for 1–100 samples. FFmpeg rotates and scales without adding borders. Quality checks up to eight consecutive frames per timestamp. The new `score` combines exposure, detail, stability, focus consistency, flicker, noise and color balance. See the [scoring guide](.agents/skills/video-quality/scoring.md) for weights, thresholds and measurement limitations. Framing cues help locate distracting edges without penalizing creative composition.

Open batch.json for the per-clip score breakdown. Each report.json includes flagged times in `review`, per-dimension coverage and recommendations. The previous three-flag percentage is available as `legacy_clean_pct`. The percentage with no warnings of any kind is `clean_sample_pct`. Use `--original` to verify flagged LRF clips, especially for focus, noise and camera movement. Only sampled windows are checked. A high score cannot establish that an entire clip is free of defects.

The ignored `.cache/video-analysis/` directory stores metadata and numeric summaries. A changed source, sample count or input conversion invalidates reuse. Grading still decodes its preview. Smart Trim measures consecutive frames separately and reuses the metadata cache.

### Check an unknown recording profile

```sh
python3 "$skills/video-inspector/scripts/inspector.py" "$folder" --suffix _D --detect-profile --out reports/profiles
```

Default inspection remains metadata-only. The optional detector checks named camera mode tags and the DJI metadata schema, then samples brightness, HSV saturation and contrast (95th minus 5th percentile luma). Evidence scores run from 0 for unknown to 1 for visual cues, 2 for a recognized HDR transfer tag and 3 for an explicit mode label. These are ordinal ratings. Confirm the profile before grading. The detector never selects a LUT for you.

For visual comparison, add `--compare-lut "/local/first.cube" --compare-lut "/local/second.cube"` to the inspector command with a new report directory. Each local cube is previewed against the original excerpt in the native player. Temporary videos are removed when the player exits. Use the camera manufacturer's matching conversion files. The software cannot distinguish D-Log variants from contrast alone.

### Compare a grade locally

Confirm the camera profile first. BT.709 tags alone do not establish the DJI recording mode. For confirmed SDR Rec.709 footage only, run the following with a local clip.

```sh
python3 "$skills/technical-colorist/scripts/grade.py" "$clip" --profile rec709 --style natural --auto-wb --preview --out reports/grade
```

For Log, replace `--profile rec709` with `--profile log --input-lut "/local/camera.cube"` using the matching conversion. Use one confirmed profile per batch. See the [grading skill](.agents/skills/technical-colorist/SKILL.md) for presets and custom LUTs.

Each grade writes a 33-point grade.cube, preview.png, before.png and after.png. With `--preview`, FFmpeg also writes two silent 24 fps excerpts up to six seconds long, scaled to fit 960 × 960. Switch Before and After in the Mac player. Use `--at 15` to start at 15 seconds. The viewer lists the source dimensions. Apply the LUT once to the original in Resolve and review scopes and playback before 4K export. No graded master is rendered.

## Use with a coding agent

Open the repository as the workspace. Agents that discover repository skills can use `$ai-video-editor` or `$smart-trim`. For another agent with local shell access, give it the instruction files explicitly. For example:

> Read AGENTS.md and .agents/skills/smart-trim/SKILL.md. Run a dry run on ~/Downloads/DJI. Show only suggested ranges and reasons. Wait for my decision before exporting.

Manual review requires access to the Mac desktop. Never send video, frames, thumbnails or audio to an agent or cloud service. Keep footage outside the checkout. Git ignore patterns cover common media files but cannot prevent every accidental commit.

## Add another skill

Follow [AGENTS.md](AGENTS.md). Create a sibling directory under `.agents/skills/`, add its SKILL.md and reusable scripts, then register it in the table above. The verifier checks skill names and descriptions and runs each standalone `scripts/test_*.py`. Keep tests local, synthetic and noninteractive. Record progress in [PROGRESS.md](PROGRESS.md).

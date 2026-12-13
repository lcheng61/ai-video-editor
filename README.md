# AI Video Editor

Inspect, screen, trim and color-grade DJI footage locally on an Apple Silicon Mac. Run the Python tools from Terminal or ask a coding agent to use them. The tools support individual editing tasks. You still assemble the timeline and render the final master in your editor.

**Start with [Video Inspector](.agents/skills/video-inspector/README.md)** to check what the camera recorded. Use [Video Quality](.agents/skills/video-quality/README.md) to find moments worth reviewing before you cut.

## Choose a skill

| Task | Guide | Result |
| --- | --- | --- |
| Check camera metadata, color profile and LRF pairing | [Video Inspector](.agents/skills/video-inspector/README.md) | Per-clip JSON and a batch manifest |
| Find exposure, focus, noise, motion or color problems | [Video Quality](.agents/skills/video-quality/README.md) | Seven technical scores, framing cues and review times |
| Locate cuts and measure each scene in one recording | [AI Video Editor](.agents/skills/ai-video-editor/README.md) | Scene boundaries and measurements in JSON |
| Review or automate cuts at the start and end | [Smart Trim](.agents/skills/smart-trim/README.md) | A separate `_trimmed` copy at source resolution |
| Create a corrective or creative LUT | [Technical Colorist](.agents/skills/technical-colorist/README.md) | Batch scene advice, per-clip 33-point cubes, 16 looks, custom LUTs and synchronized previews |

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
- Inspector, Quality and Colorist require a **new** `--out` directory. Their batch commands accept MOV, MP4, M4V and MKV. Use `--recursive` to include subfolders. The optional `--prefix` and `--suffix` filters match filename stems case-insensitively. For the example above, `--suffix _D` excludes previously trimmed copies.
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

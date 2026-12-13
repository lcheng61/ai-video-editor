# AI Video Editor

Local tools for reviewing and trimming DJI MOV and MP4 footage on Apple Silicon. Each skill can run from Terminal or through a coding agent with access to this Mac. The end-to-end editor is planned.

| Skill | Use it for | Dependencies |
| --- | --- | --- |
| [ai-video-editor](.agents/skills/ai-video-editor/SKILL.md) | Read metadata, detect cuts and measure blur, shake and exposure | FFmpeg, FFprobe, OpenCV, NumPy, PySceneDetect |
| [smart-trim](.agents/skills/smart-trim/SKILL.md) | Suggest, review or apply lossless cuts to a clip or folder | ai-video-editor, plus Swift and AVKit for manual review |

Keep both skill directories together. Smart Trim imports the analysis helpers. Neither skill requires an AI subscription, a model download or a running Resolve session.

## Install on macOS

Use an Apple Silicon Mac with Homebrew, Python 3.12, FFmpeg including libx264 and the Xcode Command Line Tools. If needed, run `xcode-select --install` and finish the installer first. With Homebrew installed, run the following to install missing tools and clone the repository.

```sh
brew install python@3.12 ffmpeg
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
./setup.sh
```

For an existing checkout, run `./setup.sh` from its root. It creates or reuses the local `.venv`, installs Python dependencies and runs `./verify.sh`. Package installation may require internet access. Verification compiles the player and runs local synthetic tests including 4K footage. It does not open a playback window or inspect your videos.

Run `./verify.sh` again to check the environment without installing packages. If compilation fails, check `xcrun --find swiftc`. If encoding fails, check that `ffmpeg -encoders` lists libx264.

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

## Use with a coding agent

Open the repository as the workspace. Agents that discover repository skills can use `$ai-video-editor` or `$smart-trim`. For another agent with local shell access, give it the instruction files explicitly. For example:

> Read AGENTS.md and .agents/skills/smart-trim/SKILL.md. Run a dry run on ~/Downloads/DJI. Show only suggested ranges and reasons. Wait for my decision before exporting.

Manual review requires access to the Mac desktop. Never send video, frames, thumbnails or audio to an agent or cloud service. Keep footage outside the checkout. Git ignore patterns cover common media files but cannot prevent every accidental commit.

## Add another skill

Follow [AGENTS.md](AGENTS.md). Create a sibling directory under `.agents/skills/`, add its SKILL.md and reusable scripts, then register it in the table above. The verifier checks skill names and descriptions and runs each standalone `scripts/test_*.py`. Keep tests local, synthetic and noninteractive. Record progress in [PROGRESS.md](PROGRESS.md).

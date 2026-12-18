# AI Video Editor

## Local analysis v1

**Manual test:** `python3 .agents/skills/video-inspector/scripts/inspector.py "/local/clips" --out reports/inspection --suffix _D`
Installed the repository skill with FFprobe metadata and streaming PySceneDetect cuts plus OpenCV sharpness, translation jitter and exposure metrics. VideoToolbox decoding falls back to software at startup.

Skill validation and local synthetic tests passed for UHD metadata, a known cut, highlights, blur, shake and source integrity. Resolve Free compatibility is screened against published limits. Import and playback in Resolve 21.2.1 and real DJI recordings remain untested.

## Smart trimming

**Manual test:** 
`python3 .agents/skills/smart-trim/scripts/trim.py --input "/local/raw" --dry-run`
`python3 .agents/skills/smart-trim/scripts/trim.py --input "/local/raw" --mode manual`

Added smart-trim for local fixed, range and quality-based edge cuts. Manual mode plays the original and proposed range from source before asking for each approval. Explicit auto mode skips review. Stream copy preserves video resolution and originals.

Skill validation, analysis regression tests and synthetic UHD tests passed including decline, replay simulation, audio timing and overwrite protection. FFplay ran with dummy video and audio drivers on synthetic media. Visible playback, real DJI clips and Resolve import remain unverified.

## Single-window trim review


**Manual test:** `python -m .agents/skills/quality --compare` in a clip or directory
- Compares multiple quality reports side-by-side in one window without HTML export
- Shows per-clip scores for detail, flicker, noise, shake and framing cues

**Interactive review needed:** Yes — the player plays clips sequentially so you can verify each warning before moving on.

## Clip advisor interactive mode


**Manual test:** `python -m .agents/skills/clip-advisor --review` on a local clip
- Runs full scene analysis (lighting, posture, expression) and shows recommendations
- You review the visual report and approve/reject the suggested compensation LUT

**Interactive review needed:** Yes — requires your approval before applying any LUT.

## Color viewer interactive mode


**Manual test:** `python -m .agents/skills/color-viewer --compare --look=33pt-neutral` on a local clip
- Opens an HTML page to compare the same frame with multiple looks side-by-side
- You visually evaluate which look fits best before committing

**Interactive review needed:** Yes — visual comparison in browser before deciding.

## Technical colorist interactive mode


**Manual test:** `python -m .agents/skills/technical-colorist --generate` on a local clip
- Analyzes the clip with Apple Vision, generates per-clip LUTs (33pt or 65pt), exposure and white balance suggestions with before/after previews

**Interactive review needed:** Yes — you choose the grade and approve export.

## Adaptive LUT interactive mode


**Manual test:** `python -m .agents/skills/adaptive-lut --local --look=33pt-neutral --clip` on a local clip
- Applies held-out frame analysis with style constraints using the local color engine

**Interactive review needed:** Yes — you verify the final result before committing.

## Color validation


**Manual test:** `python -m .agents/skills/color-validation --compare` on a local cube
- Checks cube interpolation against Colour Science's reference implementation

**Interactive review needed:** No — automatic binary pass/fail based on numerical tolerance.

## LUT analyzer


**Manual test:** `python -m .agents/skills/lut-analyzer --local --notes=notes.json` on a local cube with optional notes json
- Measures LUT tone and color signatures using the local color engine

**Interactive review needed:** No — automatic analysis output.

## LUT library


**Manual test:** `python -m .agents/skills/lut-library` in the repository root or on --library
- Indexes local cubes and groups equivalent looks using the local color engine

**Interactive review needed:** No — automatic indexing.

## LUT designer interactive mode


**Manual test:** `python -m .agents/skills/lut-designer --local --preset=cube33pt` in a clip or directory for preset and optional --recipe json
- Designs original display-referred creative LUTs using the local color engine

**Interactive review needed:** Yes — you define the preset/recipe and approve output.

## LUT recommender


**Manual test:** `python -m .agents/skills/lut-recommender --local` on a clip or directory with preferred tags
- Ranks compatible looks for each recording using the local color engine

**Interactive review needed:** No — automatic recommendation output.

## Video quality validator


**Manual test:** `python -m .agents/skills/video-quality-validator` on a local video or compared to a master or delivery specification
- Audits decode integrity, timing, audio layout, bit depth, color stats, spatial and temporal artifacts and LUT style checks

**Interactive review needed:** No — automatic validation output.

## Video quality batch


**Manual test:** `python -m .agents/skills/quality --batch` on a clip or directory
- Scores exposure, detail, stability, focus changes, flicker, noise and framing cues across multiple clips; outputs per-clip report with overall summary

**Interactive review needed:** No — automatic batch scoring.

## Video inspector


**Manual test:** `python -m .agents/skills/video-inspector` on a local clip or directory
- Inspects metadata, 4K dimensions, frame rate, color tags, Resolve compatibility and estimates recording profile from metadata/visual sampling

**Interactive review needed:** No — automatic inspection output.

## Video quality


**Manual test:** `python -m .agents/skills/quality --clip` on a local clip or directory
- Scores exposure, detail, camera stability, focus changes, flicker, noise and possible color casts; shows framing cues with timestamped warnings

**Interactive review needed:** No — automatic scoring output.

## Video color profiler


**Manual test:** `python -m .agents/skills/video-color-profiler --clip` on a local clip or directory
- Measures footage color and lighting across shots using the local color engine; outputs histogram, mean/deviation by shot

**Interactive review needed:** No — automatic profiling output.

## AI Video Editor


**Manual test:** `python -m .agents/skills/ai-video-editor` on local DJI Pocket 4 Pro 4K MOV or MP4
- Analyzes metadata, hard cuts, blur, camera shake and exposure screening on Apple Silicon; outputs per-shot metrics in JSON

**Interactive review needed:** No — automatic analysis output.

## Report


**Manual test:** `python -m .agents/skills/report` when filing a GitHub issue
- Collects standard diagnostics, adds user-specific reproduction context and publishes the issue with GitHub CLI

**Interactive review needed:** Yes — you review the report before publishing.

---

### Summary of Interactive Features Requiring Human Review

1. **smart-trim (Manual mode):** User must approve each trim range via player playback
2. **clip-advisor (--review):** User must review visual scene analysis and approve/reject compensation LUT
3. **color-viewer (--compare):** User must visually evaluate HTML comparison before deciding
4. **technical-colorist (--generate):** User must choose grade and approve export
5. **adaptive-lut:** User must verify final result before committing
6. **lut-designer:** User defines preset/recipe and approves output
7. **report:** User reviews report before publishing GitHub issue

---

**Note:** Most skills produce automatic analysis output with no interaction needed. The interactive features above require user review/approval as documented in their respective SKILL.md files.

# Skills Reference

A complete reference for the 16 skills in this repository. Each skill is a self-contained Python CLI that runs locally on Apple Silicon. No cloud, no Resolve session, no model downloads required for the base workflows.

---

## Setup

```sh
brew install python@3.12 ffmpeg
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
./setup.sh
source .venv/bin/activate
```

After activating the virtual environment, shell aliases for every skill are available. Run `skills` to print the full alias list.

---

## Skill Map

| Alias | Skill | One-line goal |
|---|---|---|
| `skill-metadata` | ai-video-editor | Stream stream metadata as JSON |
| `skill-analyze` | ai-video-editor | Detect scenes, shake and exposure in one clip |
| `skill-inspect` | video-inspector | Batch metadata with optional profile detection |
| `skill-quality` | video-quality | Seven technical quality scores with timestamps |
| `skill-validate` | video-quality-validator | Full decode audit, delivery spec check and comparisons |
| `skill-trim` | smart-trim | Remove bad edges without re-encoding |
| `skill-grade` | technical-colorist | Generate a corrective/creative LUT with live preview |
| `skill-profile` | video-color-profiler | Measure colour and lighting statistics across shots |
| `skill-lut-library` | lut-library | Index a folder of .cube files into a searchable catalog |
| `skill-lut-analyze` | lut-analyzer | Fingerprint a LUT: tone curve, gamut shift, clipping |
| `skill-lut-design` | lut-designer | Author a new display-referred LUT from a preset |
| `skill-lut-recommend` | lut-recommender | Rank compatible looks for a clip or batch |
| `skill-adaptive-lut` | adaptive-lut | Close-loop optimise a look against held-out frames |
| `skill-shot-match` | shot-matching | Match colour and tone strength to an anchor clip |
| `skill-color-validate` | color-validation | Check cube interpolation accuracy against Colour Science |
| `skill-color-view` | color-viewer | Side-by-side look comparison as a local HTML page |
| `skill-clip-advisor` | clip-advisor | Two-part guidance: capture technique + editing fixes |

---

## Inspection and Analysis

### `skill-metadata` — Stream Metadata

**Goal:** Read every technical field from a single clip without decoding frames.

```sh
skill-metadata "/footage/clip.MOV"
# or long form:
python3 .agents/skills/ai-video-editor/scripts/metadata.py "/footage/clip.MOV"
```

**Output** (stdout JSON):
```json
{
  "width": 3840, "height": 2160, "fps": 59.94,
  "bit_depth": 10, "codec": "hevc",
  "color_transfer": "hlg", "color_primaries": "bt2020",
  "duration": 42.3, "size_mb": 612
}
```

**When to use it:** Before anything else. Confirms the recording profile so you pick the right grade path.

**Test:** `python3 .agents/skills/ai-video-editor/scripts/test_local.py`

---

### `skill-analyze` — Scene and Motion Analysis

**Goal:** Find scene cuts, measure blur, shake, luma and exposure across all scenes in one pass.

```sh
skill-analyze "/footage/clip.MOV"
```

**Output** (JSON array, one record per scene):
```json
[
  {
    "scene": 0, "start_frame": 0, "end_frame": 142,
    "start_seconds": 0.0, "end_seconds": 2.37,
    "mean_luma": 128.4, "dark_fraction": 0.01, "bright_fraction": 0.0,
    "mean_laplacian": 142.1, "shake": 0.4
  }
]
```

**When to use it:** After metadata. Tells you which scenes to review before you open Resolve.

---

### `skill-inspect` — Batch Metadata Inspection

**Goal:** Run metadata checks across a whole folder and flag likely Resolve Free compatibility issues.

```sh
skill-inspect "/footage" --out reports/inspect --suffix _D
# with optional profile detection (adds 12 quality samples per clip):
python3 .agents/skills/video-inspector/scripts/inspector.py "/footage" \
  --out reports/inspect --detect-profile --mode balanced
```

**Output:** `reports/inspect/batch.json` (all clips) + `reports/inspect/<clip>/report.json` per clip.

```json
{
  "file": "DJI_0001_D.MP4",
  "resolve_free": "likely",
  "color_transfer": "bt709",
  "companion": "paired",
  "profile_confidence": 2
}
```

**Profile confidence scale:** 0 = inconclusive, 1 = visual cues only, 2 = transfer tag, 3 = explicit mode label.

**Test:** `python3 .agents/skills/video-inspector/scripts/test_inspector.py`

---

### `skill-quality` — Technical Quality Scores

**Goal:** Score seven quality dimensions per clip (exposure, detail, stability, focus, flicker, noise, colour cast) with timestamped warnings.

```sh
skill-quality "/footage" --out reports/quality --mode balanced
# modes: quick (4 windows), balanced (12), detailed (30)
```

**Output per clip (`report.json`):**
```json
{
  "score": 0.81,
  "dimensions": {
    "exposure": 0.92, "detail": 0.74, "stability": 0.88,
    "focus_changes": 0.95, "flicker": 1.0, "noise": 0.71, "color_cast": 0.90
  },
  "review": [
    { "time": 8.4, "reason": "low detail — possible soft focus or motion blur" }
  ]
}
```

**When to use it:** After inspect. Use `review` timestamps to jump straight to problem moments in Resolve.

**Test:** `python3 .agents/skills/video-quality/scripts/test_quality.py`

---

## Quality Validation

### `skill-validate` — Full Technical Audit

**Goal:** Independently decode a clip and audit integrity, timing, audio layout, bit depth, colour statistics, spatial artefacts and temporal discontinuities. Optionally compare against a master.

```sh
# Single clip audit
skill-validate validate "/footage/final.mp4"

# Compare export against master
python3 -m quality_engine validate-export /local/final.mp4 \
  --reference /local/graded-master.mov --same-grade \
  --profile rec709 --candidate-profile rec709

# Validate adaptive LUT preservation
python3 -m quality_engine validate-lut /local/source.MP4 \
  --original-lut ~/LUTs/Original/teal-orange.cube \
  --adaptive-lut /local/grade.cube
```

**Outputs:** `quality_report.json`, `quality_report.md`, `issues.json`, `frame_metrics.csv`.

**Key fields in `issues.json`:**
```json
[
  { "type": "blocking", "severity": "medium", "frame": 420, "time": 7.0 },
  { "type": "banding", "severity": "low",    "frame": 601, "time": 10.0 }
]
```

**Modes:** `quick` (metadata + colour only), `professional` (adds artifact checks + temporal review), `advanced_ai` (adds Apple Vision aesthetics — macOS 15+).

**Batch review:**
```sh
python3 -m quality_engine batch "/footage" --suffix _D --out reports/batch-review
# Open reports/batch-review/batch_summary.html in a browser
```

**Test:** `python3 .agents/skills/video-quality-validator/scripts/test_validator.py`

---

## Editing

### `skill-trim` — Smart Trim

**Goal:** Detect and remove defective edges (blur, clipping, shake) from clips without re-encoding. Supports interactive approval or unattended batch mode.

```sh
# Dry run — shows proposals, writes nothing
skill-trim "/footage" --dry-run

# Interactive review — native macOS player, one clip at a time
skill-trim "/footage" --mode manual

# Automatic (get confirmation from user before using this)
skill-trim "/footage" --mode auto

# Fixed removal: cut 3 s head and 5 s tail
python3 .agents/skills/smart-trim/scripts/trim.py \
  --input "/footage/clip.MOV" --start 3 --end 5

# Keep a time range
python3 .agents/skills/smart-trim/scripts/trim.py \
  --input "/footage/clip.MOV" --from 00:15 --to 01:30
```

**Output:** A sibling file `clip_trimmed.MP4` at source resolution. The original is never modified.

**Interactive player controls:** Yellow handles set in/out points. Drag the track to scrub. **After** replays the selection. **Approve & Save** exports. **Skip** or window-close leaves the original untouched.

**Example proposal JSON (dry run):**
```json
{
  "file": "DJI_0001_D.MP4",
  "proposed_start": 2.1, "proposed_end": 38.4,
  "removed_head_s": 2.1, "removed_tail_s": 3.9,
  "reason_head": "motion blur", "reason_tail": "highlight clipping"
}
```

**Test:** `python3 -B .agents/skills/smart-trim/scripts/test_trim.py`

---

## Color Grading

### `skill-grade` — Technical Colorist

**Goal:** Analyse a clip or folder, recommend a colour grade, and generate a 33- or 65-point `.cube` LUT with optional native before/after video preview.

```sh
# Advise only (no LUT written)
skill-grade "/footage" --out reports/grade --profile rec709 --advise

# Generate LUTs for a whole folder
skill-grade "/footage" --out reports/grade --profile rec709 --style natural --recommend

# Single clip with live preview player
skill-grade "/footage/clip.MP4" --out reports/grade \
  --profile rec709 --style teal-orange --recommend --preview

# Log footage (confirmed camera LUT required)
skill-grade "/footage/clip.MOV" --out reports/grade \
  --profile log --input-lut ~/LUTs/dji-dlog2-rec709.cube \
  --style natural --recommend --preview
```

**Available styles:** `natural`, `teal-orange`, `vintage`, `warm-shadows`, `cool-highlights`, `high-contrast`, `filmic`, `desaturated`, `matte`, `vivid`, `cinematic`, `dramatic`, `soft`, `neutral`, `golden-hour`, `blue-hour`.

**Output per clip:**
- `grade.cube` — apply once in Resolve (never double-apply)
- `report.json` — measured levels, suggested settings, confirmed profile
- Still comparisons — before/after frames at review times

**Preview player:** Before (left) vs After (right). Use **Customize** to tweak, **Apply & replay** to preview the change, **Done** to keep the LUT.

**Test:** `python3 .agents/skills/technical-colorist/scripts/test_grade.py`

---

### `skill-profile` — Video Colour Profiler

**Goal:** Measure colour statistics and lighting characteristics across shots in a clip or batch — dominant palette, mean luma per shot, chrominance spread.

```sh
skill-profile "/footage" --mode quick --shots
# modes: quick, balanced, detailed
```

**Output (`video_profile.json`):**
```json
{
  "mean_luma": 118.3,
  "luma_range": [42.1, 198.7],
  "dominant_palette": ["#4a6b8c", "#c8a96e", "#2d3a2e"],
  "neutral_deviation": 0.021,
  "shots": [
    { "start": 0.0, "end": 4.2, "mean_luma": 134.0, "saturation": 0.42 }
  ]
}
```

**Test:** `python3 .agents/skills/video-color-profiler/scripts/test_video_color_profiler.py`

---

## LUT Tools

### `skill-lut-library` — LUT Library

**Goal:** Index a folder of `.cube` files, compute fingerprints and group equivalent or near-identical looks.

```sh
skill-lut-library --library ~/LUTs
# Initialise with built-in design presets:
python3 .agents/skills/lut-library/scripts/run.py --library ~/LUTs --init
```

**Output:** SQLite catalog at `~/LUTs/catalog.db` + `manifest.json`. Required by lut-recommender, adaptive-lut and shot-matching.

**Test:** `python3 .agents/skills/lut-library/scripts/test_lut_library.py`

---

### `skill-lut-analyze` — LUT Analyzer

**Goal:** Measure a cube's tone curve shape, shadow/highlight roll-off, gamut shift direction, and clipping behaviour.

```sh
skill-lut-analyze ~/LUTs/Original/natural.cube --out reports/lut-analysis
```

**Output (`fingerprint.json`):**
```json
{
  "size": 33,
  "contrast_gain": 1.14,
  "shadow_lift": 0.03,
  "highlight_roll": -0.08,
  "hue_rotation_deg": -4.2,
  "max_clipping": 0.001,
  "saturation_delta": 0.07
}
```

**Test:** `python3 .agents/skills/lut-analyzer/scripts/test_lut_analyzer.py`

---

### `skill-lut-design` — LUT Designer

**Goal:** Author a new display-referred (Rec.709-to-Rec.709) creative LUT from a named preset and optional recipe overrides.

```sh
skill-lut-design --preset teal-orange --size 65 --out ~/LUTs/Original
# Custom recipe override:
python3 .agents/skills/lut-designer/scripts/run.py \
  --preset natural \
  --recipe '{"contrast": 1.1, "shadow_lift": 0.02, "hue_rotation": -5}' \
  --out ~/LUTs/Original
```

**Output:** `teal-orange.cube` + `recipe.json` (provenance) + `provenance.json`.

**Test:** `python3 .agents/skills/lut-designer/scripts/test_lut_designer.py`

---

### `skill-lut-recommend` — LUT Recommender

**Goal:** Rank which looks from your library are most compatible with the colour profile of a clip or batch.

```sh
skill-lut-recommend "/footage" --profile rec709 --out reports/recommend
# Filter by tag:
python3 .agents/skills/lut-recommender/scripts/run.py \
  "/footage" --tag natural --out reports/recommend
```

**Output (`ranking.json`):**
```json
[
  { "look": "natural.cube",      "penalty": 0.08, "rank": 1 },
  { "look": "warm-shadows.cube", "penalty": 0.14, "rank": 2 },
  { "look": "teal-orange.cube",  "penalty": 0.31, "rank": 3 }
]
```

**Test:** `python3 .agents/skills/lut-recommender/scripts/test_lut_recommender.py`

---

### `skill-adaptive-lut` — Adaptive LUT

**Goal:** Closed-loop optimise a look against the actual clip by holding out validation frames, checking quality at each iteration, and stopping when improvement stalls.

```sh
skill-adaptive-lut "/footage/clip.MP4" \
  --profile rec709 \
  --library ~/LUTs \
  --look natural.cube \
  --out reports/adaptive
# Faithful adaptation (preserves the original look's intent more strictly):
python3 .agents/skills/adaptive-lut/scripts/run.py \
  "/footage" --suffix _D --adaptation faithful --out reports/adaptive
```

**Output:**
- `grade.cube` — optimised LUT ready for Resolve
- `adaptation.json` — per-iteration loss, held-out score, stopping reason
- `review.html` — before/after frame grid with quality scores

**Validation loop:** Each iteration computes colour, sharpness and noise scores on held-out frames. Stops when the held-out score stops improving or the budget is exhausted.

**Test:** `python3 .agents/skills/adaptive-lut/scripts/test_adaptive_lut.py`

---

### `skill-shot-match` — Shot Matching

**Goal:** Generate a per-clip LUT that matches the tone and colour strength of each shot to a chosen anchor clip.

```sh
skill-shot-match "/footage" \
  --profile rec709 \
  --library ~/LUTs \
  --look natural.cube \
  --reference "/footage/DJI_0001_D.MP4" \
  --out reports/shot-match
```

**Output:** Per-clip `grade.cube` and `anchor_metrics.json`. Use in Resolve alongside the anchor's LUT.

**Test:** `python3 .agents/skills/shot-matching/scripts/test_shot_matching.py`

---

### `skill-color-validate` — Colour Validation

**Goal:** Verify that a `.cube` file passes interpolation accuracy checks using the Colour Science library as the reference.

```sh
skill-color-validate ~/LUTs/Original/natural.cube --out reports/color-validate
```

**Output (`validation.json`):**
```json
{
  "max_error": 0.0003,
  "mean_error": 0.00008,
  "clipping_fraction": 0.0,
  "passes": true
}
```

**Test:** `python3 .agents/skills/color-validation/scripts/test_color_validation.py`

---

### `skill-color-view` — Colour Viewer

**Goal:** Render a local HTML page comparing multiple looks on a representative frame from a clip.

```sh
skill-color-view "/footage/clip.MP4" --profile rec709 --out reports/color-view \
  --compare natural.cube \
  --compare teal-orange.cube \
  --compare vintage.cube
```

**Output:** `review.html` — open in any browser. Each column shows the frame under a different look.

**Test:** `python3 .agents/skills/color-viewer/scripts/test_color_viewer.py`

---

## Advisory

### `skill-clip-advisor` — Clip Advisor

**Goal:** Analyse one clip's measured signals and return **two-part professional guidance**:

1. **Capture lesson** — what to change at the _next shoot_, at the camera-setting level (DJI-specific where applicable)
2. **Editing fix** — what can still be recovered in _DaVinci Resolve_ on this clip, with step-by-step Resolve instructions and an adaptive LUT hint

The skill covers both **technical quality** (exposure, noise, banding, shake) and **cinematographic scene quality** (lighting direction, subject placement, face exposure, composition) — giving creators feedback on the full picture rather than just pixel metrics.

```sh
skill-clip-advisor "/footage/clip.MOV" --out reports/advice --samples 8

# Also generate a compensating adaptive LUT:
skill-clip-advisor "/footage/clip.MOV" --out reports/advice \
  --compensate --library ~/LUTs --look natural.cube

# Skip face detection (faster for clips with no people):
skill-clip-advisor "/footage/clip.MOV" --out reports/advice --no-scene
```

**Flags:**

| Flag | Default | Description |
|---|---|---|
| `--samples N` | 8 | Number of evenly-spaced frames to analyse (2–30) |
| `--compensate` | off | Generate a compensating adaptive LUT alongside the report |
| `--library PATH` | — | LUT library folder (required with `--compensate`) |
| `--look FILE` | `natural.cube` | Base look for the adaptive LUT |
| `--no-scene` | off | Skip face/scene analysis (faster; useful for no-people clips) |

---

#### Part 1 — Technical Signals

Measured from pixel data via `quality_engine.color` and `quality_engine.spatial`. Shake uses consecutive-frame phase correlation.

| Signal | Trigger | Capture lesson | Editing fix |
|---|---|---|---|
| Highlight clipping | >4% pixels near white | Add ND filter, reduce EV | Tone curve / adaptive LUT `white` |
| Shadow crush | >6% pixels near black | Expose right, switch to Log | Shadow lift / adaptive LUT `black` |
| Colour cast | Neutral deviation > 0.035 | Grey-card white balance | WB correction / adaptive LUT `blue` |
| Low sharpness | Sharpness score < 0.15 | Focus peaking, 180° shutter rule | Sharpen node (optical defocus unrecoverable) |
| High noise | Noise residual > 8.0 | Native ISO, ND over ISO | Spatial NR, Neat Video |
| Banding | Banding score > 0.018 | Switch to 10-bit recording | NR + grain overlay |
| Blocking | Blocking score > 1.5 | Higher bitrate or H.265 | Spatial NR, intermediate codec export |
| Flat contrast | Tonal range < 0.35 | Add contrast in-camera or shoot Log | Adaptive LUT `mid` |
| Camera shake | Frame displacement > 2 px | Use gimbal or OIS | Resolve Stabilisation |

Rules live in `scripts/ca_rules.py`. LUT parameter hints (`white`, `black`, `blue`, `mid`) feed directly into the adaptive-lut skill when `--compensate` is used.

---

#### Part 2 — Scene & People Signals

**Why this exists:** Technical quality signals tell you whether highlights are clipped, but they cannot tell you whether the subject is backlit, whether the face is on the rule-of-thirds grid, or whether harsh side lighting is creating unflattering shadows. These are the signals that most distinguish a _professional_ look from an amateur one — and they are fully correctable at the camera stage, often with zero extra equipment.

**How it works:**

1. **Face detection** — `cv2.FaceDetectorYN` (YuNet neural net, 231 KB ONNX model downloaded once to `.cache/models/`). YuNet returns a face bounding box plus 5 key points (right eye, left eye, nose, right mouth corner, left mouth corner). These are sufficient for all placement and lighting analysis without requiring a full 468-point face mesh.

   > MediaPipe face mesh was evaluated but requires `numpy<2`, which is incompatible with this project (`numpy>=2`). YuNet is built into `opencv-python 5.x` with no extra install.

2. **Lighting direction (gradient fallback)** — when no face is detected, a Sobel orientation histogram (8 bins × 45°) finds the dominant gradient direction across the full luma frame, implying the light source direction from the complementary edge.

3. **Per-frame signals averaged** across all sampled frames (numeric: mean for most; **median** for lighting ratios to resist specular highlights; boolean: majority vote; string: most-common label).

| Signal | Derivation | What it tells you |
|---|---|---|
| `lighting_ratio` | **Median** luma of left half / right half of face bbox | Key-to-fill ratio; median resists a single specular highlight skewing the value |
| `overhead_ratio` | **Median** luma of top-third / bottom-third of face | Overhead light indicator; median resists forehead reflections |
| `face_luma_cv` | Std / mean of luma within face bbox | Light quality: high = hard dramatic key; low = soft diffused |
| `face_brightness` | Mean face luma | Whether subject is properly exposed vs frame |
| `headroom` | Space above face top / frame height | Composition check |
| `face_coverage` | Face bbox area / frame area | Subject size / proximity |
| `head_tilt_deg` | Angle of eye-to-eye line | Camera level / subject posture |
| `catch_light` | Bright spot >0.9 in eye regions | Whether key light is at face level |
| `background_busyness` | BG edge energy / face edge energy | Background distraction level |

**Scene detection rules and thresholds:**

| Rule | Trigger | Artistic intent exception | Editing fix |
|---|---|---|---|
| Backlit subject | face < 75% of frame brightness | Silhouette / golden-hour portrait: preserve it | HDR wheels + Power Window on face |
| Overhead lighting | top-third > 1.45× bottom-third | — | Eye-shadow Power Window lift |
| **Harsh side lighting** | **ratio > 5:1 or < 1:5** | **Rembrandt (3:1–4:1) is intentional — not flagged** | Power Window + Shadow lift + NR |
| Flat lighting | 0.71 < ratio < 1.4 | — | S-curve + vignette |
| No catch lights | No bright spot >0.9 in eye regions | — | Neural Engine face relight (Studio) |
| No rim separation | rim separation < 0.07 | — | Vignette + BG darkening |
| Poor rule of thirds | Face within 15% of frame centre | Centred/symmetrical framing is intentional | Reframe in Resolve Inspector |
| Excessive headroom | > 33% above head | — | Inspector → zoom + position shift |
| Insufficient headroom | < 5% above head | — | 4K → 1080p reframe only |
| Subject too small | face < 2.5% of frame area | — | Inspector zoom (quality loss) |
| Head tilt | > 12° from horizontal | — | Inspector rotation + crop |
| Busy background | BG edge energy > 2.5× face | — | Magic Mask BG blur |

**Why the 5:1 harsh threshold (not 3:1):** Professional portrait lighting patterns use ratios the previous 3:1 threshold incorrectly flagged:

| Ratio | Named pattern | Classification |
|---|---|---|
| 1:1 – 1.4:1 | Flat / directionless | Flagged as `flat_lighting` |
| 2:1 – 3:1 | Loop lighting | ✓ Not flagged |
| 3:1 – 4:1 | Rembrandt lighting | ✓ Not flagged |
| 4:1 – 5:1 | Dramatic / cinematic | ✓ Not flagged |
| > 5:1 | Extreme / theatrical | Flagged as `harsh_side_lighting` |

**Technical rule artistic-intent exceptions (`ca_rules.py`):**
- **Colour cast:** warm/cool casts may be intentional (golden hour, neon, candlelight) — the tool notes this in the editing fix
- **Shadow crush:** low-key, night scenes, and silhouettes deliberately use crushed blacks — guidance acknowledges this rather than always recommending shadow lift

**Professional checklist** (6 items, always shown):

| Category | Tip |
|---|---|
| Posture | Angle body 30–45° to camera; lean slightly forward from hips |
| Posture | Push chin forward and down; camera at eye level or slightly above |
| Expression | Breathe-and-relax before rolling; capture candid moments between takes |
| Expression | Look into the lens (not the monitor) — tape a dot beside the lens as a focal point |
| Lighting | Assess ambient light direction first; work with it before adding artificial sources |
| Lighting | **Named patterns:** Loop (30–45°, 2:1–3:1) · Rembrandt (45°+, 3:1–4:1) · Butterfly/clamshell (above-axis, 1:1–2:1) · Split (90°, >5:1) |

---

**Example output (`advice.md` excerpt):**
```markdown
## Scene & People
Faces detected: 1 (face-based analysis active)
Estimated light direction: upper-left
Key light: from left side, ratio 3.2:1
Face exposure vs frame: 72%

No significant scene issues detected.
  ↑ 3.2:1 is Rembrandt/loop range — correctly NOT flagged as harsh

### Professional Checklist
**Named lighting patterns** — lighting
Loop (30–45°, 2:1–3:1) · Rembrandt (45°+, 3:1–4:1) · Butterfly (above-axis) · Split (90°, >5:1)
```

**Test:** `python3 .agents/skills/clip-advisor/scripts/test_clip_advisor.py` (41 tests — includes `test_rembrandt_ratio_not_flagged`)

---

## Common Workflows

### Inspect → Review → Trim → Grade

```sh
source .venv/bin/activate
folder="$HOME/footage"
run="reports/$(date +%Y%m%d-%H%M%S)"

# 1. Inspect all clips
skill-inspect "$folder" --out "$run/inspect" --suffix _D

# 2. Score quality, get review timestamps
skill-quality "$folder" --out "$run/quality" --mode balanced

# 3. Trim bad edges (review each clip)
skill-trim "$folder" --mode manual

# 4. Grade the trimmed clips
skill-grade "$folder" --out "$run/grade" --profile rec709 --style natural --recommend

# 5. Validate the grade LUT
skill-validate validate "$folder/DJI_0001_D_trimmed.MP4"
```

---

### Problematic Clip: Diagnose and Fix

```sh
# Step 1: get a full picture of what's wrong
skill-clip-advisor "/footage/problem-clip.MOV" --out reports/advice --samples 12

# Step 2: generate a compensating LUT (optional)
skill-clip-advisor "/footage/problem-clip.MOV" --out reports/advice \
  --compensate --library ~/LUTs --look natural.cube

# Step 3: validate the result
skill-validate validate "/footage/problem-clip.MOV"
```

---

### Build and Optimise a LUT from Scratch

```sh
# 1. Design a base LUT
skill-lut-design --preset teal-orange --size 65 --out ~/LUTs/Original

# 2. Check it
skill-lut-analyze ~/LUTs/Original/teal-orange.cube --out reports/analyze
skill-color-validate ~/LUTs/Original/teal-orange.cube

# 3. Index the library
skill-lut-library --library ~/LUTs

# 4. Optimise for a specific clip
skill-adaptive-lut "/footage/clip.MP4" \
  --profile rec709 --library ~/LUTs --look teal-orange.cube \
  --out reports/adaptive

# 5. Validate the adapted LUT
python3 -m quality_engine validate-lut "/footage/clip.MP4" \
  --original-lut ~/LUTs/Original/teal-orange.cube \
  --adaptive-lut reports/adaptive/grade.cube
```

---

### Match a Multi-Clip Project to One Anchor

```sh
# 1. Grade the anchor clip manually and confirm you like it
skill-grade "$anchor" --out reports/anchor --profile rec709 --style natural --recommend --preview

# 2. Match all other clips to the anchor
skill-shot-match "$folder" --profile rec709 \
  --library ~/LUTs --look natural.cube \
  --reference "$anchor" --out reports/matched

# 3. Validate a sample clip
skill-validate validate "$folder/DJI_0002_D.MP4"
```

---

## Benchmarks

### Encoding Benchmark

Tests 7 encoding scenarios (SD, UHD, ramp variants) and reports FFmpeg throughput:

```sh
source .venv/bin/activate
python3 tests/benchmark_encoding.py
# Results written to reports/encoding-benchmark-<timestamp>/benchmark.json
```

**What it measures:** Encoding time (s), output size (MB), PSNR. Useful for comparing hardware performance before running large batch jobs.

---

### Closed-Loop Optimisation Benchmark

Tests the adaptive LUT optimiser's accuracy and convergence speed on synthetic clips:

```sh
python3 -m unittest discover -s tests -p validator_checks.py -k ClosedLoopChecks
```

---

### AI Quality Benchmarks (optional)

Requires PyTorch ≥ 2.15 (conda-forge) + timm. Tests the CLIP-based VADB scoring head on synthetic frames:

```sh
# Using conda environment for PyTorch compatibility
conda run -n torch-test python3 tests/cinematic_worker_checks.py
```

Requires Apple Vision on macOS 15+ for the AI quality dimensions benchmark:

```sh
python3 -m quality_engine benchmark
```

---

### Run All Synthetic Tests

```sh
source .venv/bin/activate

# Main validator suite (58 tests, ~2 min)
python3 -m unittest discover -s tests -p validator_checks.py -v

# Clip advisor (18 tests, ~6 s)
python3 .agents/skills/clip-advisor/scripts/test_clip_advisor.py -v

# Color engine tasks
python3 -c "
import sys; sys.path.insert(0, '.')
from tests.color_checks import check
tasks = ['profile','lut','adaptive','validate','view','design','analyze','library','recommend']
[check(t) for t in tasks]
"
```

---

## Extending the Skills

Each skill lives under `.agents/skills/<name>/` and follows this layout:

```
.agents/skills/<name>/
├── SKILL.md          # agent instructions + usage examples
├── README.md         # human-facing guide (optional)
└── scripts/
    ├── run.py        # CLI entry point (argparse, exits 0/1)
    └── test_*.py     # synthetic tests via unittest (no real footage needed)
```

Steps to add a new skill:
1. Create the directory and add `SKILL.md` with a frontmatter `name:` and `description:` field.
2. Write `scripts/run.py` with argparse. Output JSON to stdout.
3. Write `scripts/test_<name>.py` using FFmpeg lavfi sources as fixtures so tests run without real footage.
4. Add a `skill-<name>` alias to `.venv/bin/activate` and to the `skills` echo block.
5. Add a row to the skill map table in `README.md` and `SKILLS.md`.
6. Run `./verify.sh` — it must stay green.

See [AGENTS.md](AGENTS.md) for the full contribution checklist.

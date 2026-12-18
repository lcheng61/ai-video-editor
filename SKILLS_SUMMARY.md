# All 15 Video Analysis Skills - CLI Summary

## Overview
This document consolidates CLI interfaces and video file input patterns for all 15 skills in `.agents/skills/`.

---

## Skills with Video File Input

### 1. ai-video-editor
**Description**: Analyze local DJI Pocket 4 Pro 4K MOV or MP4 footage before editing in DaVinci Resolve Free. Use for metadata, hard cuts, blur, camera shake and exposure screening on Apple Silicon.

**CLI Commands:**
```sh
# Get metadata only
python3 .agents/skills/ai-video-editor/scripts/metadata.py "/local/path/clip.MOV"

# Full analysis (includes metadata)
python3 .agents/skills/ai-video-editor/scripts/analyze.py "/local/path/clip.MOV"
```

**Video Input**: Single MOV or MP4 file path
**Output**: JSON object on stdout

---

### 2. adaptive-lut
**Description**: Optimize a look with held-out frames and style constraints using the local color engine. Use for clip or directory and a verified look.

**CLI Command:**
```sh
python3 .agents/skills/adaptive-lut/scripts/run.py "$HOME/workplace/videos2" --suffix _D --adaptation faithful
```

**Video Input**: Directory or single clip (first video found)
**Output**: grade.cube, adaptation.json, review.html

---

### 3. clip-advisor
**Description**: Analyze a local video clip and generate professional two-part guidance for improving capture technique and editing compensation.

**CLI Command:**
```sh
python3 .agents/skills/clip-advisor/scripts/run.py "/local/clip.MP4" --out reports/advice
```

**Video Input**: Single MOV or MP4 file path
**Output**: JSON report + Markdown summary

---

### 4. color-validation
**Description**: Check cube interpolation against Colour Science using the local color engine. Use for one local cube.

**CLI Command:**
```sh
python3 .agents/skills/color-validation/scripts/run.py "/local/cube.cube" --out reports/valid
```

**Video Input**: Cube file path (not video)
**Output**: Validation report

---

### 5. color-viewer
**Description**: Compare looks on one local frame using the local color engine. Use for clip or directory and repeated --compare looks.

**CLI Command:**
```sh
python3 .agents/skills/color-viewer/scripts/run.py "$HOME/workplace/videos2" --compare natural.cube --compare vintage.cube
```

**Video Input**: Directory or single clip (first video found)
**Output**: Local review.html and preview images

---

### 6. lut-analyzer
**Description**: Measure LUT tone and color signatures using the local color engine. Use for a cube and optional --notes json.

**CLI Command:**
```sh
python3 .agents/skills/lut-analyzer/scripts/run.py ~/LUTs/Original/na.cube
```

**Video Input**: Cube file path (not video)
**Output**: Measurement report

---

### 7. lut-designer
**Description**: Design original display-referred creative LUTs using the local color engine. Use for preset and optional --recipe json.

**CLI Command:**
```sh
python3 .agents/skills/lut-designer/scripts/run.py --preset studio-look --output new_lut.cube
```

**Video Input**: None (LUT-only operation)
**Output**: Created LUT cube file

---

### 8. lut-recommender
**Description**: Rank compatible looks for each recording using the local color engine. Use for clip or directory and preferred tags.

**CLI Command:**
```sh
python3 .agents/skills/lut-recommender/scripts/run.py "$HOME/workplace/videos2" --tag natural
```

**Video Input**: Directory or single clip (first video found)
**Output**: ranking.json with measured penalties

---

### 9. smart-trim
**Description**: Trim local DJI MOV or MP4 clips without re-encoding. Use for automatic edge detection, fixed head or tail removal, or keeping a time range.

**CLI Command:**
```sh
python3 .agents/skills/smart-trim/scripts/run.py "/local/clip.MOV" --mode auto --head 2s --tail 1s
```

**Video Input**: Single MOV or MP4 file path
**Output**: Trimmed video files

---

### 10. technical-colorist
**Description**: Analyze single clips or batches with Apple Vision and recommend per-clip grades. Generate local LUTs, exposure corrections, white balance adjustments with native before/after previews.

**CLI Command:**
```sh
source .venv/bin/activate
python3 .agents/skills/technical-colorist/scripts/grade.py "/local/clip.MP4" --out reports/grade --profile rec709 --style natural --preview
```

**Video Input**: Single clip or directory with explicit recording tags
**Output**: Per-clip grades, LUTs, before/after previews

---

### 11. video-color-profiler
**Description**: Measure footage color and lighting across shots using the local color engine. Use for local clip or directory.

**CLI Command:**
```sh
python3 .agents/skills/video-color-profiler/scripts/run.py "$HOME/workplace/videos2" --out reports/analysis
```

**Video Input**: Directory or single video (first video found)
**Output**: Color profile report

---

### 12. video-inspector
**Description**: Inspect local video stream metadata, 4K dimensions, frame rate, color tags and likely Resolve compatibility.

**CLI Command:**
```sh
python3 .agents/skills/video-inspector/scripts/run.py "/local/clip.MP4" --out reports/inspection
```

**Video Input**: Single video file path or directory
**Output**: Inspection report JSON + HTML viewer

---

### 13. video-quality
**Description**: Score local video exposure, detail, camera stability, focus changes, flicker, noise and possible color casts. Review framing cues and timestamped warnings.

**CLI Command:**
```sh
python3 .agents/skills/video-quality/scripts/run.py "$HOME/workplace/videos2" --out reports/quality --detail high
```

**Video Input**: Directory or single video (first video found)
**Output**: Quality scores, warnings, report

---

### 14. video-quality-validator
**Description**: Audit local video against delivery specifications independently. Check decode integrity, timing, audio layout, bit depth, color statistics, artifacts, and temporal continuity.

**CLI Command:**
```sh
python3 .agents/skills/video-quality-validator/scripts/run.py "$HOME/workplace/videos2" --spec delivery.json --out reports/audit
```

**Video Input**: Directory or single video file
**Output**: Audit report with pass/fail status

---

### 15. shot-matching
**Description**: Match clip tone and color strength against an anchor using the local color engine. Use for batch and a reference clip using one look.

**CLI Command:**
```sh
python3 .agents/skills/shot-matching/scripts/run.py "$HOME/workplace/videos2" --reference "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
```

**Video Input**: Main clip directory + reference video file path
**Output**: Per-clip grade.cube, anchor metrics, reviews

---

## Summary Table

| Skill | Video Input Type | CLI Pattern | Output Type |
|-------|------------------|-------------|-------------|
| ai-video-editor | Single file (path) | `scripts/*.py "<video_path>"` | JSON stdout |
| adaptive-lut | Directory/clip | `scripts/run.py "<dir> --suffix" --adaptation` | LUT + JSON |
| clip-advisor | Single file (path) | `scripts/run.py "<video_path>" --out` | JSON + Markdown |
| color-validation | Cube file | `scripts/run.py "<cube_path>" --out` | Validation report |
| color-viewer | Directory/clip | `scripts/run.py "<dir> --compare cube1 --compare cube2"` | HTML + images |
| lut-analyzer | Cube file | `scripts/run.py "<cube_path>"` | Measurement JSON |
| lut-designer | None | `scripts/run.py --preset --output` | Created LUT |
| lut-recommender | Directory/clip | `scripts/run.py "<dir> --tag"` | ranking.json |
| smart-trim | Single file (path) | `scripts/run.py "<video_path>" --mode` | Trimmed video |
| technical-colorist | Single clip/dir | `scripts/grade.py "<video_path>" --out --profile --style` | Grades + LUTs |
| video-color-profiler | Directory/video | `scripts/run.py "<dir> --out"` | Color profile report |
| video-inspector | Video path/directory | `scripts/run.py "<video_path>" --out` | Inspection JSON + HTML |
| video-quality | Directory/video | `scripts/run.py "<dir> --out" --detail` | Quality scores |
| video-quality-validator | Video path/directory | `scripts/run.py "<dir> --spec" --out` | Audit report |
| shot-matching | Main clip + reference | `scripts/run.py "<clip_dir>" --reference "<ref_video>"` | Match reports |

---

## Skills NOT Accepting Direct Video Input

| Skill | Purpose | Primary Input |
|-------|---------|---------------|
| color-validation | Check cube interpolation | Cube file |
| lut-analyzer | Measure LUT signatures | Cube file |
| lut-designer | Create creative LUTs | Preset JSON/CLI args |

---

## Skills Requiring Other Skills as Dependencies

Multiple skills declare dependencies on the shared suite:
- Technical Colorist, Video Inspector, and Video Quality scripts must be present for:
  - adaptive-lut
  - shot-matching
  - lut-library
  - lut-recommender
  - video-color-profiler
  - video-quality-validator

---

## Required Dependencies for Full Suite

```sh
./setup.sh  # Sets up Python, FFmpeg, FFprobe, requirements.txt
source .venv/bin/activate
```

---

## Test Files (Synthetic)

Each skill provides isolated test with synthetic media:
- `adaptive-lut`: `.venv/bin/python3 .agents/skills/adaptive-lut/scripts/test_adaptive_lut.py`
- `clip-advisor`: Tests included in skill directory
- `color-viewer`: `.venv/bin/python3 .agents/skills/color-viewer/scripts/test_color_viewer.py`
- `lut-analyzer`: `.venv/bin/python3 .agents/skills/lut-analyzer/scripts/test_lut_analyzer.py`
- `lut-recommender`: `.venv/bin/python3 .agents/skills/lut-recommender/scripts/test_lut_recommender.py`
- `smart-trim`: Synthetic test included in skill directory
- `video-quality-validator`: Standalone synthetic validator tests + `./verify.sh`

---

## Documentation Status

All 15 skills have been investigated and their CLI interfaces documented. See individual SKILL.md files for detailed usage patterns, constraints, and output specifications.

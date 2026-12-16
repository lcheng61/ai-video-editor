---
name: clip-advisor
description: "Analyse a local video clip and generate professional two-part guidance: (1) how to improve capture technique for the next shoot, and (2) how to compensate the current clip using editing techniques and an adaptive LUT. Includes cinematographic scene analysis — lighting direction, subject placement, posture and expression tips — using cv2.FaceDetectorYN."
---

# Clip Advisor

Analyses one local MOV or MP4 and produces a structured JSON report plus a Markdown summary.

**Part 1 — Technical signals:** exposure, noise, banding, shake, focus.  
**Part 2 — Scene & People:** lighting quality and direction, subject placement (rule of thirds, headroom), face/posture signals, expression guidance, professional checklist.

Each finding gives:
- A concrete **capture lesson** for the next shoot (with camera settings)
- A **DaVinci Resolve step-by-step editing fix** for this clip (with recovery assessment)

**Who benefits:**
- **Educators and vloggers** shooting solo: immediate feedback on what to fix on set vs in post
- **DJI drone pilots**: DJI-specific camera settings in every capture lesson
- **Colorists**: know what's recoverable before opening Resolve
- **Filmmakers**: artistic intent exceptions mean the tool won't flag deliberate Rembrandt lighting or golden-hour warmth as errors

Run from the checkout root with the activated virtual environment:

```sh
source .venv/bin/activate
python3 .agents/skills/clip-advisor/scripts/run.py "/local/clip.MP4" --out reports/advice
```

Add `--compensate --library ~/LUTs --look natural.cube` to also generate a compensating adaptive LUT.  
Add `--no-scene` to skip face detection (faster for clips with no people).

Outputs `advice.json` and `advice.md` in the report folder.  
Optionally outputs `lut/grade.cube` when `--compensate` is passed.

## Quick examples

**Outdoor educator, subject backlit by sky:**
```sh
skill-clip-advisor lesson_03.MOV --out reports/lesson_03 --samples 10
# → [HIGH] Backlit Subject: face 53% of frame brightness
#   Capture: lock AE on face, EV +1.5
#   Edit: HDR wheels Shadow +25, Power Window on face, NR after
```

**Indoor vlog, ring light at camera axis (flat, no catch lights):**
```sh
skill-clip-advisor vlog_ep7.MOV --out reports/vlog_ep7
# → [MED] No Catch Lights + [LOW] Flat Lighting
#   Capture: move light 30° to side (loop position) + add reflector opposite
#   Edit: S-curve contrast + vignette (full recovery)
```

**Dramatic interview, deliberate Rembrandt lighting (3.6:1):**
```sh
skill-clip-advisor interview.MOV --out reports/interview
# → No lighting warnings — 3.6:1 is correctly identified as professional range
# → [LOW] Busy Background (actual problem found)
#   Edit: Magic Mask BG blur in Resolve Studio
```

**Golden-hour drone footage (warm cast is intentional):**
```sh
skill-clip-advisor sunset_drone.MOV --out reports/sunset --no-scene
# → [MED] Colour Cast — but guidance explicitly notes this may be intentional
#   Edit: "bypass WB correction; grade the cast as part of the creative look"
```

## Technical Signals

| Signal | Capture lesson | Editing fix |
|--------|---------------|-------------|
| Highlight clipping | ND filter, EV reduction | Tone curve / adaptive LUT `white` |
| Shadow crush | Expose right, Log profile | Shadow lift / adaptive LUT `black` |
| Colour cast | Grey-card white balance | WB correction / adaptive LUT `blue` |
| Low sharpness | Focus peaking, 180° shutter rule | Sharpen node (minor); optical defocus unrecoverable |
| High noise | Native ISO, ND over ISO | Spatial NR, Neat Video |
| Banding | 10-bit recording | NR + grain overlay; unrecoverable from 8-bit |
| Blocking | Higher bitrate, H.265 | Spatial NR, intermediate codec export |
| Flat contrast | In-camera contrast or intentional Log | Adaptive LUT `mid` |
| Camera shake | Gimbal / OIS, shutter rule | Resolve Stabilisation |

## Scene & People Signals

Face detection uses `cv2.FaceDetectorYN` (YuNet, 231 KB model downloaded once to `.cache/models/`).

### New signals (December 2026 update)

| Signal | How it's measured | What it tells you |
|--------|------------------|-------------------|
| `face_luma_cv` | Coefficient of variation (std/mean) of luma within face bbox | Hard vs soft light: high = dramatic hard key; low = soft/diffused |
| Lighting ratio (improved) | **Median** of left/right face halves (was mean) | Robust to specular highlights on one cheek skewing the ratio |
| Overhead ratio (improved) | **Median** of top/bottom face thirds (was mean) | Robust to forehead reflections inflating the top-third reading |

### Artistic intent exceptions

The skill distinguishes between **technical problems** and **intentional creative choices**:

| What looks like a problem | May actually be intentional | Do not auto-correct if… |
|---|---|---|
| Dark face / backlit | Silhouette, golden-hour portrait | Background is bright by design; shadow is the aesthetic |
| Colour cast (warm/cool) | Golden hour, neon street, candlelight | The warmth is part of the mood |
| Crushed shadows | Low-key, night scene, horror | "A night street should not necessarily be brightened" |
| Centred composition | Formal portrait, symmetrical architecture | Subject placement is deliberate |
| High side ratio (3:1–4:1) | Rembrandt / loop lighting | Professional portrait pattern — not a problem |

### Lighting ratio thresholds (updated)

Previous versions flagged any ratio > 3:1 as harsh side lighting, incorrectly catching professional Rembrandt (3:1–4:1) and loop (2:1–3:1) lighting. Updated thresholds:

| Ratio | Classification | Skill behaviour |
|---|---|---|
| 1:1 – 1.4:1 | Flat / directionless | Flagged (`flat_lighting`) |
| 2:1 – 4:1 | Loop / Rembrandt — professional | **Not flagged** |
| 4:1 – 5:1 | Dramatic / cinematic | **Not flagged** |
| > 5:1 | Extreme / theatrical | Flagged (`harsh_side_lighting`) |

### Scene detection rules

| Rule | Trigger | Capture lesson | Editing fix |
|------|---------|---------------|-------------|
| Backlit subject | face < 75% of frame brightness | Add fill or reposition; silhouettes are exceptions | HDR wheels + Power Window on face |
| Overhead lighting | top-third > 1.45× bottom-third | Lower key to eye level (45°); add under-fill | Eye-shadow Power Window lift |
| Harsh side lighting | ratio > 5:1 or < 1:5 (extreme only) | Add fill; Rembrandt (3:1–4:1) is intentional | Power Window + Shadow lift + NR |
| Flat lighting | 0.71 < ratio < 1.4 | Add directional key at 30–45°; 3-point setup | S-curve + vignette |
| No catch lights | No bright spot >0.9 in eye regions | Light at face/camera level | Neural Engine face relight (Studio) |
| No rim separation | rim separation < 0.07 | Add rim light behind subject at 45° | Vignette + BG darkening |
| Poor rule of thirds | Face centre within 15% of frame centre | Eyes on upper-third grid line; symmetry is an exception | Reframe in Resolve Inspector |
| Excessive headroom | > 33% above head | Tilt camera down | Inspector → zoom + position shift |
| Insufficient headroom | < 5% above head | Tilt camera up | 4K → 1080p reframe only |
| Subject too small | face < 2.5% of frame area | Move closer; physical not digital zoom | Inspector zoom (quality loss) |
| Head tilt | > 12° from horizontal | Level camera; direct subject chin parallel | Inspector rotation + crop |
| Busy background | BG edge energy > 2.5× face | Wider aperture; subject further from BG | Magic Mask BG blur |

**Professional checklist** (always shown — 6 items):
- Shoulder position: 30–45° body angle to camera, lean slightly forward
- Chin projection: chin forward and down, camera at eye level
- Natural expression: breathe-and-relax before rolling; capture candid moments
- Eye engagement: look into the lens, not the monitor; tape dot beside lens
- Ambient light direction: work with existing light before adding artificial sources
- **Named lighting patterns:** Loop (30–45°, 2:1–3:1), Rembrandt (45°+, 3:1–4:1), Butterfly/clamshell (above-axis, glamour), Split (90°, >5:1 dramatic)

Run `python3 .agents/skills/clip-advisor/scripts/test_clip_advisor.py` for synthetic checks (41 tests, including `test_rembrandt_ratio_not_flagged`).

> Note: guidance rules live in `scripts/ca_rules.py` and `scripts/scene_rules.py`
> (named to avoid import collision with the technical-colorist skill's `advisor.py`).

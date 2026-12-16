---
name: clip-advisor
description: Analyse a local video clip and generate professional two-part guidance: (1) how to improve capture technique for the next shoot, and (2) how to compensate the current clip using editing techniques and an adaptive LUT. Includes cinematographic scene analysis — lighting direction, subject placement, posture and expression tips — using cv2.FaceDetectorYN.
---

# Clip Advisor

Analyses one local MOV or MP4 and produces a structured JSON report plus a Markdown summary.

**Part 1 — Technical signals:** exposure, noise, banding, shake, focus.  
**Part 2 — Scene & People:** lighting quality and direction, subject placement (rule of thirds, headroom), face/posture signals, expression guidance, professional checklist.

Each finding gives:
- A concrete **capture lesson** for the next shoot (with camera settings)
- A **DaVinci Resolve step-by-step editing fix** for this clip (with recovery assessment)

Run from the checkout root with the activated virtual environment:

```sh
source .venv/bin/activate
python3 .agents/skills/clip-advisor/scripts/run.py "/local/clip.MP4" --out reports/advice
```

Add `--compensate --library ~/LUTs --look natural.cube` to also generate a compensating adaptive LUT.  
Add `--no-scene` to skip face detection (faster for clips with no people).

Outputs `advice.json` and `advice.md` in the report folder.  
Optionally outputs `lut/grade.cube` when `--compensate` is passed.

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

| Signal | Capture lesson | Editing fix |
|--------|---------------|-------------|
| Backlit subject | Move away from bright background; add fill light | HDR wheels + Power Window on face |
| Overhead lighting | Lower key to eye level (45°); add under-fill | Eye-shadow Power Window lift |
| Harsh side lighting | Reflector on shadow side; target 2:1–4:1 ratio | Power Window + Shadow lift + NR |
| Flat lighting | Directional key light at 30–45°; 3-point setup | S-curve + vignette |
| No catch lights | Light at face/camera level | Neural Engine face relight (Studio) |
| No rim separation | Add rim light behind subject at 45° | Vignette + BG darkening |
| Poor rule of thirds | Eyes on upper-third horizontal grid line | Reframe in Resolve Inspector |
| Excessive headroom | Tilt camera down; subject sinks in frame | Inspector → zoom + position shift |
| Insufficient headroom | Tilt camera up; head cut off | 4K → 1080p reframe only |
| Subject too small | Move camera closer; physical not digital zoom | Inspector zoom (quality loss) |
| Head tilt | Level camera; direct subject chin parallel | Inspector rotation + crop |
| Busy background | Wider aperture; subject further from BG | Magic Mask BG blur |

**Professional checklist** (always shown, non-signal):
- Shoulder position: 30–45° body angle to camera, lean slightly forward
- Chin projection: chin forward and down, camera at eye level
- Natural expression: breathe-and-relax before rolling; capture candid moments
- Eye engagement: look into the lens, not the monitor; tape dot beside lens
- Ambient light direction: work with existing light before adding artificial sources

Run `python3 .agents/skills/clip-advisor/scripts/test_clip_advisor.py` for synthetic checks (38 tests).

> Note: guidance rules live in `scripts/ca_rules.py` and `scripts/scene_rules.py`
> (named to avoid import collision with the technical-colorist skill's `advisor.py`).

"""Signal-to-guidance rules for clip-advisor.

Each rule maps a measured signal to two outputs:
  capture_lesson  — what to do differently at the next shoot
  editing_fix     — what can still be done in post on this clip
"""

THRESHOLDS = {
    "near_white":      0.04,   # fraction of pixels near white clip
    "near_black":      0.06,   # fraction of pixels crushed to black
    "neutral_dev":     0.035,  # neutral-axis colour cast magnitude
    "tonal_range_low": 0.35,   # flat / compressed image
    "sharpness_low":   0.15,   # Laplacian-normalised sharpness
    "noise_high":      8.0,    # spatial noise residual
    "banding":         0.018,  # staircase score from spatial.py
    "blocking":        1.5,    # DCT-block-edge score from spatial.py
    "shake_moderate":  2.0,    # mean inter-frame displacement in pixels
    "shake_severe":    5.0,
}

RULES = [
    {
        "id": "highlight_clipping",
        "condition": lambda s: s.get("near_white", 0) > THRESHOLDS["near_white"],
        "severity": lambda s: "high" if s.get("near_white", 0) > 0.10 else "medium",
        "measured": lambda s: f"{s['near_white'] * 100:.1f}% of pixels near white clip",
        "capture_lesson": {
            "summary": "Overexposed highlights",
            "action": (
                "Add a 2–4 stop ND filter or dial EV down –1 to –2 stops. "
                "Enable zebras at 90% on the camera display to monitor highlights in real time."
            ),
            "camera_setting": (
                "DJI: ND8 for bright overcast, ND16–ND64 in direct sunlight. "
                "EV compensation wheel: –1 to –2. Lock AE before rolling."
            ),
        },
        "editing_fix": {
            "recovery": "partial — clipped detail is unrecoverable",
            "technique": (
                "Compress highlights on the tone curve. "
                "Adaptive LUT 'white' parameter pulls the highlight range back in."
            ),
            "lut_param": "white",
            "resolve_steps": [
                "Color page → Log Wheels → Highlight wheel down (–15 to –25)",
                "Or: Curves → Custom → drag top-right anchor down to ~0.85",
                "HDR wheels: bring Specular down first if specular clips are isolated",
            ],
            "limitation": (
                "Fully clipped (pure white) pixels have no recoverable detail. "
                "Only partially clipped channels can be pulled back."
            ),
        },
    },
    {
        "id": "shadow_crush",
        "condition": lambda s: s.get("near_black", 0) > THRESHOLDS["near_black"],
        "severity": lambda s: "high" if s.get("near_black", 0) > 0.15 else "medium",
        "measured": lambda s: f"{s['near_black'] * 100:.1f}% of pixels crushed to black",
        "capture_lesson": {
            "summary": "Underexposed shadows",
            "action": (
                "Expose to the right: raise EV +0.5 to +1 until the shadow histogram "
                "moves away from the left wall. If shooting Log, confirm the Log profile "
                "is active — a correctly exposed Log file looks deliberately washed out. "
                "Exception: intentional low-key, silhouette, and night scenes deliberately "
                "place subjects in shadow — crushed blacks are part of the aesthetic. "
                "A night street scene or candlelit portrait should not be brightened to satisfy exposure targets."
            ),
            "camera_setting": (
                "DJI: EV +0.7, or switch to D-Log M for 12-stop latitude. "
                "Check histogram live: shadows should sit above the left edge. "
                "For intentional low-key: expose for the highlights and let shadows fall."
            ),
        },
        "editing_fix": {
            "recovery": "partial — 8-bit shadow lift causes banding",
            "technique": (
                "Lift shadows on the tone curve. "
                "Adaptive LUT 'black' parameter raises the shadow floor."
            ),
            "lut_param": "black",
            "resolve_steps": [
                "Color page → Log Wheels → Shadow wheel up (+10 to +20)",
                "Or: Lift/Gamma/Gain → move Lift up slightly",
                "If banding appears after lift: Noise Reduction → Spatial NR Luma 10",
            ],
            "limitation": (
                "Shadow lift in 8-bit often introduces visible banding. "
                "Reshoot in 10-bit if banding appears after correction."
            ),
        },
    },
    {
        "id": "color_cast",
        "condition": lambda s: (s.get("neutral_deviation") or 0) > THRESHOLDS["neutral_dev"],
        "severity": lambda s: "medium",
        "measured": lambda s: f"Neutral-axis deviation {s.get('neutral_deviation', 0):.3f} (threshold {THRESHOLDS['neutral_dev']})",
        "capture_lesson": {
            "summary": "White balance off at capture",
            "action": (
                "Use a grey card or white card to set a custom white balance before every setup. "
                "Avoid mixing daylight and tungsten sources in the same frame. "
                "Exception: a warm colour cast may be intentional — golden-hour warmth, "
                "neon-lit street scenes, candle ambience, and creative warm/cool grades "
                "should not be neutralised automatically. Evaluate the scene and mood first."
            ),
            "camera_setting": (
                "DJI: Manual WB → point at grey card → press Set. "
                "Or shoot Log and correct consistently in post if lighting is uniform. "
                "For intentional warm/cool looks: shoot in auto WB and lock the cast in grade."
            ),
        },
        "editing_fix": {
            "recovery": "full for unintentional uniform casts; skip for intentional creative casts",
            "technique": (
                "Adaptive LUT applies a white-balance pre-correction via the neutral-deviation "
                "offset before optimising the look, so colour cast and grade are handled together. "
                "If the cast is intentional (golden hour, creative warm look), "
                "reduce the LUT's WB correction weight or bypass the colour-cast node."
            ),
            "lut_param": "blue",
            "resolve_steps": [
                "Color page → Color Wheels → Temperature/Tint sliders",
                "Or: Primaries → lift the offset wheel toward the complementary colour",
                "Mixed-lighting scenes: use a Power Window + qualifier to correct zones separately",
                "Intentional cast: bypass WB correction; grade the cast as part of the creative look",
            ],
            "limitation": (
                "Mixed-lighting colour casts (e.g. warm window + cool overhead) "
                "cannot be fully corrected with a single global WB adjustment."
            ),
        },
    },
    {
        "id": "low_sharpness",
        "condition": lambda s: (s.get("sharpness") or 1) < THRESHOLDS["sharpness_low"],
        "severity": lambda s: "high" if (s.get("sharpness") or 1) < 0.08 else "medium",
        "measured": lambda s: f"Mean sharpness {s.get('sharpness', 0):.3f} (threshold {THRESHOLDS['sharpness_low']})",
        "capture_lesson": {
            "summary": "Soft focus or motion blur",
            "action": (
                "Use focus peaking and zoom-in confirmation (DJI: 2× tap to check) before rolling. "
                "Apply the 180° shutter rule: shutter = 2× frame rate "
                "(1/50s for 25 fps, 1/60s for 30 fps). Use an ND filter to hold exposure at faster shutter."
            ),
            "camera_setting": (
                "DJI: Enable focus peaking (colour highlight on edges). Manual focus lock. "
                "Minimum shutter: 1/(2 × fps). Add ND4 to maintain correct exposure."
            ),
        },
        "editing_fix": {
            "recovery": "minor improvement only — optical defocus unrecoverable",
            "technique": (
                "Resolve Sharpen or DaVinci Neural Engine sharpening for slight detail recovery. "
                "Out-of-focus shots cannot be fixed in post."
            ),
            "lut_param": None,
            "resolve_steps": [
                "Color page → Blur/Sharpen → Sharpen Amount 0.3, Radius 0.4",
                "Effects → Sharpen (DaVinci Neural Engine) for AI-assisted sharpening",
                "Magic Mask + localised sharpen on subject only to avoid sharpening noise in BG",
            ],
            "limitation": (
                "Optical defocus is a data loss at capture. "
                "Only subtly soft shots see meaningful improvement."
            ),
        },
    },
    {
        "id": "high_noise",
        "condition": lambda s: s.get("noise", 0) > THRESHOLDS["noise_high"],
        "severity": lambda s: "high" if s.get("noise", 0) > 15.0 else "medium",
        "measured": lambda s: f"Noise level {s.get('noise', 0):.1f} (threshold {THRESHOLDS['noise_high']})",
        "capture_lesson": {
            "summary": "High ISO noise",
            "action": (
                "Shoot at native ISO (100 or 400 on most DJI sensors). "
                "Use ND filters to maintain exposure rather than raising ISO. "
                "Prioritise ISO 100 outdoors; avoid ISO 800+ in any conditions."
            ),
            "camera_setting": (
                "DJI: ISO 100 outdoors, ISO 400 for interiors with added light. "
                "Add ND4–ND8 to drop from ISO 800 back to ISO 100 at correct shutter."
            ),
        },
        "editing_fix": {
            "recovery": "significant improvement possible",
            "technique": "Resolve Spatial Noise Reduction. Neat Video plugin for best results.",
            "lut_param": None,
            "resolve_steps": [
                "Color page → Noise Reduction → Spatial NR: Luma 20, Chroma 30",
                "Advanced: Neat Video plugin — analyse a sky or uniform BG patch for the noise profile",
                "Balance NR against sharpness: use a parallel node with NR, mix with Mixer node",
            ],
            "limitation": (
                "Chroma noise reduces cleanly; luma grain reduction softens fine detail. "
                "Balance NR carefully against subject sharpness."
            ),
        },
    },
    {
        "id": "banding",
        "condition": lambda s: s.get("banding", 0) > THRESHOLDS["banding"],
        "severity": lambda s: "high",
        "measured": lambda s: f"Banding score {s.get('banding', 0):.4f} (threshold {THRESHOLDS['banding']})",
        "capture_lesson": {
            "summary": "Visible banding in gradients",
            "action": (
                "Switch to 10-bit recording. 8-bit banding in smooth gradients "
                "(sky, skin, out-of-focus backgrounds) cannot be recovered in grade."
            ),
            "camera_setting": (
                "DJI: Video format → H.265 10-bit. "
                "If your model is 8-bit only, avoid heavy grading on banding-prone scenes "
                "and reduce colour corrections to minimise quantisation steps."
            ),
        },
        "editing_fix": {
            "recovery": "minimal — reshoot in 10-bit for clean gradients",
            "technique": "Light noise reduction can soften bands. Subtle grain overlay can mask them.",
            "lut_param": None,
            "resolve_steps": [
                "Color page → Noise Reduction → Spatial NR Luma 10–15",
                "Effects → Film Grain (subtle 5–10%) to mask quantisation steps",
                "Export in ProRes or DNxHR — never re-compress a banded clip to H.264",
            ],
            "limitation": (
                "Banding from 8-bit quantisation is a data loss at capture. "
                "Grade-side fixes are cosmetic softening, not recovery."
            ),
        },
    },
    {
        "id": "blocking",
        "condition": lambda s: s.get("blocking", 0) > THRESHOLDS["blocking"],
        "severity": lambda s: "medium",
        "measured": lambda s: f"Blocking artefacts score {s.get('blocking', 0):.2f} (threshold {THRESHOLDS['blocking']})",
        "capture_lesson": {
            "summary": "Compression blocking artefacts",
            "action": (
                "Increase the recording bitrate or switch to All-I (intra-frame) encoding. "
                "Use H.265 over H.264 at the same bitrate for better quality."
            ),
            "camera_setting": (
                "DJI: Use the highest available bitrate (200 Mbps+ where supported). "
                "Prefer H.265 or ProRes if your model supports it. "
                "Avoid recording to slow SD cards that force bitrate throttling."
            ),
        },
        "editing_fix": {
            "recovery": "partial",
            "technique": "Light spatial NR reduces block-edge ringing. Avoid further compression in export.",
            "lut_param": None,
            "resolve_steps": [
                "Color page → Noise Reduction → Spatial NR Luma 5–10, low Radius",
                "Export: ProRes 422 or DNxHR as a grade intermediate — never re-compress with H.264",
            ],
            "limitation": (
                "Severe blocking from heavy compression is a data loss. "
                "Intermediate codec export preserves quality for further grading."
            ),
        },
    },
    {
        "id": "flat_contrast",
        "condition": lambda s: (
            s.get("tonal_range", 1) < THRESHOLDS["tonal_range_low"]
            and s.get("near_white", 0) < 0.02
            and s.get("near_black", 0) < 0.02
        ),
        "severity": lambda s: "low",
        "measured": lambda s: f"Tonal range {s.get('tonal_range', 0):.2f} — flat or low contrast",
        "capture_lesson": {
            "summary": "Low contrast / flat image",
            "action": (
                "If shooting Rec.709: add +1 contrast in the camera picture profile. "
                "If shooting Log: this is correct and intentional — Log is designed to look flat. "
                "Grade adds contrast in post."
            ),
            "camera_setting": (
                "DJI Rec.709: Picture style → Contrast +1 to +2. "
                "D-Log M: no change needed — flat output is correct."
            ),
        },
        "editing_fix": {
            "recovery": "full",
            "technique": (
                "Adaptive LUT 'mid' and contrast parameters add tonal depth without clipping. "
                "The look preset handles most of this automatically."
            ),
            "lut_param": "mid",
            "resolve_steps": [
                "Color page → Log Wheels → S-curve across Shadow/Mid/Highlight wheels",
                "Or: Curves → Custom → classic S-curve (pull shadows down, push highlights up)",
                "Contrast node: Contrast 1.1–1.2, Pivot 0.45",
            ],
            "limitation": "None — flat images grade well. For Log footage this is the intended starting point.",
        },
    },
    {
        "id": "camera_shake",
        "condition": lambda s: s.get("shake", 0) > THRESHOLDS["shake_moderate"],
        "severity": lambda s: "high" if s.get("shake", 0) > THRESHOLDS["shake_severe"] else "medium",
        "measured": lambda s: f"Mean inter-frame displacement {s.get('shake', 0):.1f}px (threshold {THRESHOLDS['shake_moderate']}px)",
        "capture_lesson": {
            "summary": "Camera shake / unstabilised handheld",
            "action": (
                "Use a gimbal (DJI RS series) or enable in-body OIS. "
                "For handheld: tuck elbows in, hold breath on key moments, "
                "and use a minimum shutter speed of 1/(4 × fps) for the motion feel. "
                "Move intentionally — erratic micro-movements read as instability, not energy."
            ),
            "camera_setting": (
                "DJI: Enable EIS (Electronic Image Stabilisation) in-camera. "
                "Gimbal: ActiveTrack + stabilisation mode for moving subjects."
            ),
        },
        "editing_fix": {
            "recovery": "significant improvement with ~8% crop penalty",
            "technique": "Resolve Stabilisation analyses motion vectors and warps the frame to remove shake.",
            "lut_param": None,
            "resolve_steps": [
                "Inspector panel → Stabilisation → Smooth, strength 0.5–0.8",
                "If gyro data is available (DJI .LRF companion): use Gyro Stabilisation for best results",
                "Zoom crop to remove black borders: set Zoom to match the stabilisation crop (~1.08–1.12×)",
            ],
            "limitation": (
                "Severe shake leaves warping artefacts at the edges. "
                "Stabilisation cannot recover frames where the subject left the frame entirely."
            ),
        },
    },
]


def assess(signals):
    """Apply guidance rules to signal dict. Returns findings ordered high → low severity."""
    order = {"high": 0, "medium": 1, "low": 2}
    findings = []
    for rule in RULES:
        try:
            triggered = rule["condition"](signals)
        except (KeyError, TypeError):
            continue
        if not triggered:
            continue
        sev = rule["severity"](signals)
        findings.append({
            "id": rule["id"],
            "severity": sev,
            "measured": rule["measured"](signals),
            "capture_lesson": rule["capture_lesson"],
            "editing_fix": rule["editing_fix"],
        })
    findings.sort(key=lambda f: order.get(f["severity"], 9))
    return findings


def lut_params(findings):
    """Return adaptive LUT parameter names suggested by active findings."""
    seen, params = set(), []
    for f in findings:
        p = f["editing_fix"].get("lut_param")
        if p and p not in seen:
            seen.add(p)
            params.append(p)
    return params


def summaries(findings):
    """Return (capture_summary, editing_summary) plain-text strings."""
    capture_issues = [
        f["capture_lesson"]["summary"]
        for f in findings
        if f["severity"] in ("high", "medium")
    ]
    recoverable = [
        f["id"].replace("_", " ")
        for f in findings
        if "unrecoverable" not in f["editing_fix"]["recovery"]
        and "reshoot" not in f["editing_fix"]["recovery"]
    ]
    capture_summary = (
        f"{len(capture_issues)} issue(s) to address next shoot: "
        + ", ".join(capture_issues)
        if capture_issues
        else "No major capture issues detected."
    )
    editing_summary = (
        "Editing can address: " + ", ".join(recoverable)
        if recoverable
        else "No significant editing corrections needed."
    )
    return capture_summary, editing_summary

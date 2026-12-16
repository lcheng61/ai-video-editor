"""Cinematographic scene rules: lighting, composition, posture, expression.

Each rule maps measured scene signals to two outputs:
  capture_lesson  — what to do differently at the next shoot
  editing_fix     — what can still be done in post on this clip
"""

THRESHOLDS = {
    # Lighting
    "backlit_ratio":        0.75,   # face/frame brightness ratio below this → backlit
    "overhead_ratio":       1.45,   # top/bottom face brightness above this → overhead
    # Harsh side-lighting: flag ratios beyond 5:1 (cinematic/dramatic) or beyond 6:1 (theatrical).
    # Rembrandt (3:1–4:1) and loop lighting (2:1–3:1) are intentional professional patterns
    # and must NOT be flagged. Only ratios that exceed what any intentional pattern would use
    # (>5:1 extreme, or <1:5 from the other side) indicate a problem. — ref: cinematography doc §4
    "side_harsh_high":      5.0,    # lighting_ratio above this → extreme; 3:1–4:1 is Rembrandt/loop
    "side_harsh_low":       0.20,   # lighting_ratio below this → extreme from other side (1:5)
    "flat_ratio_hi":        1.4,    # lighting_ratio range for flat/no-direction lighting
    "flat_ratio_lo":        0.71,
    "rim_low":              0.07,   # rim_separation below → no subject separation
    # Composition
    "thirds_zone":          0.15,   # dead-band around 1/3 and 2/3 grid lines
    "headroom_max":         0.33,   # too much empty space above head
    "headroom_min":         0.05,   # head cut off at top
    "face_coverage_min":    0.025,  # subject too far away
    # Posture / framing
    "head_tilt_deg":        12.0,   # unintentional tilt threshold
    # Background
    "busy_bg":              2.5,    # background edge energy > N× subject → distracting
}


def _is_on_thirds(x, zone=THRESHOLDS["thirds_zone"]):
    for target in (1 / 3, 2 / 3):
        if abs(x - target) < zone:
            return True
    return False


SCENE_RULES = [
    # ------------------------------------------------------------------
    # Lighting
    # ------------------------------------------------------------------
    {
        "id": "backlit_subject",
        "category": "lighting",
        "condition": lambda s: (
            s.get("face_brightness") is not None
            and s.get("frame_brightness") is not None
            and s.get("frame_brightness", 0) > 0.01
            and s["face_brightness"] / s["frame_brightness"] < THRESHOLDS["backlit_ratio"]
        ),
        "severity": lambda s: (
            "high" if s["face_brightness"] / s["frame_brightness"] < 0.5 else "medium"
        ),
        "measured": lambda s: (
            f"Face is {s['face_brightness']:.2f} vs frame mean {s['frame_brightness']:.2f} "
            f"({s['face_brightness'] / s['frame_brightness']:.0%} of frame brightness)"
        ),
        "capture_lesson": {
            "summary": "Subject is backlit — face in shadow",
            "action": (
                "Move the subject away from the window or bright background, "
                "OR reposition the camera so the light falls on the face from the front or 45°. "
                "If backlight is intentional for mood, add a fill light or reflector facing the subject. "
                "Exception: a deliberate silhouette (e.g. golden-hour landscape, dramatic portrait) "
                "is a creative choice — do not add fill if the shadow is the intended aesthetic."
            ),
            "camera_setting": (
                "DJI: Lock AE on the subject's face (tap face on screen) to expose correctly, "
                "then add EV +1 to +1.7 to lift the face. "
                "Or switch to manual and set exposure for the face, accepting a blown-out background. "
                "For intentional backlit silhouette: expose for the background and let the subject go dark."
            ),
        },
        "editing_fix": {
            "recovery": "partial — severe backlight causes flat, noisy shadows on face",
            "technique": (
                "Lift face region shadows using a Power Window. "
                "HDR wheels: bring Shadows and Mids up while holding Highlights. "
                "Cannot recover detail in a fully silhouetted face. "
                "If the silhouette is intentional, preserve it and grade the background colour instead."
            ),
            "resolve_steps": [
                "Color page → HDR wheels → Shadow +20 to +35, keeping Highlight anchored",
                "Draw a Power Window around the face → apply Shadow/Lift boost only to that node",
                "Noise Reduction on the face node: lifted shadows will show grain",
                "If backlight creates a rim: use it aesthetically and grade the face separately",
                "Intentional silhouette: skip shadow lift; grade background warmth/saturation instead",
            ],
            "limitation": (
                "A fully silhouetted face has no recoverable detail. "
                "Only partially backlit faces improve meaningfully in grade."
            ),
        },
    },
    {
        "id": "overhead_lighting",
        "category": "lighting",
        "condition": lambda s: (
            s.get("overhead_ratio") is not None
            and s["overhead_ratio"] > THRESHOLDS["overhead_ratio"]
        ),
        "severity": lambda s: (
            "high" if s["overhead_ratio"] > 1.8 else "medium"
        ),
        "measured": lambda s: (
            f"Top of face is {s['overhead_ratio']:.1f}× brighter than bottom "
            "(raccoon-eye shadow pattern)"
        ),
        "capture_lesson": {
            "summary": "Overhead lighting — raccoon-eye shadows under eyes",
            "action": (
                "Lower the key light to eye level (45° above, in front of face). "
                "Add a fill or reflector below the face to bounce light back up into the shadows. "
                "The ideal key light position is at the subject's eye height or slightly above, "
                "aimed at a 45° downward angle — not from directly above."
            ),
            "camera_setting": (
                "Move the light source or the subject. For natural light: position subject "
                "near a window where light comes from the side, not overhead. "
                "Outdoors: shoot in shade or use a reflector to redirect overhead sun into the face."
            ),
        },
        "editing_fix": {
            "recovery": "minimal — eye socket shadows are structural",
            "technique": (
                "A Power Window oval on the eye-shadow areas + slight Luma Lift can soften the effect. "
                "AI-based face relight tools (DaVinci Neural Engine or After Effects) offer better results."
            ),
            "resolve_steps": [
                "Color page → draw oval Power Window under the eyes → Shadow/Lift +10",
                "Magic Mask (Studio) → face qualifier → Shadow lift to taste",
                "Soft-light blend mode layer with a gradient brighter at center can simulate fill",
            ],
            "limitation": (
                "Raccoon shadows are structural depth cues. "
                "Lifting them makes the face look flatter, not better lit. Reshoot is preferred."
            ),
        },
    },
    {
        "id": "harsh_side_lighting",
        "category": "lighting",
        "condition": lambda s: (
            s.get("lighting_ratio") is not None
            and (
                s["lighting_ratio"] > THRESHOLDS["side_harsh_high"]
                or s["lighting_ratio"] < THRESHOLDS["side_harsh_low"]
            )
        ),
        "severity": lambda s: (
            "high" if max(s["lighting_ratio"], 1 / s["lighting_ratio"]) > 8.0 else "medium"
        ),
        "measured": lambda s: (
            f"Key:fill lighting ratio {max(s['lighting_ratio'], 1/s['lighting_ratio']):.1f}:1 "
            f"(flag threshold: 5:1; Rembrandt/dramatic is 3:1–4:1)"
        ),
        "capture_lesson": {
            "summary": "Extreme side lighting — ratio exceeds cinematic dramatic range",
            "action": (
                "Professional lighting ratios by intent: "
                "2:1 flat/commercial, 3:1 loop/natural, 4:1 Rembrandt/cinematic, "
                "5:1+ theatrical/horror. "
                "If the ratio exceeds 5:1 unintentionally, add a reflector or fill light "
                "on the shadow side at 45° from the camera axis. "
                "Rembrandt lighting (a small triangle of light under the shadow-side eye) "
                "is a 3:1–4:1 intentional pattern — do not add fill if that look is the goal."
            ),
            "camera_setting": (
                "Use a 5-in-1 reflector (silver side for hard fill, white for soft fill) "
                "positioned opposite the key light at the same height as the face. "
                "Indoors: bounce a second light off a white ceiling or wall for soft fill."
            ),
        },
        "editing_fix": {
            "recovery": "partial — shadow detail limited in 8-bit footage",
            "technique": (
                "Power Window on the shadow half of the face + Shadow lift. "
                "Curves node: lift only the dark tones in the shadow window. "
                "Noise Reduction required after shadow lift on compressed footage. "
                "If Rembrandt triangle is intentional, do not correct — grade the lit side only."
            ),
            "resolve_steps": [
                "Draw a half-frame Power Window on the shadow side of face",
                "Color page → Lift/Gamma → lift shadows in that window +10 to +18",
                "Add Noise Reduction node after: Spatial NR Luma 15 to manage grain",
                "Balance: check that the lit side doesn't look unnatural against the corrected shadow",
                "Intentional Rembrandt: skip shadow lift; use a Curves node to refine the triangle highlight",
            ],
            "limitation": (
                "Deep shadows in 8-bit H.264 footage show heavy banding and noise when lifted. "
                "10-bit footage grades significantly better. Reshoot preferred for extreme ratios."
            ),
        },
    },
    {
        "id": "flat_lighting",
        "category": "lighting",
        "condition": lambda s: (
            s.get("lighting_ratio") is not None
            and THRESHOLDS["flat_ratio_lo"] < s["lighting_ratio"] < THRESHOLDS["flat_ratio_hi"]
            # Only flag if face is reasonably bright (not backlit)
            and (s.get("face_brightness") or 0) > 0.25
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Key:fill ratio ~1.1:1 — lighting is flat and directionless"
        ),
        "capture_lesson": {
            "summary": "Flat lighting — no key/fill separation, face looks 2D",
            "action": (
                "Introduce a directional key light at 30–45° to the side of the face. "
                "Classic 3-point setup: key light at 45° from camera, fill at 2–3 stops dimmer "
                "on the other side, rim/kicker light behind subject for separation. "
                "Even a slight turn of the subject toward the light creates dimension."
            ),
            "camera_setting": (
                "Move the subject or main light off the camera axis. "
                "For DJI with built-in light: supplement with a small LED panel at 45° from the side. "
                "Natural light: position subject facing a window at 45°, not head-on."
            ),
        },
        "editing_fix": {
            "recovery": "full — flat footage grades easily",
            "technique": (
                "Add an S-curve for contrast. The adaptive LUT 'mid' parameter adds tonal depth. "
                "A subtle vignette draws the eye to the subject and masks flatness."
            ),
            "resolve_steps": [
                "Color page → Curves → gentle S-curve (shadows down, highlights up)",
                "Effects → Vignette: oval, soft 0.6, strength –0.3 centered on face",
                "Contrast node: Contrast 1.1–1.15, Pivot 0.42",
            ],
            "limitation": (
                "Grade adds contrast across the whole image. "
                "It cannot add the depth and dimension that directional lighting creates in 3D space."
            ),
        },
    },
    {
        "id": "no_catch_lights",
        "category": "lighting",
        "condition": lambda s: (
            s.get("catch_light") is not None
            and s.get("face_brightness") is not None
            and s["face_brightness"] > 0.2  # face is reasonably visible
            and s["catch_light"] is False
        ),
        "severity": lambda s: "medium",
        "measured": lambda s: "No catch-light highlight detected in eye regions",
        "capture_lesson": {
            "summary": "No catch lights — eyes look flat and lifeless",
            "action": (
                "Position the key light at the same height as the subject's face or slightly above, "
                "aimed directly at the face. The tiny bright reflection in the iris/cornea "
                "(the 'catch light') gives eyes life and depth — it's the single most important "
                "lighting cue for professional portraits. "
                "A ring light or on-axis LED gives a circular catch light; "
                "a softbox gives a rectangular one — both are professional."
            ),
            "camera_setting": (
                "If using a DJI drone in still-video mode: position near a reflective surface. "
                "For interview/vlog: a small ring light or LED panel at camera level creates catch lights. "
                "Even a white reflector held at face height can create a subtle catch light."
            ),
        },
        "editing_fix": {
            "recovery": "minimal — cannot add catch lights in grade",
            "technique": (
                "AI-relight tools can synthesise catch lights in post "
                "(After Effects, Luminar Neo, DaVinci Neural Engine face relight). "
                "In standard grade, increasing overall eye-region brightness is not the same."
            ),
            "resolve_steps": [
                "DaVinci Neural Engine (Studio): Face Refinement → Eye Retouch can add subtle sparkle",
                "Otherwise: a tiny bright oval on the iris in Fusion (not a grade operation)",
            ],
            "limitation": (
                "Standard colour grading cannot add catch lights. "
                "Neural Engine face tools help subtly but require Studio license."
            ),
        },
    },
    {
        "id": "no_rim_separation",
        "category": "lighting",
        "condition": lambda s: (
            s.get("rim_separation") is not None
            and s.get("face_brightness") is not None
            and s["rim_separation"] < THRESHOLDS["rim_low"]
            and s["face_brightness"] > 0.2
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Subject-background contrast {s['rim_separation']:.3f} — subject blends into background"
        ),
        "capture_lesson": {
            "summary": "No rim light — subject merges with background",
            "action": (
                "Add a rim or kicker light 30–45° behind the subject, aimed back toward the camera. "
                "It creates a bright edge outline separating the subject from the background. "
                "It doesn't need to be a spotlight — a bounced light, window behind the subject, "
                "or even a practical lamp creates separation. "
                "Alternatively: position the subject against a significantly lighter or darker background."
            ),
            "camera_setting": (
                "Move subject further from the background. "
                "For exterior: use golden hour backlight as a natural rim. "
                "For studio: add a hair light or kicker from behind at 45°."
            ),
        },
        "editing_fix": {
            "recovery": "partial — grade can enhance existing edge contrast",
            "technique": (
                "A vignette darkens the background, increasing subject pop. "
                "Curves node boosting contrast at the subject edge line."
            ),
            "resolve_steps": [
                "Effects → Vignette: oval, soft edges, center on subject, strength –0.4",
                "Or: draw a Power Window around background → lower Luma slightly to darken it",
                "Background Blur (Studio): separate subject from BG with Magic Mask",
            ],
            "limitation": "Cannot create a true rim light effect in grade; only contrast manipulation.",
        },
    },

    # ------------------------------------------------------------------
    # Composition
    # ------------------------------------------------------------------
    {
        "id": "poor_rule_of_thirds",
        "category": "composition",
        "condition": lambda s: (
            s.get("face_x") is not None
            and s.get("face_y") is not None
            and not _is_on_thirds(s["face_x"])
            and not _is_on_thirds(s["face_y"])
            # Only flag if face is big enough to trust the placement
            and (s.get("face_coverage") or 0) > 0.01
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Face centred at ({s['face_x']:.2f}, {s['face_y']:.2f}) — "
            "not aligned with any rule-of-thirds grid intersection"
        ),
        "capture_lesson": {
            "summary": "Subject not placed on rule-of-thirds grid",
            "action": (
                "Enable the rule-of-thirds grid overlay on your camera. "
                "Position the subject's EYES on the upper-horizontal third line "
                "(1/3 from the top), and the face centre near a vertical third line. "
                "For interviews: eyes at upper-third, face toward the 1/3 or 2/3 vertical. "
                "Exception: centred/symmetrical framing is an intentional compositional choice "
                "for formal portraits, symmetrical architecture, and direct-address delivery — "
                "in those cases the rule-of-thirds is not the goal. Evaluate intent before correcting."
            ),
            "camera_setting": (
                "DJI: Display Settings → enable Rule of Thirds grid. "
                "Compose so the subject's eyes hit the upper horizontal grid line. "
                "For deliberate symmetry: use the central crosshair instead."
            ),
        },
        "editing_fix": {
            "recovery": "full — simple reframe with ~5–10% quality loss",
            "technique": "Reframe (crop and zoom) in Resolve Inspector.",
            "resolve_steps": [
                "Inspector → Zoom: 1.08 (8% crop gives reframe room)",
                "Inspector → Position X/Y: shift subject to intended third-line position",
                "Or: Transform → Zoom + Pan in the Color page Node Inspector",
                "Check edges at full 4K resolution after reframe for artefacts",
            ],
            "limitation": "Every zoom crop loses resolution — stay under 1.15× for 4K → 1080p deliverables.",
        },
    },
    {
        "id": "excessive_headroom",
        "category": "composition",
        "condition": lambda s: (
            s.get("headroom") is not None
            and s["headroom"] > THRESHOLDS["headroom_max"]
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Headroom: {s['headroom']:.0%} of frame above face — "
            "ideal is 10–20% for interview, 5% for close-up"
        ),
        "capture_lesson": {
            "summary": "Too much headroom — subject sinks in frame",
            "action": (
                "Tilt the camera slightly downward, or physically raise the camera, "
                "so the subject's eyes fall on the upper-third horizontal line. "
                "Leave ~10–15% above the top of the head for interview, less for close-up. "
                "Excessive headroom makes subjects look dominated by the empty space."
            ),
            "camera_setting": "Adjust tripod head tilt or camera height.",
        },
        "editing_fix": {
            "recovery": "full",
            "technique": "Reframe upward in Resolve Inspector.",
            "resolve_steps": [
                "Inspector → Zoom 1.05–1.10 → Position Y: shift subject upward",
            ],
            "limitation": None,
        },
    },
    {
        "id": "insufficient_headroom",
        "category": "composition",
        "condition": lambda s: (
            s.get("headroom") is not None
            and s["headroom"] < THRESHOLDS["headroom_min"]
        ),
        "severity": lambda s: "medium",
        "measured": lambda s: (
            f"Headroom: {s['headroom']:.0%} — head may be cut off at top of frame"
        ),
        "capture_lesson": {
            "summary": "Head nearly cut off — insufficient headroom",
            "action": (
                "Tilt the camera upward or lower the camera to give the subject "
                "at least 5–10% breathing room above their head. "
                "The only exception is an intentional 'tight crop' portrait where "
                "the top of the head is deliberately cropped for dramatic effect."
            ),
            "camera_setting": "Adjust tripod tilt or camera position.",
        },
        "editing_fix": {
            "recovery": "none — cannot create pixels above the frame boundary",
            "technique": "If using 4K for 1080p delivery, reframe downward with zoom to reveal headroom.",
            "resolve_steps": [
                "Inspector → Zoom 1.08 → Position Y: shift subject downward in frame",
            ],
            "limitation": "Only works if delivering at lower resolution than the source.",
        },
    },
    {
        "id": "subject_too_small",
        "category": "composition",
        "condition": lambda s: (
            s.get("face_coverage") is not None
            and s["face_coverage"] < THRESHOLDS["face_coverage_min"]
        ),
        "severity": lambda s: "medium",
        "measured": lambda s: (
            f"Face covers {s['face_coverage'] * 100:.1f}% of frame — "
            "below 2.5% threshold (subject too distant for a talking-head or interview shot)"
        ),
        "capture_lesson": {
            "summary": "Subject too small in frame — move closer or zoom in",
            "action": (
                "Move the camera physically closer to the subject, or zoom in. "
                "For interview/talking-head: face should fill at least 25–40% of frame height. "
                "For environmental portrait: face can be smaller, but subject should still read clearly. "
                "Physical movement (dolly/move) gives better optical quality than digital zoom."
            ),
            "camera_setting": (
                "DJI: use optical zoom to 2× or 4× rather than digital zoom. "
                "Moving the camera physically maintains depth-of-field compression, "
                "which is often more flattering than zooming."
            ),
        },
        "editing_fix": {
            "recovery": "partial — zoom with resolution loss",
            "technique": "Zoom in Resolve Inspector, accepting resolution crop.",
            "resolve_steps": [
                "Inspector → Zoom: 1.3–2.0 to enlarge face — significant quality loss",
                "Apply sharpening after zoom: Color page → Blur/Sharpen → Sharpen 0.3",
            ],
            "limitation": "Digital zoom degrades resolution significantly. Physical proximity is always better.",
        },
    },

    # ------------------------------------------------------------------
    # Posture / Framing
    # ------------------------------------------------------------------
    {
        "id": "head_tilt",
        "category": "posture",
        "condition": lambda s: (
            s.get("head_tilt_deg") is not None
            and abs(s["head_tilt_deg"]) > THRESHOLDS["head_tilt_deg"]
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Head tilted {s['head_tilt_deg']:.1f}° from horizontal "
            f"(threshold: ±{THRESHOLDS['head_tilt_deg']}°)"
        ),
        "capture_lesson": {
            "summary": "Unintentional head tilt — camera or subject not level",
            "action": (
                "Check the camera horizon. Enable the level/horizon indicator on the camera. "
                "If the camera is level and the subject is tilting: "
                "a slight head tilt can convey curiosity or personality — "
                "but beyond ~10° it reads as the camera being crooked rather than stylistic. "
                "Direct the subject to keep chin parallel to the floor."
            ),
            "camera_setting": (
                "DJI: enable the artificial horizon display overlay. "
                "Mount on a tripod with a level bubble to ensure the camera is physically level."
            ),
        },
        "editing_fix": {
            "recovery": "full — rotation crop removes the tilt",
            "technique": "Rotate the frame in Resolve Inspector to level the horizon or eye line.",
            "resolve_steps": [
                "Inspector → Rotation: enter the negative of the measured tilt angle",
                "Inspector → Zoom 1.08–1.12 to crop out the dark corners after rotation",
                "Or: Effects → Transform → Rotation with the same crop compensation",
            ],
            "limitation": "Rotation always requires a small zoom crop to hide corners.",
        },
    },

    # ------------------------------------------------------------------
    # Background
    # ------------------------------------------------------------------
    {
        "id": "busy_background",
        "category": "composition",
        "condition": lambda s: (
            s.get("background_busyness") is not None
            and s["background_busyness"] > THRESHOLDS["busy_bg"]
        ),
        "severity": lambda s: "low",
        "measured": lambda s: (
            f"Background edge energy {s['background_busyness']:.1f}× subject — "
            "background competes with subject for attention"
        ),
        "capture_lesson": {
            "summary": "Distracting background — competes with subject",
            "action": (
                "Move the subject further from the background (increases natural background blur). "
                "Or choose a simpler, out-of-focus background. "
                "Use the widest aperture your camera supports (lowest f-stop) to maximise separation. "
                "Alternatively: position the camera so a plain sky, wall or uniform surface fills the background."
            ),
            "camera_setting": (
                "DJI: use the smallest f-stop available (e.g. f/1.8 or f/2.8). "
                "Increase the subject-to-background distance: at 3m+ distance, background blur increases dramatically. "
                "Portrait mode on some DJI models applies computational background blur."
            ),
        },
        "editing_fix": {
            "recovery": "significant improvement with masking tools",
            "technique": (
                "Blur the background behind the subject using a Power Window or Magic Mask. "
                "Cannot fully replicate real optical bokeh but reduces visual competition."
            ),
            "resolve_steps": [
                "Color page → Magic Mask (Studio) → Person qualifier → invert selection",
                "On inverted (background) node: Blur/Sharpen → Blur Amount 0.3–0.6",
                "Or: draw an oval Power Window around subject → feather edges → invert → blur",
                "Vignette on background node: Strength –0.3 to darken and de-emphasise",
            ],
            "limitation": (
                "Soft background requires Magic Mask (Studio) or manual power windows. "
                "Fake blur looks artificial on fast-moving backgrounds."
            ),
        },
    },
]


def _get(s, key, default=None):
    v = s.get(key)
    return default if v is None else v


def assess(signals: dict) -> list[dict]:
    """Apply scene rules. Returns findings ordered high → low severity."""
    if not signals:
        return []
    order = {"high": 0, "medium": 1, "low": 2}
    findings = []
    for rule in SCENE_RULES:
        try:
            triggered = rule["condition"](signals)
        except (KeyError, TypeError, ZeroDivisionError):
            continue
        if not triggered:
            continue
        sev = rule["severity"](signals)
        findings.append({
            "id": rule["id"],
            "category": rule["category"],
            "severity": sev,
            "measured": rule["measured"](signals),
            "capture_lesson": rule["capture_lesson"],
            "editing_fix": rule["editing_fix"],
        })
    findings.sort(key=lambda f: order.get(f["severity"], 9))
    return findings


def pro_checklist() -> list[dict]:
    """Static best-practice tips that apply regardless of measured signals.

    These cover posture, expression direction, and directing subjects —
    things that cannot be inferred from pixel analysis alone.
    """
    return [
        {
            "category": "posture",
            "tip": "Shoulder position",
            "advice": (
                "Ask subjects to angle their body 30–45° to the camera rather than squaring on. "
                "A slight body turn is more flattering and creates depth. "
                "Have them lean very slightly forward from the hips — it communicates engagement."
            ),
        },
        {
            "category": "posture",
            "tip": "Chin projection",
            "advice": (
                "Ask subjects to push their chin slightly forward and down — not up. "
                "Looking up at the camera from below the lens is unflattering. "
                "Camera at eye level or very slightly above gives the most natural result."
            ),
        },
        {
            "category": "expression",
            "tip": "Natural expression",
            "advice": (
                "Before rolling: have the subject take a breath, roll their shoulders back, "
                "and smile then relax back to neutral. "
                "A forced smile uses only the mouth; a genuine one (Duchenne smile) involves the eyes. "
                "Capture genuine moments between takes rather than held expressions."
            ),
        },
        {
            "category": "expression",
            "tip": "Eye engagement",
            "advice": (
                "Subject should look directly into the lens (not the screen/monitor) for direct-address pieces. "
                "Put a small piece of tape or dot next to the lens as a focus point. "
                "For documentary/interview style, subject looks just off-camera at the interviewer — "
                "never at the screen, which makes eyes wander."
            ),
        },
        {
            "category": "lighting",
            "tip": "Ambient light direction",
            "advice": (
                "Before setting up artificial lights, assess the ambient light direction. "
                "Work with it: if window light comes from the left, make that your key side. "
                "Competing sources (sunlight from one direction + room lights from another) "
                "create unflattering mixed shadows — block or diffuse one source."
            ),
        },
        {
            "category": "lighting",
            "tip": "Named lighting patterns",
            "advice": (
                "Classic portrait lighting patterns to intentionally set up — each is professional "
                "when matched to the subject and mood: "
                "Loop (key at 30–45° from camera, slightly above eye line, small nose shadow loops down) "
                "→ versatile, natural, suits most subjects, 2:1–3:1 ratio; "
                "Rembrandt (key at 45°+, creates a triangle of light under the shadow-side eye) "
                "→ dramatic, characterful, 3:1–4:1 ratio; "
                "Butterfly/clamshell (key directly above/in front at camera axis, fill below) "
                "→ glamour/beauty, minimises wrinkles, 1:1–2:1 ratio; "
                "Split (key from directly to the side, 90°) "
                "→ high-drama, often >5:1 ratio, used for mood/mystery."
            ),
        },
    ]

"""Per-clip analysis on display-referred samples. No media cache."""
import atexit
import base64
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import tempfile

import cv2
import numpy as np

from dimensions import spatial
from metadata import command
from quality import collect, MODES, WEIGHTS
from recording import declared, normalized
from lut_library import LOGS, resolve, MissingConversion
from catalog import baseline, checked


@lru_cache(maxsize=1)
def vision_tool():
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    binary = Path(folder.name) / "scene"
    try:
        subprocess.run(["swiftc", Path(__file__).with_name("Scene.swift"), "-o", binary],
                       check=True, capture_output=True, timeout=90)
        return binary
    except (OSError, subprocess.SubprocessError):
        return None


def recognize(images):
    binary = vision_tool()
    if binary:
        try:
            proc = subprocess.run([binary], input=b"\n".join(images), capture_output=True,
                                  check=True, timeout=30 + 5 * len(images))
            rows = [json.loads(line) for line in proc.stdout.splitlines()]
            if len(rows) == len(images):
                return rows
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return [None] * len(images)


def capture(path, info, args):
    result = subprocess.run(command("ffprobe", path) + [
        "-select_streams", "V:0", "-show_entries", "format_tags:stream_tags", "-of", "json"],
        capture_output=True, check=True)
    raw = json.loads(result.stdout)
    groups = [raw.get("format", {}).get("tags", {})] + [s.get("tags", {}) for s in raw.get("streams", [])]
    modes = declared(groups)
    models = {v.strip() for g in groups for k, v in g.items()
              if normalized(k) in ("comdjicameracameramodel", "cameramodel") and v.strip()}
    if info.get("dji", {}).get("CameraModel"):
        models.add(info["dji"]["CameraModel"])
    if len(models) > 1:
        raise ValueError("Camera model conflict. Inspect this clip separately.")
    model = next(iter(models), "")
    mode = modes[0] if modes else None
    transfer = info.get("color_transfer")
    if transfer in ("smpte2084", "arib-std-b67") or "HLG" in modes:
        raise ValueError(f"HDR input ({transfer}, {modes}) requires a separate HDR workflow.")
    if len(modes) > 1:
        raise ValueError(f"Recording profile conflict {modes}. Inspect camera metadata.")
    if args.profile == "auto":
        if mode in LOGS:
            official = baseline(args.catalog, model, mode)
            if official:
                args.input_lut, args.camera = Path(official["path"]), checked(official)
            else:
                try:
                    args.input_lut, args.camera = resolve(args.library, model, mode)
                except MissingConversion:
                    if not args.preview:
                        raise
                    args.missing = True
            args.profile = "log"
        elif mode in ("Rec.709", "Normal"):
            args.profile = "rec709"
        else:
            raise ValueError("No recognized camera profile. Inspect the original and confirm "
                             "--profile rec709 or --profile log --input-lut /path/to/file.cube.")
    elif mode and mode != "unrecognized" and (mode in LOGS) != (args.profile == "log"):
        raise ValueError(f"Recording profile conflict. Detected {model} {mode}, requested {args.profile}. "
                         "Use --profile auto with registered Log conversions.")
    args.recording_mode = mode
    args.model = model
    tags = {normalized(k).removeprefix("comdjicamera"): v for g in groups for k, v in g.items()}
    values = {name: next((tags[k] for k in keys if k in tags), None) for name, keys in {
        "ISO": ("iso", "isospeedratings", "isospeed"), "shutter": ("shutterspeed", "exposuretime"),
        "aperture": ("fnumber", "aperture")}.items()}

    values.update(info.get("dji", {}))
    return values


def analyze(path, info, args, convert, settings):
    n = args.samples if args.samples is not None else MODES[args.mode]
    if not 1 <= n <= 100:
        raise ValueError("Use 1 to 100 samples")
    duration = float(info.get("duration") or info["container"]["duration"])
    times = np.unique(np.linspace(0, max(0, duration - max(.25, 1/max(1, info["fps"]))), n))
    images, stats = [], []

    def inspect(image):
        x = np.asarray(convert(image), dtype=np.float32)
        stats.append(spatial(x, (x @ WEIGHTS)*255))
        images.append(base64.b64encode(cv2.imencode(".jpg", (x[:, :, ::-1]*255).astype("uint8"))[1]))
        return x

    data = collect(path, times, inspect)
    for row, extra, vision in zip(data["samples"], stats, recognize(images)):
        row.update(extra, vision=vision)
    return data, recommend(data["samples"], settings)


def recommend(rows, settings):
    def median(key):
        values = [r[key] for r in rows if r[key] is not None]
        return round(float(np.median(values)), 4) if values else None

    evidence = [r["vision"] for r in rows if r["vision"] is not None]
    labels = Counter(label for v in evidence for label in v["labels"])
    people = sum(v["people"] > 0 or "people" in v["labels"] for v in evidence)
    faces = sum(v["faces"] > 0 for v in evidence)

    def seen(*names):
        return any(labels[k] >= max(2, len(evidence)/3) for k in names)

    mid, sat = median("median_luma"), median("median_saturation")
    low, high = median("p05_luma"), median("p95_luma")
    noise = median("noise_residual")
    outdoors = seen("outdoor", "outdoors", "sky", "beach", "mountain", "landscape")
    indoors = seen("indoor", "indoors", "room", "interior")
    setting = "unknown" if indoors == outdoors else "outdoor cues" if outdoors else "indoor cues"
    sun = seen("sun", "sunny", "sunlight", "sunshine")
    light = ("possible night" if seen("night", "nighttime") and mid < .35 else
             "likely daylight" if (sun or outdoors) and high > .7 and not indoors else
             "low light" if mid < .22 else "bright" if mid > .55 else "mixed or moderate")
    dark = mid < .22 or light == "possible night"
    changes = [round(b["time"], 2) for a, b in zip(rows, rows[1:])
               if abs(a["median_luma"]-b["median_luma"]) >= .15]
    variable = np.ptp([r["median_luma"] for r in rows]) >= .20 or bool(changes)
    gamma = 1.0 if dark or variable else .96 if mid < .38 else 1.04 if mid > .60 else 1.0
    contrast = .97 if high-low > .8 else 1.0
    saturation = 1.0 if dark or sat < .03 else 1.03 if sat < .18 else .97 if sat > .55 else 1.0
    neutrals = [r["neutral_rgb"] for r in rows if r["neutral_rgb"] is not None]
    wb = "Keep WB. Insufficient neutral references."
    if len(neutrals) >= max(2, len(rows)/2):
        rgb = np.median(neutrals, axis=0)
        wb = "Keep WB. No strong neutral bias."
        if np.ptp(rgb) >= .018:
            channel = ("red", "green", "blue")[int(np.argmin(rgb))]
            wb = f"Possible {channel} deficit. Verify a gray object before trying Auto WB."
    looks = [("natural", "Preserve skin colors" if people else "Neutral color baseline"),
             ("rec709", "Preserve recorded tones after any conversion")]
    if dark:
        looks.insert(0, ("night", "Avoid automatic brightening of low light"))
    elif variable:
        looks.reverse()
        looks.append(("pastel", "Soften contrast if a muted look suits the scene"))
    else:
        looks.append(("warm_film", "Optional warmer midtones") if people else
                     ("travel_log", "Optional richer color for scenery"))
    notes = [wb, "Saturation is subdued. Try a small boost." if saturation > 1 else
             "Strong saturation. Try a small reduction." if saturation < 1 else "Keep saturation.",
             "Protect highlights and open shadows with lower contrast." if contrast < 1 else
             "Keep contrast. Check bright and dark detail on scopes.",
             "Review exposure by section. A single gamma shift could overcorrect." if variable else
             "Keep low-light mood." if dark else "Lift midtones." if gamma < 1 else
             "Lower midtones." if gamma > 1 else "Keep midtones.",
             "Check skin on the vectorscope before increasing saturation." if people else
             "Check saturated colors against the original.",
             "Check grain at full size." if noise is None or noise > 2 else "No clear need for denoising at sample scale."]
    if len(evidence) < len(rows):
        notes.append("Vision incomplete. Missing detections are unknown.")
    if variable and not changes:
        changes = [round(r["time"], 2) for r in sorted(
            (min(rows, key=lambda r: r["median_luma"]), max(rows, key=lambda r: r["median_luma"])),
            key=lambda r: r["time"])]
    if changes:
        notes.append("Review brightness changes near " + ", ".join(f"{s}s" for s in changes[:6]))
    return dict(capture=settings, scene_labels=labels.most_common(5), samples=len(rows), vision_samples=len(evidence), people_samples=people,
                face_samples=faces, setting=setting, lighting=light, sunshine="possible" if sun else "unknown",
                confidence="low" if len(evidence) < 4 or variable else "moderate",
                median_luma=mid, shadows=low, highlights=high, saturation=sat, noise=noise,
                review_seconds=changes, looks=looks, notes=notes,
                adjustments=dict(gamma=gamma, contrast=contrast, saturation=saturation))


def explain(a):
    settings = " · ".join(f"{k} {v or 'unknown'}" for k, v in a["capture"].items())
    params = " · ".join(f"{k} {v}" for k, v in a["adjustments"].items())
    return "\n".join([settings,
        f"Scene estimate ({a['confidence']} confidence) · {a['setting']} · {a['lighting']} · sunshine {a['sunshine']}",
        "Scene cues · " + (", ".join(k for k, count in a["scene_labels"]) or "unknown"),
        f"People in {a['people_samples']} of {a['vision_samples']} Vision samples · faces in {a['face_samples']}",
        f"Shadows {a['shadows']:.1%} · median {a['median_luma']:.1%} · highlights {a['highlights']:.1%} · saturation {a['saturation']:.1%}",
        f"Suggested · {params}", *a["notes"],
        "Alternative looks · " + " / ".join(f"{k} ({v})" for k, v in a["looks"])])

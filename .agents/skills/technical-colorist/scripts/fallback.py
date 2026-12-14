"""Missing camera conversions are reviewed locally before grading."""
from pathlib import Path
import json
import subprocess

import cv2
import numpy as np

from catalog import checked, describe_lut, model_matches
from cube import lookup
from looks import tile
from lut_library import register, resolve
from metadata import command
from quality import frame


def candidates(items, mode):
    # Prefer descriptive filenames when the same cube has multiple aliases.
    unique = {}
    for key, meta in sorted(items.items(), key=lambda pair: len(pair[0]), reverse=True):
        if meta["role"] == "technical" and meta["input"] == mode:
            unique.setdefault(meta["sha256"], (key, meta))
    return dict(unique.values())


def original(path, folder, start):
    args = command("ffmpeg", path)
    args[-2:-2] = ["-nostdin", "-ss", str(start)]
    movie = folder/"original.mp4"
    subprocess.run(args + ["-t", "6", "-map", "0:V:0", "-an", "-map_metadata", "-1", "-write_tmcd", "0", "-vf",
                           "fps=24,scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2",
                           "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", movie], check=True)
    return movie


def review_missing(path, info, args, folder, ui):
    duration = float(info.get("duration") or info["container"]["duration"])
    start = args.at if args.at is not None else max(0., duration/2-3)
    if not 0 <= start < duration:
        raise ValueError("Preview offset outside clip")
    second = start if args.at is not None else duration/2
    movie = original(path, folder, start)
    source = frame(path, second)
    mode, model = args.recording_mode, args.model
    choices = candidates(args.catalog, mode)
    plan = dict(movie=str(movie), title=f"{path.name} · {start:.2f}s", style="Original",
                details=f"No verified conversion for {model or 'unknown camera'} · {mode}. "
                        f"Candidate stills at {second:.2f}s are for visual review only.",
                creative="", wb=False, adjustments={}, styles=[], options=[], comparisons=[],
                lut="", intensity=1., strip="", missing=True, camera=f"{model or 'unknown'} · {mode}")
    requested = list(choices)[:3]
    error = None
    while True:
        if requested:
            try:
                images = [tile("Original", source)]
                for key in requested:
                    meta = choices[key]
                    images.append(tile(Path(key).stem, lookup(source, checked(meta))))
                strip = folder/"candidates.png"
                if not cv2.imwrite(str(strip), np.concatenate(images, axis=1)):
                    raise ValueError("Could not save candidate stills")
                plan.update(strip=str(strip), comparisons=requested)
            except (KeyError, ValueError, OSError, IndexError, cv2.error) as exc:
                error = str(exc)
            requested = []
        plan.update(options=list(choices), error=error,
                    eligible=[key for key, meta in choices.items()
                              if model and (not meta["model"] or model_matches(meta, model))],
                    labels={key: meta["model"] or "camera unverified" for key, meta in choices.items()})
        ui.stdin.write(json.dumps(plan) + "\n")
        ui.stdin.flush()
        line = ui.stdout.readline()
        if not line:
            if ui.wait():
                raise ValueError("Camera conversion viewer failed to launch")
            return False
        event = json.loads(line)
        error = None
        try:
            if event.get("load"):
                file = Path(event["load"]).resolve()
                meta = describe_lut(file)
                if meta["role"] not in ("unknown", "technical") or meta["input"] not in (mode, None):
                    raise ValueError(f"Choose a {mode} camera conversion, not a different profile or look")
                checked(meta)
                key = str(file)
                choices[key] = meta
                requested = list(dict.fromkeys([*plan["comparisons"], key]))
            elif event.get("confirm"):
                key = event["confirm"]
                if key not in plan["eligible"] or key not in plan["comparisons"]:
                    raise ValueError("Compare a matching conversion before confirming")
                meta = choices[key]
                checked(meta)
                register(args.library, model, mode, Path(meta["path"]))
                args.input_lut, args.camera = resolve(args.library, model, mode)
                return True
            else:
                requested = event["comparisons"]
                if not requested:
                    plan.update(comparisons=[], strip="")
        except (KeyError, ValueError, OSError, IndexError) as exc:
            error = str(exc)

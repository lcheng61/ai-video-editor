"""Build a local 33-point LUT for a confirmed camera profile."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
import cv2

from cube import read_cube, lookup
SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS / "video-quality/scripts"))
from quality import measurements, frame, measure, WEIGHTS
from library import batch, parser
from metadata import command

PRESETS = json.loads(Path(__file__).with_name("presets.json").read_text())


def corrections(data, preset, auto_wb):
    gain = np.ones(3)
    if auto_wb and preset.get("auto_wb", True) and data["count"] > 100:
        mean = np.array(data["neutral_sum"]) / data["count"]
        gain = np.clip(mean.mean() / np.maximum(mean, .01), .9, 1.1)
    gamma = 1.
    if preset.get("auto_exposure", True):
        gamma = float(np.clip(np.log(.42)/np.log(np.clip(data["median"], .05, .95)), .85, 1.15))
    return gain, gamma


def make_cube(convert, gain, gamma, preset, creative):
    b, g, r = np.indices((33, 33, 33)) / 32
    z = np.clip(convert(np.stack([r, g, b], -1)) * gain, 0, 1) ** gamma
    z = (z - .5) * preset.get("contrast", 1) + .5
    luma = (z @ WEIGHTS)[..., None]
    z = np.clip(luma + preset.get("saturation", 1) * (z - luma), 0, 1)
    if creative is not None:
        z = np.clip(lookup(z, creative), 0, 1)
    return z


@lru_cache(maxsize=1)
def viewer():
    import atexit
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    executable = Path(folder.name) / "review"
    subprocess.run(["swiftc", SKILLS / "smart-trim/scripts/Review.swift", "-o", executable],
                   check=True)
    return executable


def motion(path, folder, start):
    # Both views use the same decoded frames, timestamps and preview encoder.
    args = command("ffmpeg", path)
    args[-2:-2] = ["-nostdin", "-ss", str(start)]
    graph = ("[0:V:0]trim=duration=6,setpts=PTS-STARTPTS,fps=24,"
             "scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2,"
             "format=gbrp16le,split[base][copy];[base]format=yuv420p[left];"
             "[copy]lut3d=file=grade.cube:interp=trilinear,format=yuv420p[right]")
    args += ["-filter_complex", graph]
    for label, name in [("[left]", "before"), ("[right]", "after")]:
        args += ["-map", label, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                 "-an", name+".mp4"]
    subprocess.run(args, cwd=folder, check=True, stderr=subprocess.DEVNULL)


def preview(path, folder, info, start, style):
    from metadata import probe
    motion(path, folder, start)
    duration = float(probe(folder / "before.mp4")["duration"])
    plan = dict(path=str((folder/"before.mp4").resolve()), graded=str((folder/"after.mp4").resolve()),
                output=path.name, start=0, end=duration, duration=duration, fps=info["fps"],
                width=info["width"], height=info["height"], index=1, total=1, cached=False,
                points=[], statusPath="", head=f"Source offset {start:.2f}s   •   {style}",
                tail="Silent preview at 24 fps. The source file is unchanged.")
    subprocess.run([viewer()], input=json.dumps(plan), text=True, check=True)


def grade(path, folder, report, args):
    info = report["metadata"]
    duration = float(info.get("duration") or info["container"]["duration"])
    start = args.at if args.at is not None else max(0., duration/2 - 3)
    if not 0 <= start < duration:
        raise ValueError("Preview offset outside clip")

    def convert(x):
        if args.camera is None:
            return x
        return np.clip(lookup(x, args.camera), 0, 1)

    data, hit = measurements(path, info, args, convert, args.conversion)
    gain, gamma = corrections(data, args.preset, args.auto_wb)
    cube = make_cube(convert, gain, gamma, args.preset, args.creative)
    np.savetxt(folder / "grade.cube", cube.reshape(-1, 3), fmt="%.7f",
               header='TITLE "Local technical grade"\nLUT_3D_SIZE 33', comments="")
    before = frame(path, start if args.at is not None else duration/2)
    after = lookup(before, cube)
    for label, x in [("before", before), ("after", after),
                     ("preview", np.concatenate([before, after], axis=1))]:
        if not cv2.imwrite(str(folder / (label+".png")), np.uint8(np.clip(x[..., ::-1], 0, 1)*255)):
            raise ValueError("Could not save preview")
    style = "custom" if args.preset_file else args.style
    camera_gamma = info.get("dji", {}).get("ColorGammaSxS")
    summary = dict(profile=args.profile, style=style, gamma=round(gamma, 5),
                   camera_gamma=camera_gamma, analyzed=path.name,
                   rgb_gain=gain.round(5).tolist(), cached=hit)
    report.update(grade=summary, preset=args.preset, neutral_samples=data["count"],
                  input_conversion=args.conversion, creative_lut=str(args.creative_lut or ""),
                  preview_metrics=dict(before=measure(before), after=measure(after)))
    if args.preview:
        preview(path, folder, info, start, style)
    return summary


def main():
    p = parser(__doc__, sampling=True)
    p.add_argument("--profile", choices=["rec709", "log"], required=True)
    p.add_argument("--input-lut", type=Path)
    p.add_argument("--creative-lut", type=Path)
    p.add_argument("--style", choices=PRESETS, default="natural")
    p.add_argument("--preset-file", type=Path)
    p.add_argument("--auto-wb", action="store_true")
    p.add_argument("--preview", action="store_true", help="Open local before/after playback")
    p.add_argument("--at", type=float, help="Start preview at this source second")
    args = p.parse_args()
    if (args.profile == "log") != bool(args.input_lut):
        p.error("Only Log requires a verified camera conversion LUT")
    try:
        args.preset = json.loads(args.preset_file.read_text()) if args.preset_file else PRESETS[args.style]
        if not isinstance(args.preset, dict) or set(args.preset) - {
                "contrast", "saturation", "auto_wb", "auto_exposure"}:
            p.error("Invalid preset keys")
        for key in ["contrast", "saturation"]:
            v = args.preset.get(key, 1)
            if type(v) not in (int, float) or not .5 <= v <= 1.5:
                p.error("Invalid contrast or saturation")
        if any(type(args.preset.get(k, True)) != bool for k in ("auto_wb", "auto_exposure")):
            p.error("Invalid preset switch")
        args.camera = read_cube(args.input_lut) if args.input_lut else None
        args.conversion = hashlib.sha256(args.camera.tobytes()).hexdigest() if args.input_lut else "source"
        args.creative = read_cube(args.creative_lut) if args.creative_lut else None
    except (ValueError, OSError, IndexError) as err:
        p.error(str(err))
    return batch(args, grade)


if __name__ == "__main__":
    raise SystemExit(main())

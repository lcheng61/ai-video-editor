"""Build a local 33-point LUT using camera tags or a confirmed profile."""
from contextlib import ExitStack, nullcontext
from datetime import datetime
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
import cv2

from copy import copy
from details import describe
from cube import read_cube, lookup
SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS / "video-quality/scripts"))
from quality import measurements, frame, measure, WEIGHTS
from library import batch, parser
from metadata import command
from advisor import analyze, explain, capture
from lut_library import DEFAULT
from catalog import discover
from looks import prepare, select, mix, comparison
from fallback import review_missing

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


def grid_size(info, camera, creative):
    if max(info["width"], info["height"]) >= 3840:
        return 65
    return max(33, *(len(c) if c is not None else 0 for c in (camera, creative)))


def make_cube(convert, gain, gamma, preset, creative, strength=1., size=33):
    b, g, r = np.indices((size,)*3) / (size-1)
    z = np.clip(convert(np.stack([r, g, b], -1)) * gain, 0, 1) ** gamma
    z = (z - .5) * preset.get("contrast", 1) + .5
    luma = (z @ WEIGHTS)[..., None]
    z = np.clip(luma + preset.get("saturation", 1) * (z - luma), 0, 1)
    tone = preset.get("tone")
    if tone == "teal_orange":
        z = np.clip(z + (luma - .5) * [.24, -.04, -.2], 0, 1)
    elif tone:
        tint = {"warm_film": [.05, .01, -.05], "cool_film": [-.05, .01, .05],
                "sepia": [.11, .02, -.12]}[tone]
        z = np.clip(z + 4 * luma * (1 - luma) * tint, 0, 1)
    if creative is not None:
        z += strength * (np.clip(lookup(z, creative), 0, 1) - z)
    return z


@lru_cache(maxsize=1)
def viewer(grading=False):
    import atexit
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    executable = Path(folder.name) / "review"
    subprocess.run(["swiftc", Path(__file__).with_name("Compare.swift") if grading else SKILLS / "smart-trim/scripts/Review.swift", "-o", executable],
                   check=True)
    return executable


def motion(path, folder, start):
    # Both views use the same decoded frames, timestamps and preview encoder.
    args = command("ffmpeg", path)
    args[-2:-2] = ["-nostdin", "-ss", str(start)]
    graph = ("[0:V:0]trim=duration=6,setpts=PTS-STARTPTS,fps=24,"
             "scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2,"
             "format=gbrp16le,split[base][copy];[base]format=yuv420p,split[left][a];"
             "[copy]lut3d=file=grade.cube:interp=tetrahedral,format=yuv420p,split[right][b];"
             "[a][b]hstack[pair]")
    args += ["-y", "-filter_complex", graph]
    for label, name in [("[left]", "before"), ("[right]", "after"), ("[pair]", "comparison")]:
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


def apply_change(change, args, styles, folder):
    creative = Path(change["creative"]) if change["creative"] else None
    if creative and creative.resolve() == (folder/"grade.cube").resolve():
        raise ValueError("Choose a separate creative LUT")
    updated = copy(args)
    updated.compare_lut = change.get("comparisons", args.compare_lut)
    updated.intensity = change.get("intensity", args.intensity)
    select(updated, change.get("lut"), creative)
    updated.style = change["style"]
    if updated.style == "adjusted":
        styles["adjusted"] = dict(change["adjustments"], auto_exposure=False)
    updated.preset = styles[updated.style]
    updated.auto_wb = change["wb"]
    return updated


def open_viewer():
    return subprocess.Popen([viewer(True)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def review_grade(path, folder, report, start, args, styles, active=None):
    motion(path, folder, start)
    # Each line is one plan or one response. Keep the same player for this clip.
    with tempfile.TemporaryDirectory(dir=folder) as tmp, (nullcontext(active) if active else open_viewer()) as ui:
        staging = Path(tmp)
        error = None
        try:
            while True:
                plan = dict(movie=str((folder/"comparison.mp4").resolve()), title=f"{path.name} · {start:.2f}s",
                            camera=args.recording_mode or ("Rec.709" if args.profile == "rec709" else "Log"),
                            details=report["description"], styles=list(styles), style=args.style,
                            creative="" if args.lut else report["creative_lut"], wb=args.auto_wb, error=error,
                            options=list(args.options), comparisons=args.compare_lut, lut=args.lut, intensity=args.intensity,
                            strip=str((folder/"looks.png").resolve()) if args.compare_lut else "",
                            adjustments=report["advice"]["adjustments"] if args.style != "adjusted" else
                            {k: args.preset[k] for k in ("gamma", "contrast", "saturation")})
                try:
                    ui.stdin.write(json.dumps(plan) + "\n")
                    ui.stdin.flush()
                except BrokenPipeError:
                    break
                line = ui.stdout.readline()
                if not line:
                    break
                try:
                    updated = apply_change(json.loads(line), args, styles, folder)
                    candidate = report.copy()
                    render(path, staging, candidate, updated)
                    motion(path, staging, start)
                except (ValueError, OSError, IndexError, subprocess.SubprocessError, cv2.error) as exc:
                    error = f"Could not apply grade · {exc}"
                    continue
                # Replace completed files without truncating the movie still open in AVKit.
                if not updated.compare_lut:
                    (staging/"looks.png").unlink(missing_ok=True)
                    (folder/"looks.png").unlink(missing_ok=True)
                for output in staging.iterdir():
                    output.replace(folder/output.name)
                report.update(candidate)
                args = updated
                error = None
        finally:
            ui.stdin.close()
        if ui.wait():
            raise ValueError(f"Preview player exited with status {ui.returncode}. "
                             "Check Terminal diagnostics or retry without --preview in a new output directory.")


def grade(path, folder, report, args):
    args = copy(args)
    args.missing = False
    settings = capture(path, report["metadata"], args)
    with ExitStack() as stack:
        active = None
        if args.missing:
            tmp = stack.enter_context(tempfile.TemporaryDirectory(dir=folder))
            active = stack.enter_context(open_viewer())
            if not review_missing(path, report["metadata"], args, Path(tmp).resolve(), active):
                skipped = dict(status="skipped", reason="No camera conversion confirmed",
                               camera_model=args.model, recording_mode=args.recording_mode)
                report.update(skipped)
                return skipped
        return grade_confirmed(path, folder, report, args, settings, active)


def grade_confirmed(path, folder, report, args, settings, active):
    prepare(args, path)
    args.conversion = "tetra-" + args.base["sha256"] if args.base else "source"
    routing = dict(baseline=args.base, camera_model=args.model, recording_mode=args.recording_mode, profile=args.profile,
                   input_lut=str(args.input_lut or ""), input_conversion=args.conversion)
    report.update(routing)
    styles = PRESETS.copy()
    if args.preset_file:
        args.style = "custom"
        styles["custom"] = args.preset
    args.data = None
    if args.advise or args.recommend or args.preview:
        def convert(x):
            return x if args.camera is None else np.clip(lookup(x, args.camera), 0, 1)

        args.data, advice = analyze(path, report["metadata"], args, convert, settings)
        report.update(advice=advice, samples=args.data["samples"])
        if args.advise:
            report["description"] = explain(advice)
            return dict(**routing, advice=advice)
        styles["recommended"] = dict(advice["adjustments"], auto_exposure=False)
        if args.recommend:
            args.style = "recommended"
            args.preset = styles[args.style]
    start = render(path, folder, report, args)
    if args.preview:
        review_grade(path, folder, report, start, args, styles, active)
    if args.export_10bit:
        export(path, folder)
        report["grade"]["export"] = "graded.mov"
    report["grade"].update(routing)
    return report["grade"]


def render(path, folder, report, args):
    info = report["metadata"]
    duration = float(info.get("duration") or info["container"]["duration"])
    start = args.at if args.at is not None else max(0., duration/2 - 3)
    if not 0 <= start < duration:
        raise ValueError("Preview offset outside clip")

    def convert(x):
        if args.camera is None:
            return x
        return np.clip(lookup(x, args.camera), 0, 1)

    if args.data is None:
        data, hit = measurements(path, info, args, convert, args.conversion)
    else:
        data, hit = args.data, False
    gain, gamma = corrections(data, args.preset, args.auto_wb)
    gamma = args.preset.get("gamma", gamma)
    combined = args.look and args.look["role"] == "combined"

    def convert_look(x):
        base = convert(x)
        return mix(x, base, args.look, args.creative, args.intensity) if combined else base

    size = grid_size(info, args.camera, args.creative)
    cube = make_cube(convert_look, gain, gamma, args.preset, None if combined else args.creative,
                     args.intensity, size)
    np.savetxt(folder / "grade.cube", cube.reshape(-1, 3), fmt="%.7f",
               header=f'# Source profile: {args.profile}\nTITLE "Local technical grade"\nLUT_3D_SIZE {size}', comments="")
    before = frame(path, start if args.at is not None else duration/2)
    report["comparison_luts"] = comparison(folder, before, args)
    report["frame_seconds"] = start if args.at is not None else duration/2
    after = lookup(before, cube)
    for label, x in [("before", before), ("after", after),
                     ("preview", np.concatenate([before, after], axis=1))]:
        if not cv2.imwrite(str(folder / (label+".png")), np.uint8(np.clip(x[..., ::-1], 0, 1)*255)):
            raise ValueError("Could not save preview")
    style = args.style
    camera_gamma = info.get("dji", {}).get("ColorGammaSxS")
    summary = dict(look=args.look, intensity=args.intensity, interpolation="tetrahedral", grid_size=size,
                   grade_sha256=hashlib.sha256((folder/"grade.cube").read_bytes()).hexdigest(),
                   auto_wb=args.auto_wb, creative_lut=str(args.creative_lut or ""), profile=args.profile, style=style, gamma=round(gamma, 5),
                   input_lut=str(args.input_lut or ""), camera_gamma=camera_gamma, analyzed=path.name,
                   rgb_gain=gain.round(5).tolist(), cached=hit)
    report.update(grade=summary, preset=args.preset, neutral_samples=data["count"],
                  input_conversion=args.conversion, creative_lut=str(args.creative_lut or ""),
                  preview_metrics=dict(before=measure(before), after=measure(after)))
    report["description"] = describe(report, start if args.at is not None else duration/2)
    if "advice" in report:
        summary["advice"] = report["advice"]
        report["description"] += "\n" + explain(report["advice"])
    return start


def export(path, folder):
    # Full-resolution 10-bit 4:2:2 intermediate. Keep the original unchanged.
    args = command("ffmpeg", path)
    args += ["-nostdin", "-map", "0:V:0", "-map", "0:a?", "-map_metadata", "-1",
             "-vf", "format=gbrp16le,lut3d=file=grade.cube:interp=tetrahedral,"
             "scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le",
             "-c:v", "prores_ks", "-profile:v", "3", "-color_primaries", "bt709",
             "-colorspace", "bt709", "-color_trc", "bt709", "-c:a", "copy", "graded.mov"]
    subprocess.run(args, cwd=folder, check=True)


def main():
    p = parser(__doc__, sampling=True, require_out=False)
    p.add_argument("--profile", choices=["auto", "rec709", "log"], default="auto")
    p.add_argument("--library", type=Path, default=DEFAULT, help="Local camera conversion library")
    p.add_argument("--lut", help="Relative key of a library look")
    p.add_argument("--intensity", type=float, default=1.)
    p.add_argument("--compare-lut", action="append", default=[], help="Library key to compare on the same frame")
    p.add_argument("--selections", type=Path, help="JSON keyed by source-relative path")
    p.add_argument("--export-10bit", action="store_true", help="Also render source-resolution ProRes HQ")
    p.add_argument("--input-lut", type=Path)
    p.add_argument("--creative-lut", type=Path)
    p.add_argument("--style", choices=PRESETS)
    p.add_argument("--preset-file", type=Path)
    p.add_argument("--auto-wb", action="store_true")
    p.add_argument("--preview", action="store_true", help="Open local before/after playback")
    p.add_argument("--at", type=float, help="Start preview at this source second")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--advise", action="store_true", help="Write clip and batch advice only")
    modes.add_argument("--recommend", action="store_true", help="Generate one recommended grade per clip")
    args = p.parse_args()
    if args.advise and (args.lut or args.compare_lut or args.selections or args.export_10bit or args.preview or args.auto_wb or args.at is not None):
        p.error("Advice only cannot apply WB or preview a grade")
    if (args.advise or args.recommend) and (args.style or args.preset_file or args.creative_lut):
        p.error("Choose advice, recommended adjustments or a manual look")
    args.style = args.style or ("rec709" if args.lut or args.selections or args.compare_lut else "natural")
    if (args.profile == "log") != bool(args.input_lut):
        p.error("Use --input-lut only with --profile log. Auto mode uses the local LUT library.")
    try:
        args.preset = json.loads(args.preset_file.read_text()) if args.preset_file else PRESETS[args.style]
        if not isinstance(args.preset, dict) or set(args.preset) - {
                "contrast", "saturation", "auto_wb", "auto_exposure", "tone"}:
            p.error("Invalid preset keys")
        if args.preset.get("tone") not in (None, "warm_film", "cool_film", "teal_orange", "sepia"):
            p.error("Unknown tone")
        for key in ["contrast", "saturation"]:
            v = args.preset.get(key, 1)
            if type(v) not in (int, float) or not (0 if key == "saturation" else .5) <= v <= 1.5:
                p.error("Invalid contrast or saturation")
        if any(type(args.preset.get(k, True)) != bool for k in ("auto_wb", "auto_exposure")):
            p.error("Invalid preset switch")
        args.camera = read_cube(args.input_lut) if args.input_lut else None
        args.catalog, errors = discover(args.library)
        for key, issue in errors.items():
            print(f"Skipping {key}: {issue}", file=sys.stderr)
        args.selections = json.loads(args.selections.read_text()) if args.selections else {}
        if not isinstance(args.selections, dict):
            p.error("Selections must be a JSON object")
    except (ValueError, OSError, IndexError) as err:
        p.error(str(err))
    if args.out is None:
        args.out = Path("reports") / datetime.now().strftime("color-%Y%m%d-%H%M%S-%f")
    elif args.out.exists() or args.out.is_symlink():
        p.error(f"{args.out} already exists. Omit --out for a fresh timestamped directory.")
    print(f"Output directory {args.out}", file=sys.stderr)
    return batch(args, grade)


if __name__ == "__main__":
    raise SystemExit(main())

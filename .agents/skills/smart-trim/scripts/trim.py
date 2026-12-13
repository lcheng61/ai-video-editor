#!/usr/bin/env python3
"""Local MOV/MP4 trimming. Times are seconds, MM:SS or HH:MM:SS."""
import argparse
import atexit
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-video-editor/scripts"))
from batch import Batch, cached, fingerprint
from analyze import cv2, frames, measure, np
from metadata import command, probe, cached_probe
from companion import select, describe


def seconds(value):
    total = 0
    for field in value.split(":"):
        part = float(field)
        if not math.isfinite(part) or part < 0:
            raise ValueError("Invalid time")
        total = total * 60 + part
    return total


def windows(path, fps):
    window = cv2.createHanningWindow((640, 360), cv2.CV_32F)
    values = np.zeros(6)
    previous = motion = None
    start = 0
    for i, frame in enumerate(frames(path), 1):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        motion = measure(gray, previous, motion, values, window)
        previous = gray
        if i - start >= round(fps / 2):
            yield start / fps, i / fps, values.copy(), i - start
            start = i
            values.fill(0)
            previous = motion = None
    if i > start:
        yield start / fps, i / fps, values, i - start


def smart(path, fps, duration, progress):
    rows = []
    for row in windows(path, fps):
        rows.append(row)
        progress(min(99, int(100 * row[1] / duration)))
    if abs(rows[-1][1] - duration) > 1 / fps:
        raise ValueError("Inconsistent timing")
    reference = np.median([v[0] / n for _, _, v, n in rows])
    if not any(max(v[2:4]) / n < .9 and v[0] / n > 20 for _, _, v, n in rows):
        return 0, duration, ["insufficient detail"] * 2


    def edge(sequence, reverse):
        reasons = set()
        trim = 0
        for a, b, v, n in sequence:
            distance = duration - a if reverse else b
            if distance > min(5, duration / 4) + .001:
                break
            if max(v[2:4]) / n > .98:
                reason = "over 98% near black" if v[2] > v[3] else "over 98% near white"
            elif reference > 40 and v[0] / n < min(20, reference * .12):
                reason = "possible blur (sharpness below 12% of clip median)"
            elif v[5] >= n / 2 and v[4] / v[5] > 8:
                reason = "possible shake (jitter above 8 analysis pixels)"
            else:
                break
            reasons.add(reason)
            trim = distance
        return (trim, ", ".join(sorted(reasons))) if trim >= .45 else (0, "no sustained defect")

    head, first = edge(rows, False)
    tail, last = edge(reversed(rows), True)
    return head, duration - tail, [first, last]


def keyframes(path):
    args = command("ffprobe", path) + [
        "-select_streams", "V:0", "-show_entries", "packet=pts_time,flags",
        "-of", "csv=p=0"]
    keys = {}
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True) as proc:
        packet = 0
        for line in proc.stdout:
            fields = line.strip().split(",")
            if len(fields) < 2:
                continue
            if "K" in fields[1]:
                keys[float(fields[0])] = packet
            packet += 1
        if proc.wait() or not keys:
            raise ValueError("Cannot read keyframes")
    return keys


@lru_cache(maxsize=1)
def viewer():
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    executable = Path(folder.name) / "review"
    subprocess.run(["swiftc", Path(__file__).with_name("Review.swift"), "-o", executable],
                   check=True)
    return executable


def review(path, dest, start, end, duration, fps, keys, reasons, batch):
    points = sorted({0., duration, *(k for k in keys if 0 < k < duration)})
    plan = dict(**batch, path=str(path), output=dest.name, start=start, end=end, duration=duration,
                fps=fps, points=points,
                head=f"Start suggestion   −{start:.3f}s   •   {reasons[0]}",
                tail=f"End suggestion   −{duration-end:.3f}s   •   {reasons[1]}")
    with tempfile.TemporaryDirectory() as folder:
        if plan.get("proxy"):
            # AVFoundation may not recognize the LRF extension.
            alias = Path(folder) / "review.mp4"
            alias.symlink_to(plan["proxy"])
            plan["proxy"] = str(alias)
        result = subprocess.run([viewer()], input=json.dumps(plan), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    if not result.stdout.strip():
        return None
    a, b = json.loads(result.stdout)
    if a not in points or b not in points or b-a < .5 or (a == 0 and b == duration):
        raise ValueError("Invalid selection")
    return a, b


def export(path, dest, info, start, end, count):
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        temp = Path(folder) / dest.name
        args = command("ffmpeg", path)
        args[-2:-2] = ["-nostdin", "-xerror", "-ss", str(start)]
        if count is not None:
            args += ["-t", str(end - start), "-frames:v", str(count)]
        subprocess.run(args + ["-map", "0:V:0", "-map", "0:a?", "-map_metadata", "0",
                               "-c", "copy", str(temp)], check=True, stderr=subprocess.DEVNULL)
        result = probe(temp)
        actual = float(result["duration"])
        if (any(result.get(k) != info.get(k) for k in
                ("width", "height", "codec_name", "pix_fmt"))
                or abs(actual - (end - start)) > .51 / info["fps"]):
            raise ValueError("Output verification failed")
        os.link(temp, dest)
        return actual


def report(**data):
    print(json.dumps(data, separators=(",", ":")), flush=True)


def prepare(path, args, progress):
    dest = path.with_name(path.stem + "_trimmed" + path.suffix)
    if dest.parent.is_symlink() or dest.exists() or dest.is_symlink():
        return "existing output or linked directory"
    original = fingerprint(path)
    hit = False
    info, _ = cached_probe(path)
    duration = float(info["duration"])
    fps = info["fps"]
    if fps < 2 or duration < args.minimum:
        return "short or unknown rate"
    selected = select(path, info, args.original or args.mode == "auto")
    used_proxy = False
    if args.begin is not None:
        a, b, reasons = args.begin, args.until, ["requested range"] * 2
    elif args.start is not None or args.end is not None:
        a, b, reasons = args.start or 0, duration - (args.end or 0), ["requested fixed trim"] * 2
    else:
        if info["r_frame_rate"] != info["avg_frame_rate"]:
            return "variable or uncertain frame rate"
        if selected[2] == "matched":
            proxy, meta, _ = selected
            seconds = float(meta["duration"])
            try:
                (a, b, reasons), hit = cached(
                    proxy, fingerprint(proxy), seconds, meta["fps"],
                    lambda: smart(proxy, meta["fps"], seconds, progress))
                # Verify every suggested removal against the full-rate original.
                if a == 0 and b == seconds:
                    b = duration
                    used_proxy = True
            except (SystemExit, OSError, ValueError, cv2.error):
                selected = (path, info, "decode failed")
        if not used_proxy:
            (a, b, reasons), hit = cached(
                path, original, duration, fps, lambda: smart(path, fps, duration, progress))
    return dest, original, info, a, b, reasons, hit, selected, used_proxy


def process(path, args, prepared, index, batch):
    if isinstance(prepared, str):
        return report(skip=prepared)
    dest, original, info, a, b, reasons, hit, selected, used_proxy = prepared
    if original != fingerprint(path):
        raise ValueError("Source changed since analysis")
    duration = float(info["duration"])
    fps = info["fps"]
    display = dict(index=index, total=batch.total, statusPath=str(batch.status),
                   width=info["width"], height=info["height"], cached=hit)
    if selected[2] == "matched":
        current = select(path, info)
        if current[2] == "matched" and current[:2] == selected[:2]:
            display["proxy"] = str(current[0])
        else:
            selected = (path, info, "proxy changed")
    report(resolution=[info["width"], info["height"]], cached=hit,
           screened_on="LRF" if used_proxy else "original", playback=describe(selected))
    manual = args.mode == "manual" and not args.dry_run
    if not 0 <= a < b <= duration or (not manual and a == 0 and b == duration):
        return report(skip="invalid or unchanged")
    keys = keyframes(path)
    # Round outwards so the requested footage stays in the result.
    start = max([0.] + [k for k in keys if k <= a + .00001])
    end = min([duration] + [k for k in keys if k >= b - .00001])
    if (not manual and start == 0 and end == duration) or end - start < .5:
        return report(skip="no usable keyframe cut")
    report(duration=duration, requested=[a, b], proposed=[start, end], reasons=reasons)
    if args.dry_run:
        return
    if manual:
        choice = review(path, dest, start, end, duration, fps, keys, reasons, display)
        if choice is None:
            return report(skip="declined")
        start, end = choice
        report(approved=[start, end])
    if original != fingerprint(path):
        raise ValueError("Source changed")
    count = keys[end] - keys.get(start, 0) if end < duration else None
    actual = export(path, dest, info, start, end, count)
    report(saved=str(dest), video_seconds=actual, verified_resolution=[info["width"], info["height"]])
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--start", type=seconds, help="remove from head")
    p.add_argument("--end", type=seconds, help="remove from tail")
    p.add_argument("--from", dest="begin", type=seconds)
    p.add_argument("--to", dest="until", type=seconds)
    p.add_argument("--minimum", type=seconds, default=0, help="minimum source length")
    p.add_argument("--mode", choices=["manual", "auto"])
    p.add_argument("--original", action="store_true", help="Bypass LRF analysis and playback")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if (args.begin is None) != (args.until is None) or (
            args.begin is not None and (args.start is not None or args.end is not None)):
        p.error("Use --from and --to together, separately from --start/--end")
    if not args.mode and not args.dry_run:
        choice = input("Approve each trim with playback? [Y/auto] ").strip().lower()
        args.mode = "auto" if choice == "auto" else "manual"
    source = args.input.absolute()
    paths = sorted(source.iterdir()) if source.is_dir() else [source]
    files = [f for f in paths if f.suffix.lower() in (".mp4", ".mov")
             and not f.stem.lower().endswith("_trimmed")
             and not f.is_symlink() and f.is_file()]
    if not files:
        p.error("No local MOV or MP4 files")
    loading = viewer if args.mode == "manual" and not args.dry_run else None
    errors = saved = 0
    with tempfile.TemporaryDirectory() as folder:
        batch = Batch(files, lambda path, update: prepare(path, args, update),
                      Path(folder) / "progress")
        try:
            for i, path in enumerate(files, 1):
                report(file=path.name, index=i, total=len(files))
                try:
                    prepared = batch.result(i, loading)
                    if process(path, args, prepared, i, batch):
                        saved += 1
                except (SystemExit, OSError, subprocess.SubprocessError, ValueError, KeyError) as err:
                    report(error=str(err) if isinstance(err, (SystemExit, ValueError)) else type(err).__name__)
                    errors += 1
        finally:
            batch.close()
    report(completed=len(files), exports=saved, errors=errors)
    return int(bool(errors))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (EOFError, KeyboardInterrupt):
        sys.exit(130)

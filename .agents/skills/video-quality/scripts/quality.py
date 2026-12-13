"""Screen unpadded local frames for exposure and detail issues."""
from pathlib import Path
import subprocess
import sys
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-inspector/scripts"))
from library import batch, parser
from local_cache import ROOT, fingerprint, remember
from metadata import command
from companion import select, describe

MODES = {"quick": 4, "balanced": 12, "detailed": 30}
WEIGHTS = np.array([.2126, .7152, .0722], dtype=np.float32)


def frame(path, t):
    # FFmpeg autorotates before scaling. PPM carries the resulting width and height.
    for hardware in (True, False):
        args = command("ffmpeg", path, hardware)
        args[-2:-2] = ["-ss", str(t)]
        proc = subprocess.run(args + ["-nostdin", "-map", "0:V:0", "-frames:v", "1",
            "-vf", "scale=480:480:force_original_aspect_ratio=decrease",
            "-pix_fmt", "rgb48be", "-c:v", "ppm", "-f", "image2pipe", "pipe:1"],
            capture_output=True)
        if not proc.returncode and proc.stdout:
            image = cv2.imdecode(np.frombuffer(proc.stdout, np.uint8), cv2.IMREAD_UNCHANGED)
            if image is not None and image.dtype == np.uint16:
                return image[:, :, ::-1].astype(np.float32) / 65535
    raise ValueError(f"Could not sample frame at {t:.3f}s")


def measure(x):
    y = np.asarray(x, dtype=np.float32) @ WEIGHTS
    p05, median, p95 = np.percentile(y, [5, 50, 95])
    saturation = cv2.cvtColor(np.asarray(x, dtype=np.float32), cv2.COLOR_RGB2HSV)[:, :, 1]
    return dict(median_luma=float(median), p05_luma=float(p05), p95_luma=float(p95),
                median_saturation=float(np.median(saturation)),
                near_white_fraction=float(np.mean(y > .99)),
                near_black_fraction=float(np.mean(y < .01)),
                sharpness_proxy=float(cv2.Laplacian(y, cv2.CV_32F).var()))


def collect(path, times, convert):
    rows = []
    histogram = np.zeros(4096, dtype=np.int64)
    neutral_sum = np.zeros(3)
    count = 0
    for t in times:
        image = np.asarray(convert(frame(path, t)), dtype=np.float32)
        rows.append(dict(time=float(t), **measure(image)))
        pixels = image[::4, ::4].reshape(-1, 3)
        y = pixels @ WEIGHTS
        histogram += np.histogram(y, 4096, range=(0, 1))[0]
        neutral = pixels[(y > .2) & (y < .8) & (np.ptp(pixels, axis=1) < .12)]
        neutral_sum += neutral.sum(axis=0, dtype=float)
        count += len(neutral)
    median = (np.searchsorted(histogram.cumsum(), histogram.sum()/2) + .5) / 4096
    return dict(samples=rows, median=float(median), neutral_sum=neutral_sum.tolist(), count=count)


def measurements(path, info, args, convert=lambda x: x, conversion="source"):
    n = args.samples if args.samples is not None else MODES[args.mode]
    if not 1 <= n <= 100:
        raise ValueError("Use 1 to 100 samples")
    duration = float(info.get("duration") or info["container"]["duration"])
    times = np.linspace(0, max(0, duration-max(.25, 1/max(1, info["fps"]))), n)
    return remember(ROOT / f"samples-{n}-{conversion}", path, [2, fingerprint(path)],
                    lambda: collect(path, times, convert),
                    lambda d: len(d["samples"]) == n and len(d["neutral_sum"]) == 3
                    and 0 <= d["median"] <= 1 and d["count"] >= 0)


def screen_samples(path, info, args):
    selected = select(path, info, args.original)
    if selected[2] == "matched":
        try:
            data, hit = measurements(selected[0], selected[1], args)
            return data, hit, describe(selected)
        except (OSError, ValueError, cv2.error):
            selected = (path, info, "decode failed")
    data, hit = measurements(path, info, args)
    return data, hit, describe(selected)


def screen(path, folder, report, args):
    data, hit, analyzed = screen_samples(path, report["metadata"], args)
    rows = data["samples"]
    flagged = 0
    advice = set()
    for row in rows:
        flags = []
        if row["near_black_fraction"] >= .2 or row["median_luma"] < .1:
            flags.append("dark")
            advice.add("Check shadows and intentional fades")
        if row["near_white_fraction"] >= .05 or row["median_luma"] > .9:
            flags.append("bright")
            advice.add("Review highlights on scopes")
        if row["sharpness_proxy"] < .0003:
            flags.append("low_detail")
            advice.add("Check focus at full size and consider flat subjects")
        row["flags"] = flags
        flagged += bool(flags)
    summary = dict(score=round(100*(1-flagged/len(rows))), flagged=flagged,
                   samples_checked=len(rows), cached=hit, analyzed=analyzed)
    report.update(samples=rows, recommendations=sorted(advice), **summary)
    return summary


if __name__ == "__main__":
    cli = parser(__doc__, sampling=True)
    cli.add_argument("--original", action="store_true", help="Bypass LRF screening")
    raise SystemExit(batch(cli.parse_args(), screen))

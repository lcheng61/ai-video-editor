"""Native, coded-orientation crops. All spatial metrics use source pixels."""

import subprocess

import cv2
import numpy as np
from dimensions import spatial
from metadata import command
from color_engine.core import WEIGHTS


def regions(width, height):
    w, h = min(256, width) // 2 * 2, min(256, height) // 2 * 2
    if min(w, h) < 32:
        raise ValueError("Spatial inspection needs at least 32 pixels on each axis")
    # Preserve codec grid phase for blocking tests.
    return list(
        dict.fromkeys(
            (int((width - w) * f) // 16 * 16, int((height - h) * f) // 16 * 16, w, h)
            for f in (0.5, 0.15, 0.85)
        )
    )


def crops(path, second, boxes):
    args = command("ffmpeg", path)
    args[-2:-2] = ["-noautorotate", "-ss", str(second)]
    n = len(boxes)
    parts = [f"[0:V:0]split={n}" + "".join(f"[v{i}]" for i in range(n))]
    for i, (x, y, w, h) in enumerate(boxes):
        parts.append(f"[v{i}]crop={w}:{h}:{x}:{y}:exact=1[c{i}]")
    parts.append(
        "".join(f"[c{i}]" for i in range(n))
        + (f"vstack={n}" if n > 1 else "null")
        + "[out]"
    )
    data = subprocess.run(
        args
        + [
            "-nostdin",
            "-filter_complex",
            ";".join(parts),
            "-map",
            "[out]",
            "-frames:v",
            "1",
            "-pix_fmt",
            "rgb48le",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        capture_output=True,
    )
    if data.returncode or len(data.stdout) != n * w * h * 6:
        raise ValueError(f"Cannot decode native regions at {second:.4f}s")
    return (
        np.frombuffer(data.stdout, dtype="<u2").reshape(n, h, w, 3).astype(np.float32)
        / 65535
    )


def staircase(delta):
    mag = np.abs(delta)
    # Count moderate steps between flat plateaus inside locally monotone ramps.
    step = mag[:, 3:-3]
    left = mag[:, :-6] + mag[:, 1:-5] + mag[:, 2:-4]
    right = mag[:, 4:-2] + mag[:, 5:-1] + mag[:, 6:]
    plateaus = (step >= 2) & (step <= 24) & (left < 1.5) & (right < 1.5)
    signed = cv2.boxFilter(delta, cv2.CV_32F, (31, 1), normalize=False)
    total = cv2.boxFilter(mag, cv2.CV_32F, (31, 1), normalize=False)
    ramp = (np.abs(signed) > 0.9 * total) & (total < 70) & (total >= 5)
    band = float((plateaus & ramp[:, 3:-3]).mean())
    return band


def directional(y):
    """Estimate 8/16 grid discontinuities, staircase gradients and edge rebounds."""
    delta = np.diff(y, axis=1)
    mag = np.abs(delta)
    pos = np.arange(1, y.shape[1])
    block = 0.0
    for period in (8, 16):
        edge = pos % period == 0
        if edge.sum() < 3:
            continue
        # Require repeated boundaries, avoiding one strong architectural edge.
        on = np.median(mag[:, edge].mean(axis=0))
        off = mag[:, ~edge].mean()
        block = max(block, float((on - off) / (off + 1)))
    band = staircase(delta)
    # Opposite-sign derivative beside a large edge is possible ringing.
    center = delta[:, 4:-4]
    # Flat shoulders distinguish isolated edges from grain or dense texture.
    shoulders = mag[:, :-8] + mag[:, 1:-7] + mag[:, 7:-1] + mag[:, 8:]
    strong = (np.abs(center) > 50) & (shoulders < 12)
    bounce = np.maximum.reduce(
        [
            -np.sign(center) * a
            for a in (delta[:, 2:-6], delta[:, 3:-5], delta[:, 5:-3], delta[:, 6:-2])
        ]
    )
    halo = (
        float(np.mean(bounce[strong] > 0.12 * np.abs(center[strong])))
        if strong.sum() >= 32
        else None
    )
    return block, band, halo


def measure(rgb):
    gray = (rgb @ WEIGHTS * 255).astype(np.float32)
    noise = spatial(rgb, gray)["noise_residual"]
    directions = [directional(gray), directional(gray.T)]
    # Detect isoluminant color staircases as well as neutral ramps.
    opponent = (rgb[..., 0] - rgb[..., 2]).astype(np.float32) * 127.5
    green = (rgb[..., 1] * 255 - gray).astype(np.float32)
    chromatic = max(
        staircase(np.diff(axis, axis=1))
        for channel in (opponent, green)
        for axis in (channel, channel.T)
    )
    dx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, scale=0.125)
    dy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, scale=0.125)
    gx, gy = float(np.mean(dx**2)), float(np.mean(dy**2))
    energy = gx + gy
    lap = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    rebounds = [h for _, _, h in directions if h is not None]
    return dict(
        detail=lap,
        sharpness=lap / energy if energy > 1 else None,
        directional_bias=abs(gx - gy) / energy if energy > 1 else None,
        noise=noise,
        blocking=max(d[0] for d in directions),
        banding=max(chromatic, *(d[1] for d in directions)),
        halo=max(rebounds, default=None),
    )


def inspect(path, m, n):
    boxes = regions(m["width"], m["height"])
    duration = m["duration"]
    if not duration or not m["fps"]:
        raise ValueError("No reliable sampling duration or frame rate")
    times = np.minimum(
        (np.arange(n) + 0.5) * duration / n, max(0, duration - 1 / m["fps"])
    )
    rows = []
    for t in np.unique(times):
        values = [measure(x) for x in crops(path, float(t), boxes)]
        rows.append(dict(seconds=float(t), regions=values))
    summary = {}
    for key in rows[0]["regions"][0]:
        values = [r[key] for row in rows for r in row["regions"] if r[key] is not None]
        summary[key] = float(np.median(values)) if values else None
    return dict(status="measured", boxes=boxes, frames=rows, median=summary)


ADVICE = {
    "banding": "Examine smooth gradients for visible steps at 100% and verify bit depth.",
    "blocking": "Inspect grid boundaries and source texture before changing compression.",
    "halo": "Inspect ringing and sharpening around high-contrast edges.",
    "sharpness": "Inspect soft focus, motion blur and intended depth of field.",
    "noise": "Check whether grain in flat areas is intentional.",
}


def findings(data, thresholds):
    for key, threshold in thresholds.items():
        for frame in data["frames"]:
            samples = [
                (i, r[key])
                for i, r in enumerate(frame["regions"])
                if r[key] is not None
            ]
            if not samples:
                continue
            index, value = (min if key == "sharpness" else max)(
                samples, key=lambda item: item[1]
            )
            if value < threshold if key == "sharpness" else value > threshold:
                yield dict(
                    metric=key,
                    severity="informational",
                    confidence="low",
                    measurement=dict(
                        value=value, threshold=threshold, box=data["boxes"][index]
                    ),
                    start=frame["seconds"],
                    end=frame["seconds"],
                    action=ADVICE[key],
                )

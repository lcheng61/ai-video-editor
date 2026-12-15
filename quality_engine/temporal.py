"""Content screening at original cadence with bounded feature history."""

from collections import deque
import subprocess
import tempfile

import cv2
import numpy as np
from analyze import measure as track
from metadata import command

WIDTH, HEIGHT = 160, 90
LIMIT = 100
ACTIONS = {
    "freeze": "Check for a held frame or intentional pause in motion.",
    "duplicate": "Check frame cadence and any deliberate frame repetition.",
    "black_interval": "Review the abrupt blackout against the edit.",
    "flicker": "Inspect pulsing light or automatic exposure.",
    "color_pulse": "Inspect changing illumination or white balance.",
    "exposure_step": "Check intended lighting and exposure continuity.",
    "color_step": "Check intended lighting and grade continuity.",
    "temporal_noise": "Inspect moving grain and sensor noise at full resolution.",
    "detail_drop": "Check focus, motion and texture at full resolution.",
}


def scan(path, clock, cfg, signatures=None):
    for hardware in (True, False):
        try:
            stream = frames(path, clock, hardware)
            if signatures is not None:
                from .alignment import capture

                stream = capture(stream, signatures)
            result = inspect(stream, cfg)
            result["decoder_request"] = "videotoolbox" if hardware else "software"
            return result
        except ValueError:
            if not hardware:
                raise


def frames(path, clock, hardware, width=WIDTH, height=HEIGHT):
    args = command("ffmpeg", path, hardware)
    args[-2:-2] = ["-noautorotate"]
    args += [
        "-nostdin",
        "-map",
        "0:V:0",
        "-vf",
        f"scale={width}:{height}:flags=area",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "rgb48le",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    size = width * height * 6
    clock.seek(0)
    with (
        tempfile.TemporaryFile() as err,
        subprocess.Popen(args, stdout=subprocess.PIPE, stderr=err) as proc,
    ):
        try:
            for stamp in clock:
                packet = proc.stdout.read(size)
                if len(packet) != size:
                    raise ValueError("Too few temporal frames")
                yield (
                    float(stamp),
                    np.frombuffer(packet, dtype="<u2")
                    .reshape(height, width, 3)
                    .astype(np.float32)
                    / 257,
                )
            if proc.stdout.read(1) or proc.wait():
                raise ValueError("Temporal stream did not match decoded timestamps")
        finally:
            if proc.poll() is None:
                proc.kill()


def pair(previous, current, window):
    """Compare motion-aligned structure and robust tile color changes."""
    a, x = previous
    b, y = current
    shift = track(y, x, None, np.zeros(6), window)
    dx, dy = np.rint(shift).astype(int) if shift is not None else (0, 0)
    if abs(dx) > WIDTH // 3 or abs(dy) > HEIGHT // 3:
        dx = dy = 0

    def overlap(image, i, j):
        return image[max(0, j) : HEIGHT + min(0, j), max(0, i) : WIDTH + min(0, i)]

    diff = overlap(b, dx, dy) - overlap(a, -dx, -dy)
    tiles = cv2.resize(diff, (8, 5), interpolation=cv2.INTER_AREA).reshape(-1, 3)
    bias = np.median(tiles, axis=0)
    residual = diff - bias
    error = float(np.mean(np.abs(residual)))
    coherent = np.mean(np.max(np.abs(tiles - bias), axis=1) < 10) >= 0.75
    # Global light shifts preserve structure. Large incoherent changes reset history.
    cut = False
    if error > 22:
        old, new = overlap(x, -dx, -dy), overlap(y, dx, dy)
        correlation = np.mean((old - old.mean()) * (new - new.mean())) / max(
            float(old.std() * new.std()), 1.0
        )
        cut = not coherent or correlation < 0.35
    noise = float(np.median(np.abs(residual)))
    brightness = float(bias @ [0.2126, 0.7152, 0.0722])
    tint = bias - bias.mean()
    return cut, coherent, brightness, tint, noise, error


def inspect(stream, cfg):
    events = []
    cuts = []
    count = total_cuts = omitted = 0
    window = cv2.createHanningWindow((WIDTH, HEIGHT), cv2.CV_32F)
    previous = last = still = black = None
    moving = False
    changes = deque(maxlen=5)
    detail = deque(maxlen=6)
    means = deque(maxlen=3)
    noise_sum = noise_count = 0

    def add(kind, start, end, evidence):
        nonlocal omitted
        for e in reversed(events[-10:]):
            if e["metric"] == kind and start <= e["end"] + 0.08:
                e["end"] = end
                e["measurement"]["observations"] += 1
                return
        if len(events) >= LIMIT:
            omitted += 1
            return
        events.append(
            dict(
                metric=kind,
                start=start,
                end=end,
                severity="warning"
                if kind in ("freeze", "flicker", "color_pulse", "black_interval")
                else "informational",
                confidence="medium"
                if kind in ("freeze", "flicker", "color_pulse")
                else "low",
                measurement=dict(evidence, observations=1),
                action=ACTIONS[kind],
            )
        )

    for t, rgb in stream:
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        current = (rgb, gray)
        count += 1
        mean = float(gray.mean())
        dark = mean < 4 and gray.std() < 3
        if previous is not None:
            if t <= last:
                raise ValueError("No increasing timestamp correspondence")
            raw = float(np.mean(np.abs(rgb - previous[0])))
            if dark and black is None and means[-1] > 35:
                black = (t, means[-1])
            if not dark and black is not None:
                if mean > 35:
                    add(
                        "black_interval", black[0], t, dict(before=black[1], after=mean)
                    )
                black = None
            cut, coherent, dy, tint, noise, error = pair(previous, current, window)
            if cut or dark or black is not None or means[-1] < 5:
                if cut:
                    total_cuts += 1
                    if len(cuts) < LIMIT:
                        cuts.append(t)
                changes.clear()
                detail.clear()
                still = None
                moving = False
            else:
                if raw < cfg["repeat_mae"]:
                    if still is None and moving:
                        still = (last, 1)
                    elif still:
                        still = (still[0], still[1] + 1)
                else:
                    if still and raw > 2:
                        start, repeats = still
                        add(
                            "freeze"
                            if last - start >= cfg["freeze_seconds"]
                            else "duplicate",
                            start,
                            t,
                            dict(repeats=repeats, mae_limit=cfg["repeat_mae"]),
                        )
                    still = None
                    moving = raw > 2
                if coherent:
                    changes.append((last, dy, tint, noise))
                    noise_sum += noise
                    noise_count += 1
                    if len(changes) >= 4:
                        rows = list(changes)[-4:]
                        brightness = np.array([r[1] for r in rows])
                        color = np.array([r[2] for r in rows])
                        for kind, values, threshold in (
                            ("flicker", brightness, cfg["pulse"]),
                            (
                                "color_pulse",
                                color[:, np.argmax(np.ptp(color, axis=0))],
                                cfg["color_pulse"],
                            ),
                        ):
                            if (
                                np.all(values[:-1] * values[1:] < 0)
                                and np.min(abs(values)) >= threshold
                            ):
                                add(
                                    kind,
                                    rows[0][0],
                                    t,
                                    dict(
                                        min_swing=float(np.min(abs(values))),
                                        threshold=threshold,
                                    ),
                                )
                        if min(r[3] for r in rows) > cfg["temporal_noise"]:
                            add(
                                "temporal_noise",
                                rows[0][0],
                                t,
                                dict(
                                    median_residual=noise,
                                    threshold=cfg["temporal_noise"],
                                ),
                            )
                    if len(changes) == 5:
                        for kind, idx, threshold in (
                            ("exposure_step", 1, cfg["light_step"]),
                            ("color_step", 2, cfg["tint_step"]),
                        ):
                            levels = [float(np.max(np.abs(r[idx]))) for r in changes]
                            if (
                                levels[2] > threshold
                                and max(levels[:2] + levels[3:]) < 5
                            ):
                                add(
                                    kind,
                                    changes[2][0],
                                    changes[3][0],
                                    dict(step=levels[2], threshold=threshold),
                                )
                else:
                    changes.clear()
                strength = float(cv2.Laplacian(gray, cv2.CV_32F).var())
                detail.append((t, strength))
                if len(detail) == 6 and error < 12 and coherent:
                    before = min(r[1] for r in list(detail)[:3])
                    after = max(r[1] for r in list(detail)[3:])
                    if before > 80 and after < before * 0.18 and abs(dy) < 4:
                        add(
                            "detail_drop",
                            detail[2][0],
                            t,
                            dict(before=before, after=after),
                        )
        previous, last = current, t
        means.append(mean)
    if not count:
        raise ValueError("Missing frame timestamps")
    return dict(
        status="measured",
        frames=count,
        analysis_size=[WIDTH, HEIGHT],
        cuts=cuts,
        cut_count=total_cuts,
        events=events,
        omitted=omitted,
        mean_aligned_residual=noise_sum / noise_count if noise_count else None,
    )

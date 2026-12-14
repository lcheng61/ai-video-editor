"""Bounded original sampling, explicit technical conversion and display statistics."""

import re
import subprocess
from types import SimpleNamespace

import cv2
import numpy as np
from advisor import capture
from catalog import check_conversion
from dimensions import spatial
from local_cache import fingerprint, remember
from metadata import command
from quality import frame
from scipy.cluster.vq import kmeans2

from . import CACHE
from .core import REC, WEIGHTS, Table, chroma, dump, identity
from .registry import metadata

QUANTILES = [1, 5, 10, 25, 50, 75, 90, 95, 99]
COUNTS = dict(quick=6, balanced=16, detailed=40, adaptive=16)


def camera(path, info, args):
    cfg = SimpleNamespace(
        profile=args.profile,
        preview=False,
        library=args.library,
        catalog=args.items,
        input_lut=args.input_lut,
    )
    settings = capture(path, info, cfg)
    if cfg.profile == "rec709":
        return identity, None, settings
    source = metadata(cfg.input_lut)
    source["recording_range"] = info.get("color_range")
    mode = cfg.recording_mode if cfg.recording_mode != "unrecognized" else None
    mode = mode or args.log_mode
    if args.log_mode and args.log_mode != mode:
        raise ValueError("Manual Log mode conflicts with original metadata")
    if not mode or source["input"] != mode or source["role"] != "technical":
        raise ValueError("Require a verified technical conversion and exact Log mode")
    check_conversion(source, cfg.model, mode)
    if not cfg.model:
        raise ValueError("Cannot verify the camera model for Log input")
    source["model"] = cfg.model
    if not source.get("source_url") and not (args.input_lut and source["model"]):
        raise ValueError("Use an explicitly verified camera transform")
    return Table(cfg.input_lut, expected=source["id"]).require_unit(), source, settings


def cuts(path):
    cmd = command("ffmpeg", path) + [
        "-nostdin",
        "-map",
        "0:V:0",
        "-an",
        "-vf",
        "fps=4,scale=256:-2,scdet=threshold=10,metadata=print:key=lavfi.scd.time:file=-",
        "-f",
        "null",
        "-",
    ]
    values = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as proc:
        for line in proc.stdout:
            if line.startswith("lavfi.scd.time="):
                values.append(float(line.split("=")[1]))
        if proc.wait():
            raise ValueError("Scene detection failed")
    return values


def samples(path, info, args):
    duration = float(info.get("duration") or info["container"]["duration"])
    fps = info["fps"] or 24
    last = max(0.0, duration - 1 / fps)
    boundaries = cuts(path) if args.shots or args.mode == "adaptive" else []
    edges = [0.0] + [t for t in boundaries if 0 < t < last] + [duration]
    if args.times:
        if len(args.times) > 100 or any(not 0 <= t <= last for t in args.times):
            raise ValueError("Use at most 100 sample times inside video")
        times = args.times
    else:
        n = args.samples or COUNTS[args.mode]
        if not 1 <= n <= 100:
            raise ValueError("Samples must be 1–100")
        times = np.linspace(0, last, n).tolist()
        if len(edges) > 2:
            mids = [(a + b) / 2 for a, b in zip(edges, edges[1:])]
            times += [
                mids[i]
                for i in np.linspace(
                    0, len(mids) - 1, min(len(mids), 100 - n), dtype=int
                )
            ]
    return sorted({min(last, round(t * fps) / fps) for t in times}), edges


def distribution(x):
    y = x @ WEIGHTS
    q = np.percentile(y, QUANTILES)
    mask = (chroma(x) < 0.085) & (y > 0.18) & (y < 0.8)
    neutral = np.median(x[mask], axis=0) if mask.any() else None
    return dict(
        percentiles=dict(zip(map(str, QUANTILES), q.tolist())),
        mean_rgb=x.mean(axis=0).tolist(),
        chroma=float(chroma(x).mean()),
        cast=(neutral - neutral.mean()).tolist() if neutral is not None else None,
        neutral_fraction=float(mask.mean()),
        shadow_detail=float(q[2] - q[0]),
        highlight_detail=float(q[-1] - q[-3]),
        near_white=float((y > 0.99).mean()),
        near_black=float((y < 0.01).mean()),
        channel_limits=float(((x <= 0) | (x >= 1)).any(axis=-1).mean()),
    )


def hist(x, limit=1):
    return np.histogram(x, bins=64, range=(0, limit))[0].tolist()


def analyze(path, info, args, technical):
    times, edges = samples(path, info, args)
    frames = {}

    def sample(t):
        raw = frame(path, t)
        rgb = technical(raw)
        flat = rgb.reshape(-1, 3)
        chosen = flat[np.linspace(0, len(flat) - 1, min(len(flat), 2048), dtype=int)]
        m = distribution(chosen)
        m.update(
            time=t,
            shot=int(np.searchsorted(edges, t, side="right") - 1),
            noise=spatial(rgb, (rgb @ WEIGHTS) * 255)["noise_residual"],
        )
        frames[t] = (m, chosen)

    for t in times:
        sample(t)
    if args.mode == "adaptive" and not args.times:
        for a, b in zip(times, times[1:]):
            if len(frames) >= 100:
                break
            if (
                b - a > 2 / max(1, info["fps"])
                and abs(
                    frames[b][0]["percentiles"]["50"]
                    - frames[a][0]["percentiles"]["50"]
                )
                > 0.08
            ):
                sample((a + b) / 2)
    rows, pixels = zip(*(frames[t] for t in sorted(frames)))
    x = np.concatenate(pixels)
    m = distribution(x)
    median = np.array([r["percentiles"]["50"] for r in rows])
    color = np.array([r["mean_rgb"] for r in rows])
    drift = float((color - color.mean(axis=1, keepdims=True)).std(axis=0).mean())
    hue = cv2.cvtColor(x.astype(np.float32).reshape(1, -1, 3), cv2.COLOR_RGB2HSV)[
        0, :, 0
    ]
    y = x @ WEIGHTS
    histograms = dict(
        luma=hist(y),
        rgb=[hist(x[:, i]) for i in range(3)],
        hue=hist(hue[chroma(x) > 0.05], 360),
        chroma=hist(chroma(x)),
    )
    small = x[:: max(1, len(x) // 5000)]
    k = min(6, len(np.unique(small, axis=0)))
    centers, indices = kmeans2(small, k, minit="++", seed=19)
    palette = [
        dict(rgb=v.tolist(), fraction=float((indices == i).mean()))
        for i, v in enumerate(centers)
    ]
    light = float(median.std())
    low = bool(np.median(median) < 0.23)
    protected = (
        low
        or light > 0.13
        or m["chroma"] > 0.32
        or (m["cast"] and max(map(abs, m["cast"])) > 0.022)
    )
    conf = min(1.0, m["neutral_fraction"] / 0.2) * min(1.0, len(rows) / 6)
    gain = (
        0
        if protected
        else float(np.clip((0.42 - np.median(median)) * 0.30, -0.055, 0.055))
    )
    return dict(
        metrics=m,
        frames=list(rows),
        boundaries=edges,
        histograms=histograms,
        palette=palette,
        temporal=dict(
            brightness_std=light,
            chromaticity_std=drift,
            consistency=float(np.exp(-5 * (light + drift))),
        ),
        inference=dict(
            low_light=low,
            protect_lighting=bool(protected),
            wb_confidence=conf,
            display_mid_adjustment=gain,
            scene_exposure_ev=None,
        ),
        domain="BT.709 display RGB gamma 2.4 after technical conversion",
        limits="Sampled display levels. Sensor exposure, temperature and recoverable detail are unknown.",
    )


def profile(path, info, args, technical, base, folder=None):
    key = [
        3,
        fingerprint(path),
        base["id"] if base else REC,
        args.mode,
        args.shots,
        args.samples,
        args.times,
    ]
    data, hit = remember(
        CACHE / "profiles",
        path,
        key,
        lambda: analyze(path, info, args, technical),
        lambda d: bool(d["frames"]),
    )
    pixel = info.get("pix_fmt", "")
    depth = re.search(r"(?:p|gray|rgb|gbr)(9|10|12|14|16)(?:le|be)", pixel)
    data.update(
        metadata=info,
        bit_depth=int(depth[1])
        if depth
        else (
            8
            if pixel in ("yuv420p", "yuvj420p", "yuv422p", "yuv444p", "rgb24")
            else None
        ),
        cache_hit=hit,
        baseline=base,
    )
    if folder:
        dump(folder / "video_profile.json", data)
        for key in ("frames", "histograms", "palette"):
            dump(folder / (key + ".json"), data[key])
        dump(
            folder / "technical_quality.json",
            {k: data[k] for k in ("metrics", "temporal", "inference", "limits")},
        )
    return data


def held_out_pixels(path, data):
    # Pixel coordinates and frames never enter the persistent cache.
    rows = data["frames"]
    indices = np.linspace(0, len(rows) - 1, min(len(rows), 24), dtype=int)
    images = []
    times = []
    for i in indices:
        t = rows[i]["time"]
        x = frame(path, t).reshape(-1, 3)
        images.append(x[np.linspace(0, len(x) - 1, 384, dtype=int)])
        times.append(t)
    pixels = np.stack(images)
    hold = np.arange(len(pixels)) % 3 == 2
    return (
        pixels[~hold],
        pixels[hold],
        dict(training=np.array(times)[~hold], held_out=np.array(times)[hold]),
    )

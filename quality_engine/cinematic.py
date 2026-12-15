"""Compare two explicitly matched edits on a shared decoded timeline."""

import argparse
import json
import math
import os
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from color_engine.core import WEIGHTS, dump, sha
from color_engine.profiler import camera, distribution
from color_engine.registry import scan

from . import SKILL, integrity, temporal

PARTS = ("development", "selection", "final")


def plan(count, length):
    if length < 12 or length > 120 or count < 3 * length:
        raise ValueError("Need three disjoint windows of 12 to 120 frames each")
    return {
        name: range(start, start + length)
        for name, start in zip(PARTS, (0, (count - length) // 2, count - length))
    }


def align(left, right):
    previous = -1
    for i, (a, b) in enumerate(zip(left, right, strict=True)):
        t = float(a)
        if not math.isfinite(t) or t <= previous or t < 0 or t != float(b):
            raise ValueError(f"Unmatched or ambiguous decoded timestamp at frame {i}")
        previous = t


def attributes(frames):
    """Display-code observations. No inferred aesthetic rating."""
    pooled = []
    shifts = []
    last = None
    hue_mass = np.zeros(12)
    for rgb in frames:
        x = rgb.astype(np.float32)
        d = distribution(x.reshape(-1, 3))
        y = (x @ WEIGHTS).astype(np.float32)
        # Edge-energy centroid is a location cue, independent of object labels.
        edge = cv2.magnitude(
            cv2.Sobel(y, cv2.CV_32F, 1, 0), cv2.Sobel(y, cv2.CV_32F, 0, 1)
        )
        moments = cv2.moments(edge)
        row = {
            "luma_p50": d["percentiles"]["50"],
            "range_p90_p10": float(np.percentile(y, 90) - np.percentile(y, 10)),
            "near_white": d["near_white"],
            "near_black": d["near_black"],
            "chroma": d["chroma"],
            "outside_unit": float(((x < 0) | (x > 1)).any(axis=-1).mean()),
        }
        if moments["m00"] > 1e-3:
            for k, axis, size in [
                ("edge_x", "m10", y.shape[1]),
                ("edge_y", "m01", y.shape[0]),
            ]:
                row[k] = moments[axis] / moments["m00"] / (size - 1)
        hsv = cv2.cvtColor(np.clip(x, 0, 1), cv2.COLOR_RGB2HSV)
        hue_mass += np.histogram(
            hsv[..., 0], 12, (0, 360), weights=hsv[..., 1] * hsv[..., 2]
        )[0]
        pooled.append(row)
        if last is not None and min(last.std(), y.std()) > 0.01:
            (dx, dy), response = cv2.phaseCorrelate(last, y)
            if response > 0.25 and np.isfinite([dx, dy]).all():
                shifts.append(math.hypot(dx, dy) / math.hypot(*y.shape))
        last = y
    out = {
        k: float(np.mean([m[k] for m in pooled if k in m]))
        for k in set().union(*pooled)
    }
    out.update(
        motion_median=float(np.median(shifts)) if shifts else None,
        tracked_pairs=len(shifts),
        depth=None,
        mood=None,
        edge_frames=sum("edge_x" in m for m in pooled),
    )
    out["hue_fraction"] = (
        (hue_mass / hue_mass.sum()).tolist() if hue_mass.sum() > 1e-3 else None
    )
    return out


def inspect(path, clock, args, profile):
    meta = integrity.inspect(path, True)
    if (
        meta["rotation"]
        or meta.get("sample_aspect_ratio") not in ("1:1", None)
        or meta.get("color_primaries") not in (None, "bt709")
    ):
        raise ValueError("Require upright square pixels with compatible SDR primaries")
    opts = argparse.Namespace(
        profile=profile,
        items=scan([args.library])[0] if profile == "auto" else {},
        library=args.library,
        input_lut=None,
        log_mode=None,
    )
    convert, base, _ = camera(path, meta, opts)
    audit = integrity.decode(path, meta, clock)
    state = audit["streams"][meta["index"]]
    if (
        audit["status"] != "pass"
        or audit["count_mismatch"]
        or audit["non_increasing"]
        or state["missing"]
        or audit["gaps"]
    ):
        raise ValueError("Decode or frame accounting failed")
    clock.seek(0)
    return {
        "sha256": meta["sha256"],
        "stream": meta["index"],
        "count": state["count"],
        "size": [meta["width"], meta["height"]],
        "conversion": base["id"] if base else "Rec.709",
        "start": state["start"],
    }, convert


def screen(path, clock, convert, windows, size):
    cfg = json.loads((SKILL / "configs/professional.json").read_text())
    wanted = {i for w in windows.values() for i in w}
    selected = {}

    def stream():
        for i, (stamp, rgb) in enumerate(temporal.frames(path, clock, False, *size)):
            x = np.asarray(convert(rgb / 255), dtype=np.float32)
            if x.shape != rgb.shape or not np.isfinite(x).all():
                raise ValueError("Invalid converted frame")
            if i in wanted:
                selected[i] = (stamp, x)
            yield (
                stamp,
                cv2.resize(
                    x, (temporal.WIDTH, temporal.HEIGHT), interpolation=cv2.INTER_AREA
                )
                * 255,
            )

    report = temporal.inspect(stream(), cfg)
    if report["cut_count"] > len(report["cuts"]):
        raise ValueError("Too many cuts. Compare shorter segments.")
    return selected, report


def compare(args):
    start = time.perf_counter()
    with tempfile.TemporaryFile(mode="w+") as a, tempfile.TemporaryFile(mode="w+") as b:
        left, fa = inspect(args.original, a, args, args.profile)
        right, fb = inspect(args.candidate, b, args, args.candidate_profile)
        if left["size"] != right["size"] or left["count"] != right["count"]:
            raise ValueError("Resolution or frame count differs")
        align(a, b)
        windows = plan(left["count"], args.frames)
        size = tuple(max(2, round(320 * d / max(left["size"]))) for d in left["size"])
        x, tx = screen(args.original, a, fa, windows, size)
        y, ty = screen(args.candidate, b, fb, windows, size)
    results = {}
    for name, indices in windows.items():
        times = [x[i][0] for i in indices]
        row = {"ordinals": list(indices), "seconds": times}
        if any(times[0] < cut <= times[-1] for cut in tx["cuts"] + ty["cuts"]):
            row.update(status="unavailable", reason="Window crosses a detected cut")
        else:
            row.update(
                status="measured",
                original=attributes(x[i][1] for i in indices),
                candidate=attributes(y[i][1] for i in indices),
            )
            row["candidate_minus_original"] = {
                k: row["candidate"][k] - row["original"][k]
                for k in (
                    "luma_p50",
                    "range_p90_p10",
                    "chroma",
                    "outside_unit",
                    "near_black",
                    "near_white",
                )
            }
        results[name] = row
    if any(
        sha(path) != data["sha256"]
        for path, data in [(args.original, left), (args.candidate, right)]
    ):
        raise ValueError("Input changed during comparison")
    models = {}
    if args.models:
        from .judges import judge

        if results["final"]["status"] == "measured":
            pair = np.stack(
                [
                    [np.clip(store[i][1], 0, 1) for i in windows["final"]]
                    for store in (x, y)
                ]
            )
            models = judge(args, pair)
        else:
            models = {
                k: {"status": "unavailable", "reason": "Final window crosses a cut"}
                for k in args.models
            }
    return {
        "original": left,
        "candidate": right,
        "windows": results,
        "analysis_size": size,
        "models": models,
        "temporal": {"original": tx, "candidate": ty},
        "seconds": time.perf_counter() - start,
        "scope": "Aligned SDR observations only. Common edit confirmed by caller. No approval.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("original", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--same-edit", action="store_true", required=True)
    for key in ("--profile", "--candidate-profile"):
        p.add_argument(key, choices=["auto", "rec709"], default="auto")
    p.add_argument("--library", type=Path, default=Path.home() / "LUTs")
    p.add_argument("--frames", type=int, default=24)
    p.add_argument("--models", nargs="+", choices=["vadb", "qwen"], default=[])
    p.add_argument("--model-root", type=Path, default=Path(".cache/video-analysis/vqa"))
    p.add_argument("--intent", default="Preserve the atmosphere and natural lighting")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.out.exists():
            raise ValueError("Choose a fresh output directory")
        report = compare(args)
        args.out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(dir=args.out) as temp:
            path = Path(temp) / "cinematic.json"
            dump(path, report)
            os.link(path, args.out / path.name)
        print(args.out / path.name)
    except (OSError, ValueError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()

"""Local noncommercial inference adapters. No downloads at validation time."""

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from metadata import command

from color_engine import ROOT
from color_engine.core import Table, sha

HOME = ROOT / ".cache/video-analysis/vqa"
WORKER = Path(__file__).with_name("model_worker.py")
MODELS = {
    "dover": (
        "DOVER",
        "DOVER.pth",
        "f4a42c0bbc94c94dd7409e7f40887d44c5c30314d1d09e7edf03cc35813b4838",
        "DOVER/dover/models",
        "f1ddc96215bc7fbcf8f315c65d47905f339c3419",
    ),
    "fast": (
        "FAST-VQA",
        "fast-b.pth",
        "3ac0d632df6e7ebfc2c0205d76689fc6ea62fe1f520145e535e30e327fe52ed3",
        "fast/fastvqa/models",
        "8db452e2caa5d5d4da507bcf577c19b8114f2ebd",
    ),
    "musiq": (
        "MUSIQ",
        "musiq.pth",
        "e95806b9eae5f3814c410f574ba8e552362bd5bc63d758ed5b97860f5d6185aa",
        "iqa/pyiqa",
        "pyiqa 0.1.17 KonIQ-10k",
    ),
}
NOTE = "Raw advisory estimates. DOVER technical and FAST-VQA share learned weights. Do not count them as independent votes."


def installed(key):
    _, file, _, source, _ = MODELS[key]
    return (
        (HOME / "env/bin/python").is_file()
        and (HOME / source).is_dir()
        and (HOME / file).is_file()
    )


def identity(keys):
    return [
        sha(WORKER),
        [(k, sha(HOME / MODELS[k][1]) if installed(k) else None) for k in keys],
    ]


def schedule(count, keys):
    """DOVER stratified windows and FAST-VQA centered test windows."""
    plan = {}
    if "dover" in keys and count >= 192:
        rng = np.random.default_rng(0)

        def starts(n, length):
            width = count // n
            return [
                i * width + int(rng.integers(max(1, width - length))) for i in range(n)
            ]

        plan["technical"] = [[s + i * 2 for i in range(32)] for s in starts(3, 64)]
        plan["aesthetic"] = [starts(32, 2)]
    if "fast" in keys and count >= 32:
        plan["fragments"] = [
            [int((count - 31) * (j + 0.5) / 4) + i for i in range(32)] for j in range(4)
        ]
    return plan


def fragments(height, width, seed):
    rng = np.random.default_rng(seed)

    # One fixed native 32x32 region per grid cell, shared across a window.
    def offsets(n):
        step = n // 7
        return rng.integers(max(1, step - 32), size=(7, 7))

    y, x = offsets(height), offsets(width)
    return [
        (i * 32, j * 32, i * (height // 7) + y[i, j], j * (width // 7) + x[i, j])
        for i in range(7)
        for j in range(7)
    ]


def prepare(path, m, plan, convert, folder):
    h, w = m["height"], m["width"]
    if abs(m["rotation"]) % 180 == 90:
        h, w = w, h
    if min(h, w) < 224 or h * w > 4096 * 2160:
        raise ValueError("Requires native frames from 224 pixels up to 4K")
    requested = {}
    arrays = {}
    for k, groups in plan.items():
        arrays[k] = np.empty((len(groups), 32, 224, 224, 3), np.uint8)
        for j, indices in enumerate(groups):
            boxes = fragments(h, w, j)
            for i, n in enumerate(indices):
                requested.setdefault(n, []).append((k, j, i, boxes))
    # FFmpeg limits expression depth. Balance the sum even for 256 unique indices.
    terms = [f"eq(n\\,{n})" for n in sorted(requested)]
    while len(terms) > 1:
        terms = [
            "(" + "+".join(terms[i : i + 2]) + ")" for i in range(0, len(terms), 2)
        ]
    select = terms[0]
    args = command("ffmpeg", path) + [
        "-nostdin",
        "-map",
        "0:V:0",
        "-vf",
        "select=" + select,
        "-fps_mode",
        "passthrough",
        "-frames:v",
        str(len(requested)),
        "-pix_fmt",
        "rgb48le",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    with subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        try:
            for n in sorted(requested):
                raw = proc.stdout.read(h * w * 6)
                if len(raw) != h * w * 6:
                    raise ValueError("Incomplete native model sample")
                rgb = np.frombuffer(raw, "<u2").reshape(h, w, 3)
                for k, j, i, boxes in requested[n]:
                    if k == "aesthetic":
                        sampled = cv2.resize(
                            rgb, (224, 224), interpolation=cv2.INTER_AREA
                        )
                    else:
                        sampled = np.empty((224, 224, 3), np.uint16)
                        for a, b, y, x in boxes:
                            sampled[a : a + 32, b : b + 32] = rgb[
                                y : y + 32, x : x + 32
                            ]
                    display = convert(sampled.astype(np.float32) / 65535.0)
                    arrays[k][j, i] = np.rint(255 * np.clip(display, 0, 1)).astype(
                        np.uint8
                    )
            if proc.wait(timeout=30):
                raise ValueError("FFmpeg model sampling failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    for k, array in arrays.items():
        np.save(folder / (k + ".npy"), array)


def execute(key, folder, device):
    start = time.perf_counter()
    name, file, digest, _, revision = MODELS[key]
    if sha(HOME / file) != digest:
        raise ValueError("Checkpoint SHA-256 mismatch")
    env = dict(
        os.environ,
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PYTORCH_ENABLE_MPS_FALLBACK="0",
    )
    for policy in ["auto", "cpu"] if device == "auto" else [device]:
        p = subprocess.run(
            [HOME / "env/bin/python", "-I", WORKER, HOME, key, policy, folder],
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if p.returncode == 0:
            data = json.loads(p.stdout)
            expected = {
                "fast": {"fragments": 4},
                "dover": {"technical": 3, "aesthetic": 1},
                "musiq": {"image": None},
            }[key]
            if (
                not isinstance(data, dict)
                or data.get("device") not in ("mps", "cpu")
                or not isinstance(data.get("scores"), dict)
            ):
                raise ValueError("Invalid model response")
            for view, count in expected.items():
                row = data["scores"].get(view)
                if not isinstance(row, dict) or not isinstance(
                    row.get("samples"), list
                ):
                    raise TypeError("Missing observations")
                values = row["samples"]
                if not 1 <= len(values) <= 4 or count and len(values) != count:
                    raise ValueError("Incomplete observations")
                if not all(
                    type(x) in (float, int) and np.isfinite(x)
                    for x in [*values, row.get("mean")]
                ) or not np.isclose(np.mean(values), row["mean"]):
                    raise ValueError("Inconsistent model score")
            return dict(
                data,
                status="measured",
                model=name,
                revision=revision,
                sha256=digest,
                requested=device,
                retried=policy != device,
                elapsed_seconds=time.perf_counter() - start,
            )
    raise ValueError(
        f"{name} worker failed ({p.returncode}). Check runtime and device. "
        + p.stderr[-250:]
    )


def evaluate(keys, device, path, m, color, items, samples):
    results = {}
    ready = []
    for key in dict.fromkeys(keys):
        reason = None
        if not installed(key):
            reason = "Isolated model installation missing"
        elif color["status"] != "measured" or not samples:
            reason = "No verified display samples"
        elif key != "musiq" and m.get("timing") != "constant":
            reason = "Requires constant frame timing"
        if reason:
            results[key] = {"status": "unavailable", "reason": reason}
        else:
            ready.append(key)
    plan = schedule(m.get("frame_count") or 0, ready)
    errors = (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
        cv2.error,
        OverflowError,
        TypeError,
    )
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if plan:
            try:
                digest = color["conversion"]
                lut = next((x for x in items.values() if x["id"] == digest), None)
                if digest and not lut:
                    raise ValueError("Missing display conversion")
                transform = (
                    Table(lut["path"], expected=digest).require_unit()
                    if digest
                    else lambda x: x
                )
                prepare(path, m, plan, transform, folder)
            except errors as exc:
                for k in ready:
                    if k != "musiq":
                        results[k] = {"status": "unavailable", "reason": str(exc)}
        for key in ready:
            if key in results:
                continue
            try:
                if key == "musiq":
                    selected = [
                        samples[i]
                        for i in np.linspace(
                            0, len(samples) - 1, min(4, len(samples)), dtype=int
                        )
                    ]
                    np.save(
                        folder / "image.npy",
                        np.stack([x[:, :, ::-1] for _, x in selected]),
                    )
                    sampling = {
                        "seconds": [t for t, _ in selected],
                        "method": "Display previews within 480x480",
                    }
                else:
                    views = (
                        ["technical", "aesthetic"] if key == "dover" else ["fragments"]
                    )
                    if views[0] not in plan:
                        raise ValueError(
                            "Requires at least 192 frames for DOVER or 32 for FAST-VQA"
                        )
                    sampling = {
                        "indices": {k: plan[k] for k in views},
                        "method": "Seeded 7x7 native fragments and DOVER area-resized aesthetic view",
                    }
                results[key] = dict(execute(key, folder, device), sampling=sampling)
            except errors as exc:
                results[key] = {"status": "unavailable", "reason": str(exc)}
    return results


def benchmark(keys):
    """Same synthetic fixture for CPU and automatic device selection."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "control.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=320x240:rate=24:duration=9",
                "-colorspace",
                "bt709",
                "-color_range",
                "tv",
                path,
            ],
            check=True,
        )
        from quality import frame

        samples = [
            (
                t,
                np.rint(255 * np.clip(frame(path, t)[:, :, ::-1], 0, 1)).astype(
                    np.uint8
                ),
            )
            for t in (1.0, 3.0, 5.0, 7.0)
        ]
        m = {
            "timing": "constant",
            "frame_count": 216,
            "width": 320,
            "height": 240,
            "rotation": 0,
        }
        return {
            device: evaluate(
                keys,
                device,
                path,
                m,
                {"status": "measured", "conversion": None},
                {},
                samples,
            )
            for device in ("cpu", "auto")
        }

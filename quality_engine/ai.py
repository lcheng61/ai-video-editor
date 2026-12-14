"""Optional advisory inference. No network clients, installers or optimizer input."""

import json
import platform
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from functools import cache
from importlib.util import find_spec
from pathlib import Path

import cv2
import numpy as np

from color_engine import CACHE
from color_engine.core import sha

SOURCE = Path(__file__).with_name("Aesthetics.swift")
MODEL = "apple-vision-aesthetics"
SCOPE = "Sampled image preference only. No video quality, artistic intent or technical acceptance inference."


def environment():
    return {
        "system": platform.system(),
        "macos": platform.mac_ver()[0],
        "machine": platform.machine(),
        "swiftc": shutil.which("swiftc"),
        "helper_sha256": sha(SOURCE),
    }


def inventory():
    env = environment()
    ready = (
        env["system"] == "Darwin"
        and int(env["macos"].split(".")[0] or 0) >= 15
        and env["swiftc"]
    )
    models = {
        MODEL: {
            "status": "probe required" if ready else "unavailable",
            "reason": "Requires macOS 15+, Swift and working Vision services",
        }
    }
    for name in ("DOVER", "FAST-VQA", "NIQE", "BRISQUE", "MUSIQ", "NIMA", "CLIP-IQA"):
        models[name] = {
            "status": "unavailable",
            "reason": "No verified local adapter and licensed checkpoint configured",
        }
    from .perceptual import MODELS, installed

    for key, (name, *_) in MODELS.items():
        if installed(key):
            models[name] = {
                "status": "installed",
                "reason": "Optional noncommercial model. See per-file observations for inference status.",
            }
    return {
        "environment": env,
        "models": models,
        "modules_detected": {
            name: find_spec(name) is not None
            for name in ("torch", "pyiqa", "onnxruntime")
        },
    }


@cache
def helper():
    info = inventory()
    if info["models"][MODEL]["status"] == "unavailable":
        raise ValueError(info["models"][MODEL]["reason"])
    CACHE.mkdir(parents=True, exist_ok=True)
    # Compile once per process. Never load a persistent executable from a report.
    directory = tempfile.TemporaryDirectory()
    binary = Path(directory.name) / "vision"
    subprocess.run(
        [
            info["environment"]["swiftc"],
            "-module-cache-path",
            CACHE / "swift-modules",
            SOURCE,
            "-o",
            binary,
        ],
        capture_output=True,
        timeout=120,
        check=True,
    )
    return directory, binary


def infer(paths, times, device, timeout):
    _, binary = helper()
    start = time.perf_counter()
    result = subprocess.run(
        [binary, device, *paths],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    observations = [json.loads(line) for line in result.stdout.splitlines()]
    if len(observations) != len(times) or not observations:
        raise ValueError("Incomplete Vision response")
    rows = []
    for t, item in zip(times, observations):
        score = item["score"]
        if (
            type(score) not in (float, int)
            or not -1 <= score <= 1
            or item["revision"] != 1
            or type(item["utility"]) is not bool
        ):
            raise ValueError("Unexpected Vision response")
        rows.append({"seconds": t, **item})
    return {
        "status": "measured",
        "model": MODEL,
        "revision": 1,
        "compute_policy": device,
        "inference_seconds": time.perf_counter() - start,
        "frames": rows,
        "median": float(np.median([r["score"] for r in rows])),
        "range": [-1, 1],
        "scope": SCOPE,
    }


def measure(samples, device, timeout=90):
    start = time.perf_counter()
    errors = []
    result = None
    if not samples:
        return {
            "status": "unavailable",
            "model": MODEL,
            "reason": "No verified display samples",
        }
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for i, (_, rgb) in enumerate(samples):
            path = Path(tmp) / f"{i}.png"
            if not cv2.imwrite(str(path), rgb):
                raise ValueError("Could not stage Vision image")
            paths.append(path)
        for policy in ["auto", "cpu"] if device == "auto" else ["cpu"]:
            try:
                result = infer(paths, [t for t, _ in samples], policy, timeout)
                break
            except subprocess.TimeoutExpired:
                errors.append(f"{policy} timed out")
                break
            except subprocess.CalledProcessError:
                if not helper.cache_info().currsize:
                    errors.append(
                        "Swift compilation failed. Check Xcode command line tools."
                    )
                    break
                errors.append(
                    f"{policy} Vision request failed. Check local Vision service access."
                )
            except (ValueError, OSError, KeyError, TypeError) as exc:
                errors.append(str(exc))
                break
    if result is None:
        result = {"status": "unavailable", "model": MODEL, "reason": " ".join(errors)}
    return dict(
        result,
        requested=device,
        diagnostics=errors,
        elapsed_seconds=time.perf_counter() - start,
    )


def assess(samples, device, timeout):
    try:
        return measure(samples, device, timeout)
    except (OSError, ValueError, cv2.error, subprocess.SubprocessError) as exc:
        return {"status": "unavailable", "model": MODEL, "reason": str(exc)}


def benchmark():
    info = inventory()
    x = np.linspace(0, 255, 320, dtype=np.uint8)
    ramp = np.tile(x, (180, 1))
    rgb = np.dstack([ramp, ramp[:, ::-1], ramp])
    samples = [
        (0.0, rgb),
        (1.0, np.full_like(rgb, 120)),
        (2.0, np.random.default_rng(42).integers(0, 256, rgb.shape, dtype=np.uint8)),
    ]
    info["fixture"] = (
        "Three synthetic 320x180 frames. Availability and runtime probe only."
    )
    info["runs"] = [assess(samples, device, 90) for device in ("cpu", "auto")]
    info["peak_rss_bytes"] = {
        name: resource.getrusage(kind).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024)
        for name, kind in (
            ("python", resource.RUSAGE_SELF),
            ("largest_child_including_compiler", resource.RUSAGE_CHILDREN),
        )
    }
    return info

"""Screen individual frames in known display space. No target grade assumed."""

from types import SimpleNamespace

import cv2
import numpy as np
from color_engine.core import WEIGHTS, chroma
from color_engine.fingerprint import patch_stats
from color_engine.profiler import camera, distribution, hist
from quality import frame


def measure(rgb):
    y = rgb @ WEIGHTS
    d = distribution(rgb.reshape(-1, 3))
    q = d["percentiles"]
    c = chroma(rgb)
    hue = cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2HSV)[..., 0]
    residual = y - cv2.GaussianBlur(y, (0, 0), 2)
    selected = rgb[(c < 0.085) & (y > 0.18) & (y < 0.8)]
    cast = d["cast"]
    d.update(
        tonal_range=q["99"] - q["1"],
        midtone_contrast=q["75"] - q["25"],
        local_rms=float(np.sqrt(np.mean(residual**2))),
        highlight_tail=q["99"] - q["95"],
        shadow_tail=q["5"] - q["1"],
        color_spread=float(np.linalg.norm((rgb - y[..., None]).std(axis=(0, 1)))),
        high_chroma=float((c > 0.9).mean()),
        outside_display=float(((rgb < 0) | (rgb > 1)).any(axis=-1).mean()),
        floor_rgb=(rgb <= 0).mean(axis=(0, 1)).tolist(),
        ceiling_rgb=(rgb >= 1).mean(axis=(0, 1)).tolist(),
        neutral_deviation=float(np.linalg.norm(cast)) if cast is not None else None,
        neutral_confidence="low"
        if len(selected) < 100 or d["neutral_fraction"] < 0.1
        else "medium",
        saturation_p95=float(
            np.percentile(
                cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2HSV)[..., 1], 95
            )
        ),
    )
    d["histograms"] = dict(
        luma=hist(y),
        rgb=[hist(rgb[..., i]) for i in range(3)],
        hue=hist(hue[c > 0.05], 360),
        chroma=hist(c),
    )
    return d


def patches(data):
    """User-supplied, corresponding reference and measured BT.709 gamma 2.4 patches."""
    if data.get("space") != "Rec.709 gamma 2.4":
        raise ValueError("Patches require Rec.709 gamma 2.4")
    a, b = (np.asarray(data[k], dtype=float) for k in ("reference", "measured"))
    if (
        a.ndim != 2
        or a.shape[1] != 3
        or not 1 <= len(a) <= 4096
        or a.shape != b.shape
        or not np.all((np.array([a, b]) >= 0) & (np.array([a, b]) <= 1))
    ):
        raise ValueError("Expected paired finite RGB triplets in [0,1]")
    delta = patch_stats(a, b)["deltaE00"]
    return dict(
        method="CIEDE2000",
        space=data["space"],
        values=delta,
        mean=delta.mean(),
        maximum=delta.max(),
        scope="supplied patches only",
    )


def analyze(path, m, profile, library, items, n, samples=None, limit=12):
    args = SimpleNamespace(
        profile=profile, library=library, items=items, input_lut=None, log_mode=None
    )
    if m.get("color_space") not in ("bt709", None, "gbr") or m.get(
        "color_primaries"
    ) not in ("bt709", None):
        return dict(status="unavailable", reason="Unsupported matrix or primaries")
    try:
        convert, source, _ = camera(path, m, args)
    except (ValueError, FileNotFoundError) as e:
        return dict(status="unavailable", reason=str(e))
    duration = m["duration"] or float(m["container"].get("duration", 0))
    if not duration > 0:
        return dict(status="unavailable", reason="Unknown video duration")
    n = min(n, m["frame_count"] or n)
    rows = []
    # Seeking after the last PTS can yield no frame, particularly in short clips.
    last = max(0, duration - 1 / m["fps"]) if m.get("fps") else duration
    times = np.unique(np.minimum((np.arange(n) + 0.5) * duration / n, last))
    selected = set(np.linspace(0, len(times) - 1, min(limit, len(times)), dtype=int))
    for i, t in enumerate(times):
        try:
            rgb = convert(frame(path, float(t)))
            row = measure(rgb)
            if samples is not None and i in selected:
                samples.append(
                    (
                        float(t),
                        np.rint(np.clip(rgb[..., ::-1], 0, 1) * 255).astype(np.uint8),
                    )
                )
            rows.append(dict(seconds=float(t), **row))
        except ValueError as e:
            return dict(status="unavailable", reason=str(e), frames=rows)
    summary = {
        k: float(np.mean([r[k] for r in rows]))
        for k, v in rows[0].items()
        if type(v) in (int, float) and all(r[k] is not None for r in rows)
    }
    summary["median_luma"] = float(np.median([r["percentiles"]["50"] for r in rows]))
    return dict(
        status="measured",
        space="BT.709 display gamma 2.4",
        input=source["input"] if source else "Rec.709",
        conversion=source["id"] if source else None,
        frames=rows,
        summary=summary,
        confidence="medium" if m.get("color_space") and m.get("color_range") else "low",
    )

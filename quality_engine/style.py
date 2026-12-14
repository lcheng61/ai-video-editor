"""Independent look measurements in matching BT.709 display domains."""

import numpy as np
from scipy.spatial import cKDTree

from color_engine.core import WEIGHTS, grid
from color_engine.fingerprint import RAMP, chart, wheel, patch_stats

# The optimizer uses a sparse subset of the analyzer's standard probes.
# Use a denser neutral ramp, offset hues and luminance, and off-grid colors.
N = 129
H = 24
COUNT = H * 9


def probes(technical=None):
    import colour

    hsv = colour.RGB_to_HSV(wheel())
    hsv[..., 0] = (hsv[..., 0] + 0.5 / H) % 1
    hsv[..., 2] += 0.035
    colors = colour.HSV_to_RGB(hsv).reshape(-1, 3)
    _, patches = chart()
    errors = np.zeros(len(patches))
    if technical is not None:
        # Approximate chart coordinates only through the actual camera baseline.
        raw = grid(65).reshape(-1, 3)
        errors, indices = cKDTree(technical(raw)).query(patches)
        patches = raw[indices]
    lattice = np.random.default_rng(1807).uniform(size=(1024, 3))
    return np.concatenate([RAMP[::2], colors, lattice, patches]), errors


def signature(x):
    import colour

    ramp = x[:N]
    tone = ramp @ WEIGHTS
    tint = ramp - tone[:, None]
    ring = x[N : N + COUNT].reshape(H, 9, 3)
    hsv = colour.RGB_to_HSV(ring)
    separation = np.linalg.norm(ring - np.roll(ring, 1, axis=0), axis=-1)
    excursion = np.maximum(0, np.maximum(x - 1, -x)).max(axis=1)
    return dict(
        excursion=excursion,
        tone=tone,
        black=tone[0],
        shadows=tone[1:26].mean(),
        highlights=tone[-26:-1].mean(),
        rolloff=(tone[-1] - tone[-17]) * 8,
        contrast=(tone[80] - tone[48]) * 4,
        tint=tint,
        split=tint[112] - tint[16],
        hue=hsv[..., 0] * 360,
        saturation=hsv[..., 1],
        separation=separation,
        outside=((x < 0) | (x > 1)).any(axis=-1).mean(),
    )


def circular(a, b):
    return (a - b + 180) % 360 - 180


def describe(s, base):
    return dict(
        relative_tone=s["tone"] - base["tone"],
        neutral_tint=s["tint"] - base["tint"],
        split_tone=s["split"] - base["split"],
        black=s["black"],
        shadow_mean=s["shadows"],
        highlight_mean=s["highlights"],
        highlight_slope=s["rolloff"],
        midtone_slope=s["contrast"],
        hue_shift_deg=circular(s["hue"], base["hue"]),
        saturation_change=s["saturation"] - base["saturation"],
        relative_separation=s["separation"] - base["separation"],
        outside_fraction=s["outside"],
        outside_over_one_code_fraction=np.mean(s["excursion"] > 1 / 1023),
        max_excursion_codes=s["excursion"].max() * 1023,
    )


def compare(base, original, candidate, patch_error, limits):
    ref, a, b = map(signature, (base, original, candidate))
    # Hue has no useful angle on a neutral or monochrome swatch.
    mask = np.minimum(a["saturation"], b["saturation"]) > 0.06
    hue = np.abs(circular(a["hue"], b["hue"]))
    patches = patch_stats(original[-24:], candidate[-24:])
    skin_valid = bool(np.max(patch_error[:2]) <= 0.05)
    neutral = patch_stats(original[:N], candidate[:N])
    delta = np.abs
    errors = {
        key: float(delta(b[key] - a[key]))
        for key in ("black", "shadows", "highlights", "contrast", "rolloff")
    }
    errors.update(
        tone_max=delta(b["tone"] - a["tone"]).max(),
        neutral_cast=delta(b["tint"] - a["tint"]).max(),
        neutral_de00_p95=np.percentile(neutral["deltaE00"], 95),
        split_tone=delta(b["split"] - a["split"]).max(),
        hue_deg_p95=np.percentile(hue[mask], 95) if mask.any() else None,
        saturation_p95=np.percentile(delta(b["saturation"] - a["saturation"]), 95),
        separation_p95=np.percentile(delta(b["separation"] - a["separation"]), 95),
        skin_de00_max=patches["skin_deltaE00"].max() if skin_valid else None,
        # Count increases beyond one normalized 10-bit code per probe.
        # Outward changes cannot be cancelled by unrelated inward changes.
        gamut_increase=np.mean((b["excursion"] - a["excursion"]) > 1 / 1023),
        rgb_p99=np.percentile(delta(candidate - original), 99),
    )
    # A change confined to one hue can disappear in a global 95th percentile.
    by_hue = [
        float(np.median(row[valid])) if valid.any() else None
        for row, valid in zip(hue, mask)
    ]
    errors["hue_worst_sector"] = max((x for x in by_hue if x is not None), default=None)
    errors["saturation_worst_sector"] = np.median(
        delta(a["saturation"] - b["saturation"]), axis=1
    ).max()
    limits = dict(
        limits,
        hue_worst_sector=limits["hue_deg_p95"],
        saturation_worst_sector=limits["saturation_p95"],
    )
    checks = {
        k: dict(
            deviation=v,
            limit=limits[k],
            status="unavailable" if v is None else "fail" if v > limits[k] else "pass",
        )
        for k, v in errors.items()
    }
    failures = [k for k, row in checks.items() if row["status"] == "fail"]
    return dict(
        status="deviated"
        if failures
        else "inconclusive"
        if not skin_valid
        else "preserved",
        checks=checks,
        failures=failures,
        original=describe(a, ref),
        candidate=describe(b, ref),
        hue_valid=mask,
        sector_hue_error=by_hue,
        patch_names=chart()[0],
        patch_distance=patch_error,
        chart_de00=patches["deltaE00"],
        skin_reliable=skin_valid,
    )

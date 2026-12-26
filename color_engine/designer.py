"""Original display-referred looks. All parameters are in normalized code values."""

import numpy as np

from .core import REC, WEIGHTS, dump, grid, save_cube, sha

# contrast, saturation, black lift, warmth, split tone, midtone bias, highlight shoulder
PRESETS = {
    "natural": (1.015, 1.025, 0, 0.003, 0, 0.003, 0.01),
    "documentary": (1.03, 0.91, 0.005, 0, 0, 0.012, 0.025),
    "cinematic": (1.13, 0.83, 0.018, 0.008, 0.030, -0.015, 0.046),
    "print-film": (1.20, 0.89, 0.028, 0.019, 0.013, -0.012, 0.065),
    "travel-vlog": (1.06, 1.15, 0.004, 0.012, 0.010, 0.023, 0.035),
    "teal-orange": (1.09, 1.08, 0.006, 0.009, 0.084, 0.002, 0.045),
    "night-city": (1.11, 0.96, 0.012, -0.018, 0.027, -0.021, 0.038),
    "night-neon": (1.13, 1.26, 0.014, -0.021, -0.044, -0.012, 0.075),
    "golden-hour": (0.98, 1.06, 0.013, 0.058, 0.025, 0.021, 0.052),
    "landscape": (1.14, 1.17, 0.002, -0.006, 0.008, 0.004, 0.020),
    "nordic": (0.96, 0.73, 0.022, -0.034, 0.009, 0.013, 0.032),
    "vintage": (0.91, 0.79, 0.073, 0.034, 0.033, 0.008, 0.084),
    "bleach-bypass": (1.28, 0.40, 0.014, -0.006, 0.009, -0.018, 0.033),
    "monochrome": (1.16, 0, 0.008, 0, 0, 0.012, 0.037),
    "soft-contrast": (0.78, 0.94, 0.025, 0, 0.006, 0.016, 0.033),
    "high-contrast": (1.36, 1.01, 0, 0, 0, -0.008, 0.008),
    "neutral-base": (1.0, 1.0, 0, 0, 0, 0, 0),
}
LIMITS = dict(
    contrast=(0.5, 1.45),
    saturation=(0, 1.5),
    lift=(0, 0.15),
    warmth=(-0.12, 0.12),
    split=(-0.12, 0.12),
    mid=(-0.12, 0.12),
    shoulder=(0, 0.2),
)


def parameters(name, overrides=None):
    p = dict(zip(LIMITS, PRESETS[name]))
    p.update(overrides or {})
    for k, v in p.items():
        if (
            k not in LIMITS
            or type(v) not in (int, float)
            or not LIMITS[k][0] <= v <= LIMITS[k][1]
        ):
            raise ValueError(f"Invalid design parameter {k}")
    return p


def design(x, p):
    y = (x @ WEIGHTS)[..., None]
    bell = 4 * y * (1 - y)
    tone = y + bell * ((p["contrast"] - 1) * (y - 0.5) + p["mid"])
    tone = p["lift"] + (1 - p["lift"] - p["shoulder"]) * tone
    tint = p["warmth"] * np.array([1.0, 0.12, -0.93]) + p["split"] * (
        2 * y - 1
    ) * np.array([1.7, -0.35, -1.25])
    v = tone + (x - y) * p["saturation"] + bell * tint
    # Compress chroma toward the neutral axis at gamut edges.
    delta = v - tone
    extent = np.maximum(
        delta.max(axis=-1, keepdims=True) / np.maximum(1 - tone, 1e-8),
        -delta.min(axis=-1, keepdims=True) / np.maximum(tone, 1e-8),
    )
    return tone + delta / np.maximum(1, extent)


def create(folder, name, n=65, overrides=None):
    p = parameters(name, overrides)
    path = folder / (name + ".cube")
    save_cube(path, design(grid(n), p), name)
    dump(
        path.with_suffix(".cube.json"),
        dict(
            input=REC,
            role="creative",
            source="Local designer",
            version="1.0",
            license="Local original",
            sha256=sha(path),
        ),
    )
    dump(
        folder / (name + ".recipe.json"),
        dict(
            name=name,
            parameters=p,
            tags=name.split("-"),
            working_space="Rec.709 primaries, display gamma 2.4",
        ),
    )
    return path

"""Repeatable LUT probes. Compare only like domains or common display outputs."""

from functools import lru_cache

import numpy as np
from scipy.spatial import cKDTree

from .core import REC, VERSION, WEIGHTS, dump, grid, stats

RAMP = np.repeat(np.linspace(0, 1, 257)[:, None], 3, axis=1)


def lab(x):
    import colour

    rgb = np.sign(x) * np.abs(x) ** 2.4
    return colour.XYZ_to_Lab(colour.RGB_to_XYZ(rgb, "ITU-R BT.709"))


@lru_cache(maxsize=1)
def chart():
    import colour

    data = colour.CCS_COLOURCHECKERS["ColorChecker 2005"]
    xyz = colour.xyY_to_XYZ(np.array(list(data.data.values())))
    rgb = colour.XYZ_to_RGB(xyz, "ITU-R BT.709", illuminant=data.illuminant)
    return list(data.data), np.clip(rgb, 0, 1) ** (1 / 2.4)


@lru_cache(maxsize=1)
def wheel():
    import colour

    h, s, v = np.meshgrid(
        np.arange(24) / 24, [0.25, 0.55, 0.9], [0.22, 0.5, 0.85], indexing="ij"
    )
    return colour.HSV_to_RGB(np.stack([h, s, v], -1))


def probes():
    return np.concatenate(
        [RAMP[::8], wheel().reshape(-1, 3)[::3], grid(4).reshape(-1, 3), chart()[1]]
    )


def patch_stats(a, b):
    import colour

    left, right = lab(a), lab(b)
    difference = colour.delta_E(left, right, method="CIE 2000")
    x, y = colour.Lab_to_LCHab(left), colour.Lab_to_LCHab(right)
    return dict(
        deltaE00=difference,
        mean=float(difference.mean()),
        skin_deltaE00=difference[:2],
        chroma_change=y[:, 1] - x[:, 1],
        hue_shift_deg=(y[:, 2] - x[:, 2] + 180) % 360 - 180,
        hue_reliable=np.minimum(x[:, 1], y[:, 1]) > 3,
    )


def independent(table):
    import colour

    x = np.random.default_rng(41).uniform(size=(2048, 3))
    reference = getattr(colour.algebra, "table_interpolation_" + table.method)
    other = reference(x, table.cube.transpose(2, 1, 0, 3))
    error = np.abs(other - table(table.lo + x * (table.hi - table.lo)))
    return dict(
        max_abs=float(error.max()),
        rms=float(np.sqrt(np.mean(error**2))),
        passed=bool(error.max() <= 2e-5 * max(1.0, abs(other).max())),
    )


def fingerprint(table, meta, baseline=None):
    import colour

    def transform(x):
        return table(table.lo + x * (table.hi - table.lo)).astype(float)

    def reference(x):
        return baseline(x) if baseline else x

    known = meta["input"] == REC or baseline is not None
    neutral = transform(RAMP)
    curve = neutral @ WEIGHTS
    step = np.diff(curve)
    slope = np.gradient(curve, 1 / 256)
    rgb = grid(11).reshape(-1, 3)
    output = transform(rgb)
    ref = reference(RAMP)
    v = wheel()
    result = transform(v)
    w0, w1 = colour.RGB_to_HSV(reference(v)), colour.RGB_to_HSV(result)
    axes = np.eye(3)[:, None, :] * RAMP[None, ::8]
    # Probe the local derivative away from domain edges.
    pts = grid(5).reshape(-1, 3) * 0.9 + 0.05
    d = np.eye(3) / 1024
    jac = (transform(pts[:, None] + d) - transform(pts[:, None] - d)) * 512
    boundary = np.abs(rgb - 0.5).max(axis=1) == 0.5
    gradient = np.concatenate(
        [np.diff(table.cube, axis=i).reshape(-1, 3) for i in range(3)]
    )
    grad = np.linalg.norm(gradient, axis=1) * (len(table.cube) - 1)
    dense = np.linspace(0, 1, 513) ** 3
    dense = np.unique(np.r_[dense, 1 - dense])
    space = "display reference" if known else "normalized input coordinates only"
    hue = (w1[..., 0] - w0[..., 0] + 0.5) % 1 - 0.5
    bias = neutral - ref
    fp = dict(
        version=VERSION,
        sha256=table.digest,
        method=table.method,
        grid=len(table.cube),
        domain=[table.lo, table.hi],
        reference=baseline.digest if baseline else None,
        interpretation=space,
        input=meta["input"],
        output=meta["output"],
        tone=dict(
            black=neutral[0],
            white=neutral[-1],
            mid=neutral[128],
            curve=curve,
            derivative=slope,
            curvature=np.gradient(slope, 1 / 256),
            shadow_gain=slope[:32].mean(),
            highlight_gain=slope[-32:].mean(),
            mid_contrast=slope[112:145].mean(),
            rolloff=slope[-32:],
            black_lift=curve[0] - ref[0] @ WEIGHTS if known else None,
            relative_curve=(neutral - ref) @ WEIGHTS if known else None,
            negative_steps=int((step < -1 / 1023).sum()),
            flat_fraction=np.mean(abs(step) < 1e-6),
            dense_endpoints=np.column_stack(
                [dense, transform(np.repeat(dense[:, None], 3, axis=1)) @ WEIGHTS]
            ),
        ),
        chromatic=dict(
            channel_ramps=transform(axes),
            wheel_axes="24 hues × S .25/.55/.9 × V .22/.5/.85",
            hue_shift_degrees=hue * 360 if known else None,
            hue_valid=np.minimum(w0[..., 1], w1[..., 1]) > 0.025,
            saturation=w1[..., 1],
            saturation_change=w1[..., 1] - w0[..., 1] if known else None,
            wheel_rgb=result,
            neutral_bias=neutral - curve[:, None],
            warm_cool=neutral[:, 0] - neutral[:, 2],
            tint=neutral[[32, 128, 224]] - curve[[32, 128, 224], None],
            split_tone=(bias[224] - bias[32]) if known else None,
            boundary_chroma=np.ptp(output[boundary], axis=-1).mean(),
            relative_chroma=(
                np.ptp(result, axis=-1) - np.ptp(reference(v), axis=-1)
            ).mean()
            if known
            else None,
            separation=np.linalg.norm(np.diff(result, axis=0), axis=-1).mean(),
            jacobian_points=pts,
            jacobians=jac,
        ),
        quality=dict(
            interpolation=independent(table),
            range=[table.cube.min(), table.cube.max()],
            gradient_p99=np.percentile(grad, 99),
            max_gradient=grad.max(),
            roughness=np.abs(np.diff(curve, n=2)).mean(),
            banding_risk=np.mean(abs(step) < 1 / 1023),
            gradient_outliers=int((grad > max(6, 4 * np.median(grad))).sum()),
        ),
        clipping=stats(output),
        documented=meta.get("notes", {}),
        inferred={
            "low_chroma": bool(w1[..., 1].mean() < 0.15),
            "lifted_black": bool(curve[0] > 0.04),
        },
    )
    if known:
        names, patches = chart()
        inputs = patches
        if baseline:
            # Find reachable display patches numerically. Never feed display code values to Log.
            lattice = grid(33).reshape(-1, 3)
            inputs = lattice[cKDTree(baseline(lattice)).query(patches)[1]]
        a, b = reference(inputs), transform(inputs)
        fp["chart"] = dict(
            names=names,
            input_rgb=inputs,
            reference_rgb=a,
            output_rgb=b,
            requested_patch_error=np.linalg.norm(a - patches, axis=-1),
            **patch_stats(a, b),
        )
        fp["neutral_deltaE00"] = colour.delta_E(
            lab(ref), lab(neutral), method="CIE 2000"
        )
    return fp


def plots(fp, folder):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    def plot(name, y, title):
        fig, ax = plt.subplots(figsize=(7, 3), layout="constrained")
        if y is not None:
            ax.plot(np.asarray(y))
        else:
            ax.text(0.5, 0.5, "No compatible display reference", ha="center")
        ax.set_title(title)
        ax.grid(alpha=0.22)
        fig.savefig(folder / (name + ".png"), dpi=128)
        plt.close(fig)

    c = fp["chromatic"]
    plot("tone", fp["tone"]["curve"], "Neutral response · normalized input index")
    hue = c["hue_shift_degrees"]
    plot(
        "hue",
        None if hue is None else np.where(c["hue_valid"], hue, np.nan).reshape(24, -1),
        "Hue shift in degrees · 15° hue bins",
    )
    plot(
        "saturation",
        np.array(c["saturation"]).reshape(24, -1),
        "Output saturation · 15° hue bins",
    )
    plot("neutral", c["neutral_bias"], "Neutral RGB offsets from luma")
    if "chart" in fp:
        fig, ax = plt.subplots(figsize=(12, 2.5), layout="constrained")
        ax.imshow(
            np.clip([fp["chart"]["reference_rgb"], fp["chart"]["output_rgb"]], 0, 1),
            aspect="auto",
        )
        ax.set_yticks([0, 1], ["Reference", "Result"])
        ax.set_title("ColorChecker 2005 · display comparison")
        fig.savefig(folder / "colorchecker.png")
        plt.close(fig)
    dump(folder / "fingerprint.json", fp)
    dump(folder / "clipping.json", fp["clipping"])
    dump(folder / "quality.json", fp["quality"])

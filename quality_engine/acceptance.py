"""Independent Phase 5 delivery checks. No optimizer scores or weights."""

import numpy as np
from color_engine.core import WEIGHTS, chroma

POLICY = dict(
    minimum_gain=0.005,
    minimum_support=0.6,
    clip_growth=0.002,
    excursion_growth=0.001,
    detail_loss=0.012,
    midpoint_limit=0.055,
    protected_shift=0.012,
    temporal_change=0.025,
    chroma_change=0.04,
    av_seconds=0.1,
    minimum_frames=3,
)


def integrity_problem(meta, audit):
    if audit["status"] != "pass":
        return "REJECT", "Source decode failed"
    if (
        meta.get("timing") != "constant"
        or not meta.get("fps")
        or not meta.get("duration")
        or not meta.get("bit_depth")
    ):
        return "HUMAN_REVIEW_REQUIRED", "Uncertain cadence, duration or bit depth"
    if (
        audit["count_mismatch"]
        or audit["gaps"]
        or audit["non_increasing"]
        or any(c["missing"] for c in audit["streams"].values())
    ):
        return "HUMAN_REVIEW_REQUIRED", "Frame accounting or timing needs review"
    if any(
        t is None or abs(t) > POLICY["av_seconds"]
        for pair in audit["av_offsets"]
        for t in pair.values()
    ):
        return "HUMAN_REVIEW_REQUIRED", "Audio and video endpoints need review"
    if (
        meta.get("color_space") not in ("bt709", "gbr")
        or meta.get("color_primaries") not in (None, "bt709")
        or not meta.get("color_range")
    ):
        return "HUMAN_REVIEW_REQUIRED", "Unverified display matrix or range"
    return None


def measures(x):
    y = x @ WEIGHTS
    lo, shadow, mid, high, hi = np.percentile(y, [1, 10, 50, 90, 99])
    return dict(
        mid=mid,
        shadows=shadow - lo,
        highlights=hi - high,
        clipped=((x <= 0.001) | (x >= 0.999)).any(axis=-1).mean(),
        excursion=((x < -1 / 1023) | (x > 1 + 1 / 1023)).any(axis=-1).mean(),
        chroma=chroma(x).mean(),
        mean=y.mean(),
    )


def compare_frame(technical, before, after, protect):
    """Reward only reduced extreme occupancy or movement toward a broad exposure band."""
    t, a, b = map(measures, (technical, before, after))
    mid = t["mid"]
    neutral = (
        (chroma(technical) < 0.08)
        & ((technical @ WEIGHTS) > 0.18)
        & ((technical @ WEIGHTS) < 0.8)
    )
    tint = (
        np.ptp(np.median(technical[neutral], axis=0)) if neutral.mean() > 0.1 else None
    )
    protected = bool(
        protect
        or mid < 0.23
        or t["chroma"] > 0.29
        or (tint is not None and tint > 0.04)
    )
    shift = b["mid"] - a["mid"]
    # Preserve the original LUT's midtone departure from the technical baseline.
    need = 0 if protected else np.clip(mid, 0.32, 0.68) - mid
    exposure_gain = abs(need) - abs(need - shift)
    clip_gain = a["clipped"] - b["clipped"]
    # Translating a flat clipped region away from a boundary recovers no detail.
    spread_gain = max(0.0, b["highlights"] - a["highlights"]) + max(
        0.0, b["shadows"] - a["shadows"]
    )
    credited_clip_gain = min(clip_gain, spread_gain, 0.02)
    gain = exposure_gain + credited_clip_gain
    failures = []
    if clip_gain < -POLICY["clip_growth"]:
        failures.append("clipping")
    if b["excursion"] - a["excursion"] > POLICY["excursion_growth"]:
        failures.append("gamut")
    for key in ("shadows", "highlights"):
        if a[key] - b[key] > POLICY["detail_loss"]:
            failures.append(key)
    if abs(shift) > POLICY["protected_shift" if protected else "midpoint_limit"]:
        failures.append("lighting")
    if abs(a["chroma"] - b["chroma"]) > POLICY["chroma_change"]:
        failures.append("chroma")
    return dict(
        technical=t,
        original=a,
        candidate=b,
        protected=protected,
        exposure_gain=exposure_gain,
        clip_gain=clip_gain,
        credited_clip_gain=credited_clip_gain,
        gain=gain,
        failures=failures,
    )


def evaluate(pixels, technical, original, candidate, protect=False):
    if len(pixels) < POLICY["minimum_frames"]:
        return dict(
            status="HUMAN_REVIEW_REQUIRED",
            reason="Insufficient independent frames",
            failures=["samples"],
        )
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _evaluate(pixels, technical, original, candidate, protect)
    except (ValueError, TypeError, ArithmeticError) as exc:
        return dict(
            status="HUMAN_REVIEW_REQUIRED",
            reason=f"Invalid validation evidence ({type(exc).__name__})",
            failures=["invalid_evidence"],
            retry=False,
        )


def _rgb(x, shape=None):
    x = np.asarray(x)
    if (
        x.ndim not in (2, 3)
        or x.shape[-1] != 3
        or not x.size
        or (shape is not None and x.shape != shape)
        or x.dtype.kind not in "fiu"
        or not np.isfinite(x).all()
    ):
        raise ValueError("Expected finite matching RGB samples")
    return x


def _evaluate(pixels, technical, original, candidate, protect):
    rows = []
    previous = -1
    for t, x in pixels:
        if not isinstance(t, (float, int, np.floating, np.integer)) or isinstance(
            t, bool
        ):
            raise TypeError("Expected numeric timestamp")
        t = float(t)
        if not np.isfinite(t) or t < 0 or t <= previous:
            raise ValueError("Expected increasing nonnegative timestamps")
        previous = t
        x = _rgb(x)
        outputs = [_rgb(fn(x), x.shape) for fn in (technical, original, candidate)]
        row = compare_frame(*outputs, protect)
        for key in ("technical", "original", "candidate"):
            if not np.isfinite(list(row[key].values())).all():
                raise ValueError("Invalid frame measurements")
        rows.append(dict(row, seconds=t))
    changes = np.diff([r["candidate"]["mean"] - r["original"]["mean"] for r in rows])
    drift = float(np.max(np.abs(changes)))
    failures = sorted({f for r in rows for f in r["failures"]})
    if drift > POLICY["temporal_change"]:
        failures.append("temporal")
    gains = np.array([r["gain"] for r in rows])
    support = float(np.mean(gains > 0))
    gain = float(gains.mean())
    if not np.isfinite([gain, support, drift]).all():
        raise ValueError("Invalid summary measurements")
    if failures:
        status, reason = "REJECT", "New artifact risk or protected lighting change"
    elif gain < -POLICY["minimum_gain"]:
        status, reason = "REJECT", "Technical evidence worsened"
    elif gain < POLICY["minimum_gain"] or support < POLICY["minimum_support"]:
        status, reason = "HUMAN_REVIEW_REQUIRED", "No consistent meaningful improvement"
    else:
        status = "ACCEPT_WITH_WARNINGS" if gains.min() < -0.002 else "ACCEPT"
        reason = "Meaningful independent gain within technical limits"
    return dict(
        status=status,
        reason=reason,
        failures=failures,
        gain=gain,
        support=support,
        temporal_change=drift,
        frames=rows,
    )

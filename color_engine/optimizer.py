"""Low dimensional display-domain grading with independent style and validation guards."""

from pathlib import Path

import numpy as np
from catalog import PACK, compatible
from scipy.optimize import minimize

from .core import REC, WEIGHTS, Table, chroma, grid
from .fingerprint import probes
from .registry import ART

# Offsets relative to the unmodified pipeline. Mid is a display midpoint shift.
LIMITS = dict(
    mid=(-0.06, 0.06),
    red=(-0.032, 0.032),
    blue=(-0.032, 0.032),
    tint=(-0.02, 0.02),
    highlights=(0, 0.085),
    shadows=(0, 0.05),
    contrast=(-0.09, 0.09),
    intensity=(-0.18, 0),
    compression=(0, 0.12),
    saturation=(-0.09, 0.09),
    black=(0, 0.018),
    white=(-0.024, 0),
)
ZERO = np.zeros(len(LIMITS))
WEIGHTS_DEFAULT = dict(
    clipping=2.0,
    exposure=1.0,
    balance=0.4,
    highlights=0.5,
    shadows=0.5,
    skin=0.6,
    style=2.0,
    temporal=0.4,
    adjustment=0.12,
    smoothness=0.25,
)
MODES = {
    "original": (0.0, 0.0),
    "faithful": (0.5, 0.013),
    "balanced": (0.75, 0.025),
    "adaptive": (1.0, 0.04),
    "custom": (1.0, 0.025),
}


def allowed(m, base):
    if (
        m["category"] not in ART
        or m["derivatives"] is not True
        or not m["license"]
        or m["license"] == "unknown"
    ):
        return False
    if m["role"] == "creative":
        return m["input"] == REC and m["output"] == REC
    return bool(
        m["role"] == "combined"
        and base
        and base["role"] == "technical"
        and compatible(m, base["model"], base["input"])
        and (
            m["source"] != PACK
            or (
                base.get("source_url") and base.get("recording_range") in ("pc", "full")
            )
        )
    )


def choose(items, key, base):
    matches = [
        m
        for p, m in items.items()
        if Path(p).name == key or m["id"] == key or p == key or p.endswith("/" + key)
    ]
    unique = {m["id"]: m for m in matches}
    if len(unique) != 1:
        raise ValueError(
            f"Unknown or ambiguous look {key}. Use an exact filename or checksum."
        )
    meta = next(iter(unique.values()))
    if not allowed(meta, base):
        raise ValueError(
            f"{key} has incompatible input or unverified adaptation permissions"
        )
    return meta


def correct(x, p):
    mid, r, b, t, hi, lo, contrast = p[:7]
    y = (x @ WEIGHTS)[..., None]
    bell = 4 * y * (1 - y)
    # Color gains operate on display-linear values. No sensor exposure is inferred.
    gains = np.array([1 + r - t / 2, 1 + t, 1 + b - t / 2]) ** (1 / 2.4)
    return (
        x * gains + bell * (mid + contrast * (y - 0.5)) + lo * (1 - y) ** 5 - hi * y**5
    )


def refine(x, p):
    compress, sat, black, white = p[8:]
    y = (x @ WEIGHTS)[..., None]
    amount = 1 + sat - compress * np.maximum(0, chroma(x)[..., None] - 0.55) ** 2 * 4
    return black + (1 + white - black) * (y + (x - y) * amount)


class Pipeline:
    def __init__(self, technical, meta):
        self.technical = technical
        self.meta = meta
        self.look = Table(meta["path"], expected=meta["id"]).require_unit()
        self.combined = meta["role"] == "combined"

    def evaluate(self, raw, p, omit_correction=False):
        base = self.technical(raw)
        return self.from_base(raw, base, p, omit_correction)

    def from_base(self, raw, base, p, omit_correction=False):
        if self.combined:
            result = self.look(raw)
            mixed = result + p[7] * (result - base)
            return refine(mixed if omit_correction else correct(mixed, p), p)
        x = base if omit_correction else correct(base, p)
        graded = self.look(x)
        return refine(graded + p[7] * (graded - x), p)


def squared(x):
    return float(np.mean(np.square(x)))


def style_distance(y, ref):
    # Probe order includes a neutral ramp, hue/saturation sweeps, a lattice and measured patches.
    delta = y - ref
    neutral = delta[:33]
    tint = neutral - neutral.mean(axis=1, keepdims=True)
    return float(
        np.sqrt(
            squared(delta)
            + squared(tint)
            + squared(np.diff(neutral, axis=0) * 5)
            + 0.25 * squared(np.diff(delta, axis=0))
            + squared(chroma(y) - chroma(ref))
        )
    )


def config(mode, user):
    scale, threshold = MODES[mode]
    if set(user) - {
        "bounds",
        "weights",
        "style_limit",
        "min_improvement",
        "skin_confidence",
    }:
        raise ValueError("Unknown optimizer setting")
    weights = {**WEIGHTS_DEFAULT, **user.get("weights", {})}
    bounds = {k: (a * scale, b * scale) for k, (a, b) in LIMITS.items()}
    bounds.update(user.get("bounds", {}))
    if set(bounds) != set(LIMITS) or set(weights) != set(WEIGHTS_DEFAULT):
        raise ValueError("Unknown optimizer bound or weight")
    for k, (a, b) in bounds.items():
        if not LIMITS[k][0] <= a <= 0 <= b <= LIMITS[k][1]:
            raise ValueError("Bounds must include zero within hard safety limits")
    if not all(0 <= w <= 100 for w in weights.values()):
        raise ValueError("Invalid weights")
    limit = user.get("style_limit", threshold)
    minimum = user.get("min_improvement", 0.02)
    skin = user.get("skin_confidence", 0.0)
    if not (0 <= limit <= 0.06 and 0 <= minimum <= 1 and 0 <= skin <= 1):
        raise ValueError("Invalid safety settings")
    return weights, bounds, limit, minimum, skin


class Objective:
    def __init__(self, pipe, raw, weights, skin, anchor=None, protect=False):
        self.raw = raw
        self.pipe = pipe
        self.weights = weights
        self.skin = skin
        self.base = pipe.technical(raw)
        self.original = pipe.from_base(raw, self.base, ZERO)
        self.y0 = self.original @ WEIGHTS
        self.technical_y = self.base @ WEIGHTS
        self.probes = probes()
        # A display chart belongs at the creative input, after camera conversion.
        # Combined looks instead use the raw camera lattice for both branches.
        self.full_reference = pipe.evaluate(self.probes, ZERO)
        self.probe_base = pipe.technical(self.probes) if pipe.combined else self.probes
        self.reference = pipe.from_base(self.probes, self.probe_base, ZERO)
        self.mid = float(np.median(self.technical_y))
        self.neutral = (
            (chroma(self.base) < 0.07)
            & (self.technical_y > 0.22)
            & (self.technical_y < 0.72)
        )
        self.balance_conf = min(1.0, self.neutral.mean() / 0.15)
        self.original_median = float(np.median(self.y0))
        self.protect = (
            protect
            or self.mid < 0.23
            or chroma(self.base).mean() > 0.29
            or np.std(np.median(self.technical_y, axis=1)) > 0.14
        )
        if self.neutral.any():
            neutral = np.median(self.base[self.neutral], axis=0)
            self.protect |= np.ptp(neutral) > 0.045
        # Preserve LUT-specific midpoint departures. No universal middle-gray target.
        shift = np.clip(0.32 * (np.clip(self.mid, 0.36, 0.59) - self.mid), -0.04, 0.04)
        self.anchor = anchor
        if anchor is not None:
            shift = np.clip(anchor["median"] - self.original_median, -0.05, 0.05)
        self.target = self.original_median + (0 if self.protect else shift)
        self.detail = np.percentile(self.y0, [1, 10, 90, 99])
        self.original_changes = np.diff(self.y0.mean(axis=1))
        self.ranges = np.max(np.abs(list(LIMITS.values())), axis=1)

    def losses(self, p, actual=None):
        y = self.pipe.from_base(self.raw, self.base, p) if actual is None else actual
        luma = y @ WEIGHTS
        lo, ld, hd, hi = self.detail
        q = np.percentile(luma, [1, 10, 50, 90, 99])
        detail = np.array([ld - lo, hi - hd])
        degradation = np.maximum(detail - np.array([q[1] - q[0], q[4] - q[3]]), 0)
        style = self.pipe.from_base(self.probes, self.probe_base, p, True)
        distance = style_distance(style, self.reference)
        # Guard the whole pipeline too, including its response to technical shifts.
        total_distance = style_distance(
            self.pipe.evaluate(self.probes, p), self.full_reference
        )
        skin_loss = (
            self.skin * squared((style[-24:-22] - self.reference[-24:-22]) / 0.03)
            if not self.pipe.combined
            else 0
        )
        balance = 0
        if self.neutral.any() and not self.protect:
            avg = correct(self.base[self.neutral], p).mean(axis=0)
            balance = self.balance_conf * squared((avg - avg.mean()) / 0.04)
        changes = np.diff(luma.mean(axis=1))
        extreme = np.maximum(np.abs(y - 0.5) - 0.49, 0)
        boundary = np.maximum(np.abs(y - 0.5) - 0.5, 0)
        tone_loss = ((q[2] - self.target) / 0.05) ** 2
        if self.anchor and not self.protect:
            tone_loss += 0.25 * ((chroma(y).mean() - self.anchor["chroma"]) / 0.08) ** 2
        terms = dict(
            clipping=squared(extreme / 0.04) + squared(boundary / 0.015),
            exposure=tone_loss,
            balance=balance,
            highlights=(degradation[1] / 0.03) ** 2,
            shadows=(degradation[0] / 0.03) ** 2,
            skin=skin_loss,
            style=(distance / 0.025) ** 2 + 0.08 * (total_distance / 0.04) ** 2,
            temporal=squared((changes - self.original_changes) / 0.02)
            if changes.size
            else 0.0,
            adjustment=squared(p / self.ranges),
            smoothness=squared(
                np.diff((style - self.reference)[:33], n=2, axis=0) / 0.005
            ),
        )
        loss = sum(self.weights[k] * v for k, v in terms.items())
        return float(loss), terms, distance, total_distance


def optimize(pipe, train, hold, mode, user, n, anchor=None, protect=False):
    weights, bounds, limit, minimum, skin = config(mode, user)
    obj = Objective(pipe, train, weights, skin, anchor, protect)
    if obj.protect or obj.balance_conf < 0.25:
        for key in ("red", "blue", "tint"):
            bounds[key] = (0, 0)
    check = Objective(pipe, hold, weights, skin, anchor, protect) if len(hold) else None
    x = grid(n)
    source = pipe.evaluate(x, ZERO)
    baseline = grid_processor(source)
    initial = obj.losses(ZERO)
    report = dict(
        mode=mode,
        weights=weights,
        bounds=bounds,
        style_limit=limit,
        minimum=minimum,
        protected=bool(obj.protect),
        before=initial,
        accepted=False,
        parameters=dict.fromkeys(LIMITS, 0.0),
    )
    if mode == "original" or not check or len(train) < 2:
        report["reason"] = (
            "Original requested"
            if mode == "original"
            else "Insufficient disjoint frames"
        )
        return source, report
    before = check.losses(ZERO, baseline(hold))
    report["held_out_before"] = before

    def cost(p):
        return obj.losses(p)[0]

    result = minimize(
        cost,
        ZERO,
        method="L-BFGS-B",
        bounds=list(bounds.values()),
        options=dict(maxiter=25, eps=2e-4, maxfun=380, ftol=1e-8),
    )
    # Select a conservative step using training samples only.
    candidates = [
        (result.x * scale, obj.losses(result.x * scale))
        for scale in (1.0, 0.75, 0.5, 0.25, 0.125)
    ]
    feasible = [pair for pair in candidates if max(pair[1][2:]) <= limit]
    p, after = min(feasible or candidates, key=lambda pair: pair[1][0])
    baked = pipe.evaluate(x, p)
    candidate = grid_processor(baked)
    test = check.losses(p, candidate(hold))
    error = np.abs(candidate(hold) - pipe.evaluate(hold, p))
    deviation = style_distance(candidate(obj.probes), baseline(obj.probes))
    report.update(
        candidate=dict(zip(LIMITS, p)),
        after=after,
        held_out_after=test,
        optimizer_message=str(result.message),
        evaluations=result.nfev,
        baked_style_deviation=deviation,
        interpolation_max=float(error.max()),
    )
    reason = None
    if not np.isfinite(baked).all() or not np.isfinite([after[0], test[0]]).all():
        reason = "Non-finite result"
    elif max(after[2], deviation, after[3]) > limit:
        reason = "Style threshold exceeded"
    elif after[0] >= initial[0] - max(0.0001, initial[0] * minimum):
        reason = "No meaningful training improvement"
    elif test[0] >= before[0] - max(0.0001, before[0] * minimum):
        reason = "Held-out improvement insufficient"
    elif test[1]["clipping"] > before[1]["clipping"] + 0.002:
        reason = "Increased held-out clipping"
    if reason:
        report["reason"] = reason
        return source, report
    report.update(
        accepted=True,
        parameters=dict(zip(LIMITS, p)),
        reason="Improved training and held-out losses within style limits",
    )
    return baked, report


def grid_processor(values):
    from cube import processor

    return processor(values)

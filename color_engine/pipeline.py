"""Pure transform evaluation shared by grade generation and independent inspection."""

import numpy as np

from .core import WEIGHTS, Table, chroma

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

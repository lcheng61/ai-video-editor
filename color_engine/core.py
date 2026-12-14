"""Color contracts and deterministic float transforms."""

import hashlib
import json
from pathlib import Path

import numpy as np
from cube import processor, read_table

REC = "Rec.709"
WEIGHTS = np.array([0.2126, 0.7152, 0.0722])
VERSION = "1.0"


def dump(path, obj):
    def convert(x):
        if isinstance(x, (np.ndarray, np.generic)):
            return x.tolist()
        if isinstance(x, Path):
            return str(x)
        raise TypeError(type(x))

    Path(path).write_text(
        json.dumps(obj, default=convert, allow_nan=False, indent=2) + "\n"
    )


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def grid(n):
    return np.indices((n, n, n), dtype=np.float32)[::-1].transpose(1, 2, 3, 0) / (n - 1)


def save_cube(path, values, title):
    if not np.isfinite(values).all():
        raise ValueError("Non-finite grade")
    with path.open("x") as stream:
        np.savetxt(
            stream,
            values.reshape(-1, 3),
            fmt="%.8f",
            header=f'TITLE "{title}"\nLUT_3D_SIZE {len(values)}',
            comments="",
        )


class Table:
    def __init__(self, path, method="tetrahedral", expected=None):
        self.path = Path(path)
        self.digest = sha(path)
        if expected and expected != self.digest:
            raise ValueError("LUT changed since indexing. Refresh library.")
        self.cube, self.lo, self.hi = read_table(path)
        self.method = method
        self.apply = processor(self.cube, method)

    def __call__(self, rgb):
        # Input extrapolation uses constant boundary extension. Output remains floating point.
        return self.apply(np.clip((rgb - self.lo) / (self.hi - self.lo), 0, 1))

    def require_unit(self):
        if np.any(self.lo != 0) or np.any(self.hi != 1):
            raise ValueError(
                "Non-unit domain requires an explicit working-space transform"
            )
        return self


def chroma(x):
    return np.ptp(x, axis=-1)


def identity(x):
    return x


def stats(x):
    return dict(
        p01_p50_p99=np.percentile(x @ WEIGHTS, [1, 50, 99]),
        mean_chroma=chroma(x).mean(),
        out_of_gamut=((x < 0) | (x > 1)).any(axis=-1).mean(),
        at_floor=(x.min(axis=-1) <= 0.001).mean(),
        at_ceiling=(x.max(axis=-1) >= 0.999).mean(),
    )

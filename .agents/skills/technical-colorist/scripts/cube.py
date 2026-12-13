"""Unit-domain .cube import and trilinear interpolation adapted from v0.2."""
from pathlib import Path
from itertools import product
import numpy as np


def read_cube(path):
    size = None
    rows = []
    domains = {"DOMAIN_MIN": [0.] * 3, "DOMAIN_MAX": [1.] * 3}
    for line in Path(path).read_text().splitlines():
        fields = line.partition("#")[0].split()
        if not fields or fields[0] == "TITLE":
            continue
        if fields[0] == "LUT_3D_SIZE" and len(fields) == 2 and size is None:
            size = int(fields[1])
        elif fields[0] in domains:
            if list(map(float, fields[1:])) != domains[fields[0]]:
                raise ValueError("Only unit-domain cubes supported")
        elif len(fields) == 3:
            rows.append(list(map(float, fields)))
        else:
            raise ValueError("Unsupported cube directive")
    if not size or not 2 <= size <= 256 or len(rows) != size**3 or not np.isfinite(rows).all():
        raise ValueError("Invalid 3D cube")
    return np.array(rows).reshape(size, size, size, 3)


def lookup(x, cube):
    pos = np.clip(x, 0, 1) * (len(cube)-1)
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo+1, len(cube)-1)
    fraction = pos-lo
    result = np.zeros_like(x, dtype=float)
    for corner in product((0, 1), repeat=3):
        r, g, b = [(hi if upper else lo)[..., axis] for axis, upper in enumerate(corner)]
        weight = np.prod(np.where(corner, fraction, 1-fraction), axis=-1)
        result += cube[b, g, r] * weight[..., None]
    return result

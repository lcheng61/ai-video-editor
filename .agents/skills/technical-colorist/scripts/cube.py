"""Parse RGB cube tables. OCIO uses blue-fastest storage internally."""
from pathlib import Path

import numpy as np
import PyOpenColorIO as ocio


def read_table(path):
    size = None
    rows = []
    ends = {}
    with Path(path).open(encoding="utf-8-sig") as source:
        for line in source:
            fields = line.partition("#")[0].split()
            if not fields:
                continue
            key, *values = fields
            if key == "TITLE" and not rows:
                continue
            if key == "LUT_3D_SIZE" and size is None and len(values) == 1:
                size = int(values[0])
                if not 2 <= size <= 129:
                    raise ValueError("Expected a 2–129 point 3D cube")
            elif key == "LUT_3D_INPUT_RANGE" and len(values) == 2 and not ends and not rows:
                ends = dict(DOMAIN_MIN=[float(values[0])]*3, DOMAIN_MAX=[float(values[1])]*3)
            elif key in ("DOMAIN_MIN", "DOMAIN_MAX") and len(values) == 3 and key not in ends and not rows:
                ends[key] = list(map(float, values))
            elif size and len(fields) == 3 and len(rows) < size**3:
                rows.append(list(map(float, fields)))
            else:
                raise ValueError("Invalid data or unsupported cube directive (standalone 3D required)")
    lo = np.array(ends.get("DOMAIN_MIN", [0.]*3))
    hi = np.array(ends.get("DOMAIN_MAX", [1.]*3))
    if not np.isfinite([lo, hi]).all() or np.any(hi <= lo):
        raise ValueError("Invalid cube domain")
    if not size or len(rows) != size**3 or not np.isfinite(rows).all():
        raise ValueError("Invalid 3D cube")
    return np.asarray(rows).reshape(size, size, size, 3), lo, hi


def read_cube(path):
    cube, lo, hi = read_table(path)
    if np.any(lo != 0) or np.any(hi != 1):
        raise ValueError("This video path requires unit-domain cubes")
    return cube


def processor(cube, interpolation="tetrahedral"):
    mode = {"tetrahedral": ocio.INTERP_TETRAHEDRAL, "trilinear": ocio.INTERP_LINEAR}[interpolation]
    transform = ocio.Lut3DTransform(gridSize=len(cube), interpolation=mode)
    transform.setData(np.ascontiguousarray(cube.transpose(2, 1, 0, 3), dtype=np.float32))
    cpu = ocio.Config.CreateRaw().getProcessor(transform).getDefaultCPUProcessor()

    def apply(x):
        result = np.array(x, dtype=np.float32, order="C", copy=True)
        cpu.applyRGB(result.reshape(-1, 3))
        return result
    return apply


def lookup(x, cube):
    return processor(cube)(x)

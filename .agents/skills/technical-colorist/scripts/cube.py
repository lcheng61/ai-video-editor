"""Unit-domain .cube import and tetrahedral interpolation with OpenColorIO."""
from pathlib import Path
import PyOpenColorIO as ocio
import numpy as np


def read_cube(path):
    size = None
    rows = []
    domains = {"DOMAIN_MIN": [0.] * 3, "DOMAIN_MAX": [1.] * 3}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        fields = line.partition("#")[0].split()
        if not fields or fields[0] == "TITLE":
            continue
        if fields[0] == "LUT_3D_SIZE" and len(fields) == 2 and size is None:
            size = int(fields[1])
        elif fields[0] == "LUT_3D_INPUT_RANGE":
            if list(map(float, fields[1:])) != [0., 1.]:
                raise ValueError("Only unit-domain cubes supported")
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
    # .cube files vary red fastest. OCIO stores blue fastest.
    transform = ocio.Lut3DTransform(gridSize=len(cube), interpolation=ocio.INTERP_TETRAHEDRAL)
    transform.setData(np.ascontiguousarray(cube.transpose(2, 1, 0, 3), dtype=np.float32))
    cpu = ocio.Config.CreateRaw().getProcessor(transform).getDefaultCPUProcessor()
    result = np.array(x, dtype=np.float32, order="C", copy=True)
    cpu.applyRGB(result.reshape(-1, 3))
    return result

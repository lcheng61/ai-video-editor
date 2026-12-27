#!/usr/bin/env python3
"""
gen_cubes.py — generate adaptive_only.cube and full_orig_*.cube files.

Usage:
    python3 gen_cubes.py <adaptation.json> <cubes_dir> [luts_dir]

Outputs into <cubes_dir>:
    adaptive_only.cube          — 33³ correction-only cube (Rec.709 → Rec.709)
    full_orig_documentary.cube  — vendor+adaptive+documentary (33³, D-Log in)
    full_orig_natural.cube
    full_orig_nordic.cube
"""

import json
import sys
from pathlib import Path

import numpy as np

# Allow running from the project root without installing the package.
sys.path.insert(0, str(Path(__file__).parent))

from color_engine.core import Table, grid, save_cube
from color_engine.pipeline import LIMITS, correct, refine

ORIG_LUTS = [
    ("orig_documentary", "Original/documentary.cube"),
    ("orig_natural",     "Original/natural.cube"),
    ("orig_nordic",      "Original/nordic.cube"),
]

SIZE = 33


def params_array(params_dict):
    keys = list(LIMITS.keys())
    return np.array([params_dict.get(k, 0.0) for k in keys], dtype=np.float64)


def write(path, values, title):
    if path.exists():
        path.unlink()
    save_cube(path, values, title)


def gen_adaptive_only(params_dict, out_path):
    p = params_array(params_dict)
    identity = grid(SIZE).astype(np.float64)
    corrected = correct(identity, p)
    result = refine(corrected, p)
    result = np.clip(result, 0.0, 1.0).astype(np.float32)
    write(out_path, result, "Adaptive correction only")
    delta = np.abs(result - grid(SIZE)).max()
    print(f"   adaptive_only.cube  max Δ from identity = {delta:.5f}")


def gen_full_chain(grade_cube_path, lut_path, slug, out_path):
    grade = Table(grade_cube_path)
    orig  = Table(lut_path)
    identity = grid(SIZE).astype(np.float64)
    # Apply grade.cube (D-Log → Rec.709), then orig (Rec.709 → Rec.709)
    after_grade = grade(identity)
    after_orig  = orig(after_grade)
    result = np.clip(after_orig, 0.0, 1.0).astype(np.float32)
    write(out_path, result, f"Vendor + Adaptive + {slug}")
    print(f"   full_{slug}.cube")


def main():
    if len(sys.argv) < 3:
        print("Usage: gen_cubes.py <adaptation.json> <cubes_dir> [luts_dir]")
        sys.exit(1)

    adaptation_path = Path(sys.argv[1])
    cubes_dir       = Path(sys.argv[2])
    luts_dir        = Path(sys.argv[3]) if len(sys.argv) > 3 else Path.home() / "LUTs"

    adaptation  = json.loads(adaptation_path.read_text())
    params_dict = adaptation["decision"]["parameters"]
    grade_cube  = cubes_dir / "vendor_adaptive.cube"

    cubes_dir.mkdir(parents=True, exist_ok=True)

    # 1. Adaptive-only cube
    gen_adaptive_only(params_dict, cubes_dir / "adaptive_only.cube")

    # 2. Full-chain cubes (grade.cube chained with each Original Pack LUT)
    for slug, rel_path in ORIG_LUTS:
        lut_path = luts_dir / rel_path
        if not lut_path.exists():
            print(f"   skip full_{slug}.cube — LUT not found: {lut_path}")
            continue
        if not grade_cube.exists():
            print(f"   skip full_{slug}.cube — grade cube not found: {grade_cube}")
            continue
        gen_full_chain(grade_cube, lut_path, slug, cubes_dir / f"full_{slug}.cube")


if __name__ == "__main__":
    main()

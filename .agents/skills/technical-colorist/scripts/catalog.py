"""Local LUT inventory and input-domain checks. No network or image inference."""
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from cube import lookup, read_cube

PACK = "https://github.com/Codebater/pocket4-luts"
DJI = "DJI"
LOGS = ("D-Log", "D-Log M", "D-Log 2")
# SHA-256 from the Pocket 4P files linked by DJI's product download center.
# Only V1 standard D-Log is byte-identical to the Pocket 4 reference.
DJI_ROOT = ("https://terra-1-g.djicdn.com/851d20f7b9f64838a34cd02351370894/"
            "HG224%20LUT/DJI%20OSMO%20Pocket%204P%20")
DJI_FILES = {
    "ca8bc7d3bf382512ed9501137c8b88d1829ae9b22a84965d7d2e1339f615de72":
        ("D-Log", "technical", "1.0", ("PP-041", "Osmo Pocket 4")),
    "d029a958519a41f3fb98ce9ad11cc1f3fe9c7c8c48a91955136363bcc19847b9":
        ("D-Log", "technical", "2.0", ("PP-041",)),
    "fa6537da3235c281da6e361806d3e9ee93f5532ad95471878c5d6c05157caa9c":
        ("D-Log 2", "technical", "1.0", ("PP-041",)),
    "32b9b49d52fde38f95cbc1d0a4f486fcbf176eb82d28481b25d4f9a0b006734e":
        ("D-Log 2", "combined", "1.0", ("PP-041",)),
}


def official(digest):
    mode, role, version, models = DJI_FILES[digest]
    variant = "vivid%20" if role == "combined" else ""
    size = 65 if mode == "D-Log 2" else 33
    url = DJI_ROOT + mode.replace(" ", "") + f"%20to%20Rec.709%20{variant}V{version}%20size{size}.cube"
    return dict(source=DJI, role=role, input=mode, model=models[0], version=version,
                license="DJI terms (not supplied)", baseline=True, source_url=url,
                compatible_models=list(models), sha256=digest)


def validation(cube):
    # Inspect the neutral axis at 4096 positions, reporting dips in 10-bit code values.
    # Non-monotonic creative looks can be intentional. Never infer a profile from a ramp.
    ramp = np.repeat(np.linspace(0, 1, 4096)[:, None], 3, axis=1)
    tone = lookup(ramp, cube).astype(float).mean(axis=1)
    worst = float(max(0., -np.diff(tone).min()) * 1023)
    return dict(minimum=float(cube.min()), maximum=float(cube.max()),
                neutral_dip_cv10=round(worst, 5), neutral_within_one_code=worst <= 1.0)


def describe_lut(path):
    path = Path(path).resolve()
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    header = data[:4096].decode("utf-8-sig", errors="replace")
    size = re.search(r"(?m)^\s*LUT_3D_SIZE\s+(\d+)", header)
    if not size:
        raise ValueError(f"Missing 3D size in {path.name}")
    meta = dict(role="unknown", model=None, input=None, source="unknown",
                version="unknown", license="unknown", baseline=False)
    sidecar = path.with_suffix(path.suffix + ".json")
    if sidecar.is_file():
        fields = json.loads(sidecar.read_text())
        if not isinstance(fields, dict) or set(fields) - (set(meta) | {"sha256"}):
            raise ValueError(f"Invalid LUT metadata in {sidecar}")
        if fields.get("sha256", digest) != digest:
            raise ValueError(f"Checksum mismatch for {path.name}")
        meta.update(fields)
    pack = re.search(r"POCKET 4P D-Log2 LUT pack v([\d.]+)", header, re.I)
    if pack:
        meta.update(source=PACK, role="combined", input="D-Log 2", model="PP-041",
                    license="CC BY 4.0", version=pack[1], baseline=False)
    elif digest in DJI_FILES:
        return dict(official(digest), path=str(path), size=int(size[1]))
    elif re.search(r"(?im)^# Source profile: log", header):
        meta.update(role="combined", source="Technical Colorist", input="Log", baseline=False)
    elif re.search(r"(?im)^# Source profile: rec709", header):
        meta.update(role="creative", source="Technical Colorist", input="Rec.709", baseline=False)
    elif not sidecar.is_file():
        # A filename can flag a conversion but cannot authenticate a camera pairing.
        token = re.search(r"d[-_ ]?log[-_ ]?(2|m)?", path.stem, re.I)
        if token:
            mode = {"2": "D-Log 2", "m": "D-Log M", "": "D-Log"}[(token[1] or "").lower()]
            meta.update(input=mode, role="technical")
    if meta["role"] not in ("technical", "combined", "creative", "unknown"):
        raise ValueError("Unknown LUT role")
    if meta["role"] == "creative" and meta["input"] != "Rec.709":
        raise ValueError("Creative LUTs must declare Rec.709 input")
    if meta["role"] in ("technical", "combined") and meta["input"] not in (*LOGS, "Log"):
        raise ValueError("Conversion requires an exact Log input")
    if type(meta["baseline"]) is not bool or any(
            not isinstance(v, str) for k, v in meta.items() if k != "baseline" and v is not None):
        raise ValueError("Invalid LUT metadata types")
    return dict(meta, path=str(path), size=int(size[1]), sha256=digest)


def discover(root, validate=False):
    items, errors = {}, {}
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() != ".cube" or not path.is_file() or path.is_symlink():
            continue
        key = path.relative_to(root).as_posix()
        try:
            meta = describe_lut(path)
            if validate:
                meta["validation"] = validation(read_cube(path))
            items[key] = meta
        except (OSError, ValueError, IndexError, TypeError) as exc:
            errors[key] = str(exc)
    return items, errors


def checked(meta):
    path = Path(meta["path"])
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError(f"Checksum mismatch for {path.name}")
    return read_cube(path)


def model_matches(meta, model):
    return model in meta.get("compatible_models", [meta["model"]])


def compatible(meta, model, mode):
    return bool(model and mode in LOGS and model_matches(meta, model) and meta["input"] == mode)


def baseline(items, model, mode):
    matches = {m["sha256"]: m for m in items.values()
               if compatible(m, model, mode) and m["baseline"] and m["source"] == DJI}
    # Codebater uses the standard DJI transform. Keep vivid available as a look.
    standard = {key: m for key, m in matches.items() if m["role"] == "technical"}
    matches = standard or matches
    if len(matches) > 1:
        raise ValueError(f"Multiple DJI baselines for {model} {mode}. Select --input-lut explicitly.")
    return next(iter(matches.values()), None)


def check_conversion(meta, model, mode):
    if meta["role"] == "creative" or meta["source"] == PACK:
        raise ValueError("Use a technical camera LUT for conversion and select the look separately")
    if meta["input"] and meta["input"] != mode:
        raise ValueError(f"Conversion expects {meta['input']}, clip declares {mode or 'unknown'}")
    if meta["model"] and not model_matches(meta, model):
        raise ValueError(f"Conversion expects {meta['model']}, clip declares {model or 'unknown'}")

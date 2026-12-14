"""Local LUT inventory and input-domain checks. No network or image inference."""
import hashlib
import json
from pathlib import Path
import re

from cube import read_cube

PACK = "https://github.com/Codebater/pocket4-luts"
DJI = "DJI"
LOGS = ("D-Log", "D-Log M", "D-Log 2")
# The two locally supplied DJI files. Keep renamed copies in the same input domain.
DJI_FILES = {
    "ca8bc7d3bf382512ed9501137c8b88d1829ae9b22a84965d7d2e1339f615de72":
        ("Osmo Pocket 4", "D-Log", "technical"),
    "32b9b49d52fde38f95cbc1d0a4f486fcbf176eb82d28481b25d4f9a0b006734e":
        ("PP-041", "D-Log 2", "combined"),
}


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
        model, mode, role = DJI_FILES[digest]
        meta.update(source=DJI, role=role, input=mode, model=model, version="1.0",
                    license="DJI terms (not supplied)", baseline=True)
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
                read_cube(path)
            items[key] = meta
        except (OSError, ValueError, IndexError, TypeError) as exc:
            errors[key] = str(exc)
    return items, errors


def checked(meta):
    path = Path(meta["path"])
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError(f"Checksum mismatch for {path.name}")
    return read_cube(path)


def compatible(meta, model, mode):
    return bool(model and mode in LOGS and meta["model"] == model and meta["input"] == mode)


def baseline(items, model, mode):
    matches = {m["sha256"]: m for m in items.values()
               if compatible(m, model, mode) and m["baseline"] and m["source"] == DJI}
    if len(matches) > 1:
        raise ValueError(f"Multiple DJI baselines for {model} {mode}. Select --input-lut explicitly.")
    return next(iter(matches.values()), None)


def check_conversion(meta, model, mode):
    if meta["role"] == "creative" or meta["source"] == PACK:
        raise ValueError("Use a technical camera LUT for conversion and select the look separately")
    if meta["input"] and meta["input"] != mode:
        raise ValueError(f"Conversion expects {meta['input']}, clip declares {mode or 'unknown'}")
    if meta["model"] and meta["model"] != model:
        raise ValueError(f"Conversion expects {meta['model']}, clip declares {model or 'unknown'}")

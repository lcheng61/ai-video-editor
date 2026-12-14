"""Route one original through one conversion and optional Rec.709 look."""
from pathlib import Path
import cv2
import numpy as np

from catalog import PACK, DJI, checked, compatible, describe_lut, check_conversion
from cube import lookup


def prepare(args, path):
    args.base = describe_lut(args.input_lut) if args.input_lut else None
    if args.base:
        check_conversion(args.base, args.model, args.recording_mode)
        if args.base["role"] == "unknown":
            args.base.update(role="technical", input=args.recording_mode or "Log", model=args.model)
    key = path.relative_to(args.source.resolve()).as_posix() if args.source.is_dir() else path.name
    choice = args.selections.get(key, {})
    if not isinstance(choice, dict) or set(choice) - {"lut", "intensity", "compare"}:
        raise ValueError(f"Invalid LUT selection for {key}")
    args.intensity = choice.get("intensity", args.intensity)
    args.compare_lut = choice.get("compare", args.compare_lut)
    if not isinstance(args.compare_lut, list) or not all(isinstance(k, str) for k in args.compare_lut):
        raise ValueError("compare must be an array of library keys")
    args.options = {name: m for name, m in args.catalog.items()
                    if m["role"] == "creative" or (m["role"] == "combined" and
                    compatible(m, args.model, args.recording_mode) and m != args.base)}
    name = choice.get("lut", args.lut)
    if name is not None and not isinstance(name, str):
        raise ValueError("lut must be a library key")
    if name and args.creative_lut:
        raise ValueError("Select either a library LUT or a creative file")
    select(args, name, args.creative_lut)


def selection(args, name):
    if not isinstance(name, str) or name not in args.options:
        raise ValueError(f"Unknown or incompatible look {name} for {args.model} {args.recording_mode}. "
                         "Use a compatible combined LUT or a Rec.709 creative LUT.")
    meta = args.options[name]
    if meta["source"] == PACK and not (args.base and args.base["source"] == DJI and args.base["baseline"]):
        raise ValueError("Pocket4 looks require a matching official DJI comparison baseline")
    return meta


def select(args, name, external):
    if type(args.intensity) not in (float, int) or not 0 <= args.intensity <= 1:
        raise ValueError("LUT intensity must be between 0 and 1")
    meta = None
    if name:
        meta = selection(args, name)
    elif external:
        meta = describe_lut(external)
        if meta["role"] == "unknown":
            raise ValueError("Unclassified LUT. Add a .cube.json sidecar declaring a Rec.709 creative look.")
        if meta["role"] != "creative":
            raise ValueError("A conversion cannot be applied as a creative LUT. Select a combined library look.")
        meta.update(role="creative", input="Rec.709")
    if meta and args.base and meta["sha256"] == args.base["sha256"]:
        raise ValueError("Cannot apply the input conversion twice")
    args.look = meta
    args.lut = name or ""
    args.creative_lut = Path(meta["path"]) if meta else None
    args.creative = checked(meta) if meta else None


def mix(source, base, meta, cube, strength):
    if meta is None or strength == 0:
        return base
    # A combined transform consumes original Log, never the converted image.
    converted = lookup(source if meta["role"] == "combined" else base, cube)
    return np.clip(base + strength * (np.clip(converted, 0, 1) - base), 0, 1)


def tile(title, x):
    pixels = np.rint(np.clip(x[:, :, ::-1], 0, 1)*65535).astype(np.uint16)
    tile = cv2.copyMakeBorder(pixels, 36, 0, 2, 2, cv2.BORDER_CONSTANT)
    scale = min(.55, pixels.shape[1]/max(1, cv2.getTextSize(title, 0, 1, 1)[0][0]+20))
    label = np.zeros(tile[:36].shape, dtype=np.uint8)
    cv2.putText(label, title, (6, 23), 0, scale, (255,)*3, 1)
    tile[:36] = label.astype(np.uint16)*257
    return tile

def comparison(folder, source, args):
    if not args.compare_lut:
        return []
    base = np.clip(lookup(source, args.camera), 0, 1) if args.base else source
    tiles = []
    records = []

    def add(title, x):
        tiles.append(tile(title, x))

    add("Original", source)
    add("DJI baseline" if args.base and args.base["source"] == DJI else
        "Camera conversion" if args.base else "Rec.709 reference", base)
    for key in args.compare_lut:
        meta = selection(args, key)
        result = mix(source, base, meta, checked(meta), args.intensity)
        add(f"{Path(key).stem} {args.intensity:.0%}", result)
        records.append(meta)
    if not cv2.imwrite(str(folder/"looks.png"), np.concatenate(tiles, axis=1)):
        raise ValueError("Cannot save LUT comparison")
    return records

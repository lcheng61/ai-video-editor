"""Validate DJI sidecars before using them for preliminary measurements."""
from pathlib import Path
import math
from metadata import cached_probe


def mismatch(source, proxy):
    if not source.get("timecode") and not source.get("creation_time"):
        return "no timing identity"
    for key in ("timecode", "creation_time", "color_range", "color_space", "color_transfer",
                "color_primaries"):
        if source.get(key) != proxy.get(key):
            return key + " mismatch"
    for key in ("CameraModel", "ColorGammaSxS", "WhiteBalanceKelvin", "WhiteBalanceTintCc", "LensType"):
        if source["dji"].get(key) != proxy["dji"].get(key):
            return key + " mismatch"
    def rotation(info):
        return next((s["rotation"] for s in info.get("side_data_list", []) if "rotation" in s), 0)
    if (proxy["width"] >= source["width"] or rotation(source) != rotation(proxy)
            or proxy["width"] * source["height"] != source["width"] * proxy["height"]):
        return "geometry mismatch"
    if not 1 <= proxy["fps"] <= source["fps"]:
        return "invalid frame rate"
    ratio = source["fps"] / proxy["fps"]
    if not math.isclose(ratio, round(ratio), abs_tol=.001):
        return "frame rate mismatch"
    for info in (source, proxy):
        if info.get("avg_frame_rate") != info.get("r_frame_rate"):
            return "uncertain frame rate"
    delta = abs(float(source["duration"]) - float(proxy["duration"]))
    if not delta <= 1/proxy["fps"] + .00001:
        return "duration mismatch"
    return None


def select(path, info, original=False):
    path = Path(path)
    if original or path.suffix.lower() != ".mp4":
        return path, info, "original requested" if original else "not MP4"
    try:
        matches = [p for p in path.parent.iterdir()
                   if p.name.casefold() == (path.stem + ".lrf").casefold()]
        if not matches:
            return path, info, "missing"
        if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
            return path, info, "ambiguous or invalid"
        proxy = matches[0]
        metadata, _ = cached_probe(proxy)
        reason = mismatch(info, metadata)
        if reason:
            return path, info, reason
        return proxy, metadata, "matched"
    except (SystemExit, OSError, ValueError, TypeError, KeyError, ArithmeticError):
        return path, info, "unreadable"


def describe(selected):
    path, info, reason = selected
    return dict(file=path.name, pairing=reason, width=info["width"], height=info["height"],
                fps=info["fps"], pixel_format=info.get("pix_fmt"))

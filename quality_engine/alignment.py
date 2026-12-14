"""Conservative SDR delivery gate. Never authorize a pair from metadata alone."""

from pathlib import Path

import cv2
import numpy as np

# Time, mean RGB levels and low-frequency spatial change signatures.
ROW = 1 + 3 + 16 * 9 - 1


def capture(stream, output):
    """Spool numeric descriptors during the existing original-cadence pass."""
    output.seek(0)
    output.truncate()
    for t, rgb in stream:
        y = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        coeff = cv2.dct(y)[:9, :16].flatten()[1:] / np.sqrt(y.size)
        row = np.r_[t, cv2.mean(rgb)[:3], coeff].astype("<f8")
        output.write(row.tobytes())
        yield t, rgb


def compatible(candidate, reference):
    for record in (candidate, reference):
        m = record["metadata"]
        if (
            record["decode"]["status"] != "pass"
            or record.get("temporal", {}).get("status") != "measured"
        ):
            return "Full decode and timestamped content scan required"
        if (
            record["color"].get("input") != "Rec.709"
            or record["color"]["status"] != "measured"
        ):
            return "Require two verified display Rec.709 inputs without Log conversion"
        if (
            any(
                m.get(k) != "bt709"
                for k in ("color_space", "color_primaries", "color_transfer")
            )
            or m.get("color_range") != "tv"
        ):
            return "Require tagged limited-range BT.709 SDR"
        if m.get("pix_fmt") not in ("yuv420p", "yuv420p10le"):
            return "Supported formats are 8-bit or 10-bit planar 4:2:0"
        if (
            not m.get("fps")
            or not m.get("duration")
            or not m.get("frame_count")
            or record["decode"]["count_mismatch"]
        ):
            return "Uncertain frame count or duration"
        if m.get("field_order") not in ("progressive", None, "unknown"):
            return "Interlaced input is unsupported"
    a, b = candidate["metadata"], reference["metadata"]
    for key in (
        "width",
        "height",
        "rotation",
        "sample_aspect_ratio",
        "pix_fmt",
        "frame_count",
    ):
        if a.get(key) != b.get(key):
            return "Mismatch in " + key
    if (
        abs(a["fps"] - b["fps"]) > 0.001
        or abs(a["duration"] - b["duration"]) > 0.1 / a["fps"]
    ):
        return "Frame rate or duration mismatch"
    return None


def rows(path):
    with Path(path).open("rb") as file:
        while packet := file.read(ROW * 8):
            if len(packet) != ROW * 8:
                raise ValueError("Incomplete frame signature")
            yield np.frombuffer(packet, dtype="<f8")


def confirm(candidate, reference, count, fps):
    """Reject substantial color or structure differences and better adjacent matches."""
    result = dict(
        status="unavailable",
        frames_checked=0,
        max_time_error=0.0,
        max_channel_delta=0.0,
        max_structure_error=0.0,
    )
    previous = None
    refs = rows(reference)
    current = next(refs, None)
    try:
        for i, x in enumerate(rows(candidate)):
            following = next(refs, None)
            if current is None:
                raise ValueError("Missing reference signature")
            dt = float(abs(x[0] - current[0]))
            bias = float(np.max(np.abs(x[1:4] - current[1:4])))
            error = float(np.linalg.norm(x[4:] - current[4:]))
            result.update(
                frames_checked=i + 1,
                max_time_error=max(dt, result["max_time_error"]),
                max_channel_delta=max(bias, result["max_channel_delta"]),
                max_structure_error=max(error, result["max_structure_error"]),
            )
            if dt > min(0.002, 0.1 / fps):
                raise ValueError("Relative presentation timestamps differ")
            if bias > 5:
                raise ValueError("Color or brightness differs")
            if error > 5:
                raise ValueError("Spatial content differs")
            for other in (previous, following):
                if (
                    other is not None
                    and error > 0.35
                    and np.linalg.norm(x[4:] - other[4:]) < error * 0.45
                ):
                    raise ValueError("Adjacent reference frame fits better")
            previous, current = current, following
        if result["frames_checked"] != count or current is not None:
            raise ValueError("Signature count mismatch")
    except ValueError as e:
        return dict(result, reason=str(e))
    finally:
        refs.close()
    return dict(result, status="passed")

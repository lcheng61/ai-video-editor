"""Stream metadata and bounded decoded timestamp audit."""

from fractions import Fraction
from functools import cache
import json
import subprocess
import tempfile

from metadata import command, probe
from color_engine.core import sha

FIELDS = (
    "width",
    "height",
    "display_aspect_ratio",
    "sample_aspect_ratio",
    "rotation",
    "fps",
    "frame_count",
    "duration",
    "bit_depth",
    "pix_fmt",
    "chroma",
    "audio_count",
    "sample_rates",
    "channels",
    "layouts",
    "codec_name",
    "color_primaries",
    "color_transfer",
    "color_space",
    "color_range",
    "bit_rate",
    "timing",
    "sha256",
)
ADVISORY = {
    "codec_name",
    "bit_rate",
    "pix_fmt",
    "color_primaries",
    "color_transfer",
    "color_space",
    "color_range",
}


def number(value):
    return None if value in (None, "N/A") else float(value)


@cache
def formats():
    data = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_pixel_formats", "-of", "json"]
    )
    return {p["name"]: p for p in json.loads(data)["pixel_formats"]}


def inspect(path, checksum):
    try:
        info = probe(path)
    except SystemExit as e:
        raise ValueError(str(e)) from e
    fields = "stream=index,codec_type,codec_name,field_order,width,height,pix_fmt,display_aspect_ratio,sample_aspect_ratio,bit_rate,start_time,duration,time_base,nb_frames,sample_rate,channels,channel_layout:stream_disposition=attached_pic"
    streams = json.loads(
        subprocess.check_output(
            command("ffprobe", path) + ["-show_entries", fields, "-of", "json"]
        )
    )["streams"]
    video = next(
        s
        for s in streams
        if s["codec_type"] == "video"
        and not s.get("disposition", {}).get("attached_pic")
    )
    audio = [s for s in streams if s["codec_type"] == "audio"]
    fmt = formats().get(info.get("pix_fmt"), {})
    depth = max((c["bit_depth"] for c in fmt.get("components", [])), default=None)
    subsampling = {(1, 1): "4:2:0", (1, 0): "4:2:2", (0, 0): "4:4:4", (2, 0): "4:1:1"}
    chroma = None
    if fmt.get("nb_components", 0) >= 3:
        chroma = (
            "RGB"
            if fmt["flags"]["rgb"]
            else subsampling.get((fmt.get("log2_chroma_w"), fmt.get("log2_chroma_h")))
        )
    meta = {**info, **video}
    meta.update(
        bit_depth=depth,
        chroma=chroma,
        rotation=next(
            (r["rotation"] for r in info.get("side_data_list", []) if "rotation" in r),
            0,
        ),
        duration=number(video.get("duration")),
        bit_rate=int(video["bit_rate"]) if "bit_rate" in video else None,
        frame_count=int(video["nb_frames"]) if "nb_frames" in video else None,
        audio=audio,
        audio_count=len(audio),
        sample_rates=[
            int(s["sample_rate"]) if "sample_rate" in s else None for s in audio
        ],
        channels=[s.get("channels") for s in audio],
        layouts=[s.get("channel_layout") for s in audio],
        sha256=sha(path) if checksum else None,
        timing=None,
    )
    if not meta["fps"]:
        meta["fps"] = None
    return meta


def decode(path, m, clock=None):
    """One pass over decoded frames. Hold only stream endpoints and 20 suspect intervals."""
    clocks = {
        s["index"]: dict(count=0, start=None, end=None, previous=None, missing=0)
        for s in [m, *m["audio"]]
    }
    minimum = maximum = None
    cadence = 1 / m["fps"] if m["fps"] else None
    tolerance = max(0.00001, float(Fraction(m["time_base"])) * 1.1)
    gaps = reversals = 0
    intervals = []
    args = command("ffprobe", path) + [
        "-show_frames",
        "-show_entries",
        "frame=stream_index,best_effort_timestamp_time,duration_time",
        "-of",
        "compact=p=0",
    ]
    with (
        tempfile.TemporaryFile() as err,
        subprocess.Popen(args, stdout=subprocess.PIPE, stderr=err, text=True) as proc,
    ):
        for line in proc.stdout:
            row = dict(
                part.split("=", 1) for part in line.strip().split("|") if "=" in part
            )
            index = int(row.get("stream_index", -1))
            if index not in clocks:
                continue
            state = clocks[index]
            state["count"] += 1
            t = number(row.get("best_effort_timestamp_time"))
            if t is None:
                state["missing"] += 1
                continue
            if state["start"] is None:
                state["start"] = t
            if index == m["index"] and clock is not None:
                clock.write(f"{t - state['start']:.6f}\n")
            prev = state["previous"]
            if prev is not None and index == m["index"]:
                dt = t - prev
                minimum = dt if minimum is None else min(minimum, dt)
                maximum = dt if maximum is None else max(maximum, dt)
                if dt <= 0 or (cadence and dt > 1.5 * cadence + tolerance):
                    if dt <= 0:
                        reversals += 1
                    else:
                        gaps += 1
                    if len(intervals) < 20:
                        intervals.append([prev, t])
            state.update(previous=t, end=t + (number(row.get("duration_time")) or 0))
        code = proc.wait()
        err.seek(0)
        diagnostic = err.read(512).decode(errors="replace")
    v = clocks[m["index"]]
    if minimum is not None and not v["missing"]:
        m["timing"] = "variable" if maximum - minimum > tolerance else "constant"
    count_error = m["frame_count"] is not None and m["frame_count"] != v["count"]
    m["declared_frames"] = m["frame_count"]
    m["frame_count"] = v["count"]
    if v["start"] is not None and m["duration"] is None:
        m["duration"] = v["end"] - v["start"]
    offsets = []
    for stream in m["audio"]:
        a = clocks[stream["index"]]
        offsets.append(
            {
                k: a[k] - v[k] if None not in (a[k], v[k]) else None
                for k in ("start", "end")
            }
        )
    return dict(
        status="fail"
        if code or diagnostic or any(not c["count"] for c in clocks.values())
        else "pass",
        diagnostic=diagnostic or None,
        streams=clocks,
        min_step=minimum,
        max_step=maximum,
        gaps=gaps,
        non_increasing=reversals,
        intervals=intervals,
        count_mismatch=count_error,
        av_offsets=offsets,
    )


def compare(base, m, spec, allow):
    rows = []
    for key in FIELDS:
        expected = spec.get(key, base.get(key))
        if key == "sha256" and key not in spec:
            continue
        if key not in spec and not base:
            continue
        a = m.get(key)
        tolerance = {"duration": 1 / (m.get("fps") or 24), "fps": 0.001}.get(key, 0)
        numeric = type(expected) in (int, float) and type(a) in (int, float)
        delta = a - expected if numeric else None
        match = abs(delta) <= tolerance + 1e-9 if numeric else a == expected
        missing = a is None or expected is None or (isinstance(a, list) and None in a)
        status = (
            "unavailable"
            if missing
            else "pass"
            if match
            else "warning"
            if key in ADVISORY and key not in spec
            else "fail"
        )
        if key in allow and status in ("fail", "warning"):
            status = "intentional"
        rows.append(
            dict(
                metric=key,
                expected=expected,
                baseline=base.get(key),
                candidate=a,
                difference=delta,
                tolerance=tolerance,
                status=status,
                explicit=key in spec,
                confidence="unavailable" if missing else "high",
                method="decoded timestamps"
                if key in ("frame_count", "timing") and "declared_frames" in m
                else "sha256"
                if key == "sha256"
                else "FFprobe metadata",
            )
        )
    return rows

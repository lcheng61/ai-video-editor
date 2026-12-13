#!/usr/bin/env python3
import argparse
import json
import subprocess
from fractions import Fraction
from pathlib import Path


def source():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    path = parser.parse_args().video.resolve()
    if not path.is_file() or path.suffix.lower() not in (".mp4", ".mov"):
        parser.error("Expected a local MP4 or MOV file")
    return str(path)


def command(tool, path, hardware=False):
    demuxer = "matroska" if Path(path).suffix.lower() == ".mkv" else "mov"
    args = [tool, "-v", "error", "-protocol_whitelist", "file", "-f", demuxer]
    if hardware:
        args += ["-hwaccel", "videotoolbox"]
    return args + ["-i", path]


def probe(path):
    fields = ("stream=codec_name,profile,width,height,pix_fmt,avg_frame_rate,"
              "r_frame_rate,color_range,color_space,color_transfer,color_primaries,"
              "duration,nb_frames:stream_side_data=rotation:format=duration,size")
    result = subprocess.run(command("ffprobe", path) + [
        "-select_streams", "V:0", "-show_entries", fields, "-of", "json"
    ], capture_output=True)
    if result.returncode:
        raise SystemExit("FFprobe could not read the local movie")
    data = json.loads(result.stdout)
    if not data.get("streams"):
        raise SystemExit("No video stream")
    info = data["streams"][0]
    info["container"] = data["format"]
    rate = info.get("avg_frame_rate", "0/0")
    fps = float(Fraction(rate)) if rate != "0/0" else 0
    info["fps"] = fps
    typical = (info.get("codec_name") in ("h264", "hevc")
               and info.get("pix_fmt") in ("yuv420p", "yuvj420p")
               and info["width"] <= 3840 and info["height"] <= 2160
               and 0 < fps <= 60)
    info["resolve_free"] = "likely" if typical else "check_import"
    return info


def cached_probe(path):
    from local_cache import ROOT, fingerprint, remember
    path = Path(path).resolve()
    return remember(ROOT / "metadata", path, [1, fingerprint(path)], lambda: probe(path),
                    lambda m: all(m[k] > 0 for k in ("width", "height")))


if __name__ == "__main__":
    print(json.dumps(probe(source()), separators=(",", ":")))

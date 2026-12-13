"""Separate declared recording modes from weak, scene-dependent visual cues."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from library import SKILLS
from metadata import command

sys.path.insert(0, str(SKILLS / "video-quality/scripts"))
from quality import screen_samples

LABELS = {"rec709": "Rec.709", "rec2100hlg": "HLG", "normal": "Normal", "standard": "Normal", "dlog": "D-Log",
          "dlog2": "D-Log 2", "dlogm": "D-Log M", "hlg": "HLG"}
FIELDS = {"comdjicameracolorgammasxs", "colormode", "colorprofile", "recordingprofile", "djicolormode",
          "djicolorprofile", "comdjicolormode", "comdjicolorprofile"}


def normalized(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def declared(tags):
    labels = set()
    for group in tags:
        for key, value in group.items():
            if normalized(key) in FIELDS:
                token = re.sub(r"(8|10)bit$", "", normalized(value))
                labels.add(LABELS.get(token, "unrecognized"))
    if labels == {"Normal", "Rec.709"}:
        return ["Rec.709"]
    return sorted(labels)


def camera(path):
    result = subprocess.run(command("ffprobe", path) + [
        "-show_entries", "format_tags:stream=codec_tag_string,codec_type,index:stream_tags",
        "-of", "json"], capture_output=True, check=True)
    data = json.loads(result.stdout)
    tags = data.get("format", {}).get("tags", {})
    groups = [tags]
    schema = None
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            groups.append(stream.get("tags", {}))
        if stream.get("codec_tag_string") == "djmd":
            groups.append(stream.get("tags", {}))
            # Recognize the schema only. Unknown numeric protobuf fields have no
            # safe mapping to a mode without a matching vendor schema.
            packet = subprocess.run(command("ffmpeg", path) + [
                "-nostdin", "-map", "0:"+str(stream["index"]), "-frames:d", "1",
                "-c", "copy", "-f", "data", "pipe:1"], capture_output=True)
            match = re.search(rb"dvtm_[a-zA-Z0-9_]{1,64}\.proto", packet.stdout)
            schema = match.group().decode() if match else "unmapped"
    encoder = tags.get("encoder", "")
    return dict(encoder=encoder[:70] if encoder.startswith("DJI") else None,
                djmd_schema=schema, declared_modes=declared(groups))


def estimate(evidence, transfer, rows):
    modes = evidence["declared_modes"]
    # Ordinal support, never a probability. Do not distinguish Log curves visually.
    votes = []
    for r in rows:
        span = r["p95_luma"] - r["p05_luma"]
        sat = r["median_saturation"]
        if not .15 <= r["median_luma"] <= .85:
            votes.append("unknown")
        elif .12 <= span <= .4 and .03 <= sat < .2 and r["p05_luma"] > .07:
            votes.append("flat / possibly Log")
        elif span >= .55 and sat >= .20:
            votes.append("Normal-like")
        else:
            votes.append("unknown")
    result = dict(estimate="unknown", confidence=0, confirmation_required=True)
    if modes and transfer in ("arib-std-b67", "smpte2084") and not (
            transfer == "arib-std-b67" and modes == ["HLG"]):
        result["basis"] = "conflicting mode and transfer tags"
    elif modes:
        if len(modes) == 1 and "unrecognized" not in modes:
            result.update(estimate=modes[0], confidence=3, basis="explicit mode tag")
        else:
            result["basis"] = "unrecognized or conflicting mode tags"
    elif transfer in ("arib-std-b67", "smpte2084"):
        result.update(estimate="HLG transfer" if transfer == "arib-std-b67" else "PQ transfer",
                      confidence=2, basis="transfer tag only")
    else:
        result["basis"] = "no decisive evidence"
        for candidate in ("Normal-like", "flat / possibly Log"):
            if len(rows) >= 4 and votes.count(candidate) >= .75 * len(rows):
                result.update(estimate=candidate, confidence=1, basis="visual cues only")
    result["votes"] = {v: votes.count(v) for v in sorted(set(votes))}
    return result


def detect(path, info, args):
    data, hit, analyzed = screen_samples(path, info, args)
    rows = data["samples"]
    evidence = camera(path)
    result = estimate(evidence, info.get("color_transfer"), rows)
    values = {"brightness": [r["median_luma"] for r in rows],
              "saturation": [r["median_saturation"] for r in rows],
              "contrast": [r["p95_luma"]-r["p05_luma"] for r in rows]}
    result.update(evidence, analyzed=analyzed, cached=hit, samples=len(rows), percentiles_10_50_90={
        key: np.percentile(v, [10, 50, 90]).round(4).tolist() for key, v in values.items()})
    return result


def compare(path, info, candidates):
    sys.path.insert(0, str(SKILLS / "technical-colorist/scripts"))
    from grade import preview
    from cube import read_cube
    duration = float(info.get("duration") or info["container"]["duration"])
    for lut in candidates:
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            target = folder / "grade.cube"
            shutil.copyfile(lut, target)
            read_cube(target)
            preview(path, folder, info, max(0., duration/2-3),
                    "Candidate only • " + lut.name)

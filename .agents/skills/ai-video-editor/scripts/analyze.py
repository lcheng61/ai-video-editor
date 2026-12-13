#!/usr/bin/env python3
"""Detect cuts and measure quality in a local constant-frame-rate movie."""
import sys
sys.dont_write_bytecode = True
import json
import subprocess
import cv2
import numpy as np
from scenedetect import ContentDetector, FrameTimecode
from metadata import command, probe, source
from companion import select, describe


def frames(path):
    width, height = 640, 360
    for hardware in (True, False):
        args = command("ffmpeg", path, hardware) + [
            "-nostdin", "-xerror", "-map", "0:V:0", "-vf",
            f"scale={width}:{height}:flags=fast_bilinear", "-fps_mode", "passthrough",
            "-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1"]
        count = 0
        with subprocess.Popen(args, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                size = width * height * 3
                while raw := proc.stdout.read(size):
                    if len(raw) != size:
                        raise SystemExit("Incomplete frame")
                    count += 1
                    yield np.frombuffer(raw, np.uint8).reshape(height, width, 3)
                if proc.wait() == 0 and count:
                    return
            finally:
                if proc.poll() is None:
                    proc.kill()
        if count:
            break
    raise SystemExit("FFmpeg decode failed")


def measure(gray, previous, motion, values, window):
    values[:4] += [cv2.Laplacian(gray, cv2.CV_32F).var(), gray.mean(),
               (gray <= 5).mean(), (gray >= 250).mean()]
    if previous is None or gray.std() < 1 or previous.std() < 1:
        return None
    shift, confidence = cv2.phaseCorrelate(previous.copy(), gray.copy(), window)
    if confidence < 0.3:
        return None
    if motion is not None:
        values[4] += np.linalg.norm(np.subtract(shift, motion))
        values[5] += 1
    return shift


def scan(path, info):
    fps = info["fps"]
    if fps <= 0:
        raise SystemExit("Unknown frame rate")
    detector = ContentDetector(min_scene_len=1)
    window = cv2.createHanningWindow((640, 360), cv2.CV_32F)
    scenes = []
    start = 0
    previous = motion = None
    values = np.zeros(6)

    def finish(end):
        means = values[:4] / (end - start)
        shake = round(float(values[4] / values[5]), 3) if values[5] else None
        scenes.append([start, end, round(start / fps, 4),
                       *means.round(4).tolist(), shake, int(values[5])])

    for index, frame in enumerate(frames(path)):
        if detector.process_frame(FrameTimecode(index, fps), frame) and index:
            finish(index)
            start = index
            values.fill(0)
            previous = motion = None
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        motion = measure(gray, previous, motion, values, window)
        previous = gray
    if info.get("nb_frames") and index + 1 != int(info["nb_frames"]):
        raise ValueError("Incomplete frame count")
    finish(index + 1)
    return dict(metadata=info, columns="start end_exclusive start_s lap_var luma dark bright shake_px pairs",
                scenes=scenes)


def analyze(path, original=False):
    from pathlib import Path
    path = Path(path)
    source_info = probe(path)
    selected = select(path, source_info, original)
    if selected[2] == "matched":
        try:
            result = scan(selected[0], selected[1])
            ratio = source_info["fps"] / selected[1]["fps"]
            for row in result["scenes"]:
                row[:2] = [round(v * ratio) for v in row[:2]]
            result["scenes"][-1][1] = int(source_info.get("nb_frames") or
                                          round(float(source_info["duration"]) * source_info["fps"]))
            result.update(metadata=source_info, analyzed=describe(selected))
            return result
        except (SystemExit, OSError, ValueError, cv2.error):
            selected = (path, source_info, "decode failed")
    result = scan(path, source_info)
    result["analyzed"] = describe(selected)
    return result


if __name__ == "__main__":
    print(json.dumps(analyze(*source(analysis=True)), separators=(",", ":")))

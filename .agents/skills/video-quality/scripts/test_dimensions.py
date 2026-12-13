"""Deterministic technical screening checks on synthetic frames and encoded clips."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from quality import measure, WEIGHTS
from dimensions import spatial, temporal, summarize


def check(frames):
    first = frames[0]
    grays = [x @ WEIGHTS * 255 for x in frames]
    row = dict(time=0., **measure(first), **spatial(first, grays[0]), **temporal(grays))
    summary = summarize([row])
    assert 0 <= summary["score"] <= 100
    return row


rng = np.random.default_rng(42)
texture = np.clip(rng.normal(.5, .10, (180, 320)), .15, .8).astype(np.float32)
image = np.repeat(texture[:, :, None], 3, axis=2)
still = check([image]*8)
assert not still["flags"]
pan = check([np.roll(image, i, axis=1) for i in range(8)])
shake = check([np.roll(image, (i % 2)*6, axis=1) for i in range(8)])
assert "shake" not in pan["flags"] and "shake" in shake["flags"]
assert shake["score"] < pan["score"]
fade = check([image + i*.02 for i in range(8)])
pulse = check([image + (i % 2)*.15 for i in range(8)])
assert "flicker" not in fade["flags"] and "flicker" in pulse["flags"]
soft = cv2.GaussianBlur(image, (7, 7), 1.2)
assert "focus_change" in check([image]*4 + [soft]*4)["flags"]
cast = check([image + np.array([.04, 0, -.04], np.float32)]*8)
assert "color_cast" in cast["flags"] and cast["score"] < still["score"]
gray = np.full_like(image, .5)
noise = gray + np.repeat(rng.normal(0, .038, texture.shape).astype(np.float32)[:, :, None], 3, axis=2)
assert "noise" in check([noise]*8)["flags"] and "noise" not in check([gray]*8)["flags"]
blank = check([gray])
assert all(blank["scores"][k] is None for k in ("stability", "focus", "flicker"))
assert blank["framing"] is None
edge = gray.copy()
edge[:, :28] = image[:, :28]
assert "edge_activity" in check([edge]*8)["flags"]

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    path = root / "pulse.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=gray:s=640x360:r=24:d=1,eq=brightness='0.2*mod(n,2)':eval=frame",
                    "-c:v", "libx264", path], check=True)
    for i in range(2):
        out = root / str(i)
        subprocess.run([sys.executable, Path(__file__).with_name("quality.py"), path,
                        "--mode", "quick", "--out", out], capture_output=True, check=True)
        report = json.loads((out / "report.json").read_text())
        assert report["cached"] == bool(i)
        assert report["dimensions"]["flicker"]["score"] == 0
        assert all("flicker" in r["flags"] for r in report["review"])
        assert report["dimensions"]["stability"]["measured"] == 0
print("Temporal, noise, color, framing and scoring checks passed")

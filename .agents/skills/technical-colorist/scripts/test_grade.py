"""Verify profile safeguards, shared measurements, LUTs and local motion previews."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
from cube import read_cube
from grade import motion, PRESETS, SKILLS


def run(source, out, *opts, ok=True):
    command = [sys.executable, Path(__file__).with_name("grade.py"), source,
               "--out", out, "--mode", "quick", *opts]
    result = subprocess.run(command, capture_output=True)
    assert (result.returncode == 0) == ok, result.stdout
    if ok:
        return json.loads((out / "report.json").read_text())["grade"]


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for name, size in [("land", "640x360"), ("portrait", "360x640")]:
        clip = root / (name+".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"color=0x807872:s={size}:r=24:d=1", "-c:v", "libx264", clip], check=True)
    original = hashlib.sha256(clip.read_bytes()).digest()
    subprocess.run([sys.executable, SKILLS / "video-quality/scripts/quality.py", clip,
                    "--mode", "quick", "--out", root / "quality"], check=True, capture_output=True)
    for options in [["--profile", "log"], ["--profile", "rec709", "--input-lut", "x"]]:
        run(clip, root / "invalid", *options, ok=False)
    assert not (root / "invalid").exists()
    rec = ["--profile", "rec709", "--auto-wb"]
    landscape = run(root / "land.mp4", root / "land", *rec)
    for style in PRESETS:
        folder = root / style
        grade = run(clip, folder, *rec, "--style", style)
        assert grade["cached"]
        cube = read_cube(folder / "grade.cube")
        assert cube.shape == (33, 33, 33, 3) and 0 <= cube.min() <= cube.max() <= 1
        if style == "rec709":
            b, g, r = np.indices((33, 33, 33))/32
            assert np.allclose(cube, np.stack([r, g, b], -1))
        if style == "natural":
            assert grade["rgb_gain"] != [1, 1, 1]
            assert abs(grade["gamma"]-landscape["gamma"]) < .005
            motion(clip, folder, 0)
            from metadata import probe
            pair = probe(folder / "comparison.mp4")
            assert (pair["width"], pair["height"]) == (1080, 960)
            assert "median brightness" in json.loads((folder / "report.json").read_text())["description"]
            assert (folder / "after.mp4").read_bytes() != (folder / "before.mp4").read_bytes()
    # A generated Rec.709 look carries a creative-only input tag.
    run(clip, root / "wrong", "--profile", "log", "--input-lut", root / "rec709/grade.cube", ok=False)
    identity = root / "camera.cube"
    identity.write_text("LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n" for b in range(2)
                                                   for g in range(2) for r in range(2)))
    run(clip, root / "log", "--profile", "log", "--input-lut", identity,
        "--style", "rec709", "--creative-lut", root / "night/grade.cube")
    assert np.allclose(read_cube(root / "log/grade.cube"), read_cube(root / "night/grade.cube"))
    assert original == hashlib.sha256(clip.read_bytes()).digest()
    print("All preset LUTs, motion previews and grade checks passed")

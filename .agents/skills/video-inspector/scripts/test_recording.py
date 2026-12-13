"""Check metadata isolation, confidence levels, and temporary preview handling."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from unittest.mock import patch
from recording import camera, compare, declared, estimate, SKILLS

empty = {"declared_modes": []}
flat = dict(median_luma=.4, p05_luma=.2, p95_luma=.5, median_saturation=.1)
normal = dict(median_luma=.4, p05_luma=.02, p95_luma=.9, median_saturation=.4)
assert estimate(empty, "bt709", [normal]*3)["confidence"] == 0
assert estimate(empty, "bt709", [normal]*4)["estimate"] == "Normal-like"
assert estimate(empty, "bt709", [flat]*4)["estimate"] == "flat / possibly Log"
assert estimate(empty, "bt709", [flat, normal]*2)["confidence"] == 0
assert estimate(empty, "arib-std-b67", [flat]*4)["confidence"] == 2
conflict = declared([{"DJI.ColorMode": "D-Log"}, {"color_profile": "Normal"}])
assert estimate({"declared_modes": conflict}, "bt709", [normal]*4)["confidence"] == 0
assert not declared([{"title": "D-Log", "color_transfer": "bt709"}])

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    path = root / "test.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=d=1:s=320x180",
                    "-metadata", "DJI.ColorMode=D-Log 2 10bit", "-movflags", "use_metadata_tags",
                    "-c:v", "libx264", path], check=True)
    assert camera(path)["declared_modes"] == ["D-Log 2"]
    subprocess.run([sys.executable, Path(__file__).with_name("inspector.py"), path,
                    "--out", root/"report", "--detect-profile", "--mode", "quick"],
                   check=True, capture_output=True)
    rec = json.loads((root/"report/report.json").read_text())["recording_profile"]
    assert rec["confirmation_required"] and rec["confidence"] == 3 and rec["samples"] == 4
    assert not list(root.rglob("*.png"))
    sys.path.insert(0, str(SKILLS / "technical-colorist/scripts"))
    candidates = []
    for i in range(2):
        lut = root / f"test{i}.cube"
        lut.write_text("LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n"
                       for b in range(2) for g in range(2) for r in range(2)))
        candidates.append(lut)
    with patch("grade.viewer", return_value="/usr/bin/true") as launch:
        compare(path, dict(duration=1, width=320, height=180, fps=25), candidates)
        assert launch.call_count == 2
    print("Recording profile and candidate preview checks passed")

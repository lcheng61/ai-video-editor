"""Check metadata-only operation, batch selection and failure isolation."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    clips = root / "clips"
    (clips / "sub").mkdir(parents=True)
    (clips / "DJI_1_D.MP4").write_bytes(b"broken")
    (clips / "unrelated.mp4").touch()
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=s=3840x2160:r=24:d=0.25", "-colorspace", "bt709",
                    "-c:v", "libx264", "-preset", "ultrafast", clips / "sub/dji_2_d.mov"],
                   check=True)
    cmd = [sys.executable, Path(__file__).with_name("inspector.py"), clips,
           "--recursive", "--prefix", "DJI_", "--suffix", "_D", "--out", root / "reports"]
    run = subprocess.run(cmd, capture_output=True)
    assert run.returncode == 1
    manifest = root / "reports/batch.json"
    first, second = json.loads(manifest.read_text())
    assert not first["ok"] and second["ok"]
    report = json.loads((Path(second["output"]) / "report.json").read_text())
    info = report["metadata"]
    assert (info["width"], info["height"], info["fps"], info["color_space"]) == (3840, 2160, 24, "bt709")
    assert "samples" not in report and not list(root.rglob("*.png"))
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    print("4K inspection and batch checks passed")

"""Check rotation, unpadded portrait frames, screening and cache invalidation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def check(source, target):
    subprocess.run([sys.executable, Path(__file__).with_name("quality.py"), source,
                    "--mode", "quick", "--out", target], check=True, capture_output=True)
    return json.loads((target / "report.json").read_text())


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for name, size, color in [("land", "640x360", "gray"), ("port", "360x640", "gray"),
                              ("dark", "640x360", "black"), ("light", "640x360", "white")]:
        path = root / (name+".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"color={color}:s={size}:d=1", "-c:v", "libx264", path], check=True)
        result = check(path, root / name)
        assert len(result["samples"]) == 4
        row = result["samples"][0]
        if color == "gray":
            assert .45 < row["median_luma"] < .55 and row["near_black_fraction"] == 0
            assert row["flags"] == ["low_detail"]
        else:
            assert name.replace("light", "bright") in row["flags"] and result["score"] == 0
        assert result["recommendations"]
    portrait = root / "port.mp4"
    assert check(portrait, root / "warm")["cached"]
    portrait.touch()
    assert not check(portrait, root / "changed")["cached"]
    subprocess.run(["ffmpeg", "-v", "error", "-display_rotation", "90", "-i", root / "land.mp4",
                    "-c", "copy", root / "rotated.mp4"], check=True)
    rotated = check(root / "rotated.mp4", root / "rotated")
    assert rotated["samples"][0]["near_black_fraction"] == 0
    print("Portrait, rotation, quality flags and cache checks passed")

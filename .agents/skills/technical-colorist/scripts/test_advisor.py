"""Synthetic batch coverage without interactive review."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import grade
from advisor import recommend
from cube import read_cube


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = root / "clips"
    source.mkdir()
    for name, color in [("a", "0x101010"), ("b", "0xbcbcbc"), ("c", "0x404040")]:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"color={color}:s=320x180:r=24:d=1", "-metadata",
                        "com.dji.camera.ColorGammaSxS=" + ("D-Log" if name == "c" else "Rec.709"),
                        "-movflags", "use_metadata_tags", "-c:v", "libx264", source / (name+".mp4")],
                       check=True)

    def run(mode):
        out = root / mode
        with patch.object(sys, "argv", ["grade", str(source), "--profile", "rec709", "--mode",
                                       "quick", "--out", str(out), mode]), patch("builtins.print"):
            assert grade.main() == 1
        rows = json.loads((out/"batch.json").read_text())
        assert [r["ok"] for r in rows] == [True, True, False]
        assert "conflict" in rows[-1]["error"]
        return rows[:2]

    with patch("advisor.vision_tool", return_value=None):
        a, b = run("--advise")
        assert not list((root/"--advise").rglob("*.cube"))
        assert a["advice"]["vision_samples"] == 0 and a["advice"]["capture"]["ISO"] is None
        assert a["advice"]["adjustments"]["gamma"] == 1
        assert b["advice"]["adjustments"]["gamma"] > 1
        samples = json.loads((Path(a["output"])/"report.json").read_text())["samples"]
        for row in samples:
            row["vision"] = dict(people=1, faces=1, labels=["sunny", "outdoor"])
            row["p95_luma"] = .95
        samples[-1]["median_luma"] = .7
        advice = recommend(samples, {})
        assert advice["people_samples"] == 4 and advice["sunshine"] == "possible"
        assert advice["review_seconds"] and advice["confidence"] == "low"
        for row, level in zip(samples, (.30, .38, .45, .53)):
            row["median_luma"] = level
        gradual = recommend(samples, {})
        assert len(gradual["review_seconds"]) == 2 and gradual["adjustments"]["gamma"] == 1
        x, y = run("--recommend")
        for item in (x, y):
            assert item["gamma"] == item["advice"]["adjustments"]["gamma"]
            assert read_cube(Path(item["output"])/"grade.cube").shape == (33, 33, 33, 3)
        assert x["gamma"] != y["gamma"]
    print("Scene advice, missing Vision, mixed profiles and per-clip LUTs passed")

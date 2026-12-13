"""Local synthetic integration tests, with a simulated manual review decision."""
import hashlib
import os
import json
import threading
import batch
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import trim


def digest(path):
    return hashlib.sha256(path.read_bytes()).digest()


def run(path, *options):
    return subprocess.check_output([sys.executable, "-B", Path(trim.__file__), "--input",
                                    path, *options], text=True)


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    batch.CACHE = folder / "cache"
    os.environ["SMART_TRIM_CACHE"] = str(batch.CACHE)
    path = folder / "DJI test.MP4"
    dest = folder / "DJI test_trimmed.MP4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=black:s=640x360:r=24:d=1[a];testsrc2=s=640x360:r=24:d=4[b];"
                    "color=white:s=640x360:r=24:d=1[c];[a][b][c]concat=n=3:v=1:a=0,"
                    "scale=3840:2160", "-f", "lavfi", "-i", "sine=d=6",
                    "-c:v", "libx264", "-preset", "ultrafast", "-bf", "2",
                    "-g", "24", "-sc_threshold", "0", "-c:a", "aac", path], check=True)
    original = digest(path)
    assert '"proposed":[1.0,5.0]' in run(path, "--dry-run")
    assert not dest.exists()
    assert '"cached":true' in run(path, "--dry-run")
    next(batch.CACHE.glob("*.json")).write_text("invalid")
    assert '"cached":false' in run(path, "--dry-run")
    path.touch()
    assert '"cached":false' in run(path, "--dry-run")
    display = dict(index=2, total=5, statusPath="progress", width=3840, height=2160, cached=True)
    with patch("sys.argv", ["trim.py", "--input", str(path), "--start", "1",
                            "--end", "1", "--mode", "manual"]), patch(
            "trim.review", return_value=None) as decision:
        assert trim.main() == 0 and decision.called and not dest.exists()
    with patch("trim.viewer", return_value="review"), patch("subprocess.run") as play:
        play.return_value.stdout = ""
        assert trim.review(path, dest, 1, 5, 6, 24, {1, 2, 5}, ["a", "b"], display) is None
        payload = json.loads(play.call_args.kwargs["input"])
        assert all(payload[k] == v for k, v in display.items())
        play.return_value.stdout = "[2,5]"
        assert trim.review(path, dest, 1, 5, 6, 24, {1, 2, 5}, ["a", "b"], display) == (2, 5)
    result = run(folder, "--mode", "auto")
    assert '"verified_resolution":[3840,2160]' in result and '"cached":true' in result
    info = trim.probe(dest)
    assert (info["width"], info["height"], float(info["duration"])) == (3840, 2160, 4)
    audio = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                     "-show_entries", "stream=duration", "-of", "csv=p=0", dest])
    assert abs(float(audio) - 4) < .04
    saved = digest(dest)
    assert "skip" in run(path, "--mode", "auto")
    assert digest(dest) == saved and digest(path) == original
    second = folder / "second.mp4"
    path.rename(second)
    assert "saved" in run(second, "--from", "00:01.2", "--to", "04.8", "--mode", "auto")
    assert float(trim.probe(folder / "second_trimmed.mp4")["duration"]) == 4
    assert "saved" not in run(folder, "--mode", "auto")
    third = folder / "third.mp4"
    second.rename(third)
    run(third, "--dry-run")
    with patch("sys.argv", ["trim.py", "--input", str(third), "--mode", "manual"]), patch(
            "trim.review", return_value=(2., 5.)):
        assert trim.main() == 0
    assert float(trim.probe(folder / "third_trimmed.mp4")["duration"]) == 3
    assert digest(third) == original
    ready = threading.Event()

    def prepare(item, progress):
        progress(50)
        if item == 2:
            ready.set()
        return item

    queue = batch.Batch([1, 2], prepare, folder / "progress")
    try:
        assert queue.result(1, None) == 1 and ready.wait(3)
        assert queue.result(2, None) == 2
        assert queue.status.read_text() == "Analysis complete"
    finally:
        queue.close()
    print("Synthetic 4K trim and batch checks passed")

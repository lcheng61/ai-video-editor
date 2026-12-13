"""Run with python3 test_local.py from any directory."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path


def run(script, path):
    return json.loads(subprocess.check_output(
        ["python3", "-B", Path(__file__).with_name(script), path]))


def generate(path, filters):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", filters,
                    "-c:v", "libx264", "-preset", "ultrafast", path], check=True)


with tempfile.TemporaryDirectory() as folder:
    clip = Path(folder) / "test clip.mp4"
    generate(clip, "testsrc2=s=3840x2160:r=24:d=1[a];color=white:s=3840x2160:r=24:d=1[b];"
                   "[a][b]concat=n=2:v=1:a=0")
    digest = hashlib.sha256(clip.read_bytes()).digest()
    meta = run("metadata.py", clip)
    assert (meta["width"], meta["height"], meta["fps"]) == (3840, 2160, 24)
    first, second = run("analyze.py", clip)["scenes"]
    assert first[:2] == [0, 24] and second[:3] == [24, 48, 1]
    assert second[6] > .99 and second[7] is None
    assert hashlib.sha256(clip.read_bytes()).digest() == digest

    scores = []
    for name, effect in [("still", ""), ("soft", ",gblur=sigma=5"),
                         ("shake", ",crop=640:360:10+6*sin(n*PI/2):10")]:
        path = Path(folder) / (name + ".mp4")
        generate(path, "testsrc=s=660x380:r=24:d=1,format=yuv420p" + effect)
        scores.append(run("analyze.py", path)["scenes"][0])
    still, soft, shake = scores
    assert still[3] > soft[3] and shake[7] > still[7] + 1, scores
    print("Local synthetic checks passed")

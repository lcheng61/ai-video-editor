"""Exercise sidecar screening, metadata, original export and fallback."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from companion import select, mismatch
from metadata import probe
from analyze import analyze

skills = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(skills / "smart-trim/scripts"))
import trim


def generate(path, size, fps):
    filters = (f"color=black:s={size}:r={fps}:d=1[a];"
               f"testsrc2=s={size}:r={fps}:d=2[b];[a][b]concat=n=2:v=1:a=0")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", filters, "-c:v",
                    "libx264", "-preset", "ultrafast", "-g", str(fps), "-sc_threshold", "0",
                    "-metadata", "creation_time=2026-01-01T12:00:00Z",
                    "-metadata", "com.dji.camera.ColorGammaSxS=Rec.709",
                    "-metadata", "com.dji.camera.WhiteBalanceKelvin=5210",
                    "-metadata", "com.dji.camera.CameraSerialNumber=test-secret-serial",
                    "-movflags", "use_metadata_tags", "-f", "mp4", path], check=True)


def run(skill, script, path, *args):
    return json.loads(subprocess.check_output(
        [sys.executable, "-B", skills / skill / "scripts" / script, path, *args]))


with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    path = folder / "DJI sample.MP4"
    proxy = path.with_suffix(".lRf")
    generate(path, "1280x720", 48)
    info = probe(path)
    assert select(path, info)[2] == "missing"
    generate(proxy, "640x360", 24)
    digest = hashlib.sha256(path.read_bytes()).digest()
    assert select(path, info)[2] == "matched"
    assert select(path, info, True)[0] == path
    small = probe(proxy)
    for replacement in [dict(duration="7"), dict(timecode="00:00:01:00"),
                        dict(creation_time="wrong"), dict(dji={"ColorGammaSxS": "D-Log"}),
                        dict(width=600), dict(fps=17)]:
        assert mismatch(info, dict(small, **replacement))
    scenes = analyze(path)
    assert scenes["analyzed"]["pairing"] == "matched"
    assert scenes["scenes"][0][:2] == [0, 48] and scenes["scenes"][-1][1] == 144
    out = folder / "inspection"
    row = run("video-inspector", "inspector.py", folder, "--detect-profile", "--mode",
              "quick", "--out", out)
    assert row["total"] == 1 and row["estimate"] == "Rec.709" and row["confidence"] == 3
    assert row["dji"]["WhiteBalanceKelvin"] == "5210" and "test-secret-serial" not in str(row)
    for label, opts in [("matched", []), ("original requested", ["--original"])]:
        quality = run("video-quality", "quality.py", path, "--mode", "quick",
                      "--out", folder / label, *opts)
        assert quality["analyzed"]["pairing"] == label
    graded = run("technical-colorist", "grade.py", path, "--profile", "rec709",
                 "--mode", "quick", "--out", folder / "grade")
    assert graded["analyzed"] == path.name and graded["camera_gamma"] == "Rec.709"
    with patch("sys.argv", ["trim.py", "--input", str(path), "--mode", "manual",
                             "--start", "1"]), patch("trim.review", return_value=(1., 3.)) as review:
        assert trim.main() == 0
        assert review.call_args.args[-1]["proxy"] == str(proxy)
    result = probe(folder / "DJI sample_trimmed.MP4")
    assert result["width"] == 1280 and result["fps"] == 48
    assert hashlib.sha256(path.read_bytes()).digest() == digest
    proxy.write_bytes(b"unreadable")
    assert select(path, info)[2] == "unreadable"
    assert analyze(path)["analyzed"]["file"] == path.name
    print("DJI pairing, screening, original export and fallback passed")

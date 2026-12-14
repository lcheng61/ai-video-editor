"""Exercise missing-camera review with synthetic clips and a scripted player."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from unittest.mock import patch

import grade
from lut_library import resolve


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    folder = root/"clips"
    folder.mkdir()
    library = root/"library"
    library.mkdir()
    for i in range(2):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=1",
                        "-c:v", "libx264", "-movflags", "use_metadata_tags",
                        "-metadata", "com.dji.camera.CameraModel=PP-041",
                        "-metadata", "com.dji.camera.ColorGammaSxS=D-Log", folder/f"{i}.mp4"], check=True)
    identity = "LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n" for b in range(2)
                                           for g in range(2) for r in range(2))
    for name, mode in [("other", "D-Log"), ("wrong", "D-Log 2"), ("m", "D-Log M")]:
        cube = library/f"{name}.cube"
        cube.write_text(f"# {name}\n"+identity)
        cube.with_suffix(".cube.json").write_text(json.dumps(dict(role="technical", model="Other", input=mode)))
    correct = root/"verified.cube"
    correct.write_text(identity)
    player = root/"player"

    def run(out, script):
        player.write_text(f"#!{sys.executable}\nimport json, os\n" + script)
        player.chmod(0o700)
        cli = ["grade", str(folder), "--preview", "--recommend", "--library", str(library),
               "--samples", "1", "--out", str(root/out)]
        with patch.object(sys, "argv", cli), patch("grade.viewer", return_value=player) as launch, \
                patch("advisor.vision_tool", return_value=None), patch("builtins.print"):
            assert grade.main() == 0
            assert launch.call_count == 2
        return json.loads((root/out/"batch.json").read_text())

    first = """
plan = json.loads(input())
assert plan['missing'] and plan['camera'] == 'PP-041 · D-Log'
assert plan['options'] == ['other.cube'] and not plan['eligible']
assert os.path.isfile(plan['movie']) and os.path.isfile(plan['strip'])
print(json.dumps(dict(confirm='other.cube')), flush=True)
assert json.loads(input())['error']
"""
    rows = run("skip", first)
    assert all(row["status"] == "skipped" for row in rows)
    assert not list((root/"skip").rglob("*.cube")) and not list((root/"skip").rglob("*.mp4"))

    rows = run("confirm", f"""
plan = json.loads(input())
if plan.get('missing'):
    print(json.dumps(dict(load={str(library/"wrong.cube")!r})), flush=True)
    assert json.loads(input())['error']
    print(json.dumps(dict(load={str(correct)!r})), flush=True)
    plan = json.loads(input())
    assert len(plan['comparisons']) == 2
    print(json.dumps(dict(confirm=plan['eligible'][0])), flush=True)
    plan = json.loads(input())
assert plan['style'] == 'recommended' and not plan.get('missing')
""")
    saved, _ = resolve(library, "PP-041", "D-Log")
    assert all(row["input_lut"] == str(saved) for row in rows)
    print("Missing conversion preview, mismatch protection, skip and confirmed batch reuse passed")

"""Mixed original profiles, content pinning and automatic output isolation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from lut_library import register, resolve, LOGS

script = Path(__file__).resolve().with_name("grade.py")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = root / "clips"
    source.mkdir()
    library = root / "library"
    for i, mode in enumerate(["Rec.709", *LOGS, "", "D-Log"]):
        model = "Other" if i == 5 else "PP-041"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=96x64:d=1",
                        "-metadata", f"com.dji.camera.ColorGammaSxS={mode}",
                        "-metadata", f"com.dji.camera.CameraModel={model}",
                        "-color_trc", "bt709", "-movflags", "use_metadata_tags",
                        "-c:v", "libx264", source / f"{i}.mp4"], check=True)
    for i, mode in enumerate(LOGS):
        cube = root / f"{i}.cube"
        cube.write_text("LUT_3D_SIZE 2\n" + f"{i/3} 0 0\n"*8)
        register(library, "PP-041", mode, cube)

    def run():
        p = subprocess.run([sys.executable, script, source, "--library", library,
                            "--style", "rec709", "--samples", "1"], cwd=root,
                           text=True, capture_output=True)
        assert p.returncode == 1, p.stderr
        rows = [json.loads(line) for line in p.stdout.splitlines()]
        assert len(rows) == 6, p.stderr
        return rows

    first = run()
    assert [row["ok"] for row in first] == [True]*4 + [False]*2, first
    assert not first[0]["input_lut"]
    assert [r["recording_mode"] for r in first[1:4]] == list(LOGS)
    assert len({r["input_conversion"] for r in first[:4]}) == 4
    assert "No recognized" in first[4]["error"]
    assert "Other D-Log" in first[5]["error"]
    path, _ = resolve(library, "PP-041", "D-Log")
    path.write_text("changed")
    second = run()
    assert "Checksum mismatch" in second[1]["error"] and second[2]["ok"]
    assert first[0]["output"] != second[0]["output"]
    assert (Path(first[0]["output"])/"grade.cube").is_file()
    print("Automatic profiles, LUT isolation, checksum and timestamped outputs passed")

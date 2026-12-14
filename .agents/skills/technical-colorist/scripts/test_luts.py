"""Test lookup ordering, routing, per-clip selection and a 4K 10-bit local intermediate."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from catalog import describe_lut, discover, PACK, validation
from cube import lookup, read_cube
from grade import make_cube, grid_size
from looks import mix


def write(path, n, transform, header=""):
    b, g, r = np.indices((n,)*3)/(n-1)
    values = transform(np.stack([r, g, b], -1))
    np.savetxt(path, values.reshape(-1, 3), fmt="%.7f",
               header=header + f"LUT_3D_SIZE {n}\nLUT_3D_INPUT_RANGE 0 1", comments="")


def tag(path, **fields):
    path.with_suffix(path.suffix + ".json").write_text(json.dumps(fields))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    library = root/"library"
    nested = library/"looks"
    nested.mkdir(parents=True)
    src = root/"clips"
    src.mkdir()
    x = np.array([[.7, .3, .1], [1, 0, 0], [0, 0, 1]])
    for size in (17, 33, 65):
        test = root/f"{size}.cube"
        write(test, size, lambda rgb: rgb)
        cube = read_cube(test)
        assert cube.shape == (size, size, size, 3)
        assert np.allclose(lookup(x, cube), x)
        assert validation(cube)["neutral_within_one_code"]
        reversed_ramp = 1 - np.minimum(1, cube*10)
        assert not validation(reversed_ramp)["neutral_within_one_code"]
    # Only the white vertex is nonzero. Tetrahedral weight = min(R,G,B).
    vertices = np.zeros((2, 2, 2, 3))
    vertices[1, 1, 1] = 1.
    assert np.allclose(lookup(x, vertices), x.min(axis=-1, keepdims=True))
    invalid = root/"bad.cube"
    for content in ["LUT_3D_SIZE 17\n0 1 2", "LUT_3D_SIZE 2\n"+"nan 0 0\n"*8,
                    "DOMAIN_MAX 2 2 2\nLUT_3D_SIZE 2\n"+"0 0 0\n"*8]:
        invalid.write_text(content)
        try:
            read_cube(invalid)
            raise AssertionError("Invalid cube accepted")
        except ValueError:
            pass

    base = library/"baseline.cube"
    write(base, 33, lambda rgb: rgb*.5)
    tag(base, role="technical", source="DJI", model="PP-041", input="D-Log 2",
        version="fixture", license="test only", baseline=True, sha256=sha(base))
    look = nested/"pack.CUBE"
    write(look, 65, lambda rgb: rgb[..., ::-1], "# POCKET 4P D-Log2 LUT pack v1.0 - Test\n")
    creative = nested/"warm.cube"
    write(creative, 17, lambda rgb: rgb*.8)
    tag(creative, role="creative", input="Rec.709", source="test", license="test", version="1")
    items, errors = discover(library, validate=True)
    assert not errors and len(items) == 3
    assert describe_lut(look)["source"] == PACK
    for strength in (0, .5, 1):
        result = mix(x, x*.5, describe_lut(look), read_cube(look), strength)
        assert np.allclose(result, x*.5*(1-strength) + strength*x[:, ::-1])
    colors = make_cube(lambda rgb: rgb*.5, np.ones(3), 1, {}, read_cube(creative), .5)
    assert np.allclose(lookup(x, colors), x*.45)

    for i, profile in enumerate(("D-Log2", "Rec.709", "D-Log M")):
        clip = src/f"{i}.mov"
        size = "3840x2160" if i == 0 else "128x72"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=red:s={size}:r=2:d=1",
                        "-metadata", "com.dji.camera.CameraModel=PP-041", "-metadata",
                        "com.dji.camera.ColorGammaSxS="+profile, "-movflags", "use_metadata_tags",
                        "-pix_fmt", "yuv422p10le", "-c:v", "prores_ks", clip], check=True)
    for width, height in [(3840, 2160), (2160, 3840), (4096, 2160)]:
        info = dict(width=width, height=height)
        assert grid_size(info, None, None) == 65
        assert grid_size(info, read_cube(base), None) == 65
    assert grid_size(dict(width=1920, height=1080), None, read_cube(look)) == 65
    original = sha(src/"0.mov")
    # A 33-point camera conversion alone must produce a 65-point UHD grade.
    plain = root/"plain"
    subprocess.run([sys.executable, Path(__file__).with_name("grade.py"), src/"0.mov",
                    "--library", library, "--samples", "1", "--style", "rec709", "--out", plain],
                   check=True, capture_output=True)
    expanded = read_cube(plain/"grade.cube")
    assert len(expanded) == 65 and np.allclose(lookup(x, expanded), x*.5)
    assert json.loads((plain/"report.json").read_text())["grade"]["grid_size"] == 65
    plan = root/"plan.json"
    plan.write_text(json.dumps({"0.mov": {"lut": "looks/pack.CUBE", "intensity": .5,
                                 "compare": ["looks/pack.CUBE", "looks/warm.cube"]},
                                "1.mov": {"lut": "looks/warm.cube", "intensity": .25}}))
    command = [sys.executable, Path(__file__).with_name("grade.py"), src, "--library", library,
               "--samples", "1", "--out", root/"out", "--selections", plan, "--export-10bit"]
    result = subprocess.run(command, capture_output=True, text=True)
    rows = json.loads((root/"out/batch.json").read_text())
    assert [r["ok"] for r in rows] == [True, True, False], (rows, result.stderr)
    assert "D-Log M" in rows[2]["error"]
    assert rows[1]["grid_size"] == 33
    assert rows[1]["intensity"] == .25 and not rows[1]["baseline"]
    dest = Path(rows[0]["output"])
    assert rows[0]["look"]["sha256"] == sha(look) and rows[0]["grid_size"] == 65
    assert np.allclose(lookup(x, read_cube(dest/"grade.cube")), x*.25 + x[:, ::-1]*.5)
    image = cv2.imread(str(dest/"looks.png"), cv2.IMREAD_UNCHANGED)
    a, b, c, d = (part[100, 120].astype(float) for part in np.split(image, 4, axis=1))
    assert image.dtype == np.uint16 and np.allclose(b, a*.5, atol=2)
    assert np.allclose(c, (b+a[::-1])*.5, atol=2) and np.allclose(d, b*.9, atol=2)
    assert sha(src/"0.mov") == original
    stream = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                             "-of", "json", dest/"graded.mov"]))["streams"][0]
    assert (stream["width"], stream["height"], stream["pix_fmt"]) == (3840, 2160, "yuv422p10le")
    for wrong in (base, look):
        run = subprocess.run([*command[:4], library, "--creative-lut", wrong, "--out", root/wrong.stem],
                             capture_output=True)
        assert run.returncode and b"conversion cannot" in run.stdout
    print("Cube parsing, tetrahedral color, single conversion, comparisons and 4K 10-bit export passed")

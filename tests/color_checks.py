"""Standalone integration checks. All fixtures stay inside the temporary folder."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(task):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        os.environ.setdefault("VIDEO_CACHE", str(work / "cache"))
        from color_engine.core import Table, grid, save_cube
        from color_engine.designer import create
        from color_engine.optimizer import allowed
        from color_engine.registry import metadata

        lib = work / "library"
        lib.mkdir()
        source = create(lib, "natural", 17)
        if task == "adaptive-lut":
            grading_guards(source)
        out = work / "output"
        script = ROOT / ".agents/skills" / task / "scripts/run.py"

        def run(*args):
            result = subprocess.run(
                [sys.executable, script, *args, "--out", out, "--library", lib],
                capture_output=True,
                text=True,
            )
            assert not result.returncode, (result.stderr + result.stdout)[-900:]

        def data(file):
            return json.loads(next(out.rglob(file)).read_text())

        if task == "lut-library":
            sub = lib / "nested"
            sub.mkdir()
            shutil.copyfile(source, sub / "alias.CUBE")
            create(sub, "natural", 33)
            assert not allowed(metadata(sub / "alias.CUBE"), None)
            run()
            m = data("manifest.json")
            assert (m["files"], m["unique"], m["distinct_looks"]) == (3, 2, 1)
        elif task == "lut-designer":
            run("--preset", "monochrome")
            t = Table(out / "monochrome.cube")
            assert len(t.cube) == 65 and np.ptp(t(grid(6)), axis=-1).max() < 1e-6
        elif task == "lut-analyzer":
            run(source)
            assert data("fingerprint.json")["quality"]["interpolation"]["passed"]
            assert len(list(out.glob("*.png"))) >= 5
        elif task == "color-validation":
            cube = work / "domain.cube"
            save_cube(cube, grid(17) * 2, "Domain")
            cube.write_text(
                "DOMAIN_MIN -1 -1 -1\nDOMAIN_MAX 1 1 1\n" + cube.read_text()
            )
            run(cube)
            assert all(
                r["passed"] for r in data("validation.json")["interpolation"].values()
            )
            assert np.allclose(Table(cube)(np.array([[0.0, 1.0, -1.0]])), [[1, 2, 0]])
            for bad in (
                "LUT_1D_SIZE 2",
                "DOMAIN_MAX 0 1 1\nLUT_3D_SIZE 17",
                "LUT_3D_SIZE 17\nnan 0 0",
            ):
                cube.write_text(bad)
                try:
                    Table(cube)
                except ValueError:
                    continue
                raise AssertionError("Malformed cube accepted")
        else:
            clip = work / "clip.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=size=160x96:rate=12:duration=2",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p10le",
                    "-colorspace",
                    "bt709",
                    "-color_primaries",
                    "bt709",
                    "-color_trc",
                    "bt709",
                    clip,
                ],
                check=True,
            )
            options = {
                "video-color-profiler": ["--shots"],
                "adaptive-lut": ["--adaptation", "faithful"],
                "shot-matching": ["--reference", clip],
                "color-viewer": ["--compare", "natural.cube"],
                "lut-recommender": ["--tag", "natural"],
            }
            args = [clip, "--profile", "rec709", "--mode", "quick"]
            if task in ("adaptive-lut", "shot-matching"):
                args += ["--look", "natural.cube"]
            run(*args, *options[task])
            profile = data("video_profile.json")
            assert len(profile["frames"]) == 6 and profile["bit_depth"] == 10
            if task == "lut-recommender":
                assert data("ranking.json")[0]["name"] == "natural"
            elif task == "color-viewer":
                assert "natural" in next(out.rglob("review.html")).read_text()
            elif task in ("adaptive-lut", "shot-matching"):
                report = data("adaptation.json")
                assert report["interpolation"]["passed"]
                assert bool(report["anchor"]) == (task == "shot-matching")
                assert set(report["frames"]["held_out"]).isdisjoint(
                    report["frames"]["training"]
                )
                d = report["decision"]
                if d["accepted"]:
                    assert d["held_out_after"][0] < d["held_out_before"][0]
                    assert d["baked_style_deviation"] <= d["style_limit"]
                else:
                    assert not any(d["parameters"].values())
    print(task, "passed")


def grading_guards(source):
    from color_engine.core import identity
    from color_engine.optimizer import Pipeline, ZERO, optimize, allowed, config
    from color_engine.registry import metadata
    from catalog import PACK

    look = metadata(source)
    base = dict(
        role="technical",
        model="PP-041",
        input="D-Log 2",
        source_url="verified",
        recording_range="pc",
    )
    combined = dict(
        look,
        role="combined",
        category="combined",
        source=PACK,
        model="PP-041",
        input="D-Log 2",
    )
    assert allowed(combined, base)
    for mode in ("D-Log", "D-Log M"):
        assert not allowed(combined, dict(base, input=mode))
    assert not allowed(combined, dict(base, recording_range="tv"))
    x = np.random.default_rng(11).uniform(0.25, 0.32, (6, 128, 3))
    pipeline = Pipeline(lambda raw: raw * 0.5, combined)
    assert np.allclose(pipeline.evaluate(x, ZERO), pipeline.look(x))
    pipe = Pipeline(identity, look)
    _, d = optimize(pipe, x[:4], x[4:], "faithful", {}, 33)
    assert d["accepted"] and d["held_out_after"][0] < d["held_out_before"][0]
    _, d = optimize(pipe, x[:4], x[4:] + 0.20, "faithful", {}, 33)
    assert not d["accepted"] and "Held-out" in d["reason"]
    _, d = optimize(pipe, x[:4] * 0.15, x[4:] * 0.15, "faithful", {}, 33)
    assert d["protected"] and not d["accepted"]
    try:
        config("custom", {"bounds": {"intensity": [-1, 1]}})
    except ValueError:
        return
    raise AssertionError("Unsafe intensity bound")

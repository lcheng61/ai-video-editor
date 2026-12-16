"""Phase 1 fixtures generated locally. No personal footage or GUI."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from quality_engine.color import measure, patches
from quality_engine.integrity import compare, decode, inspect


class Validator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.master = cls.make(
            "master", "testsrc2=s=192x108:r=12:d=2", True, "yuv420p10le"
        )
        cls.export = cls.make("export", "testsrc2=s=128x72:r=8:d=1")
        cls.still = cls.make("still", "color=black:s=160x90:r=10:d=1")
        cls.vfr = cls.make(
            "vfr", "testsrc2=s=192x108:r=12:d=2", vf="select=not(eq(n\\,8))"
        )

    @classmethod
    def make(cls, name, src, audio=False, fmt="yuv420p", vf=None):
        path = cls.root / (name + ".mp4")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", src]
        if audio:
            cmd += [
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=48000:duration=2",
                "-c:a",
                "aac",
            ]
        if vf:
            cmd += ["-vf", vf, "-fps_mode", "vfr"]
        subprocess.run(
            cmd
            + [
                "-c:v",
                "libx264",
                "-pix_fmt",
                fmt,
                "-color_range",
                "tv",
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                path,
            ],
            check=True,
        )
        return path

    def cli(self, *args, code=0):
        out = self.root / self._testMethodName
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "quality_engine",
                *args,
                "--library",
                self.root,
                "--out",
                out,
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode, code, result.stderr[-600:] + result.stdout[-200:]
        )
        self.assertTrue((out / "frame_metrics.csv").exists())
        return json.loads((out / "quality_report.json").read_text())

    def test_encoded_blackout(self):
        clip = self.make(
            "blackout",
            "testsrc2=s=320x180:r=10:d=2",
            vf="drawbox=color=black:t=fill:enable='between(n,7,9)'",
        )
        r = self.cli("validate", clip, "--profile", "rec709", "--samples", "2")
        b = next(i for i in r["issues"] if i["metric"] == "black_interval")
        self.assertAlmostEqual(b["start"], 0.7)
        self.assertAlmostEqual(b["end"], 1.0)
        self.assertEqual(r["decision"]["status"], "HUMAN_REVIEW_REQUIRED")
        self.assertEqual(r["candidate"]["temporal"]["frames"], 20)

    def test_vfr_temporal(self):
        r = self.cli("validate", self.vfr, "--profile", "rec709", "--samples", "2")
        self.assertEqual(r["candidate"]["temporal"]["frames"], 23)
        self.assertEqual(r["candidate"]["metadata"]["timing"], "variable")

    def test_integrity(self):
        before = hashlib.sha256(self.master.read_bytes()).hexdigest()
        spec = self.root / "spec.json"
        spec.write_text(
            json.dumps(
                {
                    "expected": {
                        "width": 192,
                        "bit_depth": 10,
                        "fps": 12,
                        "sample_rates": [48000],
                        "sha256": before,
                    }
                }
            )
        )
        r = self.cli(
            "validate",
            self.master,
            "--spec",
            spec,
            "--profile",
            "rec709",
            "--samples",
            "3",
        )
        a = r["candidate"]
        self.assertEqual(a["decode"]["status"], "pass")
        self.assertEqual(a["temporal"]["frames"], 24)
        self.assertEqual(len(a["spatial"]["frames"]), 3)
        self.assertEqual(a["metadata"]["frame_count"], 24)
        self.assertEqual(a["metadata"]["timing"], "constant")
        self.assertEqual(a["metadata"]["chroma"], "4:2:0")
        self.assertTrue(all(c["status"] == "pass" for c in r["checks"]))
        self.assertEqual(hashlib.sha256(self.master.read_bytes()).hexdigest(), before)
        self.assertEqual(len(a["color"]["frames"]), 3)

    def test_damaged_export(self):
        r = self.cli(
            "validate-export",
            self.export,
            "--reference",
            self.master,
            "--profile",
            "rec709",
            "--candidate-profile",
            "rec709",
            "--samples",
            "2",
            code=1,
        )
        failures = {c["metric"] for c in r["checks"] if c["status"] == "fail"}
        self.assertTrue(
            {
                "width",
                "height",
                "duration",
                "frame_count",
                "fps",
                "audio_count",
                "bit_depth",
            }
            <= failures
        )
        self.assertEqual(r["decision"]["status"], "REJECT")
        self.assertIn("median_luma", r["color_changes"])

    def test_corrupt(self):
        file = self.root / "bad.mov"
        file.write_bytes(b"invalid")
        self.assertEqual(
            self.cli("validate", file, code=1)["candidate"]["decode"]["status"], "fail"
        )

    def test_unknown_profile(self):
        r = self.cli("validate", self.master, "--mode", "quick")
        self.assertEqual(r["candidate"]["color"]["status"], "unavailable")
        self.assertEqual(r["decision"]["status"], "HUMAN_REVIEW_REQUIRED")

    def test_static_dark(self):
        r = self.cli("validate", self.still, "--profile", "rec709", "--samples", "2")
        self.assertEqual(r["decision"]["status"], "ACCEPT_WITH_WARNINGS")
        self.assertEqual({i["metric"] for i in r["issues"]}, {"near_black"})

    def test_gap(self):
        m = inspect(self.vfr, False)
        d = decode(self.vfr, m)
        self.assertEqual(m["timing"], "variable")
        self.assertEqual(d["gaps"], 1)
        self.assertAlmostEqual(d["intervals"][0][1], 0.75, places=4)

    def test_edits(self):
        b = inspect(self.master, False)
        c = dict(b, frame_count=12, duration=1)
        rows = compare(b, c, {}, ["duration", "frame_count"])
        self.assertEqual(
            {r["metric"] for r in rows if r["status"] == "intentional"},
            {"duration", "frame_count"},
        )
        self.assertEqual(
            compare({}, c, {"sha256": "a" * 64}, [])[0]["status"], "unavailable"
        )

    def test_color_controls(self):
        ramp = np.broadcast_to(
            np.linspace(0.05, 0.95, 96)[None, :, None], (48, 96, 3)
        ).copy()
        d = measure(ramp)
        self.assertAlmostEqual(d["percentiles"]["50"], 0.5)
        self.assertAlmostEqual(d["neutral_deviation"], 0)
        self.assertEqual(sum(d["histograms"]["luma"]), 96 * 48)
        for x, k in [
            (np.clip(ramp + 0.35, 0, 1), "near_white"),
            (np.clip(ramp - 0.35, 0, 1), "near_black"),
            (ramp + [0.03, 0, 0], "neutral_deviation"),
            (ramp * 1.3, "outside_display"),
            (ramp * 0 + [1, 0, 0], "high_chroma"),
        ]:
            self.assertGreater(measure(x)[k], d[k])
        self.assertLess(measure(ramp * 0.55 + 0.2)["tonal_range"], d["tonal_range"])

    def test_checksum_failure(self):
        spec = self.root / "wrong.json"
        spec.write_text(json.dumps({"expected": {"sha256": "0" * 64}}))
        r = self.cli("validate", self.master, "--mode", "quick", "--spec", spec, code=1)
        self.assertEqual(r["checks"][0]["status"], "fail")

    def test_intentional_compare(self):
        spec = self.root / "changes.json"
        spec.write_text(
            json.dumps(
                {
                    "allow": [
                        "width",
                        "height",
                        "duration",
                        "frame_count",
                        "fps",
                        "audio_count",
                        "channels",
                        "layouts",
                        "sample_rates",
                        "bit_depth",
                    ]
                }
            )
        )
        r = self.cli(
            "compare",
            self.master,
            self.export,
            "--spec",
            spec,
            "--mode",
            "quick",
            "--profile",
            "rec709",
            "--candidate-profile",
            "rec709",
            "--samples",
            "2",
        )
        self.assertEqual(r["decision"]["status"], "HUMAN_REVIEW_REQUIRED")
        self.assertTrue(any(c["status"] == "intentional" for c in r["checks"]))

    def test_missing_reference(self):
        result = subprocess.run(
            [sys.executable, "-m", "quality_engine", "validate-export", self.export],
            capture_output=True,
        )
        self.assertEqual(result.returncode, 2)

    def test_delta_e(self):
        x = {
            "reference": [[0, 0, 0]],
            "measured": [[1, 1, 1]],
            "space": "Rec.709 gamma 2.4",
        }
        self.assertAlmostEqual(patches(x)["mean"], 100, places=3)
        self.assertAlmostEqual(patches(dict(x, measured=x["reference"]))["mean"], 0)
        with self.assertRaises(ValueError):
            patches(dict(x, space="D-Log"))


class ArtifactChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from quality_engine import SKILL

        cls.cfg = json.loads((SKILL / "configs/professional.json").read_text())
        cls.texture = (
            np.random.default_rng(7)
            .uniform(60, 170, (90, 160, 1))
            .astype(np.float32)
            .repeat(3, axis=2)
        )

    def run_stream(self, images):
        from quality_engine import temporal

        return temporal.inspect(
            ((i / 10, img.astype(np.float32)) for i, img in enumerate(images)), self.cfg
        )

    def events(self, images):
        return {r["metric"]: r for r in self.run_stream(images)["events"]}

    def test_motion_and_pause(self):
        pan = [np.roll(self.texture, i, axis=1) for i in range(12)]
        self.assertEqual(self.events(pan), {})
        hold = self.events(pan[:5] + [pan[4]] * 6 + pan[5:])
        self.assertEqual(hold["freeze"]["start"], 0.4)
        self.assertEqual(hold["freeze"]["end"], 1.1)
        self.assertIn("duplicate", self.events(pan[:5] + [pan[4]] + pan[5:]))

    def test_black_and_fade(self):
        x = self.texture
        self.assertIn("black_interval", self.events([x] * 4 + [x * 0] * 3 + [x] * 3))
        self.assertFalse(self.events([x * v for v in np.linspace(1, 0, 24)]))
        self.assertFalse(self.events([x * 0] * 20))

    def test_pulses(self):
        x = self.texture
        self.assertIn("flicker", self.events([x + 24 * (i % 2) for i in range(8)]))
        self.assertIn(
            "color_pulse",
            self.events([x + [25 * (i % 2), 0, -25 * (i % 2)] for i in range(9)]),
        )
        change = self.events([x] * 5 + [x + 50] * 5)
        self.assertEqual(change["exposure_step"]["severity"], "informational")
        self.assertNotIn("flicker", change)
        self.assertIn("color_step", self.events([x] * 4 + [x + [30, 0, -30]] * 5))

    def test_intentional_styles(self):
        import cv2

        x = self.texture
        for scene in [
            x * 0.1,
            x + [40, 10, -30],
            x * 0.75 + 35,
            x + [10, 25, -10],
            cv2.GaussianBlur(x, (0, 0), 2),
        ]:
            self.assertFalse(self.events([scene] * 10))
        other = np.flip(x, axis=0)
        result = self.run_stream([x] * 5 + [other] * 6)
        self.assertEqual(result["cut_count"], 1)
        self.assertFalse(result["events"])

    def test_detail_and_color_only_banding(self):
        from quality_engine.spatial import measure
        import cv2

        x = cv2.GaussianBlur(self.texture, (0, 0), 0.9)
        soft = cv2.GaussianBlur(x, (0, 0), 3)
        self.assertIn("detail_drop", self.events([x] * 6 + [soft] * 6))
        steps = np.tile(np.round(np.linspace(-0.3, 0.3, 256) * 16) / 16, (256, 1))
        rgb = 0.5 + steps[..., None] * [1, -0.2126 / 0.7152, 0]
        self.assertGreater(measure(rgb)["banding"], 0.018)

    def test_texture_and_noise(self):
        from quality_engine.spatial import measure

        rng = np.random.default_rng(11)
        grain = (
            rng.normal(0.5, 0.04, (256, 256, 1)).astype(np.float32).repeat(3, axis=2)
        )
        m = measure(grain)
        self.assertGreater(m["noise"], 4)
        self.assertIsNone(m["halo"])
        self.assertLess(m["banding"], 0.018)
        frames = [
            self.texture + rng.normal(0, 10, self.texture.shape) for _ in range(10)
        ]
        self.assertEqual(
            self.events(frames)["temporal_noise"]["severity"], "informational"
        )

    def test_native_signals(self):
        from quality_engine.spatial import measure, regions
        import cv2

        self.assertEqual(len(regions(3840, 2160)), 3)
        rng = np.random.default_rng(2)

        def metrics(y):
            return measure(np.repeat(y[..., None], 3, axis=2))

        ramp = np.tile(np.linspace(0.1, 0.9, 256), (256, 1))
        self.assertLess(metrics(ramp)["banding"], 0.001)
        self.assertGreater(metrics(np.round(ramp * 16) / 16)["banding"], 0.018)
        blocks = cv2.resize(
            rng.uniform(0.15, 0.85, (32, 32)), (256, 256), interpolation=0
        )
        self.assertGreater(metrics(blocks)["blocking"], 1.5)
        bars = np.tile(np.arange(256) % 24 < 12, (256, 1)) * 0.5 + 0.25
        self.assertEqual(metrics(bars)["halo"], 0)
        self.assertGreater(
            metrics(bars + (bars - cv2.GaussianBlur(bars, (0, 0), 1)) * 0.8)["halo"],
            0.7,
        )
        soft = metrics(cv2.GaussianBlur(bars, (0, 0), 3))
        self.assertLess(soft["sharpness"], 0.18)
        self.assertLess(soft["detail"], metrics(bars)["detail"])


class EncodingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.master = cls.movie("master", 10)
        cls.good = cls.movie("good", 18, cls.master)
        cls.bad = cls.movie("bad", 44, cls.master)

    @classmethod
    def movie(cls, name, crf, source=None, vf="null"):
        file = cls.root / (name + ".mp4")
        inputs = (
            ["-i", source]
            if source
            else ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=12:d=1"]
        )
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                *inputs,
                "-vf",
                vf
                + ",setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv",
                "-c:v",
                "libx264",
                "-crf",
                str(crf),
                "-x264-params",
                "colorprim=bt709:transfer=bt709:colormatrix=bt709",
                file,
            ],
            check=True,
        )
        return file

    def screen(self, candidate, confirm=True):
        folder = self.root / (self._testMethodName + candidate.stem)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "quality_engine",
                "validate-export",
                candidate,
                "--reference",
                self.master,
                "--profile",
                "rec709",
                "--candidate-profile",
                "rec709",
                "--out",
                folder,
                "--samples",
                "1",
                *(["--same-grade"] if confirm else []),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-400:])
        r = json.loads((folder / "encoding_quality.json").read_text())
        csv = folder / "encoding_frames.csv"
        if r["status"] == "unavailable":
            self.assertFalse(csv.exists())
        else:
            self.assertEqual(len(csv.read_text().splitlines()), 13)
        return r

    def test_reference(self):
        same = self.screen(self.master)
        self.assertEqual(same["metrics"]["PSNR"]["pooled"], "inf")
        self.assertEqual(same["metrics"]["SSIM"]["pooled"], 1)
        self.assertEqual(same["alignment"]["frames_checked"], 12)
        good, bad = self.screen(self.good), self.screen(self.bad)
        for key in ("PSNR", "SSIM", "MS-SSIM", "VMAF"):
            if key in ("MS-SSIM", "VMAF") and good["status"] == "partial":
                continue
            self.assertGreater(
                good["metrics"][key]["pooled"], bad["metrics"][key]["pooled"]
            )
        if good["status"] == "measured":
            self.assertEqual(good["model"], "vmaf_v0.6.1")
            self.assertEqual(good["metrics"]["CAMBI"]["frames"], 12)
            self.assertGreater(bad["metrics"]["VMAF"]["flagged_frames"], 0)
        self.assertTrue(bad["metrics"]["PSNR"]["intervals"])

    def test_no_confirmation(self):
        self.assertEqual(self.screen(self.good, False)["status"], "unavailable")

    def test_shifted_edit(self):
        shift = self.movie(
            "shift",
            16,
            self.master,
            "trim=start_frame=1,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=1",
        )
        self.assertEqual(self.screen(shift)["alignment"]["status"], "unavailable")

    def test_grade_change(self):
        changed = self.movie("changed", 16, self.master, "eq=brightness=0.12")
        self.assertEqual(self.screen(changed)["alignment"]["status"], "unavailable")

    def test_missing_filter(self):
        from quality_engine import encoding, alignment, SKILL
        from unittest.mock import patch

        thresholds = json.loads((SKILL / "configs/professional.json").read_text())[
            "encoding_review"
        ]
        with TemporaryDirectory() as tmp:
            work = Path(tmp)

            def fake(work, inputs, model):
                if model:
                    raise ValueError("libvmaf absent")
                (work / "psnr.log").write_text("n:1 psnr_avg:40\n")
                (work / "ssim.log").write_text("n:1 All:0.98\n")

            item = dict(
                metadata=dict(frame_count=1, fps=1, width=640, height=360, duration=1),
                path=str(self.good),
            )
            for role in ("candidate", "reference"):
                np.zeros(alignment.ROW, dtype="<f8").tofile(work / role)
            with (
                patch.object(alignment, "compatible", return_value=None),
                patch.object(encoding, "run_filters", side_effect=fake),
            ):
                scores = encoding.measure(work, work, item, item, thresholds)
            self.assertEqual(scores["status"], "partial")
            self.assertEqual(scores["metrics"]["VMAF"]["status"], "unavailable")
            self.assertEqual(scores["metrics"]["PSNR"]["pooled"], 40)

    def test_worst_intervals(self):
        import sqlite3
        from quality_engine.encoding import summarize

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE samples(n INTEGER,t REAL,m1 REAL)")
        db.executemany(
            "INSERT INTO samples VALUES(?,?,?)",
            [(i, i / 10, 1 if i % 2 else 0.8 - i / 200) for i in range(102)],
        )
        row = summarize(db, "SSIM", 102, 0.9, 10.2)
        self.assertEqual(row["omitted_intervals"], 1)
        self.assertEqual(row["intervals"][0]["start"], 10)
        self.assertEqual(row["intervals"][0]["end"], 10.1)
        self.assertEqual(row["flagged_frames"], 51)

    def test_unsupported_inputs(self):
        from quality_engine.alignment import compatible

        m = dict(
            color_range="tv",
            color_space="bt709",
            color_transfer="bt709",
            color_primaries="bt709",
            pix_fmt="yuv420p",
            fps=24,
            duration=1,
            frame_count=24,
            width=640,
            height=360,
        )
        item = dict(
            metadata=m,
            decode=dict(status="pass", count_mismatch=False),
            temporal=dict(status="measured"),
            color=dict(input="Rec.709", status="measured"),
        )
        self.assertIsNone(compatible(item, item))
        for changes in [
            dict(color_transfer="smpte2084"),
            dict(color_space=None),
            dict(width=320),
            dict(pix_fmt="yuv420p10le"),
            dict(frame_count=25),
            dict(color_range="pc"),
        ]:
            self.assertTrue(compatible(item, dict(item, metadata=dict(m, **changes))))
        self.assertTrue(
            compatible(item, dict(item, color=dict(input="D-Log", status="measured")))
        )


class ArtisticChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from quality_engine import SKILL, style
        from color_engine.designer import create

        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.limits = json.loads((SKILL / "configs/artistic.json").read_text())
        cls.x, cls.distance = style.probes()
        cls.look = create(cls.root, "teal-orange", 33)
        cls.source = cls.root / "synthetic.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=192x108:r=24:d=3",
                "-c:v",
                "libx264",
                "-colorspace",
                "bt709",
                "-color_range",
                "tv",
                cls.source,
            ],
            check=True,
        )

    def compare(self, a, b):
        from quality_engine import style

        return style.compare(self.x, a, b, self.distance, self.limits)

    def test_original_and_tint(self):
        from color_engine.core import Table

        x = Table(self.look)(self.x)
        self.assertEqual(self.compare(x, x)["status"], "preserved")
        self.assertIn("neutral_cast", self.compare(x, x + [0.05, 0, 0])["failures"])
        self.assertIn("black", self.compare(x, x * 0.9 + 0.06)["failures"])
        self.assertEqual(self.compare(x, self.x)["status"], "deviated")

    def test_single_hue_and_skin(self):
        from quality_engine.style import N

        y = self.x.copy()
        y[N : N + 9] = y[N : N + 9, ::-1]
        self.assertIn("hue_worst_sector", self.compare(self.x, y)["failures"])
        y = self.x.copy()
        y[-24] = [0.8, 0.1, 0.1]
        self.assertIn("skin_de00_max", self.compare(self.x, y)["failures"])

    def test_gamut_precision(self):
        base = self.x.copy()
        base[500:580, 0] = 1
        for size, expected in ((0.5, "pass"), (3.0, "fail")):
            x = base.copy()
            x[500:580, 0] += size / 1023
            row = self.compare(base, x)
            self.assertEqual(row["checks"]["gamut_increase"]["status"], expected)
            self.assertGreater(row["candidate"]["outside_fraction"], 0)
            self.assertAlmostEqual(row["candidate"]["max_excursion_codes"], size)

    def test_neutral_axis(self):
        x = self.x.mean(axis=1, keepdims=True).repeat(3, axis=1)
        r = self.compare(x, x)
        self.assertEqual(r["checks"]["hue_deg_p95"]["status"], "unavailable")
        self.assertEqual(r["status"], "preserved")

    def test_unreliable_camera_chart(self):
        from quality_engine import style

        raw, err = style.probes(lambda x: x * 0)
        r = style.compare(raw, raw, raw, err, self.limits)
        self.assertFalse(r["skin_reliable"])
        self.assertEqual(r["status"], "inconclusive")

    def test_no_combined_baseline(self):
        from quality_engine.artistic import get_pipeline
        from color_engine.registry import metadata

        combined = dict(
            metadata(self.look), role="combined", model="PP-041", input="D-Log 2"
        )
        record = dict(
            color=dict(status="measured", input="Rec.709", conversion=None), metadata={}
        )
        with self.assertRaisesRegex(ValueError, "technical baseline"):
            get_pipeline(combined, record, {})

    def test_combined_parallel(self):
        from color_engine.pipeline import Pipeline, ZERO
        from color_engine.registry import metadata

        pipe = Pipeline(lambda x: x * 0.5, dict(metadata(self.look), role="combined"))
        self.assertTrue(np.allclose(pipe.evaluate(self.x, ZERO), pipe.look(self.x)))
        p = ZERO.copy()
        p[0] = 0.04
        self.assertTrue(np.allclose(pipe.evaluate(self.x, p, True), pipe.look(self.x)))

    def make_grade(self, name, changes):
        from color_engine.core import grid, save_cube, sha, identity
        from color_engine.registry import metadata
        from color_engine.pipeline import Pipeline, LIMITS
        from local_cache import fingerprint

        folder = self.root / name
        folder.mkdir()
        path = folder / "grade.cube"
        look = metadata(self.look)
        params = dict.fromkeys(LIMITS, 0.0)
        params.update(changes)
        p = np.array(list(params.values()))
        pipe = Pipeline(identity, look)
        save_cube(path, pipe.evaluate(grid(33), p), "fixture")
        # The deliberately contradictory optimizer vote must never affect the checks.
        data = dict(
            source=self.source.name,
            source_identity=fingerprint(self.source),
            pipeline_version=1,
            grid=33,
            look=look,
            camera=None,
            input="Rec.709",
            output="BT.709 display gamma 2.4",
            sha256=sha(path),
            frames=dict(training=[0.0, 1.0], held_out=[2.0]),
            decision=dict(parameters=params, accepted=True, style_limit=99.0),
        )
        (folder / "adaptation.json").write_text(json.dumps(data))
        return path

    def test_candidate_isolation(self):
        good = self.make_grade("correction", dict(mid=0.035, blue=0.02))
        drift = self.make_grade("drift", dict(black=0.018))
        stale = self.make_grade("stale", {})
        manifest = stale.with_name("adaptation.json")
        data = json.loads(manifest.read_text())
        data["decision"]["parameters"]["mid"] = 0.02
        manifest.write_text(json.dumps(data))
        corrupt = self.make_grade("corrupt", {})
        with corrupt.open("a") as stream:
            stream.write("# changed\n")
        out = self.root / "result"
        cmd = [
            sys.executable,
            "-m",
            "quality_engine",
            "validate-lut",
            self.source,
            "--profile",
            "rec709",
            "--original-lut",
            self.look,
            "--mode",
            "quick",
            "--out",
            out,
        ]
        for path in (stale, good, drift, corrupt, self.look):
            cmd += ["--adaptive-lut", path]
        subprocess.run(cmd, check=True, capture_output=True)
        result = json.loads((out / "artistic_preservation.json").read_text())
        rows = result["candidates"]
        self.assertEqual(
            [r["status"] for r in rows],
            ["unavailable", "preserved", "deviated", "unavailable", "inconclusive"],
        )
        self.assertIn("reproduce", rows[0]["reason"])
        self.assertIn("checksum", rows[3]["reason"])
        self.assertGreater(rows[1]["technical_rgb_p99"], 0.02)
        self.assertLess(rows[1]["signature"]["checks"]["rgb_p99"]["deviation"], 1e-6)
        self.assertIn("black", rows[2]["signature"]["failures"])
        for sample in rows[1]["footage"]["frames"]:
            self.assertGreater(
                min(abs(sample["seconds"] - t) for t in (0, 1, 2)), 1.5 / 24
            )

    def test_generated_grade_round_trip(self):
        out = self.root / "generated"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "color_engine.cli",
                "adaptive-lut",
                self.source,
                "--library",
                self.root,
                "--profile",
                "rec709",
                "--look",
                self.look.name,
                "--mode",
                "quick",
                "--adaptation",
                "original",
                "--out",
                out,
            ],
            capture_output=True,
            check=True,
        )
        cube = next(out.rglob("grade.cube"))
        dest = self.root / "roundtrip"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "quality_engine",
                "validate-lut",
                "--review",
                self.source,
                "--original-lut",
                self.look,
                "--adaptive-lut",
                cube,
                "--profile",
                "rec709",
                "--mode",
                "quick",
                "--out",
                dest,
            ],
            capture_output=True,
            check=True,
        )
        r = json.loads((dest / "artistic_preservation.json").read_text())["candidates"][
            0
        ]
        self.assertEqual(r["status"], "preserved")
        self.assertEqual(r["source_check"], "local file identity")
        self.assertTrue(r["unchanged"])
        mapping = self.root / "grades.json"
        mapping.write_text(
            json.dumps(
                {
                    self.source.name: dict(
                        original=self.look.name,
                        candidates=[str(cube), str(self.root / "missing.cube")],
                    )
                }
            )
        )
        batch = self.root / "project"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "quality_engine",
                "batch",
                self.root,
                "--prefix",
                "synthetic",
                "--grades",
                mapping,
                "--mode",
                "quick",
                "--profile",
                "rec709",
                "--out",
                batch,
            ],
            capture_output=True,
            check=True,
        )
        row = json.loads((batch / "batch_summary.json").read_text())[0]
        self.assertIn("preserved", row["looks"])
        self.assertIn("unavailable", row["looks"])
        self.assertTrue((dest / "looks" / "panel-3.png").is_file())
        self.assertIn('"panels": true', (dest / "review.html").read_text())


class ClosedLoopChecks(unittest.TestCase):
    def test_no_credit_for_black_lift(self):
        from quality_engine.acceptance import compare_frame

        black = np.zeros((128, 3))
        r = compare_frame(black, black, black + 0.01, False)
        self.assertGreater(r["clip_gain"], 0)
        self.assertEqual(r["credited_clip_gain"], 0)
        self.assertLessEqual(r["gain"], 0)

    def test_lighting_and_artifacts(self):
        from quality_engine.acceptance import evaluate
        from color_engine.core import identity

        x = np.tile(np.linspace(0.2, 0.36, 128)[:, None], (1, 3))
        pixels = [(i, x) for i in range(6)]

        def assess(fn, protect=False):
            return evaluate(pixels, identity, identity, fn, protect)

        self.assertEqual(assess(lambda x: x + 0.018)["status"], "ACCEPT")
        self.assertEqual(assess(lambda x: x + 0.018, True)["status"], "REJECT")
        self.assertEqual(assess(identity)["status"], "HUMAN_REVIEW_REQUIRED")
        self.assertEqual(assess(lambda x: x - 0.018)["status"], "REJECT")
        self.assertIn(
            "clipping", assess(lambda x: np.where(x > 0.35, 1, x + 0.018))["failures"]
        )
        self.assertIn("highlights", assess(lambda x: x * 0 + 0.3)["failures"])
        mixed = pixels[:5] + [(6, x + 0.15)]
        self.assertEqual(
            evaluate(mixed, identity, identity, lambda x: x + 0.01)["status"],
            "ACCEPT_WITH_WARNINGS",
        )

    def test_disjoint_samples(self):
        from color_engine.loop import split

        used = [0, 0.5, 1, 2, 4]
        a, b = split(dict(fps=30, duration=5), used)
        self.assertEqual((len(a), len(b)), (6, 6))
        self.assertTrue(all(abs(t - u) > 0.05 for t in a + b for u in used))
        self.assertTrue(all(abs(t - u) > 0.05 for t in a for u in b))

    def test_safe_bounds(self):
        from color_engine.loop import adjust

        s = adjust(
            "adaptive",
            dict(bounds={"mid": [-0.005, 0.005]}),
            ["gamut_increase"],
            {"saturation": 0.002},
        )
        self.assertAlmostEqual(s["bounds"]["saturation"][1], 0.001)
        self.assertEqual(s["bounds"]["mid"], [-0.005, 0.005])

    def trial(self, statuses, test, limit=5, duplicate=False):
        from color_engine.loop import search

        calls = []

        def propose(i, settings):
            state, gain = statuses[i - 1]
            return dict(
                index=i,
                parameters={},
                failures=["lighting"],
                status=state,
                reason="fixture",
                gain=gain,
                sha256="same" if duplicate else str(i),
            )

        def final(best):
            calls.append(best["index"])
            return dict(status=test, reason="fixture", gain=0.02)

        r = search(propose, final, "faithful", {}, limit, float("inf"))
        return r, calls

    def test_retry_limits_and_repeat(self):
        attempts = [("REJECT", -0.1)] * 5
        r, calls = self.trial(attempts, "ACCEPT")
        self.assertEqual(len(r["attempts"]), 5)
        self.assertEqual(calls, [])
        self.assertIsNone(r["selected"])
        self.assertEqual(r["attempts"][0]["feedback"]["action"], "REOPTIMIZE")
        for n in (1, 3):
            r, _ = self.trial(attempts, "ACCEPT", n)
            self.assertEqual(len(r["attempts"]), n)
        r, _ = self.trial(attempts, "ACCEPT", duplicate=True)
        self.assertEqual(len(r["attempts"]), 2)
        from color_engine.loop import search

        r = search(None, None, "faithful", {}, 5, 0)
        self.assertEqual(len(r["attempts"]), 0)

    def test_retry_deadline_during_attempt(self):
        from unittest.mock import Mock, patch
        from color_engine.loop import search

        with patch("color_engine.loop.monotonic", return_value=0) as clock:

            def propose(index, settings):
                clock.return_value = 11
                return dict(
                    index=index, status="ACCEPT_WITH_WARNINGS", gain=0.02, sha256="abc"
                )

            final = Mock(return_value=dict(status="ACCEPT", gain=0.02))
            result = search(propose, final, "faithful", {}, 5, 10)
        self.assertEqual(result["stop"], "Retry budget exhausted")
        self.assertEqual(len(result["attempts"]), 1)
        final.assert_called_once_with(result["attempts"][0])
        self.assertEqual(result["status"], "ACCEPT_WITH_WARNINGS")

    def test_final_only_once(self):
        history = [("ACCEPT_WITH_WARNINGS", 0.02), ("REJECT", 0.1), ("ACCEPT", 0.01)]
        r, calls = self.trial(history, "ACCEPT")
        self.assertEqual(calls, [1])
        self.assertEqual(r["selected"], 1)
        r, calls = self.trial(history, "REJECT")
        self.assertEqual(calls, [1])
        self.assertIsNone(r["selected"])
        self.assertEqual(r["status"], "REJECT")

    def test_integrity(self):
        from quality_engine.acceptance import integrity_problem

        self.assertEqual(integrity_problem({}, dict(status="fail"))[0], "REJECT")
        self.assertEqual(
            integrity_problem(dict(timing="variable"), dict(status="pass"))[0],
            "HUMAN_REVIEW_REQUIRED",
        )

    def test_end_to_end(self):
        from color_engine.designer import create
        from color_engine.core import sha

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            create(root, "natural", 17)
            src = root / "medium.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=0x444444:s=192x108:r=24:d=3,format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
                    "-c:v",
                    "libx264",
                    "-x264-params",
                    "colorprim=bt709:transfer=bt709:colormatrix=bt709",
                    src,
                ],
                check=True,
            )
            before = sha(src)

            def grade(name, *extra):
                out = root / name
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "color_engine.cli",
                        "adaptive-lut",
                        src,
                        "--library",
                        root,
                        "--profile",
                        "rec709",
                        "--look",
                        "natural.cube",
                        "--mode",
                        "quick",
                        "--out",
                        out,
                        *extra,
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    result.returncode, 0, result.stderr[-400:] + result.stdout
                )
                return out

            out = grade("validated", "--closed-loop", "--max-attempts", "2")
            r = json.loads((out / "validation_decision.json").read_text())
            self.assertEqual(r["status"], "ACCEPT")
            self.assertEqual(r["output_sha256"], sha(out / "grade.cube"))
            self.assertEqual(len(r["final"]["frames"]), 6)
            from quality_engine.regression import audit

            self.assertEqual(audit(out)["issues"], [])
            r["samples"]["final"][0] = r["samples"]["validation"][0]
            (out / "validation_decision.json").write_text(json.dumps(r))
            self.assertIn("sample overlap", audit(out)["issues"])
            original = grade("reference", "--adaptation", "original")
            fallback = grade("fallback", "--closed-loop", "--samples", "1")
            self.assertEqual(sha(original / "grade.cube"), sha(fallback / "grade.cube"))
            self.assertIsNone(
                json.loads((fallback / "validation_decision.json").read_text())[
                    "selected"
                ]
            )
            self.assertEqual(sha(src), before)


class ProjectReview(unittest.TestCase):
    def test_priority(self):
        from quality_engine.batch import rank

        rows = [
            dict(clip=str(i), status="ACCEPT", warnings=0, critical=0, median_luma=x)
            for i, x in enumerate([0.4, 0.42, 0.4, 0.9])
        ]
        rows.append(dict(clip="bad", status="REJECT", warnings=0, critical=1))
        rank(rows)
        self.assertEqual(rows[0]["clip"], "bad")
        self.assertEqual(rows[1]["outliers"], ["median_luma"])
        self.assertTrue(rows[1]["review"])
        self.assertEqual(rows[1]["status"], "ACCEPT")

    def test_batch_resume(self):
        import cv2

        with TemporaryDirectory() as work:
            base = Path(work)
            src = base / "input"
            sub = src / "other"
            sub.mkdir(parents=True)
            target = base / "reports"
            clip = sub / "A<test>_D.MP4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=black:s=160x90:r=10:d=1",
                    clip,
                ],
                check=True,
            )
            (src / "A_bad_D.mp4").write_bytes(b"broken")
            (src / "B_D.mp4").write_bytes(b"skip")
            (src / "A_bad_D.mov").write_bytes(b"skip")
            (src / "A_bad.mp4").write_bytes(b"skip")
            cmd = [
                sys.executable,
                "-m",
                "quality_engine",
                "batch",
                src,
                "--out",
                target,
                "--mode",
                "quick",
                "--profile",
                "rec709",
                "--recursive",
                "--prefix",
                "A",
                "--suffix",
                "_D",
                "--extension",
                "mp4",
            ]

            def run(*args):
                proc = subprocess.run([*cmd, *args], capture_output=True)
                self.assertEqual(proc.returncode, 1, proc.stderr)
                return json.loads((target / "batch_summary.json").read_text())

            rows = run()
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["status"], "REJECT")
            self.assertFalse(rows[1]["cached"])
            self.assertIn("&lt;test&gt;", (target / "batch_summary.html").read_text())
            page = target / rows[1]["viewer"]
            self.assertNotIn("<test>", page.read_text())
            self.assertIn("near_black", page.read_text())
            self.assertTrue((page.parent / "contact.jpg").exists())
            self.assertEqual(
                cv2.imread(str(page.parent / "native.png"), -1).shape, (90, 160, 3)
            )
            self.assertEqual(
                cv2.imread(str(page.parent / "scope-0.png"), -1).shape, (360, 640)
            )
            self.assertTrue(all(r["cached"] for r in run("--resume")))
            self.assertFalse(
                any(r["cached"] for r in run("--resume", "--samples", "2"))
            )
            (src / "A_bad_D.mp4").write_bytes(b"different")
            rows = run("--resume")
            self.assertFalse(rows[0]["cached"])
            self.assertTrue(rows[1]["cached"])

    def test_pair(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "src.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=s=160x90:r=10:d=1",
                    path,
                ],
                check=True,
            )
            target = Path(work) / "paired"
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "quality_engine",
                    "compare",
                    path,
                    path,
                    "--review",
                    "--out",
                    target,
                    "--profile",
                    "rec709",
                    "--candidate-profile",
                    "rec709",
                    "--mode",
                    "quick",
                ],
                check=True,
                capture_output=True,
            )
            html = (target / "review.html").read_text()
            self.assertEqual(html.count(path.resolve().as_uri()), 2)
            self.assertNotIn("/*REPORT*/", html)


class OptionalVision(unittest.TestCase):
    def test_unavailable(self):
        from unittest.mock import patch
        from quality_engine import ai

        with patch.object(
            ai, "environment", return_value=dict(system="Linux", macos="", swiftc=None)
        ):
            with patch("quality_engine.perceptual.installed", return_value=False):
                report = ai.benchmark()
            self.assertEqual(report["models"]["MUSIQ"]["status"], "unavailable")
            for run in report["runs"]:
                self.assertEqual(run["status"], "unavailable")
                self.assertNotIn("median", run)
        self.assertEqual(ai.assess([], "auto", 1)["status"], "unavailable")

    def test_failed_inference(self):
        from unittest.mock import patch
        from quality_engine import ai

        samples = [(1.0, np.zeros((24, 24, 3), np.uint8))]
        with (
            patch.object(ai, "helper", return_value=(None, Path("local"))) as helper,
            patch.object(ai.subprocess, "run") as run,
        ):
            helper.cache_info.return_value.currsize = 1
            run.side_effect = [
                subprocess.CalledProcessError(1, "probe"),
                subprocess.CompletedProcess(
                    [], 0, '{"score":0.0,"revision":1,"utility":false}'
                ),
            ]
            r = ai.assess(samples, "auto", 1)
            self.assertEqual(r["compute_policy"], "cpu")
            self.assertEqual(r["median"], 0.0)
            self.assertEqual(r["frames"][0]["seconds"], 1.0)
            self.assertFalse(Path(run.call_args.args[0][-1]).exists())
            for value in ("", "malformed", '{"score":2,"revision":1,"utility":false}'):
                run.side_effect = [subprocess.CompletedProcess([], 0, value)]
                self.assertEqual(ai.assess(samples, "cpu", 1)["status"], "unavailable")
            run.side_effect = subprocess.TimeoutExpired("probe", 1)
            self.assertIn("timed out", ai.assess(samples, "auto", 1)["reason"])

    def test_score_is_advisory(self):
        from unittest.mock import patch
        from quality_engine.__main__ import main
        from quality_engine import ai
        import contextlib, io

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=s=160x90:r=20:d=1",
                    path,
                ],
                check=True,
            )
            spec = Path(tmp) / "spec.json"
            spec.write_text('{"expected":{"width":1920}}')
            for mode in ("professional", "advanced_ai"):
                folder = Path(tmp) / mode
                with (
                    patch.object(
                        ai,
                        "assess",
                        return_value={
                            "status": "measured",
                            "median": 1.0,
                            "compute_policy": "cpu",
                            "revision": 1,
                            "frames": [],
                        },
                    ) as assess,
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    status = main(
                        [
                            "validate",
                            str(path),
                            "--mode",
                            mode,
                            "--samples",
                            "14",
                            "--review",
                            "--profile",
                            "rec709",
                            "--out",
                            str(folder),
                            "--spec",
                            str(spec),
                        ]
                    )
                self.assertEqual(status, 1)
                result = json.loads((folder / "quality_report.json").read_text())
                self.assertEqual(result["decision"]["status"], "REJECT")
                self.assertTrue(result["settings"]["full_decode"])
                if mode == "professional":
                    assess.assert_not_called()
                    baseline = result["issues"]
                else:
                    self.assertEqual(result["issues"], baseline)
                    self.assertEqual(len(assess.call_args.args[0]), 12)
                    self.assertTrue((folder / "ai_quality.json").exists())
                    self.assertIn('"median": 1.0', (folder / "review.html").read_text())


class ExternalModels(unittest.TestCase):
    def test_samples(self):
        from quality_engine.perceptual import schedule, fragments, MODELS

        self.assertEqual(schedule(31, MODELS), {})
        self.assertNotIn("technical", schedule(191, MODELS))
        for n in [192, 1217]:
            plan = schedule(n, MODELS)
            self.assertEqual(plan, schedule(n, MODELS))
            for view, groups in plan.items():
                self.assertEqual(
                    len(groups), dict(technical=3, aesthetic=1, fragments=4)[view]
                )
                for indices in groups:
                    self.assertEqual(len(set(indices)), 32)
                    self.assertTrue(0 <= min(indices) <= max(indices) < n)
        boxes = fragments(2160, 3840, 1)
        self.assertEqual(len(boxes), 49)
        for a, b, y, x in boxes:
            self.assertTrue(
                0 <= a <= 192 and 0 <= b <= 192 and 0 <= y <= 2128 and 0 <= x <= 3808
            )

    def test_worker_checks(self):
        from unittest.mock import patch
        from quality_engine import perceptual as p

        with (
            TemporaryDirectory() as root,
            patch.object(p, "HOME", Path(root)),
            patch.object(p.subprocess, "run") as run,
        ):
            (Path(root) / "fast-b.pth").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                p.execute("fast", root, "auto")
            run.assert_not_called()
            with patch.object(p, "sha", return_value=p.MODELS["fast"][2]):
                run.side_effect = [
                    subprocess.CompletedProcess([], 1, "", "error"),
                    subprocess.CompletedProcess(
                        [],
                        0,
                        '{"device":"cpu","scores":{"fragments":{"mean":0.1,"samples":[0.1,0.1,0.1,0.1]}}}',
                    ),
                ]
                result = p.execute("fast", root, "auto")
                self.assertTrue(result["retried"])
                self.assertEqual(result["device"], "cpu")
                self.assertEqual(run.call_args.kwargs["env"]["HF_HUB_OFFLINE"], "1")

    def test_display_and_missing(self):
        from unittest.mock import patch
        from quality_engine import perceptual as p

        sample = [(0.0, np.zeros((48, 48, 3), np.uint8))]
        with (
            patch.object(p, "installed", return_value=True),
            patch.object(p, "execute") as execute,
        ):
            r = p.evaluate(
                p.MODELS, "cpu", None, {}, {"status": "unavailable"}, {}, sample
            )
            self.assertTrue(all(v["status"] == "unavailable" for v in r.values()))
            execute.assert_not_called()
            execute.return_value = {"status": "measured"}
            r = p.evaluate(
                p.MODELS,
                "cpu",
                None,
                {"timing": "variable"},
                {"status": "measured"},
                {},
                sample,
            )
            self.assertEqual(r["fast"]["status"], "unavailable")
            self.assertEqual(r["musiq"]["status"], "measured")
            self.assertEqual(execute.call_count, 1)

    def test_native_sampling(self):
        from quality_engine import perceptual as p

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "video.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=white:s=320x240:r=24:d=9",
                    path,
                ],
                check=True,
            )
            p.prepare(
                path,
                dict(height=240, width=320, rotation=0),
                p.schedule(216, p.MODELS),
                lambda x: x * 0.5,
                root,
            )
            result = np.load(root / "fragments.npy")
            self.assertEqual(result.shape, (4, 32, 224, 224, 3))
            self.assertTrue(124 <= result.mean() <= 129)


class BlindStudy(unittest.TestCase):
    def test_groups(self):
        from color_engine.study import manifest
        from types import SimpleNamespace

        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            a, b = p / "one_D.mp4", p / "two_D.mp4"
            a.write_bytes(b"same")
            b.write_bytes(b"same")
            with self.assertRaisesRegex(ValueError, "Duplicate content"):
                manifest(SimpleNamespace(calibration=[a], evaluation=[b], suffix="_D"))

    def test_votes(self):
        from color_engine import study
        from unittest.mock import patch

        rows = [
            dict(
                id=k,
                look="example",
                group=k,
                choices={
                    "A": {"modes": ["original", "faithful"]},
                    "B": {"modes": ["adaptive"]},
                },
                prediction="original",
            )
            for k in study.GROUPS
        ]

        def vote(group, c):
            return dict(study=study.study_id(rows), group=group, votes={group: c})

        with (
            TemporaryDirectory() as tmp,
            patch.object(study, "read_rows", return_value=rows),
            patch.object(study, "page"),
            patch("builtins.print"),
        ):
            root = Path(tmp)
            for invalid in [
                vote("evaluation", "A"),
                vote("calibration", "skip"),
                vote("calibration", "C"),
            ]:
                with self.assertRaises(ValueError):
                    study.apply_votes(root, "freeze", invalid)
            study.apply_votes(root, "freeze", vote("calibration", "B"))
            with self.assertRaises(ValueError):
                study.apply_votes(root, "freeze", vote("calibration", "A"))
            study.apply_votes(root, "score", vote("evaluation", "A"))
            result = json.loads((root / "agreement.json").read_text())
            self.assertEqual(
                result["agreement"], dict(machine=1.0, original=1.0, calibrated=0.0)
            )
            with self.assertRaises(FileExistsError):
                study.apply_votes(root, "score", vote("evaluation", "B"))

    def test_pilot(self):
        from color_engine.designer import create
        from color_engine import study

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            look = create(root, "natural", 17)
            paths = []
            for i in range(2):
                path = root / f"{i}_D.mp4"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        f"testsrc2=s=160x90:r=24:d={i + 2}",
                        path,
                    ],
                    check=True,
                )
                paths.append(path)
            dest = root / "study"
            cmd = [
                sys.executable,
                "-m",
                "color_engine.study",
                "prepare",
                "--calibration",
                paths[0],
                "--evaluation",
                paths[1],
                "--profile",
                "rec709",
                "--library",
                root,
                "--look",
                look.name,
                "--mode",
                "quick",
                "--out",
                dest,
            ]
            for args in (cmd, cmd + ["--resume"]):
                run = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
            rows = study.read_rows(dest)
            self.assertEqual(len(rows), 2)
            html = (dest / "calibration.html").read_text()
            self.assertNotIn(rows[1]["id"], html)
            self.assertNotIn("faithful", html)
            self.assertFalse((dest / "evaluation.html").exists())
            for row in rows:
                self.assertEqual(set(row["metrics"]), set(study.MODES))
                self.assertTrue(
                    all(
                        abs(a - b) > 1.5 / 24
                        for a in row["profiling"]
                        for b in row["independent"]
                    )
                )
            from quality_engine import benchmark
            from unittest.mock import patch

            out = root / "assessment"
            before = {p: p.read_bytes() for p in dest.rglob("*.json")}
            with patch(
                "quality_engine.challenges.challenge", side_effect=InterruptedError
            ):
                with self.assertRaises(InterruptedError):
                    benchmark.run(dest, out)
            with patch.object(benchmark, "score", side_effect=AssertionError):
                result = benchmark.run(dest, out, resume=True)
            self.assertEqual(result["study"]["clips"], 2)
            self.assertIsNone(result["study"]["human_agreement"])
            self.assertEqual(len((out / "pairs.csv").read_text().splitlines()), 21)
            self.assertEqual(before, {p: p.read_bytes() for p in dest.rglob("*.json")})
            with self.assertRaises(FileExistsError):
                benchmark.run(dest, out)
            with self.assertRaises(ValueError):
                benchmark.run(dest, dest / "nested")
            with self.assertRaises(ValueError):
                benchmark.run(None, out, resume=True)
            rows[0]["independent"][1] = rows[0]["independent"][0]
            with self.assertRaises(ValueError):
                benchmark.score(rows[0])
            rows[1]["metrics"]["technical"]["frames"][0]["mid"] = float("nan")
            with self.assertRaises(ValueError):
                benchmark.score(rows[1])
            rows = study.read_rows(dest)
            for action, row in zip(("freeze", "score"), rows):
                data = dict(
                    study=study.study_id(rows),
                    group=row["group"],
                    votes={row["id"]: "A"},
                )
                votes = root / "vote.json"
                votes.write_text(json.dumps(data))
                subprocess.run(
                    [sys.executable, "-m", "color_engine.study", action, dest, votes],
                    check=True,
                    capture_output=True,
                )
            self.assertTrue((dest / "agreement.json").exists())


class JudgeInstallerTests(unittest.TestCase):
    def test_download_and_reuse(self):
        from quality_engine.install_judge import weights
        from unittest.mock import patch

        with patch("builtins.print"), TemporaryDirectory() as tmp:
            target = Path(tmp) / "model"
            items = {
                "test.pt": (
                    "https://example.invalid",
                    hashlib.sha256(b"ok").hexdigest(),
                )
            }

            def fetch(cmd, check):
                Path(cmd[-1]).write_bytes(b"ok")

            with patch("subprocess.run", side_effect=fetch) as run:
                weights(target, items)
                weights(target, items)
                run.assert_called_once()
                (target / "test.pt").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    weights(target, items)
                self.assertEqual((target / "test.pt").read_bytes(), b"changed")
                run.assert_called_once()

    def test_reject_incomplete_download(self):
        from quality_engine.install_judge import weights
        from unittest.mock import patch

        with (
            patch("builtins.print"),
            TemporaryDirectory() as tmp,
            patch("subprocess.run"),
        ):
            target = Path(tmp) / "model"
            with self.assertRaises(ValueError):
                weights(target, {"bad": ("https://example.invalid", "0" * 64)})
            self.assertFalse(target.exists())


class TournamentChecks(unittest.TestCase):
    def fixture(self, index, choice):
        return dict(
            session=str(index),
            files=[str(index) + "a", str(index) + "b"],
            label=choice,
            votes=dict(vadb=choice, qwen=choice),
            delta=1 if choice == "candidate" else -1,
        )

    def test_freeze_and_leakage(self):
        from quality_engine.tournament import freeze, evaluate

        rows = [self.fixture(i, ["candidate", "original"][i % 2]) for i in range(10)]
        lock = freeze(rows[:3], {})
        result = evaluate(rows[3:], {}, lock)
        self.assertEqual(result["preference"]["accuracy"]["fusion"], 1)
        self.assertEqual(result["gain_over_best95"], [0, 0])
        self.assertEqual(result["fusion"], "keep baseline")
        with self.assertRaises(ValueError):
            evaluate(rows, {}, lock)
        with self.assertRaises(ValueError):
            evaluate(rows[3:], {"qwen": "different"}, lock)
        rows[3]["files"][0] = rows[0]["files"][0]
        with self.assertRaises(ValueError):
            evaluate(rows[3:], {}, lock)
        lock["lock"]["weights"][0] = 100
        with self.assertRaises(ValueError):
            evaluate(rows[4:], {}, lock)

    def test_missing(self):
        from quality_engine.tournament import evaluate, freeze

        r = self.fixture(1, "original")
        r["label"] = None
        self.assertIsNone(evaluate([r], {})["preference"])
        r["votes"]["qwen"] = None
        self.assertIsNone(evaluate([r], {})["agreement"])
        with self.assertRaises(ValueError):
            freeze([r], {})

    def test_loop_controls(self):
        from quality_engine.regression import controls

        cases = controls()
        self.assertEqual(len(cases), 6)
        self.assertTrue(all(c["passed"] for c in cases), cases)

    def test_invalid_final(self):
        from color_engine.loop import search

        result = search(
            lambda i, s: dict(index=i, status="ACCEPT", gain=0.01),
            lambda b: dict(status="ACCEPT", gain=float("nan")),
            "balanced",
            {},
            2,
            float("inf"),
        )
        self.assertIsNone(result["selected"])
        self.assertEqual(result["status"], "HUMAN_REVIEW_REQUIRED")
        json.dumps(result, allow_nan=False)

    def test_invalid_gain(self):
        from color_engine.loop import search

        for value in (float("nan"), float("inf"), 0):
            r = search(
                lambda i, s: dict(status="ACCEPT", gain=value),
                None,
                "balanced",
                {},
                1,
                float("inf"),
            )
            self.assertIsNone(r["selected"])
            self.assertEqual(r["status"], "HUMAN_REVIEW_REQUIRED")


class CinematicTests(unittest.TestCase):
    def test_partitions(self):
        from quality_engine.cinematic import align, plan

        windows = plan(95, 24)
        self.assertEqual(len(set().union(*windows.values())), 72)
        with self.assertRaises(ValueError):
            plan(35, 12)
        for bad in ([0, 0, 2], [0, 2, 3], [0, 1], [0, 1, np.nan]):
            with self.assertRaises(ValueError):
                align([0, 1, 2], bad)

    def test_critique(self):
        from quality_engine.judges import validate, HEADS

        raw = dict(
            forward=dict(choice="first", reason="Natural"),
            reverse=dict(choice="second", reason="Soft"),
        )
        self.assertEqual(validate("qwen", raw)["choice"], "original")
        raw["reverse"]["choice"] = "first"
        self.assertEqual(validate("qwen", raw)["choice"], "abstain")
        raw["forward"]["reason"] = ""
        with self.assertRaises(ValueError):
            validate("qwen", raw)
        heads = dict.fromkeys(HEADS, 1.25)
        data = dict(original=heads, candidate=dict(heads, tone=2))
        self.assertEqual(validate("vadb", data)["delta"]["tone"], 0.75)
        heads["color"] = np.nan
        with self.assertRaises(ValueError):
            validate("vadb", data)

    def test_qwen_sheets(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from quality_engine.judge_worker import qwen
        from quality_engine.judges import validate

        def fake(model, processor, text, images, **kwargs):
            self.assertEqual(images[0].size, (24, 36))
            self.assertEqual(kwargs["temperature"], 0)
            pick = "first" if np.asarray(images[0]).mean() > 0 else "second"
            return SimpleNamespace(text=json.dumps({"choice": pick, "reason": "warm"}))

        api = SimpleNamespace(load=Mock(return_value=(None, None)), generate=fake)
        modules = {
            "mlx_vlm": api,
            "mlx_vlm.utils": Mock(),
            "mlx_vlm.prompt_utils": Mock(),
        }
        pair = np.zeros((2, 3, 12, 24, 3))
        pair[1] = 0.5
        with (
            patch.dict(sys.modules, modules),
            patch("quality_engine.judge_worker.version", return_value="mock"),
        ):
            result = qwen(pair, Path("unused"), "test")
        self.assertEqual(validate("qwen", result)["choice"], "candidate")

    def test_cinematic_cli(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "control.mp4"
            target = root / "cut.mp4"
            for file, filters in [
                (source, "null"),
                (target, "negate=enable='gte(n,42)'"),
            ]:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        "testsrc2=s=320x180:r=24:d=4",
                        "-vf",
                        filters,
                        "-c:v",
                        "libx264",
                        "-colorspace",
                        "bt709",
                        "-color_trc",
                        "bt709",
                        "-color_primaries",
                        "bt709",
                        file,
                    ],
                    check=True,
                )
            output = root / "run"
            cmd = [
                sys.executable,
                "-m",
                "quality_engine.cinematic",
                source,
                target,
                "--profile",
                "rec709",
                "--candidate-profile",
                "rec709",
                "--same-edit",
                "--models",
                "vadb",
                "qwen",
                "--model-root",
                root,
                "--out",
                output,
            ]
            before = source.read_bytes()
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads((output / "cinematic.json").read_text())
            self.assertEqual(data["temporal"]["original"]["frames"], 96)
            self.assertEqual(data["windows"]["selection"]["status"], "unavailable")
            self.assertEqual(data["windows"]["final"]["status"], "measured")
            self.assertEqual(data["windows"]["final"]["ordinals"][0], 72)
            self.assertEqual(data["models"]["qwen"]["status"], "unavailable")
            self.assertEqual(data["models"]["vadb"]["status"], "unavailable")
            self.assertEqual(source.read_bytes(), before)
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


class MachineBenchmark(unittest.TestCase):
    def test_recovery_and_resume(self):
        from quality_engine.benchmark import run
        from unittest.mock import patch

        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "controls"
            result = run(None, out)
            self.assertIsNone(result["study"])
            counts = result["synthetic"]
            self.assertEqual(counts["recovery_trials"], 9)
            self.assertEqual(counts["defect_trials"], 33)
            self.assertEqual(counts["controls"], 10)
            self.assertEqual(counts["order_changes"], 0)
            self.assertGreater(
                counts["choices"]["inverse"], counts["always_original_wins"]
            )
            self.assertGreater(counts["optimizer_improved"], 0)
            self.assertEqual(counts["choices"].get("wrong", 0), 0)
            path = out / "challenges.json"
            doc = json.loads(path.read_text())
            for case in doc["data"]["recovery"]:
                self.assertLess(case["mae"]["inverse"], 1e-12)
                self.assertGreater(case["mae"]["wrong"], case["mae"]["unchanged"])
            hits = {r["kind"] for r in doc["data"]["signals"] if r["passed"]}
            self.assertTrue({"hold", "blackout", "banding", "night", "fade"} <= hits)
            with patch(
                "quality_engine.challenges.challenge", side_effect=AssertionError
            ):
                self.assertEqual(run(None, out, True)["synthetic"], counts)
            doc["data"]["summary"]["detected"] = 1000
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                run(None, out, True)

    def test_blind_order_and_tie(self):
        from quality_engine.challenges import select

        x = np.full((12, 3), 0.28)
        samples = list(enumerate([x] * 3))
        good = lambda z: z + 0.03
        bad = lambda z: z - 0.03
        for pair, key in [
            ({"A": good, "B": bad}, "A"),
            ({"B": good, "A": bad}, "B"),
            ({"A": good, "B": good}, None),
        ]:
            self.assertEqual(select(samples, pair)[0], key)


class AuditRegression(unittest.TestCase):
    def setUp(self):
        self.x = np.full((16, 16, 3), 0.28)

    def decision(self, times=(0, 1, 2), bad=None, stage=0):
        from quality_engine.acceptance import evaluate
        from color_engine.core import identity

        samples = [(t, self.x.copy()) for t in times]
        transforms = [identity, identity, lambda x: x + 0.03]
        if bad is not None:
            if stage:
                fn = transforms[stage - 1]
                transforms[stage - 1] = lambda x: bad if x is samples[-1][1] else fn(x)
            else:
                samples[-1] = (times[-1], bad)
        result = evaluate(samples, *transforms)
        json.dumps(result, allow_nan=False)
        return result["status"]

    def test_invalid_rgb(self):
        for stage in range(4):
            for value in (np.nan, np.inf, -np.inf):
                bad = self.x.copy()
                bad[0, 0, 0] = value
                with self.subTest(stage=stage, value=value):
                    self.assertEqual(
                        self.decision(bad=bad, stage=stage), "HUMAN_REVIEW_REQUIRED"
                    )
            for bad in (
                np.empty((0, 3)),
                np.zeros((4, 4)),
                np.full_like(self.x, 1e308),
            ):
                self.assertEqual(
                    self.decision(bad=bad, stage=stage), "HUMAN_REVIEW_REQUIRED"
                )
        self.assertEqual(
            self.decision(bad=self.x[:1], stage=3), "HUMAN_REVIEW_REQUIRED"
        )

    def test_static_and_invalid_times(self):
        self.assertEqual(self.decision(), "ACCEPT")
        for times in (
            (0, 1),
            (0, 0, 0),
            (0, 2, 1),
            (-1, 0, 1),
            (0, 1, np.nan),
            (0, 1, np.inf),
        ):
            with self.subTest(times=times):
                self.assertEqual(self.decision(times), "HUMAN_REVIEW_REQUIRED")

    def test_nonlinear_rgb_oracle(self):
        from itertools import permutations
        from color_engine.core import Table

        # Red varies fastest. Corner outputs encode RG, GB, BR.
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "pairs.cube"
            path.write_text("""LUT_3D_SIZE 2
0 0 0
0 0 0
0 0 0
1 0 0
0 0 0
0 0 1
0 1 0
1 1 1
""")
            x = np.array(
                list(permutations([0.1, 0.4, 0.8])) + [(0.5, 0.5, 0.5), (1, 0, 1)]
            )
            y = np.roll(x, -1, axis=1)
            np.testing.assert_allclose(Table(path)(x), np.minimum(x, y), atol=1e-6)
            np.testing.assert_allclose(Table(path, "trilinear")(x), x * y, atol=1e-6)


if __name__ == "__main__":
    unittest.main()

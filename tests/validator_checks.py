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


if __name__ == "__main__":
    unittest.main()

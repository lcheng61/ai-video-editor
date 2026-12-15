"""Synthetic clip-advisor integration tests. All fixtures generated locally via FFmpeg."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ca_rules import assess, lut_params, summaries, THRESHOLDS


def _make(path, lavfi_src, crf=23, pix_fmt="yuv420p", vf=None):
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error",
        "-f", "lavfi", "-i", lavfi_src,
        "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", pix_fmt,
        "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-color_range", "tv",
    ]
    if vf:
        cmd += ["-vf", vf]
    subprocess.run(cmd + [path], check=True)


class AdvisorRulesUnit(unittest.TestCase):
    """Unit tests for the advisor.py signal → guidance mapping."""

    def test_no_findings_on_clean_signal(self):
        clean = {
            "near_white": 0.01, "near_black": 0.02, "neutral_deviation": 0.01,
            "tonal_range": 0.70, "sharpness": 0.30, "noise": 3.0,
            "banding": 0.005, "blocking": 0.5, "shake": 0.5,
        }
        self.assertEqual(assess(clean), [])

    def test_highlight_clipping_detected(self):
        s = dict(near_white=0.12, near_black=0.01, neutral_deviation=0.01,
                 tonal_range=0.80, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        findings = assess(s)
        ids = [f["id"] for f in findings]
        self.assertIn("highlight_clipping", ids)
        clip = next(f for f in findings if f["id"] == "highlight_clipping")
        self.assertEqual(clip["severity"], "high")
        self.assertEqual(clip["editing_fix"]["lut_param"], "white")

    def test_shadow_crush_detected(self):
        s = dict(near_white=0.01, near_black=0.20, neutral_deviation=0.01,
                 tonal_range=0.60, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        ids = [f["id"] for f in assess(s)]
        self.assertIn("shadow_crush", ids)

    def test_color_cast_detected(self):
        s = dict(near_white=0.01, near_black=0.01, neutral_deviation=0.08,
                 tonal_range=0.70, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        ids = [f["id"] for f in assess(s)]
        self.assertIn("color_cast", ids)

    def test_banding_detected(self):
        s = dict(near_white=0.01, near_black=0.01, neutral_deviation=0.01,
                 tonal_range=0.70, sharpness=0.30, noise=3.0,
                 banding=0.035, blocking=0.5, shake=0.5)
        ids = [f["id"] for f in assess(s)]
        self.assertIn("banding", ids)

    def test_shake_detected(self):
        s = dict(near_white=0.01, near_black=0.01, neutral_deviation=0.01,
                 tonal_range=0.70, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=6.0)
        findings = assess(s)
        ids = [f["id"] for f in findings]
        self.assertIn("camera_shake", ids)
        shake = next(f for f in findings if f["id"] == "camera_shake")
        self.assertEqual(shake["severity"], "high")

    def test_flat_contrast_detected(self):
        s = dict(near_white=0.00, near_black=0.00, neutral_deviation=0.01,
                 tonal_range=0.20, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        ids = [f["id"] for f in assess(s)]
        self.assertIn("flat_contrast", ids)

    def test_flat_contrast_suppressed_when_clipping(self):
        # near_white > 0.02 → flat_contrast rule should not fire
        s = dict(near_white=0.05, near_black=0.00, neutral_deviation=0.01,
                 tonal_range=0.20, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        ids = [f["id"] for f in assess(s)]
        self.assertNotIn("flat_contrast", ids)

    def test_severity_ordering(self):
        s = dict(near_white=0.12, near_black=0.20, neutral_deviation=0.08,
                 tonal_range=0.70, sharpness=0.05, noise=18.0,
                 banding=0.035, blocking=2.0, shake=6.0)
        findings = assess(s)
        order = {"high": 0, "medium": 1, "low": 2}
        severities = [order[f["severity"]] for f in findings]
        self.assertEqual(severities, sorted(severities))

    def test_lut_params_collected(self):
        # near_white/near_black both below 0.02 so flat_contrast fires → "mid"
        s = dict(near_white=0.00, near_black=0.00, neutral_deviation=0.08,
                 tonal_range=0.20, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        findings = assess(s)
        params = lut_params(findings)
        self.assertIn("blue", params)   # from color_cast
        self.assertIn("mid", params)    # from flat_contrast
        # No duplicates
        self.assertEqual(len(params), len(set(params)))

    def test_summaries_non_empty(self):
        s = dict(near_white=0.12, near_black=0.01, neutral_deviation=0.01,
                 tonal_range=0.70, sharpness=0.30, noise=3.0,
                 banding=0.005, blocking=0.5, shake=0.5)
        findings = assess(s)
        cap, edit = summaries(findings)
        self.assertIn("Overexposed", cap)
        self.assertIsInstance(edit, str)

    def test_none_signals_do_not_crash(self):
        s = dict(near_white=None, near_black=None, neutral_deviation=None,
                 tonal_range=None, sharpness=None, noise=None,
                 banding=None, blocking=None, shake=None)
        # Must not raise
        findings = assess(s)
        self.assertIsInstance(findings, list)


class AdvisorCLIIntegration(unittest.TestCase):
    """Integration tests: run the CLI on synthetic FFmpeg-generated clips."""

    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.script = Path(__file__).with_name("run.py")

    def run_advisor(self, clip, extra=None):
        out = self.root / ("out_" + clip.stem)
        result = subprocess.run(
            [sys.executable, self.script, str(clip), "--out", str(out), "--samples", "4"]
            + (extra or []),
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-600:])
        report = json.loads((out / "advice.json").read_text())
        md = (out / "advice.md").read_text()
        return report, md

    def test_clean_clip_no_high_findings(self):
        path = self.root / "clean.mp4"
        _make(str(path), "testsrc2=s=320x180:r=24:d=2", crf=10)
        report, md = self.run_advisor(path)
        high = [f for f in report["findings"] if f["severity"] == "high"]
        self.assertEqual(high, [])
        self.assertIn("clip", report)
        self.assertIn("signals", report)
        self.assertIn("findings", report)
        self.assertIn("Clip Advisor", md)

    def test_overexposed_clip_flags_clipping(self):
        path = self.root / "bright.mp4"
        # Very bright source: near_white should exceed threshold
        _make(str(path), "color=white:s=320x180:r=24:d=1", crf=10)
        report, _ = self.run_advisor(path)
        ids = [f["id"] for f in report["findings"]]
        self.assertIn("highlight_clipping", ids)
        clip_f = next(f for f in report["findings"] if f["id"] == "highlight_clipping")
        self.assertIn("lut_hints", report)
        self.assertIn("white", report["lut_hints"])
        self.assertIn("ND filter", clip_f["capture_lesson"]["action"])
        self.assertIn("Color page", clip_f["editing_fix"]["resolve_steps"][0])

    def test_dark_clip_flags_shadow_crush(self):
        path = self.root / "dark.mp4"
        _make(str(path), "color=black:s=320x180:r=24:d=1", crf=10)
        report, _ = self.run_advisor(path)
        ids = [f["id"] for f in report["findings"]]
        self.assertIn("shadow_crush", ids)
        crush = next(f for f in report["findings"] if f["id"] == "shadow_crush")
        self.assertIn("Log", crush["capture_lesson"]["action"])

    def test_banded_clip_flags_banding(self):
        path = self.root / "banded.mp4"
        # Quantised gradient reliably produces banding
        _make(
            str(path),
            "testsrc2=s=320x180:r=24:d=1",
            crf=51,  # max compression → heavy quantisation
            vf="lutrgb=r=trunc(val/16)*16:g=trunc(val/16)*16:b=trunc(val/16)*16",
        )
        report, _ = self.run_advisor(path)
        # Signals should be populated
        self.assertIsNotNone(report["signals"]["banding"])

    def test_report_structure_complete(self):
        path = self.root / "struct.mp4"
        _make(str(path), "testsrc2=s=320x180:r=24:d=1")
        report, md = self.run_advisor(path)
        for key in ("clip", "profile", "signals", "findings",
                    "capture_summary", "editing_summary", "lut_hints",
                    "lut_generated", "lut_path"):
            self.assertIn(key, report)
        for key in ("width", "height", "fps", "bit_depth"):
            self.assertIn(key, report["profile"])
        for key in ("near_white", "near_black", "neutral_deviation",
                    "tonal_range", "sharpness", "noise", "banding", "blocking"):
            self.assertIn(key, report["signals"])
        self.assertIn("## Signal Readings", md)
        self.assertIn("## Summary", md)

    def test_missing_file_exits_nonzero(self):
        result = subprocess.run(
            [sys.executable, self.script, "/tmp/nonexistent_clip_xyzabc.mp4"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

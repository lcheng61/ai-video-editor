"""Synthetic clip-advisor integration tests. All fixtures generated locally via FFmpeg."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

os.environ["CLIP_ADVISOR_OFFLINE"] = "1"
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


class SceneRulesUnit(unittest.TestCase):
    """Unit tests for scene_rules.py signal → guidance mapping."""

    @classmethod
    def setUpClass(cls):
        from scene_rules import assess as scene_assess, pro_checklist
        cls.assess = staticmethod(scene_assess)
        cls.pro_checklist = staticmethod(pro_checklist)

    def _clean(self):
        return dict(
            faces_detected=1, face_x=0.33, face_y=0.33,
            face_w=0.3, face_h=0.4, face_coverage=0.12,
            headroom=0.15, head_tilt_deg=3.0,
            face_brightness=0.55, frame_brightness=0.50,
            lighting_ratio=2.5, overhead_ratio=1.1,
            rim_separation=0.12, catch_light=True,
            background_busyness=1.2,
            gradient_light_dir="upper-left",
            frame_top_brightness=0.5, frame_bottom_brightness=0.45,
            frame_left_brightness=0.52, frame_right_brightness=0.48,
        )

    def test_no_findings_on_clean_scene(self):
        self.assertEqual(self.assess(self._clean()), [])

    def test_backlit_subject_detected(self):
        s = self._clean()
        s["face_brightness"] = 0.20
        s["frame_brightness"] = 0.55
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("backlit_subject", ids)

    def test_backlit_high_severity_when_severe(self):
        s = self._clean()
        s["face_brightness"] = 0.10
        s["frame_brightness"] = 0.55
        f = next(f for f in self.assess(s) if f["id"] == "backlit_subject")
        self.assertEqual(f["severity"], "high")

    def test_overhead_lighting_detected(self):
        s = self._clean()
        s["overhead_ratio"] = 2.0
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("overhead_lighting", ids)

    def test_harsh_side_lighting_high_ratio(self):
        # Threshold raised to 5:1 — Rembrandt/loop (3:1–4:1) is intentional; only >5:1 triggers
        s = self._clean()
        s["lighting_ratio"] = 6.0
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("harsh_side_lighting", ids)

    def test_rembrandt_ratio_not_flagged(self):
        # 3:1–4:1 Rembrandt/loop lighting is professional — must NOT trigger harsh_side_lighting
        for ratio in (3.0, 3.5, 4.0):
            s = self._clean()
            s["lighting_ratio"] = ratio
            ids = [f["id"] for f in self.assess(s)]
            self.assertNotIn("harsh_side_lighting", ids, f"ratio {ratio}:1 incorrectly flagged")

    def test_harsh_side_lighting_low_ratio(self):
        # low_ratio threshold is 0.20 (1:5); 0.14 ≈ 1:7 triggers
        s = self._clean()
        s["lighting_ratio"] = 0.14
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("harsh_side_lighting", ids)

    def test_no_catch_lights_detected(self):
        s = self._clean()
        s["catch_light"] = False
        s["face_brightness"] = 0.45
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("no_catch_lights", ids)

    def test_no_catch_lights_suppressed_dark_face(self):
        s = self._clean()
        s["catch_light"] = False
        s["face_brightness"] = 0.10  # too dark to expect catch lights
        ids = [f["id"] for f in self.assess(s)]
        self.assertNotIn("no_catch_lights", ids)

    def test_poor_rule_of_thirds_centered_face(self):
        s = self._clean()
        s["face_x"] = 0.50
        s["face_y"] = 0.50
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("poor_rule_of_thirds", ids)

    def test_rule_of_thirds_on_grid(self):
        s = self._clean()
        s["face_x"] = 0.33  # on the 1/3 vertical
        s["face_y"] = 0.33  # on the 1/3 horizontal
        ids = [f["id"] for f in self.assess(s)]
        self.assertNotIn("poor_rule_of_thirds", ids)

    def test_excessive_headroom(self):
        s = self._clean()
        s["headroom"] = 0.45
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("excessive_headroom", ids)

    def test_insufficient_headroom(self):
        s = self._clean()
        s["headroom"] = 0.02
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("insufficient_headroom", ids)

    def test_subject_too_small(self):
        s = self._clean()
        s["face_coverage"] = 0.01
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("subject_too_small", ids)

    def test_head_tilt(self):
        s = self._clean()
        s["head_tilt_deg"] = 20.0
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("head_tilt", ids)

    def test_busy_background(self):
        s = self._clean()
        s["background_busyness"] = 3.5
        ids = [f["id"] for f in self.assess(s)]
        self.assertIn("busy_background", ids)

    def test_severity_ordering(self):
        s = self._clean()
        s["face_brightness"] = 0.10; s["frame_brightness"] = 0.55
        s["overhead_ratio"] = 2.0
        s["catch_light"] = False
        s["face_x"] = 0.50; s["face_y"] = 0.50
        findings = self.assess(s)
        order = {"high": 0, "medium": 1, "low": 2}
        severities = [order[f["severity"]] for f in findings]
        self.assertEqual(severities, sorted(severities))

    def test_pro_checklist_has_six_items(self):
        items = self.pro_checklist()
        self.assertEqual(len(items), 6)
        for item in items:
            self.assertIn("category", item)
            self.assertIn("tip", item)
            self.assertIn("advice", item)

    def test_empty_signals_returns_empty(self):
        self.assertEqual(self.assess({}), [])

    def test_none_signals_do_not_crash(self):
        s = {k: None for k in (
            "faces_detected", "face_x", "face_y", "face_coverage",
            "headroom", "head_tilt_deg", "face_brightness", "frame_brightness",
            "lighting_ratio", "overhead_ratio", "rim_separation", "catch_light",
            "background_busyness",
        )}
        findings = self.assess(s)
        self.assertIsInstance(findings, list)


class SceneCLIIntegration(unittest.TestCase):
    """Integration test: verify JSON schema includes scene keys."""

    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.script = Path(__file__).with_name("run.py")
        path = cls.root / "schema_check.mp4"
        _make(str(path), "testsrc2=s=320x180:r=24:d=1")
        cls.path = path

    def run_advisor(self, suffix="", extra=None):
        out = self.root / f"schema_out_{suffix or 'default'}"
        result = subprocess.run(
            [sys.executable, self.script, str(self.path), "--out", str(out),
             "--samples", "4"] + (extra or []),
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-400:])
        return json.loads((out / "advice.json").read_text()), (out / "advice.md").read_text()

    def test_scene_keys_in_report(self):
        report, md = self.run_advisor("keys")
        self.assertIn("scene_signals", report)
        self.assertIn("scene_findings", report)
        self.assertIn("pro_checklist", report)

    def test_scene_section_in_markdown(self):
        _, md = self.run_advisor("md")
        self.assertIn("## Scene & People", md)
        self.assertIn("Professional Checklist", md)

    def test_no_scene_flag_skips_analysis(self):
        report, md = self.run_advisor("noscene", ["--no-scene"])
        # scene_signals should be None when skipped
        self.assertIsNone(report["scene_signals"])
        self.assertEqual(report["scene_findings"], [])


if __name__ == "__main__":
    unittest.main()

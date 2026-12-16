"""clip-advisor: analyse a clip and produce professional capture and editing guidance."""

import argparse
import json
import math
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ca_rules import THRESHOLDS, assess, lut_params, summaries
from quality_engine.color import measure as color_measure
from quality_engine.integrity import inspect as meta_inspect
from quality_engine.spatial import measure as spatial_measure


# ---------------------------------------------------------------------------
# Frame extraction
# ---------------------------------------------------------------------------

def _extract_frames(path, n):
    """Return n evenly-spaced frames as float32 RGB arrays in [0, 1]."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {path}")
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    indices = sorted(set(max(0, int(i * total / n)) for i in range(n)))
    frames = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, float(idx))
        ok, bgr = cap.read()
        if ok and bgr is not None:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            frames.append(rgb)
    cap.release()
    return frames


def _consecutive_frames(path, start_frame, count):
    """Return `count` consecutive frames from `start_frame` for shake estimation."""
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, float(start_frame))
    frames = []
    for _ in range(count):
        ok, bgr = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        frames.append(gray)
    cap.release()
    return frames


# ---------------------------------------------------------------------------
# Signal aggregation
# ---------------------------------------------------------------------------

def _mean(dicts, key):
    vals = [d[key] for d in dicts if d.get(key) is not None and math.isfinite(d[key])]
    return float(np.mean(vals)) if vals else None


def _aggregate(frames):
    color_m = [color_measure(f) for f in frames]
    spatial_m = [spatial_measure(f) for f in frames]
    return {
        "near_white":        _mean(color_m, "near_white"),
        "near_black":        _mean(color_m, "near_black"),
        "neutral_deviation": _mean(color_m, "neutral_deviation"),
        "tonal_range":       _mean(color_m, "tonal_range"),
        "sharpness":         _mean(spatial_m, "sharpness"),
        "noise":             _mean(spatial_m, "noise"),
        "banding":           _mean(spatial_m, "banding"),
        "blocking":          _mean(spatial_m, "blocking"),
    }


def _shake(path, total_frames):
    """Estimate mean inter-frame camera displacement (pixels) over a short window."""
    if total_frames < 4:
        return 0.0
    start = max(0, total_frames // 4)
    grays = _consecutive_frames(path, start, 16)
    if len(grays) < 2:
        return 0.0
    displacements = []
    prev = grays[0]
    for curr in grays[1:]:
        shift, _ = cv2.phaseCorrelate(prev, curr)
        displacements.append(math.hypot(shift[0], shift[1]))
        prev = curr
    return float(np.median(displacements)) if displacements else 0.0


def _run_scene_analysis(frames):
    """Run face/scene analysis. Returns (scene_signals, error_note)."""
    try:
        from scene_analysis import analyze as scene_analyze
        from scene_rules import assess as scene_assess, pro_checklist
        signals = scene_analyze(frames, ROOT)
        findings = scene_assess(signals)
        checklist = pro_checklist()
        return signals, findings, checklist, None
    except Exception as exc:
        return {}, [], [], f"scene analysis unavailable: {exc}"


# ---------------------------------------------------------------------------
# Markdown renderer
# ---------------------------------------------------------------------------

def _fmt_finding(f, sev_tags):
    tag = sev_tags.get(f["severity"], "")
    cl = f["capture_lesson"]
    ef = f["editing_fix"]
    lines = [
        f"### {tag} {f['id'].replace('_', ' ').title()}",
        f"**Measured:** {f['measured']}",
        "",
        "**Capture lesson**",
        f"*{cl['summary']}* — {cl['action']}",
    ]
    if cl.get("camera_setting"):
        lines.append(f"Camera setting: {cl['camera_setting']}")
    lines += [
        "",
        "**Editing fix**",
        f"Recovery: *{ef['recovery']}*",
        ef["technique"],
    ]
    if ef.get("resolve_steps"):
        lines.append("Resolve steps:")
        for step in ef["resolve_steps"]:
            lines.append(f"  - {step}")
    if ef.get("limitation"):
        lines.append(f"Note: {ef['limitation']}")
    lines.append("")
    return lines


def _markdown(clip_name, meta, signals, findings, capture_summary, editing_summary,
               scene_signals, scene_findings, checklist, scene_note):
    SEV = {"high": "[HIGH]", "medium": "[MED]", "low": "[LOW]"}
    lines = [
        f"# Clip Advisor: {clip_name}",
        "",
        "## Clip Profile",
        f"- Resolution: {meta.get('width', '?')}×{meta.get('height', '?')}",
        f"- Frame rate: {meta.get('fps', '?')} fps",
        f"- Bit depth: {meta.get('bit_depth', '?')}-bit",
        f"- Colour space: {meta.get('color_space') or meta.get('color_transfer') or 'unknown'}",
        f"- Timing: {meta.get('timing', 'unknown')}",
        "",
        "## Signal Readings",
    ]
    for k, v in signals.items():
        thresh = THRESHOLDS.get(k) or THRESHOLDS.get(k + "_moderate")
        flag = " ⚠" if thresh is not None and v is not None and v > thresh else ""
        lines.append(f"- {k}: {v:.4f}{flag}" if v is not None else f"- {k}: n/a")

    lines += [
        "",
        "---",
        "",
        "## Summary",
        "",
        f"**Next shoot:** {capture_summary}",
        f"**This clip:** {editing_summary}",
        "",
    ]

    if not findings:
        lines.append("No significant technical issues detected.")
    else:
        lines.append("## Technical Findings\n")
        for f in findings:
            lines.extend(_fmt_finding(f, SEV))

    # Scene & People section
    lines += ["", "---", "", "## Scene & People", ""]

    if scene_note:
        lines.append(f"> {scene_note}")
    elif not scene_signals:
        lines.append("> No scene signals available.")
    else:
        faces = scene_signals.get("faces_detected", 0)
        lines.append(
            f"**Faces detected:** {faces} "
            f"{'(face-based analysis active)' if faces else '(no face detected — gradient-only lighting analysis)'}"
        )

        # Lighting summary from gradient signals
        light_dir = scene_signals.get("gradient_light_dir")
        if light_dir:
            lines.append(f"**Estimated light direction:** {light_dir}")

        if faces:
            lr = scene_signals.get("lighting_ratio")
            if lr is not None:
                ratio = max(lr, 1 / lr) if lr > 0 else None
                side = "left" if lr >= 1.0 else "right"
                if ratio:
                    lines.append(f"**Key light:** from {side} side, ratio {ratio:.1f}:1")
            fr = scene_signals.get("face_brightness")
            fb = scene_signals.get("frame_brightness")
            if fr is not None and fb is not None and fb > 0.01:
                lines.append(f"**Face exposure vs frame:** {fr / fb:.0%}")
            catch = scene_signals.get("catch_light")
            if catch is not None:
                lines.append(f"**Catch lights in eyes:** {'yes' if catch else 'no — see findings'}")

        lines.append("")

        if scene_findings:
            lines.append("### Scene Findings\n")
            # Group by category for readability
            cats = ["lighting", "composition", "posture"]
            cat_labels = {"lighting": "Lighting", "composition": "Composition / Framing", "posture": "Posture"}
            by_cat: dict[str, list] = {}
            for f in scene_findings:
                by_cat.setdefault(f["category"], []).append(f)
            for cat in cats:
                if cat in by_cat:
                    lines.append(f"#### {cat_labels.get(cat, cat.title())}\n")
                    for f in by_cat[cat]:
                        lines.extend(_fmt_finding(f, SEV))
        else:
            lines.append("No significant scene issues detected.")

        if checklist:
            lines += ["", "### Professional Checklist (always applies)\n"]
            for item in checklist:
                lines += [
                    f"**{item['tip']}** _{item['category']}_",
                    item["advice"],
                    "",
                ]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(
        description="Analyse a clip and produce professional capture and editing guidance."
    )
    p.add_argument("clip", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--samples", type=int, default=8,
        choices=range(2, 31), metavar="N",
        help="Number of frames to sample (default 8)",
    )
    p.add_argument(
        "--compensate", action="store_true",
        help="Also generate a compensating adaptive LUT",
    )
    p.add_argument("--profile", choices=["auto", "rec709"], default="auto")
    p.add_argument("--library", type=Path, help="LUT library for --compensate")
    p.add_argument("--look", default="natural.cube", help="Base look for --compensate")
    p.add_argument("--no-scene", action="store_true", help="Skip scene/face analysis")
    args = p.parse_args(argv)

    clip = args.clip.resolve()
    if not clip.exists():
        print(f"clip-advisor: file not found: {clip}", file=sys.stderr)
        return 1

    folder = args.out or (
        Path("reports") / ("clip-advisor-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    )
    folder.mkdir(parents=True, exist_ok=False)

    # Metadata
    meta = meta_inspect(clip, False)

    # Frame-level signals
    frames = _extract_frames(clip, args.samples)
    if not frames:
        print("clip-advisor: could not decode any frames", file=sys.stderr)
        return 1
    signals = _aggregate(frames)

    # Shake (requires consecutive frames)
    total_frames = meta.get("frame_count") or 0
    signals["shake"] = _shake(clip, total_frames)

    # Technical guidance
    findings = assess(signals)
    hints = lut_params(findings)
    capture_summary, editing_summary = summaries(findings)

    # Scene / cinematographic analysis
    if args.no_scene:
        scene_signals, scene_findings, checklist, scene_note = {}, [], [], "scene analysis disabled (--no-scene)"
    else:
        scene_signals, scene_findings, checklist, scene_note = _run_scene_analysis(frames)
        if scene_note:
            print(f"clip-advisor: {scene_note}", file=sys.stderr)

    # Optional compensating LUT
    lut_path = None
    if args.compensate:
        if not args.library:
            print("clip-advisor: --library required with --compensate", file=sys.stderr)
        else:
            lut_out = folder / "lut"
            result = subprocess.run(
                [
                    sys.executable, "-m", "color_engine.cli", "adaptive-lut",
                    str(clip),
                    "--library", str(args.library),
                    "--profile", args.profile,
                    "--look", args.look,
                    "--mode", "quick",
                    "--out", str(lut_out),
                ],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                lut_path = str(lut_out / "grade.cube")
            else:
                print(
                    f"clip-advisor: LUT generation failed — {result.stderr[-300:]}",
                    file=sys.stderr,
                )

    # Serialise scene_signals (booleans and strings need to survive json.dumps)
    def _serialise(v):
        if v is None or isinstance(v, (int, float, bool, str)):
            return v
        return str(v)

    report = {
        "clip": str(clip),
        "profile": {
            "width": meta.get("width"),
            "height": meta.get("height"),
            "fps": meta.get("fps"),
            "bit_depth": meta.get("bit_depth"),
            "color_space": meta.get("color_space") or meta.get("color_transfer"),
            "timing": meta.get("timing"),
        },
        "signals": {k: round(v, 6) if isinstance(v, float) else v for k, v in signals.items()},
        "findings": findings,
        "capture_summary": capture_summary,
        "editing_summary": editing_summary,
        "lut_hints": hints,
        "lut_generated": lut_path is not None,
        "lut_path": lut_path,
        "scene_signals": {k: _serialise(v) for k, v in scene_signals.items()} if scene_signals else None,
        "scene_findings": scene_findings,
        "pro_checklist": checklist,
    }

    (folder / "advice.json").write_text(json.dumps(report, indent=2))
    md = _markdown(
        clip.name, meta, signals, findings, capture_summary, editing_summary,
        scene_signals, scene_findings, checklist, scene_note,
    )
    (folder / "advice.md").write_text(md)

    all_findings = len(findings) + len(scene_findings)
    print(json.dumps({
        "folder": str(folder),
        "technical_findings": len(findings),
        "scene_findings": len(scene_findings),
        "total_findings": all_findings,
        "severity_counts": {
            s: sum(1 for f in findings + scene_findings if f["severity"] == s)
            for s in ("high", "medium", "low")
        },
        "faces_detected": scene_signals.get("faces_detected", 0) if scene_signals else 0,
        "capture_summary": capture_summary,
        "editing_summary": editing_summary,
        "lut_generated": lut_path is not None,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

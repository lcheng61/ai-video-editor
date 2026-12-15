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


# ---------------------------------------------------------------------------
# Markdown renderer
# ---------------------------------------------------------------------------

def _markdown(clip_name, meta, signals, findings, capture_summary, editing_summary):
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
        lines.append("No significant issues detected.")
    else:
        lines.append("## Findings\n")
        for f in findings:
            tag = SEV.get(f["severity"], "")
            cl = f["capture_lesson"]
            ef = f["editing_fix"]
            lines += [
                f"### {tag} {f['id'].replace('_', ' ').title()}",
                f"**Measured:** {f['measured']}",
                "",
                "**Capture lesson**",
                f"*{cl['summary']}* — {cl['action']}",
                f"Camera setting: {cl['camera_setting']}",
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

    # Guidance
    findings = assess(signals)
    hints = lut_params(findings)
    capture_summary, editing_summary = summaries(findings)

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

    # Outputs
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
        "signals": {k: round(v, 6) if v is not None else None for k, v in signals.items()},
        "findings": findings,
        "capture_summary": capture_summary,
        "editing_summary": editing_summary,
        "lut_hints": hints,
        "lut_generated": lut_path is not None,
        "lut_path": lut_path,
    }

    (folder / "advice.json").write_text(json.dumps(report, indent=2))
    md = _markdown(clip.name, meta, signals, findings, capture_summary, editing_summary)
    (folder / "advice.md").write_text(md)

    print(json.dumps({
        "folder": str(folder),
        "findings": len(findings),
        "severity_counts": {
            s: sum(1 for f in findings if f["severity"] == s)
            for s in ("high", "medium", "low")
        },
        "capture_summary": capture_summary,
        "editing_summary": editing_summary,
        "lut_generated": lut_path is not None,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

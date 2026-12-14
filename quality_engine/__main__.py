"""Local, independent technical and color quality screen."""

import argparse
from datetime import datetime
from importlib.metadata import version
import json
from pathlib import Path
import math
import re
import resource
import subprocess
import sys
import time
import tempfile

from . import SKILL, VERSION
from . import integrity, color, report, spatial, temporal, encoding
from color_engine.registry import scan


def options(argv):
    p = argparse.ArgumentParser(
        description=__doc__,
        epilog="Run python -m quality_engine benchmark for the local AI probe.",
    )
    p.add_argument(
        "action",
        choices=("batch", "validate", "compare", "validate-export", "validate-lut"),
    )
    p.add_argument("video", type=Path)
    p.add_argument("processed", type=Path, nargs="?")
    p.add_argument("--reference", type=Path)
    p.add_argument(
        "--mode",
        choices=("professional", "quick", "advanced_ai"),
        default="professional",
    )
    p.add_argument(
        "--models",
        nargs="+",
        choices=("dover", "fast", "musiq"),
        default=[],
        help="Optional local noncommercial models for advanced_ai",
    )
    p.add_argument("--ai-device", choices=("auto", "cpu"))
    p.add_argument("--samples", type=int)
    p.add_argument("--out", type=Path)
    p.add_argument("--spec", type=Path)
    p.add_argument("--patches", type=Path)
    p.add_argument("--library", type=Path, default=Path.home() / "LUTs")
    p.add_argument("--checksum", action="store_true")
    for name in ("--profile", "--candidate-profile"):
        p.add_argument(name, choices=("auto", "rec709"), default="auto")
    p.add_argument(
        "--same-grade",
        action="store_true",
        help="Confirm the export and reference have identical grade and edit decisions",
    )
    p.add_argument("--original-lut", type=Path)
    p.add_argument(
        "--adaptive-lut",
        type=Path,
        action="append",
        help="Candidate grade.cube. Repeat for additional versions.",
    )
    p.add_argument(
        "--review", action="store_true", help="Create an offline quality viewer"
    )
    p.add_argument(
        "--grades",
        type=Path,
        help="Batch JSON mapping relative filenames to original and candidates",
    )
    p.add_argument("--resume", action="store_true")
    p.add_argument("--recursive", action="store_true")
    p.add_argument("--prefix", default="")
    p.add_argument("--suffix", default="")
    p.add_argument("--extension", action="append")
    a = p.parse_args(argv)
    if (a.models or a.ai_device) and a.mode != "advanced_ai":
        p.error("--models and --ai-device require --mode advanced_ai")
    if a.action != "batch" and (
        a.grades or a.resume or a.recursive or a.prefix or a.suffix or a.extension
    ):
        p.error("Directory options require batch")
    if a.resume and not a.out:
        p.error("--resume requires --out")
    if a.action == "validate-lut":
        if not a.original_lut or not a.adaptive_lut:
            p.error(
                "validate-lut requires --original-lut and at least one --adaptive-lut"
            )
    elif a.original_lut or a.adaptive_lut:
        p.error("LUT inputs require validate-lut")
    if a.same_grade and (a.action != "validate-export" or a.mode == "quick"):
        p.error(
            "--same-grade requires validate-export in professional or advanced_ai mode"
        )
    if (a.action == "compare") != bool(a.processed) or (
        a.action == "validate-export"
    ) != bool(a.reference):
        p.error(
            "Use validate VIDEO, compare ORIGINAL PROCESSED or validate-export VIDEO --reference MASTER"
        )
    if a.samples is not None and not 1 <= a.samples <= 100:
        p.error("Use 1–100 samples")
    if a.action == "batch":
        if not a.video.is_dir():
            p.error("Batch requires a directory")
        return a
    if a.processed:
        a.reference, a.video = a.video, a.processed
    for path in (a.video, a.reference):
        if path and (
            not path.is_file()
            or path.suffix.lower() not in {".mov", ".mp4", ".m4v", ".mkv"}
        ):
            p.error("Supply local MOV, MP4, M4V or MKV files")
    return a


def specification(path):
    data = json.loads(path.read_text()) if path else {}
    if not isinstance(data, dict) or set(data) - {"expected", "allow"}:
        raise ValueError("Use expected and allow fields")
    spec, allow = data.get("expected", {}), data.get("allow", [])
    if (
        not isinstance(spec, dict)
        or not isinstance(allow, list)
        or set(spec).union(allow) - set(integrity.FIELDS)
        or set(spec).intersection(allow)
    ):
        raise ValueError("Invalid, unknown or conflicting specification fields")
    for key, value in spec.items():
        if key in {"fps", "duration"}:
            valid = type(value) in (int, float) and math.isfinite(value) and value > 0
        elif key in {
            "bit_rate",
            "rotation",
            "bit_depth",
            "width",
            "height",
            "frame_count",
            "audio_count",
        }:
            valid = type(value) is int and (key == "rotation" or value >= 0)
        elif key in {"sample_rates", "channels", "layouts"}:
            valid = isinstance(value, list) and all(
                type(x) is (str if key == "layouts" else int) for x in value
            )
        elif key == "sha256":
            valid = isinstance(value, str) and re.fullmatch("[a-fA-F0-9]{64}", value)
            if valid:
                spec[key] = value.lower()
        else:
            valid = isinstance(value, str) and bool(value)
        if not valid:
            raise ValueError(f"Invalid expected {key}")
    return spec, allow


def versions():
    tools = {
        t: subprocess.check_output([t, "-version"], text=True).splitlines()[0]
        for t in ("ffmpeg", "ffprobe")
    }
    return dict(
        tools,
        engine=VERSION,
        **{
            t: version(t)
            for t in ("numpy", "opencv-python", "colour-science", "opencolorio")
        },
    )


def record(path, profile, cfg, a, items, signature=None):
    path = path.resolve()
    try:
        m = integrity.inspect(path, a.checksum)
    except (ValueError, subprocess.CalledProcessError, StopIteration) as e:
        return dict(
            path=str(path),
            metadata={},
            decode=dict(status="fail", diagnostic=str(e) or "Missing video stream"),
            color=dict(status="unavailable", reason="Unreadable video"),
        )
    audit = native = motion = dict(status="unavailable", reason="Quick mode")
    if cfg["full_decode"]:
        with tempfile.TemporaryFile(mode="w+t") as clock:
            audit = integrity.decode(path, m, clock)
            if audit["status"] == "pass":
                try:
                    if signature:
                        with signature.open("wb") as f:
                            motion = temporal.scan(path, clock, cfg, f)
                    else:
                        motion = temporal.scan(path, clock, cfg)
                except ValueError as exc:
                    motion = dict(status="unavailable", reason=str(exc))
                try:
                    native = spatial.inspect(path, m, cfg["samples"])
                except ValueError as exc:
                    native = dict(status="unavailable", reason=str(exc))
            else:
                native = motion = dict(status="unavailable", reason="Decode errors")
    samples = [] if a.mode == "advanced_ai" else None
    if audit["status"] == "fail":
        measurements = dict(status="unavailable", reason="Decode errors")
    else:
        measurements = color.analyze(
            path,
            m,
            profile,
            a.library,
            items,
            cfg["samples"],
            samples,
            cfg.get("max_ai_samples", 12),
        )
    extra = {}
    if samples is not None:
        from .ai import assess

        extra["aesthetics"] = assess(
            samples if measurements["status"] == "measured" else [],
            cfg["device"],
            cfg["timeout_seconds"],
        )
        if a.models:
            from .perceptual import evaluate as score_models

            try:
                extra["perceptual"] = score_models(
                    a.models, cfg["device"], path, m, measurements, items, samples
                )
            except OSError as exc:
                extra["perceptual"] = {
                    k: dict(status="unavailable", reason=str(exc)) for k in a.models
                }
    return dict(
        path=str(path),
        metadata=m,
        decode=audit,
        color=measurements,
        spatial=native,
        temporal=motion,
        **extra,
    )


def validate(a, shared=None):
    start = time.perf_counter()
    cfg = json.loads((SKILL / "configs" / (a.mode + ".json")).read_text())
    if a.mode == "advanced_ai":
        cfg = {**json.loads((SKILL / "configs/professional.json").read_text()), **cfg}
        cfg["models"] = a.models
        cfg["device"] = a.ai_device or cfg["device"]
    if a.samples:
        cfg["samples"] = a.samples
    spec, allow = specification(a.spec)
    a.checksum |= "sha256" in spec
    patches = color.patches(json.loads(a.patches.read_text())) if a.patches else None
    folder = a.out or Path("reports") / datetime.now().strftime(
        "validation-%Y%m%d-%H%M%S-%f"
    )
    folder.mkdir(parents=True, exist_ok=False)
    tools = shared[0] if shared else versions()
    items, errors = (
        shared[1]
        if shared
        else (
            scan([a.library])
            if a.profile == "auto" or (a.reference and a.candidate_profile == "auto")
            else ({}, {})
        )
    )
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        base = (
            record(
                a.reference,
                a.profile,
                cfg,
                a,
                items,
                work / "reference" if a.same_grade else None,
            )
            if a.reference
            else None
        )
        current = record(
            a.video,
            a.candidate_profile if base else a.profile,
            cfg,
            a,
            items,
            work / "candidate" if a.same_grade else None,
        )
        if a.same_grade:
            scores = encoding.measure(
                work, folder, current, base, cfg["encoding_review"]
            )
        else:
            scores = encoding.unavailable(
                "Requires professional validate-export with --same-grade confirmation"
            )
        scores["same_grade_confirmed"] = a.same_grade
    checks = integrity.compare(
        base["metadata"] if base else {}, current["metadata"], spec, allow
    )
    r = dict(
        mode=a.mode,
        scenario=a.action,
        settings=cfg,
        versions=tools,
        library_errors=len(errors),
        units=dict(
            duration="s",
            fps="frames/s",
            bit_rate="bits/s",
            sample_rates="Hz",
            rotation="degrees",
            width="pixels",
            height="pixels",
            bit_depth="bits/component",
            color="normalized display code or fraction",
            histograms="pixel counts",
            hue="64 bins over 360 degrees",
        ),
        encoding=scores,
        unavailable=[
            *(
                []
                if scores.get("alignment", {}).get("status") == "passed"
                else ["content alignment"]
            ),
            *[k for k, v in scores["metrics"].items() if v["status"] == "unavailable"],
            "artistic preservation",
            "skin identification",
            "aesthetic models",
        ],
        reference=base,
        candidate=current,
        checks=checks,
        expected=spec,
        allow=allow,
        patches=patches,
        sampling="Color bin midpoints, RGB48 within 480x480. Professional adds native crops at midpoints and a 160x90 scan at original cadence.",
        color_changes={},
        limits=[
            "Technical screening only. Reference metrics require confirmed matched exports. No grade approval or scene accuracy.",
            "Endpoint alignment cannot establish lip sync. Cadence cannot establish content duplication.",
            "Decoder RGB is bounded. Gamut flags only cover resulting display samples.",
            "Native crops and temporal proxies can miss artifacts. No subjective aesthetic verdict.",
        ],
    )
    if base and base["color"]["status"] == current["color"]["status"] == "measured":
        for k, b in base["color"]["summary"].items():
            v = current["color"]["summary"].get(k)
            if v is not None:
                r["color_changes"][k] = dict(
                    baseline=b, candidate=v, difference=v - b, status="descriptive"
                )
    r["spatial_changes"] = {}
    if base:
        for key, b in base.get("spatial", {}).get("median", {}).items():
            v = current.get("spatial", {}).get("median", {}).get(key)
            if v is not None and b is not None:
                r["spatial_changes"][key] = dict(
                    baseline=b, candidate=v, difference=v - b, status="descriptive"
                )
    if a.action == "validate-lut":
        from .artistic import evaluate

        r["artistic"] = evaluate(a, current, items)
        if r["artistic"]["status"] == "measured":
            r["unavailable"].remove("artistic preservation")
        r["limits"].append(
            "LUT signatures evaluate mathematical behavior. Use adaptive-lut --closed-loop for independent improvement checks."
        )
    issues = report.evaluate(r)
    status = "ACCEPT"
    reason = "Measured technical scope passed."
    if any(i["severity"] == "critical" for i in issues):
        status, reason = (
            "REJECT",
            "Failed decode or unexpected technical requirement. Inspect critical issues.",
        )
    elif a.action == "validate-lut":
        status = "HUMAN_REVIEW_REQUIRED"
        reason = "Review the separate look measurements. Technical improvement has not been approved."
    elif (
        base
        or not cfg["full_decode"]
        or current["color"]["status"] != "measured"
        or current["color"].get("confidence") == "low"
        or any(i["severity"] == "warning" for i in issues)
    ):
        status, reason = (
            "HUMAN_REVIEW_REQUIRED",
            "Incomplete evidence, comparison or timing concern. Review scope and issues.",
        )
    elif issues:
        status, reason = (
            "ACCEPT_WITH_WARNINGS",
            "No hard technical failure. Inspect flagged lighting samples.",
        )
    r.update(
        issues=issues,
        decision=dict(
            status=status,
            reason=reason,
            scope="Technical screening and Phase 4 signature review",
        ),
        runtime_seconds=time.perf_counter() - start,
        peak_rss_bytes={
            key: resource.getrusage(kind).ru_maxrss
            * (1 if sys.platform == "darwin" else 1024)
            for key, kind in (
                ("python", resource.RUSAGE_SELF),
                ("largest_child", resource.RUSAGE_CHILDREN),
            )
        },
    )
    if a.mode == "advanced_ai":
        from .ai import inventory

        r["ai"] = inventory()
        for name in ("candidate", "reference"):
            if r.get(name):
                r["ai"][name] = r[name].get(
                    "aesthetics",
                    {"status": "unavailable", "reason": "Source unreadable"},
                )
                if a.models:
                    r["ai"][name + "_models"] = r[name].get(
                        "perceptual",
                        {
                            k: dict(status="unavailable", reason="Source unreadable")
                            for k in a.models
                        },
                    )
        if r["ai"]["candidate"]["status"] == "measured":
            r["unavailable"].remove("aesthetic models")
        r["limits"].append(
            "Vision scores use sampled 8-bit display previews and never affect technical acceptance."
        )
    report.write(folder, r)
    if a.review:
        from .viewer import build

        build(folder, r, items)
    if shared:
        return r
    print(
        json.dumps(
            dict(
                report=str(folder),
                decision=status,
                issues=len(issues),
                seconds=round(r["runtime_seconds"], 3),
            )
        )
    )
    return int(status == "REJECT")


def main(argv=None):
    try:
        args = sys.argv[1:] if argv is None else argv
        if args and args[0] == "benchmark":
            from .ai import benchmark
            from color_engine.core import dump

            parser = argparse.ArgumentParser(
                description="Probe built-in Apple Vision locally with synthetic images"
            )
            parser.add_argument("--out", type=Path)
            parser.add_argument(
                "--models", nargs="+", choices=("dover", "fast", "musiq")
            )
            bench = parser.parse_args(args[1:])
            dest = bench.out or Path("reports") / datetime.now().strftime(
                "ai-%Y%m%d-%H%M%S-%f"
            )
            dest.mkdir(parents=True, exist_ok=False)
            info = benchmark()
            if bench.models:
                from . import perceptual

                info["external_fixture"] = (
                    "9 s, 320x240 testsrc2, 24 fps. Raw scores only."
                )
                info["external"] = perceptual.benchmark(bench.models)
                print(
                    json.dumps(
                        {
                            d: {k: v["status"] for k, v in results.items()}
                            for d, results in info["external"].items()
                        }
                    )
                )
            dump(dest / "benchmark.json", info)
            print(
                json.dumps(
                    {"report": str(dest), "runs": [x["status"] for x in info["runs"]]}
                )
            )
            return 0
        a = options(args)
        if a.action == "batch":
            from .batch import run

            return run(a, validate, versions())
        return validate(a)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        RuntimeError,
    ) as e:
        print(f"Validation error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

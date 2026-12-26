"""Entry points for the adaptive color skills."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from library import batch, parser
from lut_library import DEFAULT
from metadata import probe
from local_cache import fingerprint as source_identity

from .core import REC, WEIGHTS, Table, chroma, dump, save_cube, sha
from .designer import PRESETS, create
from .fingerprint import independent, plots
from .library_setup import install
from .optimizer import MODES, ZERO, Pipeline, choose, optimize
from .profiler import COUNTS, camera, held_out_pixels, profile
from .registry import connection, index, measure, metadata, reference, scan
from .review import compare, rank


def read_json(path):
    data = json.loads(path.read_text()) if path else {}
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def new_folder(folder):
    folder.mkdir(exist_ok=False, parents=True)


def common(p):
    p.add_argument("--library", type=Path, default=DEFAULT)
    p.add_argument("--out", type=Path)


def inventory(skill, argv):
    p = argparse.ArgumentParser(prog=skill)
    common(p)
    if skill == "lut-library":
        p.add_argument("roots", nargs="*", type=Path)
        p.add_argument(
            "--init",
            action="store_true",
            help="Create the original look pack in the library",
        )
        p.add_argument("--archive", type=Path)
    elif skill == "lut-designer":
        p.add_argument("--preset", choices=list(PRESETS) + ["all"], default="natural")
        p.add_argument("--recipe", type=Path)
        p.add_argument("--size", type=int, choices=[17, 33, 65], default=65)
    else:
        p.add_argument("source", type=Path)
        p.add_argument(
            "--interpolation",
            choices=["tetrahedral", "trilinear"],
            default="tetrahedral",
        )
        p.add_argument("--notes", type=Path)
    a = p.parse_args(argv)
    folder = a.out or report_dir(skill)
    new_folder(folder)
    if skill == "lut-library":
        if a.init or a.archive:
            install(a.library, a.archive)
        result = index(a.roots or [a.library], folder)
        print(json.dumps(dict(result, folder=str(folder))))
        return int(bool(result["errors"]))
    if skill == "lut-designer":
        for name in PRESETS if a.preset == "all" else [a.preset]:
            create(folder, name, a.size, read_json(a.recipe))
    else:
        m = metadata(a.source)
        m["notes"].update(read_json(a.notes))
        table = Table(a.source, a.interpolation)
        m["interpolation"] = a.interpolation
        if np.any(table.lo != 0) or np.any(table.hi != 1):
            m.update(input=None, output=None, category="unknown")
        items, _ = scan([a.library])
        ref = reference(items, m)
        with connection() as db:
            fp = measure(db, table, m, ref)
        dump(folder / "metadata.json", m)
        if skill == "color-validation":
            checks = {
                k: independent(Table(a.source, k)) for k in ("trilinear", "tetrahedral")
            }
            dump(
                folder / "validation.json",
                dict(
                    interpolation=checks, quality=fp["quality"], clipping=fp["clipping"]
                ),
            )
            if not all(x["passed"] for x in checks.values()):
                raise ValueError("Interpolation reference mismatch")
        else:
            plots(fp, folder)
    print(folder)
    return 0


def report_dir(skill):
    return Path("reports") / (skill + datetime.now().strftime("-%Y%m%d-%H%M%S-%f"))


def look_for(args, path):
    key = (
        path.relative_to(args.source.resolve()).as_posix()
        if args.source.is_dir()
        else path.name
    )
    return args.choices.get(key, args.look)


def anchor_for(args):
    path = args.reference.resolve()
    info = probe(path)
    tech, base, _ = camera(path, info, args)
    look = choose(args.items, args.look, base)
    data = profile(path, info, args, tech, base)
    a, b, _ = held_out_pixels(path, data)
    pixels = Pipeline(tech, look).evaluate(np.concatenate([a, b]), ZERO)
    return dict(
        file=path.name,
        median=float(np.median(pixels @ WEIGHTS)),
        chroma=float(chroma(pixels).mean()),
        look=look["id"],
    )


def process(path, folder, report, args):
    tech, base, settings = camera(path, report["metadata"], args)
    info = report["metadata"]
    data = profile(path, info, args, tech, base, folder)
    result = dict(
        profile=base["input"] if base else REC,
        samples=len(data["frames"]),
        cache_hit=data["cache_hit"],
    )
    report.update(capture=settings, baseline=base)
    if args.task == "video-color-profiler":
        return result
    train, hold, times = held_out_pixels(path, data)
    if args.task == "lut-recommender":
        matches = rank(args.items, tech, base, np.concatenate([train, hold]), args.tag)
        if not matches:
            raise ValueError("No compatible verified artistic looks in this library")
        dump(folder / "ranking.json", matches)
        return dict(result, top=[x["name"] for x in matches[:5]])
    timestamp = (
        args.at
        if args.at is not None
        else data["frames"][len(data["frames"]) // 2]["time"]
    )
    if (
        not 0
        <= timestamp
        < float(info.get("duration") or info["container"]["duration"])
    ):
        raise ValueError("Frame time outside clip")
    if args.task == "color-viewer":
        variants = []
        for key in args.compare or [args.look]:
            look = choose(args.items, key, base)
            pipe = Pipeline(tech, look)
            variants.append((look["name"], lambda x, p=pipe: p.evaluate(x, ZERO)))
        compare(path, folder, timestamp, tech, variants)
        return dict(result, review="review.html")
    look = choose(args.items, look_for(args, path), base)
    pipe = Pipeline(tech, look)
    size = (
        65
        if max(info["width"], info["height"]) >= 3840
        else max(33, look["size"], base["size"] if base else 0)
    )
    if args.anchor and args.anchor["look"] != look["id"]:
        raise ValueError("Matching requires one consistent look")
    provenance = dict(
        camera=base,
        look=look,
        source=path.name,
        source_identity=source_identity(path),
        pipeline_version=1,
        grid=size,
        input=result["profile"],
        output="BT.709 display gamma 2.4",
        frames=times,
        anchor=args.anchor,
    )
    if getattr(args, "closed_loop", False):
        from .loop import run as validate_grade

        values, decision = validate_grade(
            path, folder, pipe, train, hold, data, provenance, args
        )
        result["validation"] = decision["validation"]
    else:
        values, decision = optimize(
            pipe,
            train,
            hold,
            args.adaptation,
            args.config,
            size,
            args.anchor,
            args.protect,
        )
    lut = folder / "grade.cube"
    save_cube(lut, values, "Local grade")
    baked = Table(lut, expected=decision.get("verified_sha256"))
    audit = independent(baked)
    if not audit["passed"]:
        raise ValueError("Baked grade failed independent interpolation validation")
    provenance.update(sha256=baked.digest, interpolation=audit, decision=decision)
    dump(folder / "adaptation.json", provenance)
    # Input-specific assets must never be automatically stacked as generic looks.
    dump(
        folder / "grade.cube.json",
        dict(
            role="combined" if base else "creative",
            input=result["profile"],
            model=base["model"] if base else None,
            source="Adaptive LUT",
            license=look["license"] if not base else "Local use only",
            version="1",
            sha256=sha(lut),
        ),
    )
    dump(
        folder / "grade.rights.json",
        dict(
            sha256=sha(lut),
            author=look["author"],
            url=look["url"],
            redistribution=False,
            derivatives=False,
            notes={"source_look": look["name"], "changes": decision["parameters"]},
        ),
    )
    compare(
        path,
        folder,
        timestamp,
        tech,
        [
            ("Unmodified " + look["name"], lambda x: pipe.evaluate(x, ZERO)),
            ("Selected grade", baked),
        ],
    )
    return dict(
        result,
        look=look["name"],
        grid=size,
        accepted=decision["accepted"],
        reason=decision["reason"],
    )


def main(task, argv=None):
    if task in ("lut-library", "lut-analyzer", "color-validation", "lut-designer"):
        return inventory(task, argv)
    p = parser(task, require_out=False)
    p.add_argument("--library", type=Path, default=DEFAULT)
    p.add_argument("--profile", choices=["auto", "rec709", "log"], default="auto")
    p.add_argument("--input-lut", type=Path)
    p.add_argument("--log-mode", choices=["D-Log", "D-Log 2", "D-Log M"])
    p.add_argument("--mode", choices=list(COUNTS), default="balanced")
    p.add_argument("--shots", action="store_true")
    sample = p.add_mutually_exclusive_group()
    sample.add_argument("--times", type=float, nargs="+")
    sample.add_argument("--samples", type=int, choices=range(1, 101), metavar="N")
    if task == "lut-recommender":
        p.add_argument("--tag", action="append", default=[])
    if task in ("adaptive-lut", "shot-matching", "color-viewer"):
        p.add_argument("--look", default="Original/natural.cube")
        p.add_argument("--at", type=float)
    if task == "color-viewer":
        p.add_argument("--compare", action="append")
    if task in ("adaptive-lut", "shot-matching"):
        p.add_argument("--adaptation", choices=MODES, default="faithful")
        p.add_argument("--config", type=Path)
        p.add_argument("--protect", action="store_true")
        p.add_argument("--choices", type=Path)
    if task == "shot-matching":
        p.add_argument("--reference", type=Path, required=True)
    if task == "adaptive-lut":
        p.add_argument(
            "--closed-loop",
            action="store_true",
            help="Validate and retry before selecting the grade",
        )
        p.add_argument("--max-attempts", type=int, choices=range(1, 6))
        p.add_argument(
            "--budget-seconds",
            type=int,
            help="Per-clip soft deadline for starting retries",
        )
        p.add_argument(
            "--preview", "--edit",
            dest="preview",
            action="store_true",
            help="Open the result in LUT Studio (browser) for interactive review after generating the grade",
        )
    args = p.parse_args(argv)
    if task == "adaptive-lut":
        if not args.closed_loop and (
            args.max_attempts is not None or args.budget_seconds is not None
        ):
            p.error("Retry options require --closed-loop")
        if args.budget_seconds is not None and args.budget_seconds < 1:
            p.error("Budget must be positive")
        args.max_attempts = args.max_attempts or 5
        args.budget_seconds = args.budget_seconds or 300
        if args.preview and args.source.is_dir():
            p.error("--preview/--edit only supports a single clip, not a directory")
    if (args.profile == "log") != bool(args.input_lut):
        p.error("Use an explicit --input-lut only with --profile log")
    args.items, _ = scan([args.library])
    args.out = args.out or report_dir(task)
    args.task = task
    args.anchor = None
    if task in ("adaptive-lut", "shot-matching"):
        args.config = read_json(args.config)
        args.choices = read_json(args.choices)
    if task == "shot-matching":
        args.anchor = anchor_for(args)
    result = batch(args, process)
    if task == "adaptive-lut" and getattr(args, "preview", False) and result == 0:
        rows = json.loads((args.out / "batch.json").read_text())
        if rows and rows[0].get("ok"):
            from .preview import launch_and_wait

            launch_and_wait(args.source.resolve(), Path(rows[0]["output"]))
    return result


def run(task):
    try:
        return main(task)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as e:
        print(f"{task} failed · {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2:]))

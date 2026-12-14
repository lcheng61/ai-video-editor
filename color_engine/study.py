"""Offline, blinded comparison of one look across disjoint source groups."""

import argparse
import hashlib
import json
import random
import resource
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from metadata import probe
from quality import frame

from quality_engine import SKILL, acceptance, artistic, style

from .core import REC, dump, sha
from .optimizer import choose, grid_processor, optimize
from .pipeline import LIMITS, ZERO, Pipeline
from .profiler import camera, held_out_pixels, profile
from .registry import scan

MODES = ("technical", "original", "faithful", "balanced", "adaptive")
GROUPS = ("calibration", "evaluation")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def manifest(args):
    seen = {}
    clips = []
    for group in GROUPS:
        files = set()
        for path in getattr(args, group):
            if not path.exists():
                raise ValueError(f"Missing input {path}")
            for p in [path] if path.is_file() else path.rglob("*"):
                if (
                    p.is_file()
                    and p.suffix.lower() in {".mp4", ".mov", ".mkv", ".m4v"}
                    and p.stem.endswith(args.suffix)
                ):
                    files.add(p.resolve())
        if not files:
            raise ValueError(f"No matching {group} clips")
        for path in sorted(files):
            key = sha(path)
            if key in seen:
                raise ValueError(f"Duplicate content in {seen[key]} and {path}")
            seen[key] = path
            clips.append({"path": str(path), "group": group, "id": key})
    return clips


def clip(row, args, folder):
    start = time.perf_counter()
    path = Path(row["path"])
    m = probe(path)
    tech, base, _ = camera(path, m, args)
    look = choose(args.items, args.look, base)
    pipe = Pipeline(tech, look)
    data = profile(path, m, args, tech, base)
    train, hold, split = held_out_pixels(path, data)
    used = [r["time"] for r in data["frames"]]
    m["duration"] = float(m.get("duration") or m["container"]["duration"])
    times = artistic.sample_times(m, used, 6)
    if len(times) < 3:
        raise ValueError("Too few independent timestamps")
    pixels = list(artistic.sampled_pixels(path, times))
    previews = [times[i] for i in (0, len(times) // 2, -1)]
    images = [frame(path, t) for t in previews]
    size = (
        65
        if max(m["width"], m["height"]) >= 3840
        else max(33, look["size"], (base or {}).get("size", 0))
    )
    probes, errors = style.probes(tech if pipe.combined else None)
    baseline = tech(probes) if pipe.combined else probes
    original = pipe.from_base(probes, baseline, ZERO)
    limits = json.loads((SKILL / "configs/artistic.json").read_text())
    transforms = {"technical": tech}
    results = {}
    unique = {}
    for mode in MODES:
        metrics = {}
        if mode != "technical":
            grid, decision = optimize(pipe, train, hold, mode, {}, size)
            transforms[mode] = grid_processor(grid)
            p = np.array([decision["parameters"][k] for k in LIMITS])
            isolated = pipe.from_base(probes, baseline, p, omit_correction=True)
            signature = style.compare(baseline, original, isolated, errors, limits)
            metrics.update(
                style=signature["status"],
                failures=signature["failures"],
                parameters=decision["parameters"],
                optimizer_reason=decision["reason"],
            )
            if mode != "original":
                metrics["validation"] = acceptance.evaluate(
                    pixels, tech, transforms["original"], transforms[mode]
                )
        fn = transforms[mode]
        rows = [dict(seconds=t, **acceptance.measures(fn(x))) for t, x in pixels]
        metrics["frames"] = rows
        metrics["means"] = {
            k: float(np.mean([item[k] for item in rows]))
            for k in rows[0]
            if k != "seconds"
        }
        results[mode] = metrics
        rendered = [
            np.rint(np.clip(fn(x), 0, 1) * 65535).astype(np.uint16) for x in images
        ]
        key = hashlib.sha256(np.stack(rendered).tobytes()).hexdigest()
        if key not in unique:
            for i, image in enumerate(rendered):
                if not cv2.imwrite(str(folder / f"{key}-{i}.png"), image[:, :, ::-1]):
                    raise OSError("Preview failed")
        unique.setdefault(key, []).append(mode)
    keys = sorted(unique)
    random.Random(row["id"]).shuffle(keys)
    choices = {
        chr(65 + i): {"image": k, "modes": unique[k]} for i, k in enumerate(keys)
    }
    valid = [
        k
        for k in MODES[2:]
        if results[k]["style"] == "preserved"
        and results[k]["validation"]["status"].startswith("ACCEPT")
    ]
    pick = max(
        valid, key=lambda k: results[k]["validation"]["gain"], default="original"
    )
    return dict(
        **row,
        input=base["input"] if base else REC,
        conversion=(base or {}).get("id"),
        look=look["id"],
        grid=size,
        split=split,
        profiling=used,
        independent=times,
        previews=previews,
        choices=choices,
        metrics=results,
        prediction=pick,
        seconds=time.perf_counter() - start,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    )


def prepare(a):
    a.items, _ = scan([a.library])
    a.samples = a.times = a.input_lut = a.log_mode = None
    a.shots = False
    rows = manifest(a)
    settings = {
        "clips": rows,
        "look": a.look,
        "mode": a.mode,
        "library": digest(sorted((k, v["id"]) for k, v in a.items.items())),
        "profile": a.profile,
        "version": 2,
    }
    root = a.out
    if a.resume:
        if json.loads((root / "manifest.json").read_text()) != settings:
            raise ValueError("Changed inputs or settings. Use a fresh directory")
    else:
        root.mkdir(parents=True, exist_ok=False)
        dump(root / "manifest.json", settings)
    completed = []
    for i, row in enumerate(rows, 1):
        dest = root / row["id"]
        try:
            if not dest.exists():
                with TemporaryDirectory(dir=root) as tmp:
                    result = clip(row, a, Path(tmp))
                    dump(Path(tmp) / "metrics.json", result)
                    Path(tmp).rename(dest)
            result = json.loads((dest / "metrics.json").read_text())
            if any(result[k] != row[k] for k in row):
                raise ValueError("Clip identity mismatch")
            for item in result["choices"].values():
                if not all(
                    (dest / f"{item['image']}-{n}.png").is_file() for n in range(3)
                ):
                    raise ValueError("Missing cached preview. Use a fresh directory")
            completed.append(result)
            print(
                json.dumps(
                    {
                        "index": i,
                        "total": len(rows),
                        "group": row["group"],
                        "clip": Path(row["path"]).name,
                        "distinct": len(result["choices"]),
                        "seconds": round(result["seconds"], 2),
                    }
                ),
                flush=True,
            )
        except (Exception, SystemExit) as e:  # noqa: BLE001 - isolate clip failures
            print(json.dumps({"index": i, "error": str(e)}), flush=True)
    if len(completed) != len(rows):
        raise ValueError("Incomplete study. Fix failures and resume")
    publish(root, completed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("prepare")
    for group in GROUPS:
        make.add_argument("--" + group, nargs="+", type=Path, required=True)
    make.add_argument("--suffix", default="_D")
    make.add_argument("--profile", choices=("auto", "rec709"), default="auto")
    make.add_argument("--look", required=True)
    make.add_argument("--mode", choices=["quick", "balanced"], default="balanced")
    make.add_argument("--library", type=Path, default=Path.home() / "LUTs")
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--resume", action="store_true")
    for key in ("freeze", "score"):
        cmd = sub.add_parser(key)
        cmd.add_argument("root", type=Path)
        cmd.add_argument("votes", type=Path)
    a = parser.parse_args()
    if a.action == "prepare":
        prepare(a)
    else:
        apply_votes(a.root, a.action, json.loads(a.votes.read_text()))


def read_rows(root):
    manifest = json.loads((root / "manifest.json").read_text())
    rows = []
    for source in manifest["clips"]:
        path = root / source["id"] / "metrics.json"
        row = json.loads(path.read_text())
        if any(row[k] != source[k] for k in source):
            raise ValueError("Study record mismatch")
        rows.append(row)
    return rows


def study_id(rows):
    return digest(
        [
            {
                "id": r["id"],
                "group": r["group"],
                "look": r["look"],
                "choices": r["choices"],
                "prediction": r["prediction"],
            }
            for r in rows
        ]
    )


def page(root, rows, group):
    cards = []
    for r in rows:
        if r["group"] == group:
            cards.append(
                {
                    "id": r["id"],
                    "times": r["previews"],
                    "options": {label: v["image"] for label, v in r["choices"].items()},
                }
            )
    package = {"study": study_id(rows), "group": group, "cards": cards}
    html = Path(__file__).with_name("study.html").read_text()
    (root / f"{group}.html").write_text(
        html.replace("/*DATA*/", json.dumps(package).replace("<", "\\u003c"))
    )


def publish(root, rows):
    if len({r["look"] for r in rows}) != 1:
        raise ValueError("Use a single creative look")
    page(root, rows, "calibration")
    report = {
        "study": study_id(rows),
        "count": len(rows),
        "scope": "Independent sampled display comparison. No export or human approval.",
        "clips": [
            {
                "id": r["id"],
                "group": r["group"],
                "source": r["path"],
                "profile": r["input"],
                "grid": r["grid"],
                "distinct": len(r["choices"]),
                "machine": r["prediction"],
                "metrics": {mode: m["means"] for mode, m in r["metrics"].items()},
            }
            for r in rows
        ],
    }
    dump(root / "study.json", report)
    print(root / "calibration.html")


def preferences(rows, group, data):
    if (
        not isinstance(data, dict)
        or data.get("study") != study_id(rows)
        or data.get("group") != group
    ):
        raise ValueError("Wrong study or review stage")
    votes = data.get("votes")
    eligible = [r for r in rows if r["group"] == group]
    if not isinstance(votes, dict) or set(votes) != {r["id"] for r in eligible}:
        raise ValueError("Vote or explicitly skip every clip")
    selections = []
    for row in eligible:
        choice = votes[row["id"]]
        if choice == "skip":
            continue
        if not isinstance(choice, str) or choice not in row["choices"]:
            raise ValueError("Unexpected choice")
        selections.append((row, row["choices"][choice]["modes"]))
    if not selections:
        raise ValueError("No preferences supplied")
    return selections


def apply_votes(root, action, data):
    rows = read_rows(root)
    frozen = root / "frozen.json"
    if action == "freeze":
        choices = preferences(rows, "calibration", data)
        # Predict the user's preferred rendered appearance with one constant mode.
        # Identical outputs tie. Prefer the original creative look in a tie.
        support = {k: sum(k in winners for _, winners in choices) for k in MODES}
        mode = max(
            ("original", "technical", "faithful", "balanced", "adaptive"),
            key=support.get,
        )
        lock = {
            "study": study_id(rows),
            "votes": data,
            "support": support,
            "mode": mode,
            "reviewed": len(choices),
        }
        if frozen.exists():
            if json.loads(frozen.read_text()) != lock:
                raise ValueError("Preferences already frozen")
        else:
            with frozen.open("x") as f:
                json.dump(lock, f, indent=2)
        page(root, rows, "evaluation")
        print(root / "evaluation.html")
    else:
        lock = json.loads(frozen.read_text())
        if lock["study"] != study_id(rows):
            raise ValueError("Study changed after calibration")
        choices = preferences(rows, "evaluation", data)
        results = []
        for row, winners in choices:
            results.append(
                {
                    "id": row["id"],
                    "preferred": winners,
                    "calibrated": lock["mode"] in winners,
                    "machine": row["prediction"] in winners,
                    "original": "original" in winners,
                }
            )
        metrics = {
            k: sum(x[k] for x in results) / len(results)
            for k in ("calibrated", "machine", "original")
        }
        summary = {
            "study": lock["study"],
            "mode": lock["mode"],
            "reviewed": len(results),
            "agreement": metrics,
            "results": results,
            "votes": data,
        }
        with (root / "agreement.json").open("x") as f:
            json.dump(summary, f, indent=2)
        print(root / "agreement.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(str(exc)) from exc

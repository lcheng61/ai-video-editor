"""Unattended, read-only analysis of prepared studies and synthetic controls."""

import argparse
import csv
import itertools
import json
import math
import os
import re
import resource
import sys
import time
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from color_engine import study
from color_engine.core import dump, sha

from . import SKILL

MODES = study.MODES
FIELDS = ("mid", "shadows", "highlights", "clipped", "excursion", "chroma", "mean")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def score(row):
    groups = list(row["choices"].values())
    names = [m for g in groups for m in g["modes"]]
    require(
        sorted(names) == sorted(MODES)
        and all(g["modes"] for g in groups)
        and len({g["image"] for g in groups}) == len(groups),
        "Invalid preview grouping",
    )
    images = {m: g["image"] for g in groups for m in g["modes"]}
    times = row["independent"]
    require(
        len(times) >= 3
        and all(number(t) and t >= 0 for t in times)
        and all(a < b for a, b in itertools.pairwise(times)),
        "Invalid sample times",
    )
    metrics = row["metrics"]
    eligible = {}
    attempts = []
    for mode in MODES:
        m = metrics[mode]
        require([f["seconds"] for f in m["frames"]] == times, "Missing frame evidence")
        for key in FIELDS:
            values = [f[key] for f in m["frames"]]
            require(
                all(map(number, values))
                and number(m["means"][key])
                and math.isclose(
                    math.fsum(values) / len(values), m["means"][key], abs_tol=1e-7
                ),
                "Missing or inconsistent measurements",
            )
        if mode in MODES[:2]:
            continue
        v = m["validation"]
        status = v["status"]
        require(
            status
            in ("ACCEPT", "ACCEPT_WITH_WARNINGS", "REJECT", "HUMAN_REVIEW_REQUIRED"),
            "Unknown validation status",
        )
        if "frames" in v:
            frames = v["frames"]
            require(
                [f["seconds"] for f in frames] == times, "Validation sample mismatch"
            )
            gains = [f["gain"] for f in frames]
            require(
                all(map(number, gains))
                and number(v["gain"])
                and math.isclose(
                    v["gain"], math.fsum(gains) / len(gains), abs_tol=1e-7
                ),
                "Inconsistent validation gain",
            )
            for label, variant in (
                ("technical", "technical"),
                ("original", "original"),
                ("candidate", mode),
            ):
                for f, source in zip(frames, metrics[variant]["frames"]):
                    require(
                        all(f[label][key] == source[key] for key in FIELDS),
                        "Inconsistent validation frames",
                    )
        if status.startswith("ACCEPT"):
            require("frames" in v, "Missing approval evidence")
            require(
                number(v.get("gain")) and v["gain"] > 0 and not v["failures"],
                "Invalid approval",
            )
            if m["style"] == "preserved":
                eligible[mode] = v["gain"]
        attempts.append(
            {
                "mode": mode,
                "status": status,
                "reason": v["reason"],
                "style": m["style"],
                "failures": v["failures"],
                "gain": v.get("gain"),
                "optimizer": m["optimizer_reason"],
                "same_preview_as_original": images[mode] == images["original"],
            }
        )
    pick = max(eligible, key=eligible.get, default="original")
    require(
        pick == row["prediction"], "Saved prediction disagrees with selection rules"
    )
    pairs = []
    for a, b in itertools.combinations(MODES, 2):
        pairs.append(
            dict(
                left=a,
                right=b,
                same_preview=images[a] == images[b],
                **{k: metrics[b]["means"][k] - metrics[a]["means"][k] for k in FIELDS},
            )
        )
    return {
        "id": row["id"],
        "group": row["group"],
        "profile": row["input"],
        "look": row["look"],
        "distinct": len(groups),
        "unique_pairs": math.comb(len(groups), 2),
        "pick": pick,
        "attempts": attempts,
        "pairs": pairs,
    }


def load_study(root):
    manifest = json.loads((root / "manifest.json").read_text())
    ids = [x["id"] for x in manifest["clips"]]
    require(
        ids
        and len(set(ids)) == len(ids)
        and all(re.fullmatch("[0-9a-f]{64}", i) for i in ids),
        "Invalid or repeated source ID",
    )
    rows = study.read_rows(root)
    published = json.loads((root / "study.json").read_text())
    require(
        study.study_id(rows) == published["study"]
        and len(rows) == published["count"]
        and len({r["look"] for r in rows}) == 1
        and {r["group"] for r in rows} == set(study.GROUPS),
        "Incomplete or mismatched study",
    )
    require(len(published["clips"]) == len(rows), "Incomplete published study")
    for r, c in zip(rows, published["clips"]):
        require(
            c["id"] == r["id"]
            and c["machine"] == r["prediction"]
            and c["profile"] == r["input"]
            and c["metrics"] == {k: v["means"] for k, v in r["metrics"].items()},
            "Published results differ from measurements",
        )
    json.dumps(rows, allow_nan=False)
    return rows


def summarize(clips):
    attempts = [a for r in clips for a in r["attempts"]]
    profiles = {
        g: dict(Counter(r["profile"] for r in clips if r["group"] == g))
        for g in study.GROUPS
    }
    return {
        "clips": len(clips),
        "profiles": profiles,
        "profile_imbalance": set(profiles["calibration"])
        != set(profiles["evaluation"]),
        "selections": dict(Counter(r["pick"] for r in clips)),
        "statuses": dict(Counter(a["status"] for a in attempts)),
        "styles": dict(Counter(a["style"] for a in attempts)),
        "identical_to_original": sum(a["same_preview_as_original"] for a in attempts),
        "distinct_preview_pairs": sum(r["unique_pairs"] for r in clips),
        "human_agreement": None,
    }


def run(root, out, resume=False):
    start = time.perf_counter()
    if root:
        require(
            not out.resolve().is_relative_to(root.resolve()), "Write outside the study"
        )
    rows = load_study(root) if root else []
    sources = [
        p
        for package in (Path(__file__).parent, Path(study.__file__).parent)
        for p in sorted(package.glob("*.py"))
    ]
    sources.append(SKILL.parent / "technical-colorist/scripts/cube.py")
    sources.append(SKILL / "configs/professional.json")
    contract = {
        "version": 1,
        "study": study.digest(rows),
        "python": sys.version,
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "code": study.digest([sha(p) for p in sources]),
    }
    if resume:
        require(
            json.loads((out / "run.json").read_text()) == contract,
            "Inputs or code changed. Start a fresh run.",
        )
    else:
        out.mkdir(parents=True, exist_ok=False)

    def publish(name, writer):
        with TemporaryDirectory(dir=out) as tmp:
            path = Path(tmp) / name
            writer(path)
            os.link(path, out / name)

    if not resume:
        publish("run.json", lambda p: dump(p, contract))

    def report(name, writer):
        path = out / name
        if not path.exists():
            publish(name, writer)
        else:
            with TemporaryDirectory(dir=out) as tmp:
                check = Path(tmp) / name
                writer(check)
                require(sha(check) == sha(path), "Changed report. Start a fresh run.")

    def stage(name, fn):
        path = out / name
        if path.exists() and resume:
            cached = json.loads(path.read_text())
            require(
                cached["checksum"] == study.digest([contract, name, cached["data"]]),
                "Changed checkpoint",
            )
            return cached["data"]
        data = fn()
        publish(
            name,
            lambda p: dump(
                p, {"data": data, "checksum": study.digest([contract, name, data])}
            ),
        )
        return data

    clips = []
    for row in rows:
        clips.append(stage(row["id"] + ".json", lambda row=row: score(row)))
    from .challenges import challenge

    tests = stage("challenges.json", challenge)
    summary = summarize(clips) if clips else None
    if clips:

        def table(path):
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(
                    f, fieldnames=["id", "left", "right", "same_preview", *FIELDS]
                )
                writer.writeheader()
                for clip in clips:
                    writer.writerows(
                        dict(id=clip["id"], **pair) for pair in clip["pairs"]
                    )

        report("pairs.csv", table)
    result = {
        "study": summary,
        "synthetic": tests["summary"],
        "scope": "Saved sample metrics and synthetic controls only. No footage approval or human votes.",
        "seconds": time.perf_counter() - start,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    }

    def markdown(path):
        lines = ["# Cinematic benchmark", "", result["scope"], ""]
        if summary:
            lines.extend(
                ["## Saved study", "", f"Selections across {len(clips)} clips", ""]
            )
            for clip in clips:
                lines.append(
                    f"- `{clip['id'][:12]}` {clip['pick']} ({clip['distinct']} distinct preview sets)"
                )
            if summary["profile_imbalance"]:
                lines.extend(
                    [
                        "",
                        "Profile coverage differs between groups. Avoid generalization.",
                    ]
                )
        lines.extend(
            [
                "",
                "## Recovery in display RGB",
                "",
                "| Perturbation | Strength | Supplied winner | Input MAE | Optimized MAE | Validator |",
                "|---|---:|---|---:|---:|---|",
            ]
        )
        for r in tests["recovery"]:
            o = r["optimizer"]
            lines.append(
                f"| {r['kind']} | {r['strength']} | {r['winner']} | {r['mae']['unchanged']:.5f} | {o['mae']:.5f} | {o['validation']['status']} |"
            )
        lines.extend(
            [
                "",
                "## Detector coverage",
                "",
                "| Trial | Level | Expected | Result |",
                "|---|---:|---|---|",
            ]
        )
        for r in tests["signals"]:
            outcome = (
                "match"
                if r["passed"]
                else "unavailable"
                if r.get("value", 0) is None
                else "miss"
                if r["expected"]
                else "false alarm"
            )
            lines.append(
                f"| {r['kind']} | {r['strength'] or '-'} | {r['expected'] or 'no event'} | {outcome} |"
            )
        path.write_text("\n".join(lines) + "\n")

    report("benchmark.md", markdown)
    if (out / "benchmark.json").exists():
        saved = json.loads((out / "benchmark.json").read_text())
        require(
            all(saved[k] == result[k] for k in ("study", "synthetic", "scope")),
            "Changed summary",
        )
    else:
        publish("benchmark.json", lambda p: dump(p, result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--study", type=Path, help="Prepared Phase 8 study. Omit for synthetic only."
    )
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.study, args.out, args.resume)
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

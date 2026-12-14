"""Serial local validation with durable, content-keyed report directories."""

import csv
import hashlib
import json
from argparse import Namespace
from datetime import datetime
from html import escape
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from local_cache import fingerprint

from color_engine.registry import metadata, scan

from . import SKILL
from .integrity import sha

FORMATS = {"mov", "mp4", "mkv", "m4v"}
ORDER = ["ERROR", "REJECT", "HUMAN_REVIEW_REQUIRED", "ACCEPT_WITH_WARNINGS", "ACCEPT"]


def rank(rows):
    for row in rows:
        row["outliers"] = []
    for key in ("median_luma", "chroma", "near_white", "near_black"):
        values = [
            r[key]
            for r in rows
            if r.get(key) is not None and r["status"] not in ORDER[:2]
        ]
        if len(values) < 4:
            continue
        center = median(values)
        limit = max(0.1, 4.5 * median(abs(x - center) for x in values))
        for row in rows:
            if row.get(key) is not None and abs(row[key] - center) > limit:
                row["outliers"].append(key)
    rows.sort(
        key=lambda r: (
            ORDER.index(r["status"]),
            -r["critical"],
            -r["warnings"],
            -len(r["outliers"]),
            r["clip"],
        )
    )
    for i, row in enumerate(rows, 1):
        row["priority"] = i
        row["review"] = row["status"] != "ACCEPT" or bool(row["outliers"])


def summary(root, rows):
    rank(rows)
    with TemporaryDirectory(dir=root) as work:
        base = Path(work) / "batch_summary"
        base.with_suffix(".json").write_text(
            json.dumps(rows, indent=2, allow_nan=False)
        )
        with base.with_suffix(".csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        k: (
                            "'" + v
                            if isinstance(v, str)
                            and v.startswith(("=", "-", "+", "@", "\t", "\r"))
                            else v
                        )
                        for k, v in row.items()
                    }
                )
        page = """<!doctype html><meta charset=utf-8><title>Project review</title>
        <style>body{background:#10161c;color:#eee;font:16px system-ui;margin:5%}a{color:#78e3cc}td,th{text-align:left;padding:10px;border-bottom:1px solid #456}</style>
        <h1>Project review</h1><p>Highest priority first · Outliers describe the group and may reflect intentional lighting.</p>
        <table><tr><th>Rank<th>Clip<th>Decision<th>Critical<th>Warnings<th>Look checks<th>Outliers or errors"""
        for r in rows:
            name = escape(r["clip"])
            if r["viewer"]:
                name = f'<a href="{r["viewer"]}">{name}</a>'
            page += f"<tr><td>{r['priority']}<td>{name}<td>{r['status']}<td>{r['critical']}<td>{r['warnings']}<td>{escape(r['looks'])}<td>{escape(r['error'] or ', '.join(r['outliers']))}"
        base.with_suffix(".html").write_text(page + "</table>")
        for p in base.parent.iterdir():
            p.replace(root / p.name)


def grade_settings(opts, entry):
    if (
        not isinstance(entry, dict)
        or not isinstance(entry.get("candidates"), list)
        or not entry["candidates"]
    ):
        raise ValueError("Missing original or candidates for selected clip")
    base = opts.grades.resolve().parent
    opts.action = "validate-lut"
    opts.original_lut = (base / entry["original"]).resolve()
    opts.adaptive_lut = [(base / p).resolve() for p in entry["candidates"]]
    signatures = []
    for path in opts.adaptive_lut:
        recipe = path.with_name("adaptation.json")
        signatures.append(
            [
                str(path),
                sha(path) if path.is_file() else None,
                sha(recipe)
                if recipe.is_file()
                else (metadata(path) if path.is_file() else None),
            ]
        )
    return [
        metadata(opts.original_lut),
        signatures,
        sha(SKILL / "configs/artistic.json"),
    ]


def run(a, validate, tools):
    start = perf_counter()
    extensions = {x.lower().lstrip(".") for x in a.extension or FORMATS}
    if extensions - FORMATS:
        raise ValueError("Unsupported video extension")
    files = sorted(
        p
        for p in (a.video.rglob("*") if a.recursive else a.video.iterdir())
        if p.suffix.lower()[1:] in extensions
        and p.stem.startswith(a.prefix)
        and p.stem.endswith(a.suffix)
        and p.is_file()
        and not p.is_symlink()
    )
    if not files:
        raise ValueError("No matching clips")
    grades = json.loads(a.grades.read_text()) if a.grades else {}
    if not isinstance(grades, dict):
        raise TypeError("Expected a grades mapping")
    root = a.out or Path("reports") / datetime.now().strftime("batch-%Y%m%d-%H%M%S-%f")
    marker = root / ".vqve-batch"
    if a.resume:
        if marker.read_text() != "1":
            raise ValueError("Unknown batch directory")
    else:
        root.mkdir(parents=True, exist_ok=False)
        marker.write_text("1")
    library = scan([a.library]) if a.profile == "auto" else ({}, {})
    ai_config = None
    if a.mode == "advanced_ai":
        from .ai import environment

        from .perceptual import identity

        ai_config = [
            identity(a.models),
            environment(),
            a.ai_device,
            sha(SKILL / "configs/professional.json"),
        ]
    settings = json.dumps(
        [
            tools,
            library,
            sha(Path(__file__).with_name("review.html")),
            ai_config,
            a.profile,
            a.samples,
            a.mode,
            a.checksum,
            (SKILL / "configs" / (a.mode + ".json")).read_text(),
            *[p.read_text() if p else None for p in (a.spec, a.patches)],
        ],
        sort_keys=True,
        default=str,
    )
    rows = []
    for index, path in enumerate(files, 1):
        row = {
            "clip": str(path.relative_to(a.video)),
            "status": "ERROR",
            "critical": 0,
            "warnings": 0,
            "median_luma": None,
            "chroma": None,
            "near_white": None,
            "near_black": None,
            "viewer": "",
            "cached": False,
            "error": "",
            "looks": "",
        }
        try:
            opts = Namespace(**vars(a))
            opts.video = path
            opts.review = True
            before = fingerprint(path)
            look = grade_settings(opts, grades.get(row["clip"])) if a.grades else None
            key = hashlib.sha256(
                json.dumps(
                    [settings, str(path.resolve()), before, sha(path), look],
                    default=str,
                    sort_keys=True,
                ).encode()
            ).hexdigest()
            folder = root / key
            if folder.exists():
                result = json.loads((folder / "quality_report.json").read_text())
                if not (folder / "review.html").is_file():
                    raise ValueError("Incomplete cached viewer")
                row["cached"] = True
            else:
                with TemporaryDirectory(dir=root) as work:
                    opts.out = Path(work) / "clip"
                    result = validate(opts, (tools, library))
                    if before != fingerprint(path):
                        raise ValueError("Source changed during validation")
                    opts.out.rename(folder)
            for k in ("median_luma", "chroma", "near_white", "near_black"):
                row[k] = result["candidate"]["color"].get("summary", {}).get(k)
            row.update(
                status=result["decision"]["status"],
                viewer=key + "/review.html",
                looks=", ".join(
                    f"{c.get('mode', 'candidate')} {c['status']}"
                    for c in result.get("artistic", {}).get("candidates", [])
                ),
                critical=sum(i["severity"] == "critical" for i in result["issues"]),
                warnings=sum(i["severity"] == "warning" for i in result["issues"]),
            )
        except Exception as exc:  # noqa: BLE001 - isolate clip failures, allow cancellation
            row["error"] = str(exc)
        rows.append(row)
        print(json.dumps(dict(index=index, total=len(files), **row)), flush=True)
    summary(root, rows)
    print(
        json.dumps(
            {
                "report": str(root / "batch_summary.html"),
                "seconds": round(perf_counter() - start, 3),
            }
        )
    )
    return int(any(r["status"] in ORDER[:2] for r in rows))

"""Native paired SDR measurements using FFmpeg and optional libvmaf."""

from contextlib import closing
import csv
import math
from pathlib import Path
import sqlite3
import subprocess
from xml.etree import ElementTree as ET

from metadata import command
from . import alignment

METRICS = ("PSNR", "SSIM", "MS-SSIM", "VMAF", "CAMBI")
FEATURES = {"MS-SSIM": "float_ms_ssim", "VMAF": "vmaf", "CAMBI": "cambi"}


def unavailable(reason):
    return dict(
        status="unavailable",
        reason=reason,
        metrics={name: dict(status="unavailable", reason=reason) for name in METRICS},
    )


def run_filters(work, inputs, model):
    args = ["ffmpeg", "-v", "error", "-nostdin", "-xerror"]
    for path in inputs:
        args += ["-noautorotate", *command("ffmpeg", path)[3:]]
    # After one-to-one alignment, use frame indices to prevent framesync repeats
    # caused by dissimilar container time bases. Original PTS go to the CSV.
    filters = ["psnr=stats_file=psnr.log:stats_version=2", "ssim=stats_file=ssim.log"]
    if model:
        filters.append(
            f"libvmaf=model=version={model}:feature=name=cambi|name=float_ms_ssim:log_fmt=xml:log_path=vmaf.xml:n_threads=2"
        )
    chains = []
    for i in range(2):
        labels = "".join(f"[f{i}_{j}]" for j in range(len(filters)))
        chains.append(f"[{i}:V:0]settb=1/1000,setpts=N,split={len(filters)}{labels}")
    for j, f in enumerate(filters):
        chains.append(f"[f0_{j}][f1_{j}]{f}:shortest=1:repeatlast=0")
    args += [
        "-filter_complex",
        ";".join(chains),
        "-fps_mode",
        "passthrough",
        "-f",
        "null",
        "-",
    ]
    with (work / "ffmpeg.log").open("w+b") as err:
        result = subprocess.run(args, cwd=work, stderr=err)
        err.seek(0)
        if result.returncode:
            raise ValueError(
                err.read(300).decode(errors="replace") or "Filter run failed"
            )


def basic(path, field):
    with path.open() as f:
        for line in f:
            if not line.startswith("n:"):
                continue
            parts = dict(token.split(":", 1) for token in line.split() if ":" in token)
            yield int(parts["n"]) - 1, float(parts[field])


def extra(path, info):
    parent = None
    for event, row in ET.iterparse(path, events=("start", "end")):
        if event == "start":
            if row.tag == "VMAF":
                info["libvmaf"] = row.attrib["version"]
            if row.tag == "frames":
                parent = row
        elif row.tag == "frame":
            yield (
                int(row.attrib["frameNum"]),
                [float(row.attrib[k]) for k in FEATURES.values()],
            )
            parent.remove(row)


def load(db, work, count, model, info):
    db.execute("DELETE FROM samples")
    scores = [basic(work / "psnr.log", "psnr_avg"), basic(work / "ssim.log", "All")]
    if model:
        scores.append(extra(work / "vmaf.xml", info))
    for i, signature in enumerate(alignment.rows(work / "candidate")):
        values = []
        for stream in scores:
            index, value = next(stream, (-1, None))
            if index != i:
                raise ValueError("Missing or misnumbered filter output")
            values.extend(value if isinstance(value, list) else [value])
        if any(
            not math.isfinite(v) and not (j == 0 and v == math.inf)
            for j, v in enumerate(values)
        ):
            raise ValueError("Invalid metric value")
        db.execute(
            "INSERT INTO samples VALUES(?,?,?,?,?,?,?)",
            (i, signature[0], *values, *([None] * (5 - len(values)))),
        )
    if (
        any(next(stream, None) is not None for stream in scores)
        or db.execute("SELECT count(*) FROM samples").fetchone()[0] != count
    ):
        raise ValueError("Filter output length mismatch")


def finite(x):
    return "inf" if x == math.inf else x


def summarize(db, name, count, limit, end):
    column = "m" + str(METRICS.index(name))

    def percentile(q):
        return finite(
            db.execute(
                f"SELECT {column} FROM samples ORDER BY {column} LIMIT 1 OFFSET ?",
                (max(0, math.ceil(count * q) - 1),),
            ).fetchone()[0]
        )

    if name == "PSNR":
        mse = (
            math.fsum(
                10 ** (-v / 10) for (v,) in db.execute(f"SELECT {column} FROM samples")
            )
            / count
        )
        pooled = -10 * math.log10(mse) if mse else math.inf
    else:
        pooled = db.execute(f"SELECT avg({column}) FROM samples").fetchone()[0]
    higher_bad = name == "CAMBI"
    intervals = []
    total = runs = 0
    active = None

    def retain(interval):
        intervals.append(interval)
        intervals.sort(key=lambda row: row["worst"], reverse=higher_bad)
        del intervals[50:]

    for t, v, stop in db.execute(
        f"SELECT t,{column},lead(t,1,?) OVER(ORDER BY n) FROM samples ORDER BY n",
        (end,),
    ):
        if not (v > limit if higher_bad else v < limit):
            if active is not None:
                retain(active)
                active = None
            continue
        total += 1
        if active is None:
            runs += 1
            active = dict(start=t, end=stop, worst=v)
        else:
            active.update(
                end=stop, worst=(max if higher_bad else min)(active["worst"], v)
            )
    if active is not None:
        retain(active)
    return dict(
        status="warning" if total else "pass",
        frames=count,
        pooled=finite(pooled),
        p05=percentile(0.05),
        p95=percentile(0.95),
        threshold=limit,
        flagged_frames=total,
        intervals=intervals,
        omitted_intervals=runs - len(intervals),
        confidence="medium",
        unit="dB" if name == "PSNR" else "score",
        higher_is_better=not higher_bad,
    )


def measure(work, folder, current, base, thresholds):
    reason = alignment.compatible(current, base)
    if reason:
        return unavailable(reason)
    m = current["metadata"]
    count = m["frame_count"]
    check = alignment.confirm(work / "candidate", work / "reference", count, m["fps"])
    if check["status"] != "passed":
        return dict(unavailable(check["reason"]), alignment=check)
    model = "vmaf_4k_v0.6.1" if max(m["width"], m["height"]) >= 3840 else "vmaf_v0.6.1"
    info = dict(
        alignment=check,
        model=None,
        scope="Native SDR export vs confirmed same-grade master",
    )
    paths = [Path(r["path"]) for r in (current, base)]
    with closing(sqlite3.connect(work / "scores.db")) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute(
            "CREATE TABLE samples(n INTEGER PRIMARY KEY,t REAL,m0 REAL,m1 REAL,m2 REAL,m3 REAL,m4 REAL)"
        )
        for selected in (model, None):
            try:
                run_filters(work, paths, selected)
                load(db, work, count, selected, info)
                info["model"] = selected
                break
            except (KeyError, ValueError, ET.ParseError, OSError) as exc:
                if not selected:
                    return dict(unavailable(str(exc)), alignment=check)
                info["feature_error"] = str(exc)
        metrics = {}
        for name in METRICS:
            if not info["model"] and name in FEATURES:
                metrics[name] = dict(status="unavailable", reason=info["feature_error"])
            else:
                metrics[name] = summarize(
                    db, name, count, thresholds[name], m["duration"]
                )
        with (folder / "encoding_frames.csv").open("w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["frame", "seconds", *METRICS])
            writer.writerows(db.execute("SELECT * FROM samples ORDER BY n"))
    return dict(
        info, status="measured" if info["model"] else "partial", metrics=metrics
    )

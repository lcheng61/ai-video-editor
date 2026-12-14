"""Offline report assets. Keep native extraction separate from display samples."""

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from metadata import command
from quality import frame

from color_engine import review
from color_engine.core import WEIGHTS, Table

from . import artistic


def scopes(rgb):
    """Four log-density displays in normalized display code."""
    rgb = np.clip(rgb, 0, 1)
    r, g, b = rgb.transpose(2, 0, 1)
    y = rgb @ WEIGHTS
    x = np.broadcast_to(np.linspace(0, 1, y.shape[1]), y.shape)

    def density(a, b):
        hist = np.histogram2d(
            1 - b.ravel(), a.ravel(), bins=(180, 320), range=((0, 1), (0, 1))
        )[0]
        hist = np.log1p(hist)
        return np.uint8(255 * hist / max(1, hist.max()))

    wave = density(x, y)
    parade = np.hstack(
        [
            cv2.resize(density(x, c), (w, 180))
            for c, w in zip((r, g, b), (106, 107, 107))
        ]
    )
    vector = density(0.5 + (b - y) / 1.8556, 0.5 + (r - y) / 1.5748)
    hist = np.zeros_like(wave)
    counts = np.log1p(np.histogram(y, 320, (0, 1))[0])
    for i, v in enumerate(counts):
        hist[180 - round(179 * v / max(1, counts.max())) :, i] = 255
    return np.block([[wave, parade], [vector, hist]])


def write(path, image):
    if not cv2.imwrite(str(path), image):
        raise ValueError("Cannot write review image")


def assets(folder, record, items, issues, data):
    path = Path(record["path"])
    if record["decode"]["status"] == "fail":
        return
    color = record["color"]
    conversion = color.get("conversion")
    transform = None
    if conversion:
        item = next(m for m in items.values() if m["id"] == conversion)
        transform = Table(item["path"], expected=conversion).require_unit()
    times = list(
        dict.fromkeys(float(i["start"]) for i in issues if i.get("start") is not None)
    )[:9]
    if not times:
        times = [data["samples"][0][0] if data["samples"] else 0.0]
    tiles = []
    for t in times:
        try:
            im = frame(path, t)
            if transform:
                im = transform(im)
            if color["status"] == "measured":
                write(folder / f"scope-{len(tiles)}.png", scopes(im))
            thumb = np.uint8(np.clip(im[:, :, ::-1], 0, 1) * 255)
            scale = min(320 / thumb.shape[1], 180 / thumb.shape[0])
            small = cv2.resize(thumb, None, fx=scale, fy=scale)
            tile = np.zeros((208, 320, 3), np.uint8)
            tile[: small.shape[0], : small.shape[1]] = small
            cv2.putText(
                tile,
                f"{t:.3f} s",
                (8, 199),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (235, 235, 235),
                1,
                cv2.LINE_AA,
            )
            tiles.append(tile)
            data["times"].append(t)
        except ValueError as exc:
            data["notes"].append(str(exc))
    if tiles:
        cols = min(3, len(tiles))
        tiles.extend([np.zeros_like(tiles[0])] * (-len(tiles) % cols))
        write(
            folder / "contact.jpg",
            np.vstack(
                [np.hstack(tiles[i : i + cols]) for i in range(0, len(tiles), cols)]
            ),
        )
    args = command("ffmpeg", path, False)
    args[-2:-2] = ["-ss", str(times[0])]
    dest = folder / "native.png"
    result = subprocess.run(
        args
        + [
            "-nostdin",
            "-map",
            "0:V:0",
            "-frames:v",
            "1",
            "-pix_fmt",
            "rgb48be",
            str(dest),
        ],
        check=False,
        capture_output=True,
    )
    if result.returncode == 0 and dest.is_file():
        data["native"] = times[0]
    else:
        data["notes"].append("Native frame unavailable")


def build(folder, r, items):
    rec = r["candidate"]
    issues = sorted(
        r["issues"],
        key=lambda i: (
            {"critical": 0, "warning": 1}.get(i["severity"], 2),
            i.get("start") or 0,
        ),
    )
    color = rec["color"]
    data = {
        "status": r["decision"]["status"],
        "reason": r["decision"]["reason"],
        "issues": issues,
        "clips": [Path(x["path"]).as_uri() for x in (r["reference"], rec) if x],
        "name": Path(rec["path"]).name,
        "samples": [
            [s["seconds"], s["percentiles"]["50"], s["chroma"]]
            for s in color.get("frames", [])
        ],
        "cuts": rec.get("temporal", {}).get("cuts", []),
        "duration": rec["metadata"].get("duration"),
        "times": [],
        "notes": [],
        "looks": [],
        "display": color["status"] == "measured",
        "models": r.get("ai", {}).get("candidate_models"),
        "ai": r.get("ai", {}).get("candidate"),
    }
    try:
        assets(folder, rec, items, issues, data)
        art = r.get("artistic", {})
        if art.get("status") == "measured" and data["times"]:
            pipe = artistic.get_pipeline(
                artistic.metadata(Path(art["original"])), rec, items
            )
            variants = [("Original look", lambda x: pipe.evaluate(x, artistic.ZERO))]
            for row in art["candidates"]:
                if "signature" in row:
                    variants.append(
                        (row["mode"], Table(row["path"], expected=row["sha256"]))
                    )
                    data["looks"].append(
                        {
                            k: row[k]
                            for k in ("path", "mode", "status", "sha256", "signature")
                        }
                    )
            panels = folder / "looks"
            panels.mkdir()
            review.compare(
                Path(rec["path"]), panels, data["times"][0], pipe.technical, variants
            )
            data["panels"] = True
    except (
        cv2.error,
        OSError,
        ValueError,
        RuntimeError,
        StopIteration,
        subprocess.SubprocessError,
    ) as exc:
        data["notes"].append(f"Limited preview availability. {exc}")
    template = Path(__file__).with_name("review.html").read_text()
    payload = json.dumps(data, allow_nan=False, default=lambda x: x.tolist()).replace(
        "<", "\\u003c"
    )
    (folder / "review.html").write_text(template.replace("/*REPORT*/", payload))

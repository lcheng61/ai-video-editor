"""Local comparison sheets and compatibility-constrained ranking."""

from html import escape

import cv2
import numpy as np
from quality import frame

from .core import WEIGHTS, chroma, dump, stats
from .optimizer import ZERO, Pipeline, allowed


def rank(items, technical, base, pixels, tags):
    unique = {}
    for m in items.values():
        if allowed(m, base):
            key = (m["author"], m["name"]) if m["author"] == "Codebater" else m["id"]
            if key not in unique or m["size"] > unique[key]["size"]:
                unique[key] = m
    ref = technical(pixels)
    mid = np.median(ref @ WEIGHTS)
    results = []
    for meta in unique.values():
        try:
            y = Pipeline(technical, meta).evaluate(pixels, ZERO)
        except (OSError, ValueError, RuntimeError):
            continue
        clip = float((np.abs(y - 0.5) > 0.499).mean())
        shift = float(np.median(y @ WEIGHTS) - mid)
        chroma_shift = float(chroma(y).mean() - chroma(ref).mean())
        drift = float(np.std((y @ WEIGHTS - ref @ WEIGHTS).mean(axis=1)))
        labels = " ".join([meta["name"], *meta["tags"]]).lower()
        matched = [k for k in tags if k.lower() in labels]
        loss = (
            2 * clip
            + abs(shift) * (2 if mid < 0.23 else 1)
            + drift
            + abs(chroma_shift) * 0.25
        )
        score = 100 * np.exp(-loss) + min(len(matched), 2) * 5
        results.append(
            dict(
                name=meta["name"],
                id=meta["id"],
                file=meta["path"],
                score=round(float(score), 3),
                clipping=clip,
                midpoint_shift=shift,
                chroma_change=chroma_shift,
                drift=drift,
                matched_tags=matched,
            )
        )
    return sorted(results, key=lambda r: (-r["score"], r["name"]))


def compare(path, folder, second, technical, variants):
    raw = frame(path, second)
    tiles = [("Original", raw), ("Technical reference", technical(raw))]
    tiles.extend((label, fn(raw)) for label, fn in variants)
    records = []
    figures = []
    for i, (title, pixels) in enumerate(tiles):
        name = f"panel-{i}.png"
        encoded = np.rint(np.clip(pixels[..., ::-1], 0, 1) * 65535).astype(np.uint16)
        if not cv2.imwrite(str(folder / name), encoded):
            raise ValueError("Cannot save local comparison")
        measures = stats(pixels)
        records.append(dict(title=title, image=name, **measures))
        figures.append(
            f'<figure><figcaption>{escape(title)}</figcaption><img src="{name}" alt="{escape(title)}">'
            f"<small>Median luma {measures['p01_p50_p99'][1]:.1%} · Out of gamut {measures['out_of_gamut']:.2%}</small></figure>"
        )
    dump(folder / "comparison.json", dict(second=second, panels=records))
    page = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'">
<title>Color review</title><style>
body{background:#111619;color:#edf1eb;font:16px system-ui;margin:3vw}main{display:flex;gap:12px;overflow:auto}
figure{margin:0;flex:1 0 max(300px,22vw)}img{width:100%;display:block;margin:14px 0}
small,p{color:#adc6bc}figcaption{font-weight:600}input:checked~main figure{flex-basis:48%}
</style>"""
    page += f"<h1>{escape(path.name)}</h1><p>{second:.2f}s · Same source frame · Display previews only</p>"
    page += (
        "<input type=checkbox id=large> <label for=large>Enlarge panels</label><main>"
        + "".join(figures)
        + "</main>"
    )
    (folder / "review.html").write_text(page + "</html>")

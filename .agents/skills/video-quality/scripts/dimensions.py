"""Local technical screening. Scores are heuristic review priorities."""
import cv2
import numpy as np
from analyze import measure as track

WEIGHTS = {"exposure": 25, "detail": 20, "stability": 15, "focus": 10,
           "flicker": 10, "noise": 10, "balance": 10}
ADVICE = {
    "dark": "Check shadows and intentional fades",
    "bright": "Review highlights on scopes",
    "low_detail": "Check focus at full size and consider flat subjects",
    "focus_change": "Review focus transitions and changes of subject",
    "shake": "Check camera jitter versus subject movement",
    "flicker": "Look for pulsing light or exposure changes",
    "noise": "Inspect smooth areas at original resolution for grain or compression",
    "color_cast": "Check a known neutral reference before adjusting white balance",
    "edge_activity": "Review the frame edges for distractions or cropped subjects",
}


def spatial(image, gray):
    # Approximate grain in locally smooth midtones. Edges and texture can bias it.
    smooth = cv2.GaussianBlur(gray, (5, 5), 1)
    spread = cv2.morphologyEx(smooth, cv2.MORPH_GRADIENT, np.ones((5, 5), np.uint8))
    flat = (spread < 10) & (gray > 15) & (gray < 240)
    noise = float(np.median(np.abs(gray[flat] - smooth[flat]))) if flat.mean() >= .03 else None

    mid = (gray > 51) & (gray < 204) & (np.ptp(image, axis=2) < .12)
    rgb = np.median(image[mid], axis=0) if mid.mean() >= .03 else None
    cast = float(np.ptp(rgb)) if rgb is not None else None

    edges = cv2.Canny(smooth.astype(np.uint8), 40, 100)
    h, w = edges.shape
    moments = cv2.moments(edges, binaryImage=True)
    framing = None
    if moments["m00"] >= .002 * edges.size:
        total = moments["m00"]
        center = [round(moments["m10"]/total/w, 3), round(moments["m01"]/total/h, 3)]
        border = 1 - cv2.countNonZero(edges[h//10:h-h//10, w//10:w-w//10])/total
        framing = dict(edge_center=center, border_edge_fraction=round(border, 4))
    return dict(noise_residual=noise, neutral_spread=cast,
                neutral_rgb=[round(float(c), 4) for c in rgb] if rgb is not None else None,
                neutral_fraction=float(mid.mean()), framing=framing)


def temporal(grays):
    # Reuse the scene analyzer's phase correlation. Never compare separate seeks.
    height, width = grays[0].shape
    values = np.zeros(6)
    prev = motion = None
    changes, focus = [], []
    window = cv2.createHanningWindow((width, height), cv2.CV_32F)
    for gray in grays:
        motion = track(gray, prev, motion, values, window)
        tiles = cv2.resize(gray, (6, 6), interpolation=cv2.INTER_AREA)
        detail = float(cv2.Laplacian(gray, cv2.CV_32F).var())
        if prev is not None:
            delta = tiles - prev_tiles
            shift = float(np.median(delta))
            coherent = (np.mean(delta * np.sign(shift) >= abs(shift)*.5) >= .75)
            changes.append(shift if coherent else 0.)
            # Suppress focus warnings across hard cuts and featureless frames.
            if motion is not None and max(detail, last_detail) > 20 and abs(shift) < 10:
                focus.append(1-min(detail, last_detail)/max(detail, last_detail))
        prev, prev_tiles, last_detail = gray, tiles, detail
    pulses = [min(abs(a), abs(b)) for a, b in zip(changes, changes[1:]) if a*b < 0]
    return dict(frames=len(grays), tracked_pairs=int(values[5]),
                jitter_px=float(values[4]/values[5]) if values[5] >= 2 else None,
                detail_drop=max(focus) if len(focus) >= 2 else None,
                flicker_levels=sorted(pulses)[-2] if len(pulses) >= 2 else
                (0. if len(changes) >= 4 else None))


def rating(value, good, bad):
    if value is None:
        return None
    return round(100*min(1., max(0., (bad-value)/(bad-good))), 1)


def score_row(row):
    y = row["median_luma"]
    dark, bright = row["near_black_fraction"], row["near_white_fraction"]
    scores = dict(
        exposure=min(rating(dark, 0, .25), rating(bright, 0, .10),
                     rating(y, .25, .02), rating(y, .75, .98)),
        detail=rating(row["sharpness_proxy"], .012, .0001),
        stability=rating(row["jitter_px"], .25, 8),
        focus=rating(row["detail_drop"], .15, .9),
        flicker=rating(row["flicker_levels"], 2, 25),
        noise=rating(row["noise_residual"], .5, 6),
        balance=rating(row["neutral_spread"], .015, .10))
    flags = []
    if dark >= .2 or y < .1:
        flags.append("dark")
    if bright >= .05 or y > .9:
        flags.append("bright")
    if row["sharpness_proxy"] < .0003:
        flags.append("low_detail")
    for name, flag in [("stability", "shake"), ("focus", "focus_change"),
                       ("flicker", "flicker"), ("noise", "noise"), ("balance", "color_cast")]:
        if scores[name] is not None and scores[name] < 40:
            flags.append(flag)
    if row["framing"] and row["framing"]["border_edge_fraction"] > .7:
        flags.append("edge_activity")
    available = [k for k in scores if scores[k] is not None]
    score = sum(scores[k]*WEIGHTS[k] for k in available)/sum(WEIGHTS[k] for k in available)
    if max(dark, bright) >= .98:
        score = 0.
    row.update(scores=scores, score=round(score, 1), flags=flags)


def summarize(rows):
    for row in rows:
        score_row(row)
    dimensions = {}
    for key, weight in WEIGHTS.items():
        values = [r["scores"][key] for r in rows if r["scores"][key] is not None]
        dimensions[key] = dict(score=round(sum(values)/len(values), 1) if values else None,
                               measured=len(values), weight=weight)
    return dict(dimensions=dimensions, score=round(sum(r["score"] for r in rows)/len(rows), 1),
                flagged=sum(bool(r["flags"]) for r in rows),
                frames_sampled=sum(r["frames"] for r in rows),
                legacy_clean_pct=round(100*sum(
                    not {"dark", "bright", "low_detail"}.intersection(r["flags"])
                    for r in rows)/len(rows)),
                clean_sample_pct=round(100*sum(not r["flags"] for r in rows)/len(rows)),
                review=[dict(time=round(r["time"], 3), flags=r["flags"], score=r["score"])
                        for r in rows if r["flags"]])

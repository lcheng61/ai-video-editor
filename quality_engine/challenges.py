"""Known-answer display RGB fixtures. Ground truth never enters candidate selection."""

import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from color_engine.core import grid, identity, save_cube, sha
from color_engine.optimizer import grid_processor, optimize
from color_engine.pipeline import Pipeline
from color_engine.profiler import distribution

from . import SKILL, acceptance, color, spatial, temporal

SEED = 409


def select(samples, candidates):
    decisions = {}
    for label, fn in candidates.items():
        result = acceptance.evaluate(samples, identity, identity, fn)
        decisions[label] = {k: v for k, v in result.items() if k != "frames"}
    passing = {
        k: v["gain"]
        for k, v in decisions.items()
        if v["status"] in ("ACCEPT", "ACCEPT_WITH_WARNINGS")
    }
    winners = [k for k, v in passing.items() if v == max(passing.values())]
    return (winners[0] if len(winners) == 1 else None), decisions


def recovery(pipe):
    # Separate random textures for training, optimizer holdout and independent selection.
    rng = np.random.default_rng(SEED)
    texture = rng.uniform(-0.09, 0.09, (9, 256, 1)).repeat(3, axis=-1)
    results = []
    for kind, mid, axis in [
        ("dark", 0.32, np.full(3, -1.0)),
        ("bright", 0.68, np.ones(3)),
        ("tint", 0.50, np.array([1.0, 0.0, -1.0])),
    ]:
        for strength in (0.015, 0.03, 0.045):
            clean = mid + texture
            delta = axis * strength
            damaged = clean + delta
            samples = list(enumerate(damaged[6:]))
            # Random opaque IDs prevent insertion order or method names from identifying the answer.
            names = list(rng.permutation(["inverse", "unchanged", "wrong"]))
            transforms = {
                "inverse": lambda x, delta=delta: x - delta,
                "unchanged": identity,
                "wrong": lambda x, delta=delta: x + delta,
            }
            candidates = {k: transforms[name] for k, name in zip("ABC", names)}
            winner, votes = select(samples, candidates)
            reverse, _ = select(samples, dict(reversed(candidates.items())))
            answer = dict(zip("ABC", names))

            def error(fn, damaged=damaged, clean=clean):
                value = float(np.mean(np.abs(fn(damaged[6:]) - clean[6:])))
                if not np.isfinite(value):
                    raise ValueError("Invalid recovery measurement")
                return value

            errors = {k: error(fn) for k, fn in transforms.items()}
            if (
                errors["inverse"] > 1e-12
                or not errors["inverse"] < errors["unchanged"] < errors["wrong"]
            ):
                raise ValueError("Invalid reversible challenge")
            baked, decision = optimize(
                pipe, damaged[:3], damaged[3:6], "balanced", {}, 17
            )
            fn = grid_processor(baked)
            optimized = error(fn)
            _, check = select(samples, {"optimized": fn})
            results.append(
                {
                    "kind": kind,
                    "strength": strength,
                    "labels": answer,
                    "votes": votes,
                    "winner": answer.get(winner, "abstain"),
                    "stable": winner == reverse,
                    "mae": errors,
                    "optimizer": {
                        "mae": optimized,
                        "improved": optimized < errors["unchanged"] - 1e-6,
                        "generated": decision["accepted"],
                        "reason": decision["reason"],
                        "validation": check["optimized"],
                    },
                }
            )
    return results


def defects(cfg):
    rng = np.random.default_rng(SEED)
    texture = rng.uniform(60, 170, (90, 160, 1)).repeat(3, axis=2)
    pan = [np.roll(texture, i, axis=1) for i in range(14)]
    trials = []

    def event(name, images, expected=None, strength=None, interval=None):
        stream = ((i / 10, x.astype(np.float32)) for i, x in enumerate(images))
        events = temporal.inspect(stream, cfg)["events"]
        hits = [e for e in events if e["metric"] == expected]

        def overlap(e):
            a, b = interval
            return max(0, min(b, e["end"]) - max(a, e["start"])) / (
                max(b, e["end"]) - min(a, e["start"])
            )

        iou = max(map(overlap, hits), default=0) if interval else None
        trials.append(
            {
                "kind": name,
                "strength": strength,
                "expected": expected,
                "events": events,
                "interval": interval,
                "iou": iou,
                "passed": (iou >= 0.5 if interval else bool(hits))
                if expected
                else not events,
            }
        )

    for name, x in {
        "static": texture,
        "night": texture * 0.1,
        "warm": texture + [40, 10, -30],
        "vintage": texture * 0.75 + 35,
        "soft": cv2.GaussianBlur(texture, (0, 0), 2),
        "grain": texture + rng.normal(0, 4, texture.shape),
        "neon": texture * [1.4, 0.3, 1.35],
    }.items():
        event(name, [x] * 12)
    event("pan", pan)
    event("fade", [texture * v for v in np.linspace(1, 0, 24)])
    event("cut", [texture] * 6 + [texture[::-1]] * 6)
    ramp = np.tile(np.linspace(0, 1, 256), (128, 1))[..., None].repeat(3, axis=-1)
    gray = np.full_like(ramp, 0.5)
    noise = rng.normal(size=ramp.shape[:2])[..., None]
    blocks = cv2.resize(
        rng.uniform(-0.1, 0.1, (16, 32)), (256, 128), interpolation=cv2.INTER_NEAREST
    )
    for level in (1, 2, 3):
        event(
            "flicker",
            [texture + 10 * level * (i % 2) for i in range(10)],
            "flicker",
            level,
        )
        event(
            "tint_pulse",
            [texture + np.array([10, 0, -10]) * level * (i % 2) for i in range(10)],
            "color_pulse",
            level,
        )
        count = level * 3
        event(
            "hold",
            pan[:5] + [pan[4]] * count + pan[5:],
            "freeze",
            level,
            [0.4, 0.5 + count / 10],
        )
        event(
            "blackout",
            pan[:5] + [texture * 0] * count + pan[5:],
            "black_interval",
            level,
            [0.5, 0.5 + count / 10],
        )

        def signal(name, observed, threshold, greater=True, level=level):
            trials.append(
                {
                    "kind": name,
                    "strength": level,
                    "expected": name,
                    "value": None if observed is None else float(observed),
                    "threshold": threshold,
                    "passed": observed is not None
                    and bool(observed > threshold if greater else observed < threshold),
                }
            )

        native = cfg["native_thresholds"]
        signal(
            "noise",
            spatial.measure(gray + noise * 0.02 * level)["noise"],
            native["noise"],
        )
        signal(
            "blocking",
            spatial.measure(gray + blocks[..., None] * level)["blocking"],
            native["blocking"],
        )
        saturated = np.clip(gray + ramp * [0.4, 0, -0.4] * level, 0, 1)
        signal(
            "saturation", color.measure(saturated)["high_chroma"], cfg["high_chroma"]
        )
        step = 2 ** (level + 1)
        signal(
            "banding",
            spatial.measure(np.floor(ramp * 255 / step) * step / 255)["banding"],
            native["banding"],
        )
        blur = cv2.GaussianBlur(texture / 255, (0, 0), level)
        signal("blur", spatial.measure(blur)["sharpness"], native["sharpness"], False)
        for name, x, threshold in [
            ("highlights", ramp + 0.12 * level, cfg["near_white"]),
            ("shadows", ramp - 0.12 * level, cfg["near_black"]),
        ]:
            key = "near_white" if name == "highlights" else "near_black"
            signal(name, distribution(np.clip(x, 0, 1).reshape(-1, 3))[key], threshold)
    return trials


def challenge():
    cfg = json.loads((SKILL / "configs/professional.json").read_text())
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "identity.cube"
        save_cube(path, grid(17), "Identity control")
        pipe = Pipeline(identity, {"path": path, "id": sha(path), "role": "creative"})
        cases = recovery(pipe)
    trials = defects(cfg)
    positives = [r for r in trials if r["expected"]]
    summary = {
        "recovery_trials": len(cases),
        "choices": dict(Counter(r["winner"] for r in cases)),
        "order_changes": sum(not r["stable"] for r in cases),
        "always_original_wins": sum(
            r["mae"]["unchanged"] == min(r["mae"].values()) for r in cases
        ),
        "optimizer_improved": sum(r["optimizer"]["improved"] for r in cases),
        "optimizer_approved": sum(
            r["optimizer"]["validation"]["status"].startswith("ACCEPT") for r in cases
        ),
        "unavailable": sum("value" in r and r["value"] is None for r in positives),
        "defect_trials": len(positives),
        "detected": sum(r["passed"] for r in positives),
        "controls": len(trials) - len(positives),
        "false_alarms": sum(not r["passed"] and not r["expected"] for r in trials),
    }
    return {"seed": SEED, "summary": summary, "recovery": cases, "signals": trials}

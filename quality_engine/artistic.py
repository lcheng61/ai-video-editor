"""Independent artistic inspection. Never consume optimizer scores or verdicts."""

import json

import numpy as np
from catalog import PACK, compatible
from local_cache import fingerprint
from quality import frame

from color_engine.core import REC, Table, WEIGHTS, grid, stats, identity
from color_engine.fingerprint import patch_stats
from color_engine.pipeline import LIMITS, ZERO, Pipeline
from color_engine.registry import metadata
from . import SKILL, style


def require(condition, message):
    if not condition:
        raise ValueError(message)


def get_pipeline(look, record, items):
    color = record["color"]
    require(
        color["status"] == "measured", color.get("reason", "Missing display conversion")
    )
    require(
        look["category"] not in ("unknown", "adapted")
        and look["role"] in ("combined", "creative"),
        "Require a verified original creative or combined LUT",
    )
    base = None
    technical = identity
    if color["conversion"]:
        base = next((m for m in items.values() if m["id"] == color["conversion"]), None)
        require(
            base and base["role"] == "technical" and base["input"] == color["input"],
            "No matching technical baseline",
        )
        technical = Table(base["path"], expected=base["id"]).require_unit()
    if look["role"] == "combined":
        model = record["metadata"].get("dji", {}).get("CameraModel") or (
            base or {}
        ).get("model")
        require(
            base and compatible(look, model, base["input"]),
            "Combined look requires matching model, Log mode and technical baseline",
        )
        if look["source"] == PACK:
            require(
                base.get("source_url")
                and record["metadata"].get("color_range") in ("pc", "full"),
                "Codebater requires full-range D-Log 2 and standard DJI conversion",
            )
    else:
        require(look["input"] == REC, "Creative LUT must operate on display RGB")
    return Pipeline(technical, look)


def recipe(path, source, record, pipe, baked):
    data = json.loads(path.read_text())
    require(data.get("pipeline_version", 1) == 1, "Unsupported grade recipe version")
    require(data["source"] == source.name, "Grade belongs to another source")
    if "source_identity" in data:
        require(
            data["source_identity"] == fingerprint(source),
            "Source file identity changed",
        )
    require(
        data["sha256"] == baked.digest and data["grid"] == len(baked.cube),
        "Baked LUT checksum or size mismatch",
    )
    require(
        data["look"]["id"] == pipe.look.digest
        and data["look"]["role"] == pipe.meta["role"],
        "Original LUT mismatch",
    )
    require(
        data["input"] == record["color"]["input"]
        and data["output"] == "BT.709 display gamma 2.4",
        "Grade color domain mismatch",
    )
    require(
        (data["camera"] or {}).get("id") == record["color"]["conversion"],
        "Camera baseline mismatch",
    )
    settings = data["decision"]["parameters"]
    require(set(settings) == set(LIMITS), "Incomplete grade parameters")
    for key, (lo, hi) in LIMITS.items():
        require(
            type(settings[key]) in (float, int) and lo <= settings[key] <= hi,
            "Invalid " + key,
        )
    p = np.array([settings[k] for k in LIMITS], dtype=float)
    # Confirm every stored node, not just a few probe values or a sidecar hash.
    require(len(baked.cube) in (17, 33, 65), "Unsupported grade grid")
    values = pipe.evaluate(grid(len(baked.cube)), p)
    residual = float(np.max(np.abs(values - baked.cube)))
    require(residual < 2e-6, "Applied parameters do not reproduce the exported LUT")
    return data, p, residual


def sample_times(m, used, n):
    fps = m.get("fps")
    duration = m.get("duration")
    if not fps or not duration:
        return []
    last = max(0.0, duration - 1 / fps)
    # Never use ALCE training or optimizer validation timestamps.
    possible = np.linspace(0, last, min(4096, max(1, int(round(fps * duration)))))
    for t in used:
        require(np.isfinite(t) and 0 <= t <= duration, "Invalid optimizer sample time")
        possible = possible[np.abs(possible - t) > 1.5 / fps]
    count = min(n, len(possible))
    return [
        float(possible[int((i + 0.5) * len(possible) / count)]) for i in range(count)
    ]


def sampled_pixels(source, times):
    # At most 100 x 2048 RGB triples in memory, discarded after the report.
    for t in times:
        raw = frame(source, t).reshape(-1, 3)
        indices = np.random.default_rng(409).choice(
            len(raw), min(2048, len(raw)), replace=False
        )
        yield t, raw[indices]


def footage(record, pipe, row, pixels):
    baked = Table(row["path"], expected=row["sha256"]).require_unit()
    p = np.array([row["parameters"][key] for key in LIMITS], dtype=float)
    rows = []
    for t, raw in pixels:
        base = pipe.technical(raw)
        a = pipe.from_base(raw, base, ZERO)
        b = baked(raw)
        replay = pipe.from_base(raw, base, p)
        rows.append(
            dict(
                seconds=t,
                technical=stats(base),
                original=stats(a),
                candidate=stats(b),
                median_luma_shift=np.median(b @ WEIGHTS) - np.median(a @ WEIGHTS),
                bake_error_p99=np.percentile(np.abs(b - replay), 99),
            )
        )
    return dict(
        frames=rows,
        excluded_times=row["excluded_times"],
        coverage="distinct CFR times"
        if record["metadata"].get("timing") == "constant"
        else "distinct requested times only",
        status="measured" if len(rows) >= 3 else "insufficient",
    )


def evaluate_one(source, record, pipe, path, limits):
    baked = Table(path).require_unit()
    # A bare cube has no unique decomposition into technical and creative work.
    manifest = path.with_name("adaptation.json")
    if not manifest.is_file():
        meta = metadata(path)
        require(
            meta["category"] != "unknown" and meta["input"] == record["color"]["input"],
            "Missing recipe or unknown candidate input",
        )
        if record["color"]["input"] != REC:
            require(
                meta["role"] == "combined"
                and compatible(
                    meta,
                    pipe.meta["model"]
                    or record["metadata"].get("dji", {}).get("CameraModel"),
                    record["color"]["input"],
                ),
                "Unverified combined LUT",
            )
        else:
            require(meta["role"] == "creative", "Require a display-referred look")
        raw, _ = style.probes(pipe.technical if record["color"]["conversion"] else None)
        return dict(
            status="inconclusive",
            reason="No adaptation.json. Cannot isolate technical corrections.",
            sha256=baked.digest,
            full_rgb_p99=np.percentile(
                np.abs(pipe.evaluate(raw, ZERO) - baked(raw)), 99
            ),
        )
    data, p, error = recipe(manifest, source, record, pipe, baked)
    # Isolated style receives display probes directly for creative-only LUTs.
    # Combined looks consume raw probes on both branches, including the baseline.
    x, distances = style.probes(pipe.technical if pipe.combined else None)
    baseline = pipe.technical(x) if pipe.combined else x
    original = pipe.from_base(x, baseline, ZERO)
    isolated = pipe.from_base(x, baseline, p, omit_correction=True)
    measurements = style.compare(baseline, original, isolated, distances, limits)
    raw = (
        style.probes(pipe.technical)[0]
        if record["color"]["conversion"] and not pipe.combined
        else x
    )
    full = pipe.evaluate(raw, p)
    without = pipe.evaluate(raw, p, omit_correction=True)
    exported = baked(raw)
    used = data["frames"]["training"] + data["frames"]["held_out"]
    for group in ("profiling", "validation", "final_test"):
        used = used + data["frames"].get(group, [])
    require(
        isinstance(used, list)
        and 0 < len(used) <= 200
        and all(
            type(t) in (float, int)
            and np.isfinite(t)
            and 0 <= t <= (record["metadata"].get("duration") or 0)
            for t in used
        ),
        "Invalid optimizer sample manifest",
    )
    bake_de00 = np.percentile(patch_stats(full, exported)["deltaE00"], 95)
    status = measurements["status"]
    reason = {
        "deviated": "Isolated creative change exceeds independent limits.",
        "preserved": "Isolated look falls within measured tolerances.",
        "inconclusive": "Unreliable baseline patch mapping.",
    }[status]
    if bake_de00 > 2 and status == "preserved":
        status, reason = (
            "inconclusive",
            "Baked output differs materially from reconstructed pipeline.",
        )
    return dict(
        status=status,
        reason=reason,
        sha256=baked.digest,
        grid=len(baked.cube),
        source_check="local file identity"
        if "source_identity" in data
        else "legacy filename only",
        recipe=str(manifest),
        parameters=data["decision"]["parameters"],
        unchanged=not bool(p.any()),
        node_max_error=error,
        bake_de00_p95=bake_de00,
        signature=measurements,
        excluded_times=used,
        mode=data["decision"].get("mode", "unspecified"),
        technical_rgb_p99=np.percentile(np.abs(full - without), 99),
        full_rgb_p99=np.percentile(np.abs(exported - pipe.evaluate(raw, ZERO)), 99),
        bake_rgb_p99=np.percentile(np.abs(exported - full), 99),
    )


def evaluate(args, record, items):
    limits = json.loads((SKILL / "configs/artistic.json").read_text())
    results = []
    look = None
    try:
        look = metadata(args.original_lut)
        pipe = get_pipeline(look, record, items)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as e:
        return dict(
            status="unavailable",
            reason=str(e),
            original=str(args.original_lut),
            candidates=[
                dict(path=str(p), status="unavailable", reason=str(e))
                for p in args.adaptive_lut
            ],
        )
    for path in args.adaptive_lut:
        try:
            row = evaluate_one(
                args.video.resolve(),
                record,
                pipe,
                path.resolve(),
                limits,
            )
        except (
            OverflowError,
            ValueError,
            OSError,
            KeyError,
            TypeError,
            RuntimeError,
            AttributeError,
            IndexError,
        ) as e:
            row = dict(status="unavailable", reason=str(e))
        results.append(dict(path=str(path), **row))
    # Each candidate sees the same pixels, outside every verified recipe's sample set.
    used = sorted({t for row in results for t in row.get("excluded_times", [])})
    n = args.samples or (4 if args.mode == "quick" else 12)
    times = sample_times(record["metadata"], used, n) if used else []
    pixels = []
    sampling_error = None
    try:
        pixels = list(sampled_pixels(args.video.resolve(), times))
    except (OSError, ValueError) as exc:
        sampling_error = str(exc)
    for row in results:
        if "signature" not in row:
            continue
        try:
            row["footage"] = footage(record, pipe, row, pixels)
        except (OSError, ValueError, RuntimeError) as exc:
            row["footage"] = dict(status="unavailable", frames=[], coverage=str(exc))
        if row["footage"]["status"] != "measured" and row["status"] == "preserved":
            row.update(
                status="inconclusive",
                reason=sampling_error or "Insufficient independent footage samples.",
            )
    return dict(
        shared_exclusions=used,
        status="measured"
        if any("signature" in row for row in results)
        else "unavailable",
        source=str(args.video),
        original_notes=look["notes"],
        original=str(args.original_lut),
        original_sha256=look["id"],
        role=look["role"],
        technical_sha256=record["color"]["conversion"],
        input=record["color"]["input"],
        output="BT.709 display gamma 2.4",
        candidates=results,
        limits=limits,
        scope="Mathematical signature only. No approval of technical improvement or subjective intent.",
    )

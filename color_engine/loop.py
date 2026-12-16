"""Opt-in bounded orchestration between grading and the independent validator."""

import json
import math
import resource
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from quality_engine import SKILL, VERSION, acceptance, artistic, integrity
from .core import Table, dump, grid, save_cube, sha
from .optimizer import config, optimize
from .pipeline import LIMITS, ZERO

PASS = {"ACCEPT", "ACCEPT_WITH_WARNINGS"}


def adjust(mode, settings, failures, parameters):
    """Narrow allowed corrections only. Never tune validation limits."""
    weights, bounds, *_ = config(mode, settings)
    issues = set(failures)
    if issues & {
        "gamut_increase",
        "gamut",
        "chroma",
        "saturation_p95",
        "saturation_worst_sector",
    }:
        keys = ("saturation", "compression")
        weights["clipping"] = min(100, weights["clipping"] * 1.5)
    elif issues & {
        "shadows",
        "highlights",
        "lighting",
        "temporal",
        "clipping",
        "technical",
    }:
        keys = ("mid", "red", "blue", "tint", "shadows", "highlights", "contrast")
        weights["adjustment"] = min(100, weights["adjustment"] * 2)
    else:
        keys = ("intensity", "compression", "saturation", "black", "white")
        weights["style"] = min(100, weights["style"] * 2)
    for key in keys:
        old = parameters.get(key, 0)
        lo, hi = (v / 2 for v in bounds[key])
        if old > 0:
            hi = min(hi, old / 2)
        if old < 0:
            lo = max(lo, old / 2)
        bounds[key] = (lo, hi)
    return dict(settings, bounds=bounds, weights=weights)


def valid_gain(row):
    value = row.get("gain")
    return (
        type(value) in (int, float)
        and math.isfinite(value)
        and value >= acceptance.POLICY["minimum_gain"]
    )


def search(propose, final, mode, settings, limit, deadline):
    """Rank using validation only. Never retry after touching final test data."""
    if not 1 <= limit <= 5:
        raise ValueError("Use one to five attempts")
    history = []
    best = None
    stop = "Attempt limit reached"
    seen = set()
    for index in range(1, limit + 1):
        if monotonic() >= deadline:
            stop = "Retry budget exhausted"
            break
        proposal = propose(index, settings)
        if (
            proposal["status"] in PASS and not valid_gain(proposal)
        ) or "invalid_evidence" in proposal.get("failures", []):
            return dict(
                status="HUMAN_REVIEW_REQUIRED",
                reason="Invalid selection gain. Retain original look.",
                attempts=history,
                selected=None,
                final=None,
                stop="Invalid selection gain",
            )
        history.append(proposal)
        if proposal["status"] in PASS:
            if best is None or proposal["gain"] > best["gain"]:
                best = proposal
            if proposal["status"] == "ACCEPT":
                stop = "Clean validation pass"
                break
        if not proposal.get("retry", True):
            stop = proposal["reason"]
            break
        if proposal["sha256"] in seen:
            stop = "Repeated transformation"
            break
        seen.add(proposal["sha256"])
        if index < limit and monotonic() < deadline:
            prior = config(mode, settings)[1]
            settings = adjust(
                mode,
                settings,
                proposal["failures"] or ["technical"],
                proposal["parameters"],
            )
            proposal["feedback"] = dict(
                action="REOPTIMIZE",
                narrowed=[
                    k for k in LIMITS if tuple(settings["bounds"][k]) != tuple(prior[k])
                ],
                bounds=settings["bounds"],
                weights=settings["weights"],
            )
        elif monotonic() >= deadline:
            stop = "Retry budget exhausted"
            break
    result = dict(attempts=history, stop=stop, selected=None, final=None)
    if best is None:
        status = (
            "REJECT"
            if history and all(row["status"] == "REJECT" for row in history)
            else "HUMAN_REVIEW_REQUIRED"
        )
        return dict(
            result, status=status, reason=stop.rstrip(".") + ". Retain original look."
        )
    test = final(best)
    if test["status"] in PASS and not valid_gain(test):
        test = dict(
            status="HUMAN_REVIEW_REQUIRED",
            reason="Invalid final gain",
            failures=["invalid_evidence"],
        )
    result.update(final=test, finalist=best["index"])
    if test["status"] not in PASS:
        return dict(
            result,
            status=test["status"],
            reason="Final test failed. Retain original look. " + test["reason"],
        )
    result["selected"] = best["index"]
    warning = "ACCEPT_WITH_WARNINGS" in (best["status"], test["status"])
    return dict(
        result,
        status="ACCEPT_WITH_WARNINGS" if warning else "ACCEPT",
        reason="Passed style, independent validation and one-time final test",
    )


def split(meta, excluded):
    times = artistic.sample_times(meta, excluded, 12)
    # Keep selection and final samples separated even for very short sources.
    spaced = []
    for t in times:
        if not spaced or (t - spaced[-1]) * meta["fps"] > 1.5:
            spaced.append(t)
    return spaced[::2], spaced[1::2]


def run(path, folder, pipe, train, hold, data, provenance, args):
    start = monotonic()
    mode = args.adaptation
    size = provenance["grid"]
    config(mode, args.config)
    m = integrity.inspect(path, False)
    audit = integrity.decode(path, m)
    failure = acceptance.integrity_problem(m, audit)
    used = [r["time"] for r in data["frames"]]
    limits = json.loads((SKILL / "configs/artistic.json").read_text())
    validation, test = split(m, used) if not failure else ([], [])
    if not failure:
        partitions = [used, validation, test]
        if any(len(set(group)) != len(group) for group in partitions) or any(
            abs(x - y) * m["fps"] <= 1.5
            for i, left in enumerate(partitions)
            for right in partitions[i + 1 :]
            for x in left
            for y in right
        ):
            failure = ("HUMAN_REVIEW_REQUIRED", "Overlapping sample times")
    details = dict(
        source=str(path),
        original_lut_sha256=pipe.look.digest,
        camera_lut_sha256=(provenance["camera"] or {}).get("id"),
        look=pipe.meta["name"],
        source_identity=provenance["source_identity"],
        grade_mode=mode,
        version=VERSION,
        scope="Virtual LUT on sampled source pixels. No delivery, spatial or aesthetic approval.",
        style_limits=limits,
        metadata=m,
        decode=audit,
        policy=acceptance.POLICY,
        max_attempts=args.max_attempts,
        budget_seconds=args.budget_seconds,
        samples=dict(profiling=used, validation=validation, final=test),
    )

    def finish(result):
        details.update(
            result,
            elapsed_seconds=monotonic() - start,
            process_peak_rss_bytes={
                key: resource.getrusage(kind).ru_maxrss
                * (1 if sys.platform == "darwin" else 1024)
                for key, kind in (
                    ("python", resource.RUSAGE_SELF),
                    ("largest_child", resource.RUSAGE_CHILDREN),
                )
            },
        )
        provenance["frames"].update(
            profiling=used, validation=validation, final_test=test
        )
        dump(folder / "validation_decision.json", details)
        selected = result["selected"] or (
            "original" if audit["status"] == "pass" else "no output"
        )
        lines = [
            "# Closed-loop LUT assessment",
            f"**{result['status']}** · {result['reason']}",
            f"Selected · {selected}",
            details["scope"],
            "## Attempts",
        ]
        for row in result["attempts"]:
            lines.append(f"{row['index']}. {row['status']} · {row['reason']}")
            if row["failures"]:
                lines.append("Review " + ", ".join(row["failures"]))
            if "gain" in row:
                lines.append(
                    f"Selection gain {row['gain']:.5f} · Improved frames {row['support']:.0%}"
                )
            if "feedback" in row:
                lines.append(
                    "REOPTIMIZE · Narrowed " + ", ".join(row["feedback"]["narrowed"])
                )
        if result.get("final"):
            test_row = result["final"]
            lines.append("Final test · " + test_row["reason"])
            if "gain" in test_row:
                lines.append(
                    f"Final gain {test_row['gain']:.5f} · Improved frames {test_row['support']:.0%}"
                )
        (folder / "validation_decision.md").write_text("\n\n".join(lines) + "\n")

    if failure and audit["status"] == "fail":
        finish(dict(status="REJECT", reason=failure[1], attempts=[], selected=None))
        raise ValueError("Source failed full decode. No grade generated.")
    base = pipe.evaluate(grid(size), ZERO)
    default = dict(mode=mode, accepted=False, parameters=dict.fromkeys(LIMITS, 0.0))
    if (
        failure
        or len(test) < 3
        or len(train) < 2
        or not len(hold)
        or mode == "original"
    ):
        reason = (
            failure[1]
            if failure
            else "Original requested"
            if mode == "original"
            else "Insufficient disjoint frames"
        )
        result = dict(
            status="HUMAN_REVIEW_REQUIRED", reason=reason, attempts=[], selected=None
        )
        finish(result)
        return base, dict(default, reason=reason, validation=result["status"])
    record = dict(
        metadata=m,
        color=dict(
            status="measured",
            input=provenance["input"],
            conversion=(provenance["camera"] or {}).get("id"),
        ),
    )
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        save_cube(root / "original.cube", base, "Local grade")
        original = Table(root / "original.cube")
        if monotonic() >= start + args.budget_seconds:
            result = dict(
                status="HUMAN_REVIEW_REQUIRED",
                reason="Retry budget exhausted during source checks",
                attempts=[],
                selected=None,
                output_sha256=original.digest,
            )
            finish(result)
            return base, dict(
                default,
                reason=result["reason"],
                validation=result["status"],
                verified_sha256=original.digest,
            )
        selection = list(artistic.sampled_pixels(path, validation))

        def propose(index, settings):
            values, decision = optimize(
                pipe, train, hold, mode, settings, size, None, args.protect
            )
            attempt = root / str(index)
            attempt.mkdir()
            cube = attempt / "grade.cube"
            save_cube(cube, values, "Local grade")
            digest = sha(cube)
            dump(
                attempt / "adaptation.json",
                dict(provenance, decision=decision, sha256=digest),
            )
            row = dict(
                index=index,
                sha256=digest,
                failures=[],
                parameters=decision["parameters"],
                optimizer_reason=decision["reason"],
            )
            if digest == original.digest:
                return dict(
                    row,
                    status="HUMAN_REVIEW_REQUIRED",
                    reason="Optimizer retained original. " + decision["reason"],
                    retry=False,
                )
            try:
                style = artistic.evaluate_one(path, record, pipe, cube, limits)
            except (ValueError, OSError, RuntimeError) as exc:
                return dict(
                    row,
                    status="HUMAN_REVIEW_REQUIRED",
                    reason=f"Candidate verification unavailable. {exc}",
                    retry=False,
                )
            row.update(
                style=style["status"],
                signature_checks=style["signature"]["checks"],
                bake_de00_p95=style["bake_de00_p95"],
                node_error=style["node_max_error"],
            )
            if style["status"] != "preserved":
                row["failures"] = style["signature"]["failures"]
                return dict(
                    row,
                    status="REJECT" if row["failures"] else "HUMAN_REVIEW_REQUIRED",
                    reason=style["reason"],
                    retry=bool(row["failures"]),
                )
            assessment = acceptance.evaluate(
                selection,
                pipe.technical,
                original,
                Table(cube, expected=digest),
                args.protect,
            )
            return dict(row, **assessment)

        def final(best):
            cube = Table(
                root / str(best["index"]) / "grade.cube", expected=best["sha256"]
            )
            return acceptance.evaluate(
                list(artistic.sampled_pixels(path, test)),
                pipe.technical,
                original,
                cube,
                args.protect,
            )

        result = search(
            propose,
            final,
            mode,
            args.config,
            args.max_attempts,
            start + args.budget_seconds,
        )
        decision = default
        values = base
        if result["selected"]:
            chosen = root / str(result["selected"])
            decision = json.loads((chosen / "adaptation.json").read_text())["decision"]
            digest = result["attempts"][result["selected"] - 1]["sha256"]
            values = Table(chosen / "grade.cube", expected=digest).cube
        else:
            digest = original.digest
        result["output_sha256"] = digest
        finish(result)
        return values, dict(
            decision,
            accepted=bool(result["selected"]),
            reason=result["reason"],
            validation=result["status"],
            verified_sha256=digest,
        )

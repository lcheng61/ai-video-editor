"""Evidence-first policy for technical screening. No automatic grading approval."""

import csv
from color_engine.core import dump
from .spatial import findings


def evaluate(report):
    issues = []
    m = report["candidate"]["metadata"]
    cfg = report["settings"]

    def flag(kind, severity, confidence, value, action, start=None, end=None):
        issues.append(
            dict(
                metric=kind,
                severity=severity,
                confidence=confidence,
                measurement=value,
                start=start,
                end=end,
                action=action,
            )
        )

    for r in report["checks"]:
        if r["status"] in ("warning", "fail", "unavailable"):
            flag(
                r["metric"],
                "critical" if r["status"] == "fail" else "warning",
                "high" if r["status"] != "unavailable" else "low",
                r,
                "Check delivery requirements or declare the intended change.",
            )
    for name in ("candidate", "reference"):
        if not report.get(name):
            continue
        scan = report[name]["decode"]
        if scan["status"] == "fail":
            flag(
                name + " decode",
                "critical" if name == "candidate" else "warning",
                "high",
                scan["diagnostic"],
                "Check source integrity and re-export from a readable master.",
            )
        if "streams" in scan:
            if scan["count_mismatch"] or any(
                s["missing"] for s in scan["streams"].values()
            ):
                flag(
                    name + " frame accounting",
                    "warning",
                    "medium",
                    scan["streams"],
                    "Review container index and timestamps.",
                )
            for a, b in scan["intervals"]:
                flag(
                    name + " cadence",
                    "warning",
                    "low",
                    b - a,
                    "Inspect the transition. VFR can produce legitimate gaps.",
                    min(a, b),
                    max(a, b),
                )
            for offset in scan["av_offsets"]:
                if any(
                    t is None or abs(t) > cfg["av_seconds"] for t in offset.values()
                ):
                    flag(
                        name + " AV offset",
                        "warning",
                        "medium",
                        offset,
                        "Review start and end sync against the edit.",
                    )
        if cfg["full_decode"] and scan["status"] == "pass":
            for kind in ("spatial", "temporal"):
                result = report[name][kind]
                if result["status"] == "unavailable":
                    flag(
                        name + " " + kind,
                        "warning",
                        "low",
                        result["reason"],
                        "Check timing and native decode support.",
                    )
                elif name == "candidate":
                    if kind == "spatial":
                        issues.extend(findings(result, cfg["native_thresholds"]))
                    else:
                        issues.extend(result["events"])
        color = report[name]["color"]
        if color["status"] != "measured":
            flag(
                name + " color",
                "warning",
                "low",
                color["reason"],
                "Verify camera profile before assessing color.",
            )
        elif name == "candidate":
            for row in color["frames"]:
                for k in ("near_white", "near_black", "high_chroma", "outside_display"):
                    if row[k] > cfg[k]:
                        flag(
                            k,
                            "informational",
                            "low",
                            dict(value=row[k], threshold=cfg[k]),
                            "Review lighting and artistic intent before changing the grade.",
                            row["seconds"],
                            row["seconds"],
                        )
    if not m.get("fps") or not m.get("bit_depth"):
        flag("metadata", "warning", "low", None, "Verify frame rate and bit depth.")
    scores = report["encoding"]
    if scores["same_grade_confirmed"] and scores["status"] != "measured":
        flag(
            "reference scoring",
            "warning",
            "low",
            scores.get("reason") or scores.get("feature_error"),
            "Check matching edits, SDR tags, frame timing and installed filters.",
        )
    for name, stats in scores["metrics"].items():
        for interval in stats.get("intervals", []):
            flag(
                name,
                "warning",
                "medium",
                dict(
                    worst=interval["worst"],
                    threshold=stats["threshold"],
                    unit=stats["unit"],
                ),
                "Inspect the same interval in the graded master and export before changing encoding.",
                interval["start"],
                interval["end"],
            )
    for row in report.get("artistic", {}).get("candidates", []):
        if row["status"] != "preserved":
            flag(
                "artistic preservation",
                "warning",
                "medium" if row["status"] == "deviated" else "low",
                dict(
                    candidate=row["path"],
                    status=row["status"],
                    reason=row["reason"],
                    failures=row.get("signature", {}).get("failures", []),
                ),
                "Retain the original look or reduce the creative adjustment."
                if row["status"] == "deviated"
                else "Verify the grade recipe, source and camera baseline.",
            )
    return issues


def write(folder, r):
    dump(folder / "quality_report.json", r)
    dump(folder / "issues.json", r["issues"])
    dump(folder / "encoding_quality.json", r["encoding"])
    dump(folder / "validation_decision.json", r["decision"])
    lines = [
        "# Video quality validation",
        f"**{r['decision']['status']}**",
        r["decision"]["reason"],
        f"Mode {r['mode']} · {r['runtime_seconds']:.3f} seconds",
        "",
    ]
    for key in ("candidate", "reference"):
        if r.get(key):
            record = r[key]
            lines.extend(
                [
                    f"## {key.title()}",
                    record["path"],
                    f"Decode {record['decode']['status']} · Color {record['color']['status']}",
                    "",
                ]
            )
    if "ai" in r:
        dump(folder / "ai_quality.json", r["ai"])
        lines += [
            "## Optional Apple Vision aesthetics",
            "Advisory only. Raw range −1 to 1. No effect on validation.",
        ]
        for name in ("candidate", "reference"):
            if name in r["ai"]:
                row = r["ai"][name]
                lines.append(
                    f"{name} · "
                    + (
                        f"median {row['median']:.4f} · {row['compute_policy']} · {len(row['frames'])} samples"
                        if row["status"] == "measured"
                        else "unavailable · " + row["reason"]
                    )
                )
        if "candidate_models" in r["ai"]:
            from .perceptual import NOTE

            lines.extend(["## Additional local models", NOTE])
            for role in ("reference", "candidate"):
                for key, row in r["ai"].get(role + "_models", {}).items():
                    text = row.get("reason") or " · ".join(
                        f"{k} {v['mean']:.5f}" for k, v in row["scores"].items()
                    )
                    lines.append(f"{role} · {key} · {row['status']} · {text}")
    scores = r["encoding"]
    lines += [
        "## Encoding quality",
        scores.get("reason")
        or f"Model {scores.get('model') or 'unavailable'} · Matched delivery screen. CAMBI measures candidate banding.",
    ]
    if scores.get("feature_error"):
        lines.append(scores["feature_error"])
    if scores["status"] != "unavailable":
        lines += [
            "\n".join(
                [
                    "| Metric | Pooled | P05 | P95 | Flagged frames |",
                    "|---|---|---|---|---|",
                ]
                + [
                    f"| {name} | {row['pooled']} | {row['p05']} | {row['p95']} | {row['flagged_frames']} |"
                    if "pooled" in row
                    else f"| {name} | unavailable | | | |"
                    for name, row in scores["metrics"].items()
                ]
            )
        ]
    if "artistic" in r:
        art = r["artistic"]
        dump(folder / "artistic_preservation.json", art)
        lines += ["## Artistic preservation", f"Original {art['original']}"]
        for row in art["candidates"]:
            lines += [f"### {row['path']}", f"**{row['status']}** · {row['reason']}"]
            if "signature" in row:
                lines += [
                    f"Mode {row['mode']} · {'unchanged parameters' if row['unchanged'] else 'adjusted'} · Bake ΔE00 P95 {row['bake_de00_p95']:.4f}",
                    f"Source check · {row['source_check']}. Independent samples · {len(row['footage']['frames'])}. {row['footage']['coverage']}.",
                    f"Technical RGB P99 {row['technical_rgb_p99']:.5f} · Full RGB P99 {row['full_rgb_p99']:.5f} · Bake RGB P99 {row['bake_rgb_p99']:.5f}",
                    "\n".join(
                        [
                            "| Isolated change | Deviation | Limit | Status |",
                            "|---|---|---|---|",
                        ]
                        + [
                            f"| {key} | {round(value['deviation'], 6) if value['deviation'] is not None else 'unavailable'} | {value['limit']} | {value['status']} |"
                            for key, value in row["signature"]["checks"].items()
                        ]
                    ),
                ]
    if r["checks"]:
        lines += [
            "## Delivery checks",
            "\n".join(
                ["| Field | Expected | Candidate | Status |", "|---|---|---|---|"]
                + [
                    f"| {row['metric']} | {row['expected']} | {row['candidate']} | {row['status']} |"
                    for row in r["checks"]
                ]
            ),
        ]
    for key in ("candidate", "reference"):
        c = (r.get(key) or {}).get("color", {})
        if "summary" in c:
            lines += [
                f"## {key.title()} display samples",
                f"{c['input']} to {c['space']} · {len(c['frames'])} samples",
                "\n".join(f"- {k} {v:.5f}" for k, v in c["summary"].items()),
            ]
    for key in ("candidate", "reference"):
        record = r.get(key) or {}
        motion = record.get("temporal", {})
        native = record.get("spatial", {})
        if motion.get("status") == "measured":
            lines += [
                f"## {key.title()} motion",
                f"{motion['frames']} frames · {motion['cut_count']} possible cuts · {len(motion['events'])} review intervals · {motion['omitted']} omitted",
            ]
        if native.get("status") == "measured":
            lines += [
                f"## {key.title()} native crop medians",
                "\n".join(
                    f"- {k} {v:.4f}" if v is not None else f"- {k} unavailable"
                    for k, v in native["median"].items()
                ),
            ]
    lines += ["## Review"] + [
        f"- {i['severity']} · {i['metric']} · {str(i['start']) + '–' + str(i['end']) + ' s' if i['start'] is not None else 'file'} · {i['confidence']} confidence · {i['action']}"
        for i in r["issues"]
    ]
    lines += [
        "",
        "## Limits",
        *r["limits"],
        "",
        "See quality_report.json for measurements and thresholds.",
    ]
    (folder / "quality_report.md").write_text("\n\n".join(lines) + "\n")
    with (folder / "frame_metrics.csv").open("w", newline="") as f:
        keys = [
            "seconds",
            "near_black",
            "near_white",
            "high_chroma",
            "midtone_contrast",
            "local_rms",
            "tonal_range",
            "neutral_deviation",
            "outside_display",
        ]
        w = csv.writer(f)
        w.writerow(["role", *keys])
        for key in ("candidate", "reference"):
            for row in (r.get(key) or {}).get("color", {}).get("frames", []):
                w.writerow([key, *[row[k] for k in keys]])

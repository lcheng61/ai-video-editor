"""Evidence-first policy for phase one. No automatic grading approval."""

import csv
from color_engine.core import dump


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
    return issues


def write(folder, r):
    dump(folder / "quality_report.json", r)
    dump(folder / "issues.json", r["issues"])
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
    lines += ["## Review"] + [
        f"- {i['severity']} · {i['metric']} · {i['start'] if i['start'] is not None else 'file'} · {i['action']}"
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

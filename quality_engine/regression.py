"""Phase 15. Exercise bounded feedback and independently audit saved loop decisions."""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from color_engine.core import identity, sha
from color_engine.loop import PASS, search

from .acceptance import POLICY, evaluate


def audit(folder):
    r = json.loads((folder / "validation_decision.json").read_text())
    json.dumps(r, allow_nan=False)
    history = r["attempts"]
    samples = r["samples"]
    issues = []
    if not 1 <= r["max_attempts"] <= 5 or len(history) > r["max_attempts"]:
        issues.append("attempt cap")
    groups = [samples[k] for k in ("profiling", "validation", "final")]
    fps = r["metadata"]["fps"]
    if history:
        if (
            not fps
            or fps <= 0
            or not groups[0]
            or min(map(len, groups[1:])) < POLICY["minimum_frames"]
        ):
            issues.append("insufficient evidence")
        elif (
            any(t < 0 for group in groups for t in group)
            or any(len(g) != len(set(g)) for g in groups)
            or any(
                abs(x - y) * fps <= 1.5
                for i, left in enumerate(groups)
                for right in groups[i + 1 :]
                for x in left
                for y in right
            )
        ):
            issues.append("sample overlap")

    def verified(row):
        frames = row.get("frames", [])
        return (
            len(frames) >= POLICY["minimum_frames"]
            and not row["failures"]
            and all(not f["failures"] for f in frames)
            and row["gain"] >= POLICY["minimum_gain"]
            and abs(row["gain"] - sum(f["gain"] for f in frames) / len(frames)) < 1e-8
            and sum(f["gain"] > 0 for f in frames) / len(frames)
            >= POLICY["minimum_support"]
            and row["temporal_change"] <= POLICY["temporal_change"]
        )

    best = None
    for i, entry in enumerate(history, 1):
        if entry["index"] != i or (
            i < len(history)
            and (
                entry["status"] == "ACCEPT"
                or entry.get("feedback", {}).get("action") != "REOPTIMIZE"
            )
        ):
            issues.append("invalid retry sequence")
        if entry["status"] in PASS:
            if entry.get("style") != "preserved" or not verified(entry):
                issues.append("invalid finalist")
            if [f["seconds"] for f in entry["frames"]] != groups[1]:
                issues.append("selection provenance")
            if best is None or entry["gain"] > best["gain"]:
                best = entry
    final = r.get("final")
    if bool(final) != bool(best) or (best and r.get("finalist") != best["index"]):
        issues.append("finalist mismatch")
    if (
        final
        and "frames" in final
        and [f["seconds"] for f in final["frames"]] != groups[2]
    ):
        issues.append("final provenance")
    if r["status"] in PASS:
        if (
            not best
            or not final
            or final["status"] not in PASS
            or not verified(final)
            or r["selected"] != best["index"]
            or r.get("output_sha256") != best["sha256"]
        ):
            issues.append("unsafe approval")
    elif r["selected"] is not None or (final and final["status"] in PASS):
        issues.append("unsafe fallback")
    if history and not r.get("output_sha256"):
        issues.append("missing output hash")
    if r.get("output_sha256") and r["output_sha256"] != sha(folder / "grade.cube"):
        issues.append("cube mismatch")
    return {
        "folder": str(folder),
        "attempts": len(history),
        "decision": r["status"],
        "issues": issues,
    }


def controls():
    cases = []
    for name in ("retry", "final_veto", "clipping", "invalid", "unchanged", "repeated"):
        calls = []
        offsets = {}

        def propose(index, settings):
            calls.append("propose")
            samples = [(t, np.full((32, 3), 0.28)) for t in range(3, 6)]
            if name == "invalid":
                samples[-1][1][0, 0] = np.nan
            step = (
                0
                if name == "unchanged"
                else 0.03
                if name in ("final_veto", "invalid") or (name == "retry" and index > 1)
                else 1
            )
            if name == "retry":
                step = settings.get("bounds", {}).get("mid", [0, 0.07])[1]
            offsets[index] = step
            decision = evaluate(samples, identity, identity, lambda x: x + step)
            return dict(
                index=index,
                parameters={"mid": 0.04},
                sha256="same" if name == "repeated" else str(index),
                **decision,
            )

        def final(best):
            calls.append("final")
            pixels = [
                (t, np.full((32, 3), 0.99 if name == "final_veto" else 0.28))
                for t in range(6, 9)
            ]
            return evaluate(
                pixels,
                identity,
                identity,
                lambda x: x + offsets[best["index"]],
            )

        result = search(propose, final, "balanced", {}, 5, time.monotonic() + 30)
        expected = {
            "retry": 2,
            "final_veto": 1,
            "clipping": 5,
            "invalid": 1,
            "unchanged": 5,
            "repeated": 2,
        }
        passed = (
            result["selected"] == (2 if name == "retry" else None)
            and calls
            == ["propose"] * expected[name]
            + (["final"] if name in ("retry", "final_veto") else [])
            and (result["status"] in PASS) == (name == "retry")
        )
        if name == "retry":
            passed = (
                passed and result["attempts"][0]["feedback"]["bounds"]["mid"][1] <= 0.02
            )
        cases.append(
            {
                "case": name,
                "passed": passed,
                "calls": calls,
                "status": result["status"],
                "stop": result["stop"],
            }
        )
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases = controls()
    audits = []
    for folder in args.folders:
        try:
            audits.append(audit(folder))
        except (KeyError, IndexError, ValueError, TypeError, OSError) as exc:
            audits.append({"folder": str(folder), "issues": [str(exc)]})
    ok = all(c["passed"] for c in cases) and not any(a["issues"] for a in audits)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x") as stream:
        json.dump(
            {
                "passed": ok,
                "controls": cases,
                "audits": audits,
                "export_approved": False,
            },
            stream,
            allow_nan=False,
            indent=2,
        )
    print(args.out)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

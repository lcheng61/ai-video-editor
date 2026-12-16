"""Local advisory comparison of Phase 11–13 paired cinematic reports."""

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from color_engine.core import sha

SIDES = ("original", "candidate")
MODELS = ("vadb", "qwen")


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def read(path):
    data = json.loads(path.read_text())
    digest(data)
    return data


def observation(path, session, label=None):
    r = read(path)
    ids = [r[k]["sha256"] for k in SIDES]
    if (
        not all(re.fullmatch("[a-f0-9]{64}", i) for i in ids)
        or not isinstance(session, str)
        or not session.strip()
    ):
        raise ValueError("Require file hashes and a recording session")
    if label not in (*SIDES, "tie", None) or (ids[0] == ids[1] and label in SIDES):
        raise ValueError("Invalid human preference")
    votes = {}
    revisions = {}
    delta = None
    for name in MODELS:
        m = r["models"].get(name, {})
        votes[name] = None
        if (
            m.get("status") != "measured"
            or r["windows"]["final"]["status"] != "measured"
        ):
            continue
        if (
            not m.get("sha256")
            or not m.get("worker_sha256")
            or (name == "qwen" and not m.get("prompt_sha256"))
        ):
            raise ValueError("Missing evaluator provenance")
        revisions[name] = digest(
            [m[k] for k in ("sha256", "worker_sha256", "versions", "indices")]
            + [m.get("prompt_sha256"), r["analysis_size"]]
        )
        if name == "vadb":
            scores = [m["scores"][k]["overall"] for k in SIDES]
            if not all(type(v) in (int, float) and math.isfinite(v) for v in scores):
                raise ValueError("Invalid overall score")
            delta = scores[1] - scores[0]
            if not math.isclose(delta, m["delta"]["overall"], abs_tol=1e-7):
                raise ValueError("Inconsistent VADB delta")
            votes[name] = "tie" if abs(delta) <= 1e-7 else SIDES[int(delta > 0)]
        else:
            if m.get("choice") not in (*SIDES, "tie", "abstain"):
                raise ValueError("Invalid Qwen choice")
            votes[name] = (
                m["choice"] if m.get("order_consistent") is True else "abstain"
            )
    return {
        "report": sha(path),
        "files": ids,
        "session": session,
        "label": label,
        "votes": votes,
        "delta": delta,
        "revisions": revisions,
    }


def cohort(manifest):
    records = read(manifest)
    rows = []
    pairs = set()
    sessions = {}
    versions = {}
    for item in records:
        row = observation(
            manifest.parent / item["report"], item["session"], item.get("label")
        )
        pair = tuple(sorted(row["files"]))
        if pair in pairs:
            raise ValueError("Duplicate or reversed pair")
        pairs.add(pair)
        for f in pair:
            if sessions.setdefault(f, row["session"]) != row["session"]:
                raise ValueError("Same file assigned to different sessions")
        for k, v in row["revisions"].items():
            if versions.setdefault(k, v) != v:
                raise ValueError("Mixed judge revisions or prompts")
        rows.append(row)
    if not rows:
        raise ValueError("Empty cohort")
    return rows, versions


def usable(rows):
    return [
        r
        for r in rows
        if r["label"] in SIDES and all(r["votes"][m] in SIDES for m in MODELS)
    ]


def features(r):
    return [r["delta"], 1 if r["votes"]["qwen"] == "candidate" else -1]


def freeze(rows, versions):
    valid = usable(rows)
    if len({r["session"] for r in valid}) < 2 or {r["label"] for r in valid} != set(
        SIDES
    ):
        raise ValueError(
            "Calibration needs decisive examples of both preferences across sessions"
        )
    x = np.array([features(r) for r in valid])
    y = np.array([1 if r["label"] == "candidate" else -1 for r in valid])
    counts = Counter(r["session"] for r in valid)
    weights = [1 / counts[r["session"]] for r in valid]

    def loss(w):
        return np.average(np.logaddexp(0, -y * (x @ w)), weights=weights) + 0.01 * (
            w @ w
        )

    result = minimize(loss, [1.0, 1.0], bounds=[(0, 100)] * 2, method="L-BFGS-B")
    if not result.success:
        raise ValueError("Calibration failed")
    lock = {
        "version": 1,
        "weights": result.x.tolist(),
        "sessions": sorted({r["session"] for r in rows}),
        "files": sorted({f for r in rows for f in r["files"]}),
        "revisions": versions,
        "calibration": digest(rows),
        "used": len(valid),
    }
    return {"lock": lock, "checksum": digest(lock)}


def evaluate(rows, versions, frozen=None):
    paired = [r for r in rows if all(r["votes"][k] in SIDES for k in MODELS)]
    out = {
        "pairs": len(rows),
        "labels": dict(Counter(r["label"] or "unavailable" for r in rows)),
        "coverage": {
            m: dict(Counter(r["votes"][m] or "unavailable" for r in rows))
            for m in MODELS
        },
        "decisive_pairs": len(paired),
        "agreement": sum(r["votes"]["vadb"] == r["votes"]["qwen"] for r in paired)
        / len(paired)
        if paired
        else None,
        "preference": None,
        "fusion": "unavailable",
        "observations": rows,
    }
    methods = ["retain", *MODELS]
    if frozen is not None:
        lock = frozen["lock"]
        if (
            lock["version"] != 1
            or digest(lock) != frozen["checksum"]
            or any(lock["revisions"].get(k) != v for k, v in versions.items())
        ):
            raise ValueError("Changed calibration or evaluator configuration")
        if any(
            r["session"] in lock["sessions"]
            or set(r["files"]).intersection(lock["files"])
            for r in rows
        ):
            raise ValueError("Calibration session or file leakage")
        out["calibration"] = frozen["checksum"]
        methods.append("fusion")
        out["fusion"] = "insufficient evidence"
        for r in paired:
            score = float(np.dot(features(r), lock["weights"]))
            r["fusion"] = "tie" if abs(score) < 1e-8 else SIDES[int(score > 0)]
    valid = usable(rows)
    if not valid:
        return out
    sessions = sorted({r["session"] for r in valid})

    def hits(r):
        predictions = dict(r["votes"], retain="original", fusion=r.get("fusion"))
        return [predictions[m] == r["label"] for m in methods]

    matrix = np.array(
        [
            np.mean([hits(r) for r in valid if r["session"] == s], axis=0)
            for s in sessions
        ]
    )
    accuracy = matrix.mean(axis=0)
    out["preference"] = {
        "used": len(valid),
        "sessions": len(sessions),
        "accuracy": dict(zip(methods, accuracy.tolist())),
        "interval95": None,
    }
    if len(sessions) >= 5:
        rng = np.random.default_rng(409)
        boot = np.array(
            [
                matrix[rng.integers(len(matrix), size=len(matrix))].mean(axis=0)
                for _ in range(2000)
            ]
        )

        def interval(x):
            return np.quantile(x, [0.025, 0.975]).tolist()

        out["preference"]["interval95"] = {
            m: interval(boot[:, i]) for i, m in enumerate(methods)
        }
        if frozen is not None:
            gain = interval(boot[:, -1] - boot[:, :-1].max(axis=1))
            out["gain_over_best95"] = gain
            out["fusion"] = "advisory advantage" if gain[0] > 0 else "keep baseline"
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--lock", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        rows, versions = cohort(args.manifest)
        result = (
            freeze(rows, versions)
            if args.freeze
            else evaluate(rows, versions, read(args.lock) if args.lock else None)
        )
        payload = json.dumps(result, indent=2, allow_nan=False)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x") as f:
            f.write(payload + "\n")
        print(args.out)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

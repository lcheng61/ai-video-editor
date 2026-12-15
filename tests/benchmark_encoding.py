"""Local Phase 3 synthetic benchmark. Run from repository root in .venv."""

from datetime import datetime
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

TAGS = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"


def check_results(results):
    metrics = {r["label"]: r["metrics"] for r in results}
    expected = {"sd20", "sd42", "uhd32", "ramp1", "ramp4", "ramp8", "ramp16"}
    if set(metrics) != expected or len(results) != len(expected):
        raise AssertionError("Missing or duplicate benchmark case")
    for label, row in metrics.items():
        for name in ("PSNR", "SSIM"):
            v = row.get(name)
            if label == "ramp1" and name == "PSNR" and v == "inf":
                continue
            if type(v) not in (int, float) or not math.isfinite(v):
                raise AssertionError(f"{label} invalid {name} {v!r}")
    if metrics["ramp1"]["PSNR"] != "inf" or metrics["ramp1"]["SSIM"] != 1:
        raise AssertionError("Lossless self-comparison failed")
    if any(metrics["sd20"][key] <= metrics["sd42"][key] for key in ("PSNR", "SSIM")):
        raise AssertionError("Heavy compression should reduce PSNR and SSIM")
    if (
        not metrics["ramp4"]["PSNR"]
        > metrics["ramp8"]["PSNR"]
        > metrics["ramp16"]["PSNR"]
    ):
        raise AssertionError("Coarser ramp quantization should reduce PSNR")


def make(path, source, *args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", *source, *args, path], check=True
    )
    return path


def run(work, out):
    def check(label, master, candidate, n):
        folder = out / label
        subprocess.run(
            [
                sys.executable,
                "-m",
                "quality_engine",
                "validate-export",
                candidate,
                "--reference",
                master,
                "--same-grade",
                "--profile",
                "rec709",
                "--candidate-profile",
                "rec709",
                "--samples",
                str(n),
                "--out",
                folder,
            ],
            check=True,
        )
        r = json.loads((folder / "quality_report.json").read_text())
        e = r["encoding"]
        return dict(
            label=label,
            seconds=r["runtime_seconds"],
            memory=r["peak_rss_bytes"],
            model=e.get("model"),
            status=e["status"],
            metrics={k: v.get("pooled") for k, v in e["metrics"].items()},
        )

    results = []
    for name, src, crf, grades in [
        ("sd", "testsrc2=s=640x360:r=24:d=2", 10, [20, 42]),
        ("uhd", "testsrc2=s=3840x2160:r=8:d=1,format=yuv420p10le", 12, [32]),
    ]:
        opts = [
            "-c:v",
            "libx264",
            "-x264-params",
            "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        ]
        if name == "uhd":
            opts += ["-preset", "ultrafast"]
        master = make(
            work / (name + ".mp4"),
            ["-f", "lavfi", "-i", src + "," + TAGS],
            *opts,
            "-crf",
            str(crf),
        )
        for grade in grades:
            label = name + str(grade)
            candidate = make(
                work / (label + ".mp4"), ["-i", master], *opts, "-crf", str(grade)
            )
            results.append(check(label, master, candidate, 2 if name == "uhd" else 3))
    for step in [1, 4, 8, 16]:
        label = "ramp" + str(step)
        src = (
            f"nullsrc=s=1280x720:d=0.5:r=8,format=yuv420p10le,geq=lum='64+floor(876*X/W/{step})*{step}':cb=512:cr=512,"
            + TAGS
        )
        candidate = make(
            work / (label + ".mkv"), ["-f", "lavfi", "-i", src], "-c:v", "ffv1"
        )
        results.append(check(label, work / "ramp1.mkv", candidate, 1))
    (out / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n")
    print(out)
    check_results(results)


if __name__ == "__main__":
    out = Path("reports") / datetime.now().strftime(
        "encoding-benchmark-%Y%m%d-%H%M%S-%f"
    )
    out.mkdir(parents=True)
    with TemporaryDirectory() as tmp:
        run(Path(tmp), out)

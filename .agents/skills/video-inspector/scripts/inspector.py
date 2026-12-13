"""Read stream metadata. Optionally sample color and compare local conversion LUTs."""
from pathlib import Path
from library import batch, parser
from companion import describe, select


def inspect(path, folder, report, args):
    info = report["metadata"]
    report["profile_note"] = "Confirm the camera recording mode before grading."
    summary = {key: info.get(key) for key in ("width", "height", "fps", "codec_name",
                                              "pix_fmt", "color_transfer", "resolve_free")}
    summary["dji"] = info["dji"]
    report["companion"] = summary["companion"] = describe(select(path, info))
    if args.detect_profile or args.compare_lut:
        from recording import compare, detect
        profile = report["recording_profile"] = detect(path, info, args)
        summary.update(estimate=profile["estimate"], confidence=profile["confidence"],
                       confirmation_required=True)
        if args.compare_lut:
            compare(path, info, args.compare_lut)
    return summary


if __name__ == "__main__":
    cli = parser(__doc__, sampling=True)
    cli.add_argument("--original", action="store_true", help="Bypass LRF sampling")
    cli.add_argument("--detect-profile", action="store_true", help="Sample visual cues and read camera metadata")
    cli.add_argument("--compare-lut", action="append", type=Path, help="Repeat for each local camera LUT")
    args = cli.parse_args()
    if args.compare_lut and any(not p.is_file() for p in args.compare_lut):
        cli.error("Each comparison requires a local .cube file")
    raise SystemExit(batch(args, inspect))

"""Inspect local stream metadata without decoding images."""
from library import batch, parser


def inspect(path, folder, report, args):
    info = report["metadata"]
    report["profile_note"] = "Camera recording profile requires confirmation before grading."
    return {key: info.get(key) for key in ("width", "height", "fps", "codec_name",
                                         "pix_fmt", "color_transfer", "resolve_free")}


if __name__ == "__main__":
    raise SystemExit(batch(parser(__doc__).parse_args(), inspect))

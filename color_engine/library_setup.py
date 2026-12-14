"""Prepare the original collection and optionally import verified MIT archive files."""

import shutil

from .core import REC, dump, sha
from .designer import PRESETS, create
from .registry import ARCHIVE, PINNED


def install(folder, archive=None):
    designs = folder / "Original"
    if not designs.exists():
        designs.mkdir(parents=True)
        for name in PRESETS:
            create(designs, name, 33)
    if archive:
        license_file = archive / "LICENSE"
        if not license_file.exists() or "MIT License" not in license_file.read_text():
            raise ValueError("Keep the upstream LICENSE beside the archive cubes")
        dest = folder / "LUT-Archive"
        dest.mkdir(parents=True, exist_ok=True)
        for source in sorted(archive.glob("*.cube")):
            digest = sha(source)
            if PINNED.get(digest, {}).get("pack") != "archive":
                continue
            target = dest / source.name
            if not target.exists():
                with target.open("xb") as f:
                    f.write(source.read_bytes())
                dump(
                    target.with_suffix(".cube.json"),
                    dict(
                        input=REC,
                        role="creative",
                        source=ARCHIVE,
                        version="cd8bcc9",
                        license="MIT",
                        sha256=digest,
                    ),
                )
        if not (dest / "LICENSE").exists():
            shutil.copyfile(license_file, dest / "LICENSE")

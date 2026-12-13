"""Common file selection, metadata, and safe per-file output."""
import argparse
import cv2
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SKILLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILLS / "ai-video-editor/scripts"))
from local_cache import fingerprint
from metadata import cached_probe


def parser(description, sampling=False, require_out=True):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("source", type=Path)
    p.add_argument("--out", type=Path, required=require_out, help="New local directory")
    p.add_argument("--recursive", action="store_true")
    p.add_argument("--prefix", default="")
    p.add_argument("--suffix", default="")
    if sampling:
        group = p.add_mutually_exclusive_group()
        group.add_argument("--mode", choices=["quick", "balanced", "detailed"], default="balanced")
        group.add_argument("--samples", type=int)
    return p


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False))


def batch(args, action):
    source = args.source.resolve()
    paths = ([source] if source.is_file() else
             sorted(source.rglob("*") if args.recursive else source.glob("*")))
    files = [p for p in paths if p.suffix.lower() in {".mov", ".mp4", ".m4v", ".mkv"}
             and p.is_file() and not p.is_symlink()
             and p.stem.lower().startswith(args.prefix.lower())
             and p.stem.lower().endswith(args.suffix.lower())]
    if not files:
        raise SystemExit("No matching local clips")
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit("Choose a new output directory")
    args.out.mkdir(parents=True)
    rows = []
    for index, path in enumerate(files, 1):
        folder = args.out
        if source.is_dir():
            folder /= path.stem + "-" + hashlib.sha256(bytes(path)).hexdigest()[:10]
            folder.mkdir()
        row = dict(file=path.name, output=str(folder.resolve()), index=index, total=len(files))
        try:
            original = fingerprint(path)
            info, hit = cached_probe(path)
            report = dict(metadata=info, metadata_cached=hit)
            summary = action(path, folder, report, args)
            if original != fingerprint(path):
                raise ValueError("File changed while processing")
            save_json(folder / "report.json", report)
            row.update(ok=True, **summary)
        except (SystemExit, OSError, cv2.error, subprocess.SubprocessError, ValueError,
                KeyError, TypeError, ArithmeticError) as error:
            row.update(ok=False, error=str(error) if isinstance(error, (ValueError, SystemExit))
                       else type(error).__name__)
        rows.append(row)
        print(json.dumps(row, separators=(",", ":")), flush=True)
        save_json(args.out / "batch.json", rows)
    return int(any(not row["ok"] for row in rows))

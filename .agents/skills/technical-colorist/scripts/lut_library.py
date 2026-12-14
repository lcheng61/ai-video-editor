"""Register a verified local camera-to-Rec.709 cube for automatic grading."""
import argparse
import hashlib
import json
import shlex
from pathlib import Path

from cube import read_cube
from catalog import LOGS, check_conversion, discover, describe_lut

DEFAULT = Path.home() / "LUTs"



def entry(root, model, mode):
    if not model.strip() or mode not in LOGS:
        raise ValueError("Registration needs a camera model and an exact Log variant")
    # Never interpret a camera tag as a filesystem path.
    key = json.dumps([model.strip(), mode]).encode()
    return root / (hashlib.sha256(key).hexdigest() + ".json")


def register(root, model, mode, source):
    target = entry(root, model, mode)
    meta = describe_lut(source)
    check_conversion(meta, model, mode)
    read_cube(source)
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    root.mkdir(parents=True, exist_ok=True)
    cube = root / (digest + ".cube")
    if not cube.exists():
        with cube.open("xb") as output:
            output.write(data)
    if cube.read_bytes() != data:
        raise ValueError(f"Damaged library copy at {cube}")
    sidecar = cube.with_suffix(".cube.json")
    if not sidecar.exists():
        with sidecar.open("x") as out:
            json.dump(dict(role="technical", input=mode, model=model.strip(), source=meta["source"],
                           version=meta["version"], license=meta["license"], sha256=digest), out, indent=2)
    record = dict(model=model.strip(), mode=mode, sha256=digest, source=source.name)
    if target.exists():
        old = json.loads(target.read_text())
        if old != record:
            raise ValueError(f"Already registered. Review {target} before changing this mapping.")
    else:
        with target.open("x") as output:
            json.dump(record, output, indent=2)
    return target


class MissingConversion(ValueError):
    pass


def resolve(root, model, mode):
    if not model:
        raise MissingConversion(f"{mode} detected without a camera model. Use --profile log --input-lut with a verified conversion.")
    target = entry(root, model, mode)
    if not target.is_file() and entry(root/"camera-conversions", model, mode).is_file():
        return resolve(root/"camera-conversions", model, mode)
    if not target.is_file():
        example = shlex.join([".venv/bin/python3", ".agents/skills/technical-colorist/scripts/lut_library.py",
                              "--library", str(root), "--model", model, "--mode", mode, "/path/to/file.cube"])
        raise MissingConversion(f"Missing {model} {mode} to Rec.709 LUT in {root}. "
                         f"Register the matching cube with {example}")
    try:
        record = json.loads(target.read_text())
        digest = record["sha256"]
        if (record["model"], record["mode"]) != (model, mode) or len(bytes.fromhex(digest)) != 32:
            raise ValueError("Incorrect mapping")
        path = root / (digest + ".cube")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Checksum mismatch")
        return path, read_cube(path)
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        raise ValueError(f"Check {model} {mode} library entry {target} and its cube. {exc}") from exc


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cube", type=Path, nargs="?")
    p.add_argument("--list", action="store_true", help="Validate and print recursive catalog as JSON")
    p.add_argument("--model")
    p.add_argument("--mode", choices=LOGS)
    p.add_argument("--library", type=Path, default=DEFAULT)
    args = p.parse_args()
    if args.list:
        items, errors = discover(args.library, validate=True)
        print(json.dumps(dict(items=items, errors=errors), indent=2))
        raise SystemExit(int(bool(errors)))
    if not all((args.cube, args.mode, args.model)):
        p.error("Supply --list or --model, --mode and a cube")
    try:
        print(register(args.library, args.model, args.mode, args.cube))
    except (OSError, ValueError, IndexError) as err:
        p.error(str(err))

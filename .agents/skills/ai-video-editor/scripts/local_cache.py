"""Source-aware cache shared by the local video skills. Never store media."""
from contextlib import suppress
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

ROOT = Path(os.getenv("VIDEO_CACHE") or Path(__file__).resolve().parents[4] / ".cache/video-analysis")


def fingerprint(path):
    s = path.stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def remember(folder, path, identity, compute, validate, field="result"):
    entry = folder / (sha256(os.fsencode(path)).hexdigest() + ".json")
    try:
        data = json.loads(entry.read_text())
        if data["identity"] == identity and validate(data[field]):
            return data[field], True
    except (OSError, ValueError, KeyError, TypeError, OverflowError, IndexError):
        pass
    source = fingerprint(path)
    result = compute()
    if source != fingerprint(path):
        raise ValueError("Source changed during analysis")
    payload = json.dumps({"identity": identity, field: result}, allow_nan=False)
    with suppress(OSError):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
            tmp.write(payload)
        os.replace(tmp.name, entry)
    return result, False

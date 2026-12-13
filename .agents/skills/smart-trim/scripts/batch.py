"""Local, versioned suggestion cache and live progress for the review player."""
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import threading

CACHE = Path(os.getenv("SMART_TRIM_CACHE") or
             Path(__file__).resolve().parents[4] / ".cache" / "smart-trim")


def fingerprint(path):
    s = path.stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def cached(path, source, duration, fps, compute):
    # Increment the schema when the scoring algorithm changes.
    identity = [1, source, duration, fps]
    entry = CACHE / (sha256(os.fsencode(path)).hexdigest() + ".json")
    try:
        data = json.loads(entry.read_text())
        a, b, reasons = data["suggestion"]
        if (data["identity"] == identity and 0 <= a < b <= duration
                and math.isfinite(b) and isinstance(reasons, list)
                and len(reasons) == 2 and all(isinstance(r, str) for r in reasons)):
            return (a, b, reasons), True
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        pass
    result = compute()
    if source != fingerprint(path):
        raise ValueError("Source changed during analysis")
    with suppress(OSError):
        CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(mode="w", dir=CACHE, delete=False) as tmp:
            json.dump(dict(identity=identity, suggestion=result), tmp)
        os.replace(tmp.name, entry)
    return result, False


class Batch:
    """One analysis worker. Only the foreground loop can ask for approval or save."""

    def __init__(self, files, prepare, status):
        self.status = status
        self.total = len(files)
        self.stop = threading.Event()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.jobs = [self.pool.submit(self.run, i, path, prepare)
                     for i, path in enumerate(files, 1)]

    def run(self, i, path, prepare):
        last = None

        def progress(percent):
            nonlocal last
            if self.stop.is_set():
                raise InterruptedError()
            if percent != last:
                last = percent
                temp = self.status.with_suffix(".tmp")
                temp.write_text(f"Analyzing {i} of {self.total}   •   {percent}%")
                temp.replace(self.status)

        progress(0)
        try:
            return prepare(path, progress)
        finally:
            if i == self.total:
                self.status.write_text("Analysis complete")

    def result(self, i, loading):
        job = self.jobs[i-1]
        if loading and wait([job], timeout=.4).not_done:
            player = loading()
            if not job.done():
                with subprocess.Popen([player, "--loading", self.status],
                                      stderr=subprocess.DEVNULL) as window:
                    try:
                        return job.result()
                    finally:
                        window.terminate()
        return job.result()

    def close(self):
        self.stop.set()
        self.pool.shutdown(cancel_futures=True)

"""Local, versioned suggestion cache and live progress for the review player."""
from concurrent.futures import ThreadPoolExecutor, wait
import sys
import math
import os
from pathlib import Path
import subprocess
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-video-editor/scripts"))
from local_cache import fingerprint, remember

CACHE = Path(os.getenv("SMART_TRIM_CACHE") or
             Path(__file__).resolve().parents[4] / ".cache" / "smart-trim")


def cached(path, source, duration, fps, compute):
    def valid(result):
        a, b, reasons = result
        return (0 <= a < b <= duration and math.isfinite(b)
                and isinstance(reasons, list) and len(reasons) == 2
                and all(isinstance(r, str) for r in reasons))

    return remember(CACHE, path, [1, source, duration, fps], compute, valid, "suggestion")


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

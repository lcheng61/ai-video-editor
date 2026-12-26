"""Local-only HTTP server that opens LUT Studio pre-loaded with a clip, its
vendor LUT, creative look LUT and adaptation.json — no manual drag-and-drop.

Binds to 127.0.0.1 only and serves a fixed whitelist of exact routes (never a
directory listing), so it never exposes more of the filesystem than the
specific files it was told about.
"""

import json
import re
import socket
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
STUDIO_HTML = REPO_ROOT / "lut_studio.html"

CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".m4v": "video/mp4",
    ".mkv": "video/x-matroska",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".cube": "text/plain",
    ".json": "application/json",
}


def _content_type(path):
    return CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")


def find_free_port(start=8743, attempts=50):
    port = start
    for _ in range(attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
        port += 1
    raise RuntimeError("No free local port found for the preview server")


def _make_handler(routes, preload):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # keep the CLI output quiet

        def _serve_bytes(self, body, content_type):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _serve_file(self, path):
            if not path.is_file():
                self.send_error(404, "Not found")
                return
            size = path.stat().st_size
            content_type = _content_type(path)
            range_header = self.headers.get("Range")
            match = re.match(r"bytes=(\d+)-(\d*)", range_header) if range_header else None
            if match:
                start = int(match.group(1))
                end = int(match.group(2)) if match.group(2) else size - 1
                start = max(0, min(start, size - 1))
                end = max(start, min(end, size - 1))
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(length))
                self.send_header("Content-Type", content_type)
                self.end_headers()
                with path.open("rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(1 << 20, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            else:
                self.send_response(200)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Type", content_type)
                self.end_headers()
                with path.open("rb") as f:
                    while True:
                        chunk = f.read(1 << 20)
                        if not chunk:
                            break
                        self.wfile.write(chunk)

        def do_GET(self):
            if self.path == "/":
                html = STUDIO_HTML.read_text(encoding="utf-8")
                inject = f"<script>window.__LUT_STUDIO_PRELOAD__ = {json.dumps(preload)};</script>"
                html = html.replace("</head>", inject + "</head>", 1) if "</head>" in html else inject + html
                self._serve_bytes(html.encode("utf-8"), "text/html; charset=utf-8")
                return
            if self.path in routes:
                self._serve_file(routes[self.path])
                return
            self.send_error(404, "Not found")

    return Handler


def start_server(video_path, vendor_path=None, look_path=None, adaptation_path=None, port=None):
    """Starts the preview server in a background thread. Returns (server, url)."""
    if not STUDIO_HTML.is_file():
        raise FileNotFoundError(f"lut_studio.html not found at {STUDIO_HTML}")
    if not video_path.is_file():
        raise FileNotFoundError(f"Clip not found: {video_path}")

    routes = {"/media/clip": video_path}
    preload = {"video": {"url": "/media/clip", "name": video_path.name, "path": str(video_path)}}

    if vendor_path and Path(vendor_path).is_file():
        vendor_path = Path(vendor_path)
        routes["/media/vendor.cube"] = vendor_path
        preload["vendor"] = {"url": "/media/vendor.cube", "name": vendor_path.name, "path": str(vendor_path)}
    if look_path and Path(look_path).is_file():
        look_path = Path(look_path)
        routes["/media/look.cube"] = look_path
        preload["look"] = {"url": "/media/look.cube", "name": look_path.name, "path": str(look_path)}
    if adaptation_path and Path(adaptation_path).is_file():
        adaptation_path = Path(adaptation_path)
        routes["/media/adaptation.json"] = adaptation_path
        preload["adaptation"] = {
            "url": "/media/adaptation.json",
            "name": adaptation_path.name,
            "path": str(adaptation_path),
        }

    port = port or find_free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), _make_handler(routes, preload))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/"


def launch_and_wait(video_path, folder, adaptation_name="adaptation.json", open_browser=True, port=None):
    """Used by `adaptive-lut --preview`/`--edit`: reads the just-produced
    adaptation.json for vendor/look LUT paths, opens LUT Studio pre-loaded,
    and blocks until the user is done reviewing."""
    folder = Path(folder)
    adaptation_path = folder / adaptation_name
    vendor_path = look_path = None
    if adaptation_path.is_file():
        data = json.loads(adaptation_path.read_text())
        camera = data.get("camera")
        if camera and camera.get("path"):
            vendor_path = Path(camera["path"])
        look = data.get("look")
        if look and look.get("path"):
            look_path = Path(look["path"])

    server, url = start_server(
        Path(video_path), vendor_path, look_path,
        adaptation_path if adaptation_path.is_file() else None, port,
    )
    print(f"LUT Studio: {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        input("Press Enter here when you're done reviewing to continue… ")
    finally:
        server.shutdown()


def main(argv=None):
    import argparse

    p = argparse.ArgumentParser(
        description="Open LUT Studio pre-loaded with a clip and its LUTs — no drag-and-drop needed"
    )
    p.add_argument("--video", type=Path, required=True, help="Source clip to preview")
    p.add_argument("--adaptation", type=Path, help="adaptation.json from an adaptive-lut run")
    p.add_argument("--vendor", type=Path, help="Vendor D-Log-to-Rec.709 .cube (inferred from --adaptation if omitted)")
    p.add_argument("--look", type=Path, help="Creative look .cube (inferred from --adaptation if omitted)")
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--no-open", action="store_true", help="Don't auto-open a browser tab")
    args = p.parse_args(argv)

    vendor_path, look_path = args.vendor, args.look
    if args.adaptation and args.adaptation.is_file():
        data = json.loads(args.adaptation.read_text())
        if not vendor_path and data.get("camera", {}).get("path"):
            vendor_path = Path(data["camera"]["path"])
        if not look_path and data.get("look", {}).get("path"):
            look_path = Path(data["look"]["path"])

    server, url = start_server(args.video.resolve(), vendor_path, look_path, args.adaptation, args.port)
    print(f"LUT Studio: {url}")
    if not args.no_open:
        webbrowser.open(url)
    print("Press Ctrl+C to stop the preview server.")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.shutdown()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

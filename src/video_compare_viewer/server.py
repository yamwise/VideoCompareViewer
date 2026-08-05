"""Static server with byte-range support for browser video seeking."""

from __future__ import annotations

import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import Any

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")
CHUNK_SIZE = 256 * 1024
VIEWER = Path(str(files("video_compare_viewer").joinpath("viewer.html")))


class RangeRequestHandler(SimpleHTTPRequestHandler):
    """Serve a comparison root plus the package's viewer HTML."""

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0].rstrip("/")
        if clean in ("", "/viewer.html"):
            return str(VIEWER)
        return super().translate_path(path)

    def end_headers(self) -> None:
        if self.path.split("?", 1)[0].endswith("manifest.json"):
            self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def do_GET(self) -> None:
        requested_range = self.headers.get("Range")
        path = Path(self.translate_path(self.path))
        if not requested_range or not path.is_file():
            super().do_GET()
            return
        match = RANGE_RE.fullmatch(requested_range.strip())
        if not match:
            super().do_GET()
            return

        size = path.stat().st_size
        start_text, end_text = match.groups()
        if not start_text and not end_text:
            super().do_GET()
            return
        if not start_text:
            start, end = max(0, size - int(end_text)), size - 1
        else:
            start = int(start_text)
            end = min(int(end_text), size - 1) if end_text else size - 1
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return

        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with path.open("rb") as handle:
            handle.seek(start)
            remaining = end - start + 1
            while remaining:
                block = handle.read(min(CHUNK_SIZE, remaining))
                if not block:
                    break
                try:
                    self.wfile.write(block)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(block)

    def log_message(self, fmt: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(fmt, *args)


def create_server(root: Path | str, host: str = "127.0.0.1", port: int = 8000,
                  quiet: bool = False) -> ThreadingHTTPServer:
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Comparison root is not a directory: {root}")
    server = ThreadingHTTPServer(
        (host, port), partial(RangeRequestHandler, directory=str(root))
    )
    server.quiet = quiet  # type: ignore[attr-defined]
    return server

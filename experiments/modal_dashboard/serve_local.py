"""Serve the dashboard on loopback without requiring the remote password."""

import argparse
import mimetypes
import re
from contextlib import suppress
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from collect import ROOT, SNAPSHOT, STATE


class DashboardHandler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        route = urlsplit(self.path).path
        assets = {"/" + p.name: p for p in (ROOT / "static").iterdir() if p.is_file()}
        assets["/"] = ROOT / "static/index.html"
        assets["/dashboard.json"] = SNAPSHOT
        for replay in (STATE / "fixture-replays").glob("fixture-*.mp4"):
            assets["/" + replay.name] = replay
        file = assets.get(route)
        if file is None or not file.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        contents = file.read_bytes()
        size = len(contents)
        start, end = 0, size - 1
        byte_range = self.headers.get("Range") if file.suffix == ".mp4" else None
        if byte_range:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", byte_range)
            if match and any(match.groups()):
                lo, hi = match.groups()
                start = int(lo) if lo else max(0, size - int(hi))
                end = min(int(hi), end) if lo and hi else end
            if not match or not any(match.groups()) or start > end:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(HTTPStatus.OK)
        if file.suffix == ".mp4":
            self.send_header("Accept-Ranges", "bytes")
        self.send_header(
            "Content-Type", mimetypes.guess_type(file)[0] or "application/octet-stream"
        )
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            with suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(contents[start : end + 1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8876)
    ThreadingHTTPServer(
        ("127.0.0.1", parser.parse_args().port), DashboardHandler
    ).serve_forever()

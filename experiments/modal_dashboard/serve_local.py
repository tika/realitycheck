"""Serve the dashboard on loopback without requiring the remote password."""

import argparse
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from collect import ROOT, SNAPSHOT


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path).path
        assets = {"/" + p.name: p for p in (ROOT / "static").iterdir() if p.is_file()}
        assets["/"] = ROOT / "static/index.html"
        assets["/dashboard.json"] = SNAPSHOT
        file = assets.get(route)
        if file is None or not file.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        contents = file.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header(
            "Content-Type", mimetypes.guess_type(file)[0] or "application/octet-stream"
        )
        self.send_header("Content-Length", str(len(contents)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(contents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8876)
    ThreadingHTTPServer(
        ("127.0.0.1", parser.parse_args().port), DashboardHandler
    ).serve_forever()

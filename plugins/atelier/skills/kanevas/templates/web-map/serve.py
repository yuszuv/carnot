#!/usr/bin/env python3
"""Serve this folder to your own browser, on 127.0.0.1 only, with the HTTP byte ranges a PMTiles archive needs. This file belongs to the project: change it.

Needs: Python 3, nothing else.

    python3 serve.py [port]          # default 8000; 0 picks a free port. Then open http://127.0.0.1:<port>/

Why not `python3 -m http.server`: it answers a Range request with the whole file (status 200), and pmtiles.js gives up on that.
Here one range gets 206 and a Content-Range, a range that starts past the end gets 416, several ranges or a header that is no
range (also a number of more than 18 digits) get the whole file, and every answer says `Accept-Ranges: bytes`.

It binds 127.0.0.1 and nothing else, so only this machine reaches it, and it answers only a request whose Host header is
127.0.0.1:<port> or localhost:<port> (else 421): a web page of another name that a DNS trick points at this machine reads nothing.
It serves files below the folder of this file and nothing outside it: a `..` (also as %2e%2e), a path that starts at the root of
the disk, a backslash or a drive letter in a path, and a symlink that points out of the folder all give 404, and so does every name
that starts with a dot (`.git`, `.claude`, `.env`): the folder is a project, not only a website. A folder has no listing; its index.html is served, else 404.

    import serve
    httpd = serve.make_server(port=0, root="web")      # for tests; httpd.server_address[1] is the port, httpd.serve_forever() runs it

For a Ruby reader: a class that inherits `BaseHTTPRequestHandler` is a Rack-less request object: `do_GET` is the route for GET, and
`self.wfile.write` is the response body; `with open(path, "rb") as f:` is `File.open(path, "rb") { |f| … }`; `a, b = x.groups()`
destructures like `a, b = *x`; `raise X` inside a function and `except X:` in the caller is `raise` / `rescue`.
"""
import os
import re
import sys
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"                                   # never anything else
DEFAULT_PORT = 8000
CHUNK = 1 << 16
ROOT = os.path.dirname(os.path.abspath(__file__))
MIME = {                                             # our own table: Windows would ask its registry, which gets .js wrong
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
    ".json": "application/json", ".pbf": "application/x-protobuf", ".pmtiles": "application/octet-stream",
    ".png": "image/png", ".svg": "image/svg+xml", ".txt": "text/plain; charset=utf-8",
}
RANGE = re.compile(r"bytes=(\d{0,18})-(\d{0,18})")      # 18 digits are far beyond any file; a longer number is garbage, not a range


class Gone(Exception):
    """The request names nothing this server serves (404)."""


def names_of(target: str) -> list:
    """The names of the path of a request (with %-escapes), as a list below the root: [] for the root itself. Gone when a name is
    `..`, starts with a dot, or holds a backslash, a colon or a NUL, so that nothing but a name below the root is ever joined to the root: a path that
    starts at the root of the disk (`/etc/passwd`, `//host/share`, `%2fetc`) is read as names below ours and finds nothing."""
    path = urllib.parse.unquote(urllib.parse.urlsplit(target).path)
    names = [name for name in path.split("/") if name not in ("", ".")]
    if any(name.startswith(".") or any(char in name for char in "\\:\0") for name in names):
        raise Gone(path)
    return names


def inside(root: str, path: str) -> str:
    """The real path of `path` (symlinks followed) when it lies in the real `root`; Gone when it does not."""
    base, found = os.path.realpath(root), os.path.realpath(path)
    if found != base and not found.startswith(base + os.sep):
        raise Gone(path)
    return found


def resolve(root: str, target: str) -> str:
    """The real path of the file or folder a request names below `root`; Gone for anything outside it (see names_of, inside)."""
    return inside(root, os.path.join(root, *names_of(target)))


def parse_range(header, size: int):
    """What a Range header asks of a file of `size` bytes: None (no usable range: send it all), "unsatisfiable", or the
    (first, last) byte, both included. Several ranges, a unit other than bytes and any other garbage count as no range."""
    match = RANGE.fullmatch(header.strip()) if header else None
    if not match or match.group(1) == match.group(2) == "":
        return None
    first, last = match.groups()
    if first == "":                                  # bytes=-N: the last N bytes
        return "unsatisfiable" if int(last) == 0 or size == 0 else (max(0, size - int(last)), size - 1)
    start = int(first)
    if last != "" and int(last) < start:             # bytes=5-2 is no range
        return None
    if start >= size:
        return "unsatisfiable"
    return start, size - 1 if last == "" else min(int(last), size - 1)


class Handler(BaseHTTPRequestHandler):
    root = ROOT
    quiet = True
    server_version = "kanevas-serve"

    def log_message(self, format, *args):            # the default writes every request to stderr
        if not self.quiet:
            super().log_message(format, *args)

    def do_HEAD(self):
        self.send_file(body=False)

    def do_GET(self):
        self.send_file(body=True)

    def own_host(self) -> bool:
        """True when the Host header names this machine and this server's port (127.0.0.1:<port> or localhost:<port>)."""
        port = self.server.server_address[1]
        return (self.headers.get("Host") or "").strip().lower() in (f"{HOST}:{port}", f"localhost:{port}")

    def send_file(self, body: bool) -> None:
        if not self.own_host():
            self.send_error(HTTPStatus.MISDIRECTED_REQUEST, "Misdirected request")
            return
        try:
            names = names_of(self.path)
            path = inside(self.root, os.path.join(self.root, *names))
            if os.path.isdir(path):
                if not urllib.parse.urlsplit(self.path).path.endswith("/"):         # relative links need the slash
                    self.send_response(HTTPStatus.MOVED_PERMANENTLY)
                    self.send_header("Location", "/" + "".join(urllib.parse.quote(name) + "/" for name in names))   # our names, never the raw path
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                path = inside(self.root, os.path.join(path, "index.html"))
            f = open(path, "rb")
        except (Gone, OSError):
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        with f:
            size = os.fstat(f.fileno()).st_size
            asked = parse_range(self.headers.get("Range"), size)
            if asked == "unsatisfiable":
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            first, last = asked or (0, size - 1)
            self.send_response(HTTPStatus.PARTIAL_CONTENT if asked else HTTPStatus.OK)
            self.send_header("Content-Type", MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream"))
            self.send_header("Accept-Ranges", "bytes")
            if asked:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.send_header("Content-Length", str(last - first + 1 if size else 0))
            self.end_headers()
            if not body or not size:
                return
            f.seek(first)
            left = last - first + 1
            while left > 0:
                chunk = f.read(min(CHUNK, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)


def make_server(port: int = 0, root: str = ROOT, quiet: bool = True) -> ThreadingHTTPServer:
    """A server on 127.0.0.1:`port` (0: a free one) for the files below `root`. Not started: call serve_forever()."""
    handler = type("RootHandler", (Handler,), {"root": os.path.abspath(root), "quiet": quiet})
    return ThreadingHTTPServer((HOST, port), handler)


def main(argv: list) -> int:
    try:
        port = int(argv[0]) if argv else DEFAULT_PORT
        if not 0 <= port <= 65535:
            raise ValueError(port)
    except ValueError:
        print(f"usage: serve.py [port]   (a port from 0 to 65535, not {argv[0]!r})")
        return 2
    try:
        httpd = make_server(port, ROOT, quiet=False)
    except OSError as error:
        print(f"cannot listen on {HOST}:{port}: {error}")
        return 1
    print(f"serving {ROOT} at http://{HOST}:{httpd.server_address[1]}/ (Ctrl-C stops it)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))

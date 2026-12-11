#!/usr/bin/env python3
"""Local server for the game: like `python3 -m http.server`, but with caching disabled.

It tells the browser not to cache, so code changes always show up on reload.

Usage: scripts/serve.py [-p PORT] [PORT]   (default port 8000; -h for help)
"""

import argparse
import errno
import functools
import http.server
import os
import sys

DEFAULT_PORT = 8000


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler that sends no-cache headers and serves .js as JavaScript."""

    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
    }

    def end_headers(self) -> None:
        """Add the no-cache headers, then finish the header block."""
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()


def port_number(text: str) -> int:
    """Return `text` as a TCP port number (1-65535), or raise argparse.ArgumentTypeError."""
    try:
        port = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a port number: {text!r}") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port must be between 1 and 65535, got {port}")
    return port


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Return the parsed command line; the port may be given as -p/--port or as a bare number."""
    parser = argparse.ArgumentParser(
        description="Serve Swarm Wars II on http://127.0.0.1:PORT/ with browser caching turned off."
    )
    parser.add_argument("-p", "--port", type=port_number, help=f"port to listen on (default {DEFAULT_PORT})")
    parser.add_argument("port_pos", nargs="?", type=port_number, metavar="PORT", help="same as --port")
    args = parser.parse_args(argv)
    if args.port is not None and args.port_pos is not None and args.port != args.port_pos:
        parser.error("give the port once, either as --port or as a bare number")
    if args.port is None:
        args.port = args.port_pos if args.port_pos is not None else DEFAULT_PORT
    return args


def main(argv: list[str]) -> int:
    """Serve the repository root until Ctrl+C; return the process exit code."""
    port = parse_args(argv).port
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    handler = functools.partial(NoCacheHandler, directory=root)
    try:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            print(f"serve.py: port {port} is already in use; try another with --port", file=sys.stderr)
            return 1
        raise
    with srv:
        print(
            f"Swarm Wars II: http://127.0.0.1:{port}/  (Ctrl+C to stop; caching is off, so a reload always "
            "shows the latest code)",
            flush=True,
        )
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Print a TCP port on 127.0.0.1 for a headless script's static server.

Usage: python3 scripts/free_port.py DEFAULT. Prints DEFAULT if it is free, otherwise a free port the system
picks. Each browser script keeps its own default port so Chromium's cache (one shared profile) stays warm
between runs; a second run that overlaps the first moves to another port instead of loading the first run's
pages from its server, which come back empty when that run ends first.
"""

import socket
import sys


def pick(default: int) -> int:
    """Return default if a server can bind it on 127.0.0.1, otherwise a free port chosen by the system."""
    with socket.socket() as s:
        # http.server sets SO_REUSEADDR, so a port left in TIME_WAIT by the last run counts as free.
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", default))
        except OSError:
            s.bind(("127.0.0.1", 0))
        port: int = s.getsockname()[1]
        return port


if __name__ == "__main__":
    print(pick(int(sys.argv[1])))

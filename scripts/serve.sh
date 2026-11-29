#!/usr/bin/env bash
# Serve the game locally with browser caching disabled.
# Usage: scripts/serve.sh [-p PORT | --port PORT | PORT]   (default port 8000; -h for help)
exec python3 "$(dirname "$0")/serve.py" "$@"

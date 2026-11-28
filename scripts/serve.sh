#!/usr/bin/env bash
# Serve the game locally with browser caching disabled. Usage: scripts/serve.sh [port]
exec python3 "$(dirname "$0")/serve.py" "${1:-8000}"

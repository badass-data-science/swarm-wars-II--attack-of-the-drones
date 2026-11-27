#!/usr/bin/env bash
# Serve the game locally. Usage: scripts/serve.sh [port]
cd "$(dirname "$0")/.." && exec python3 -m http.server "${1:-8000}" --bind 127.0.0.1

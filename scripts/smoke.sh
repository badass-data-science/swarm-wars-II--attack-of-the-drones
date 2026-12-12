#!/usr/bin/env bash
# Headless smoke test: loads the game with autostart and prints the self-test
# report (errors, ship count, player state). Also saves a screenshot.
# Usage: scripts/smoke.sh [extra-query] [outdir]
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8765)}  # its own port, or a free one if another run holds it
Q=${1:-}
OUT=${2:-$PWD/.smoke}; mkdir -p "$OUT"
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
URL="http://127.0.0.1:$PORT/index.html?autostart&selftest=5000&seed=42$Q"
FLAGS="--headless=new --no-sandbox --use-angle=swiftshader --enable-unsafe-swiftshader --window-size=1280,720 --virtual-time-budget=9000"
$CHROME $FLAGS --dump-dom "$URL" 2>/dev/null | grep -o '<pre id="selftest">[^<]*' | sed 's/<pre id="selftest">//' || echo "NO REPORT"
$CHROME $FLAGS --screenshot="$OUT/smoke.png" "$URL" >/dev/null 2>&1 || true
echo "screenshot: $OUT/smoke.png"

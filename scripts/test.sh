#!/usr/bin/env bash
# Run unit tests headless. Exit code 0 only if all pass.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8766)}  # its own port, or a free one if another run holds it
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
DOM=$($CHROME --headless=new --no-sandbox --virtual-time-budget=5000 --dump-dom "http://127.0.0.1:$PORT/tests/index.html" 2>/dev/null)
echo "$DOM" | grep -oE '(PASS|FAIL) [^<]*' || true
echo "$DOM" | grep -oE 'RESULT: [^<]*' || { echo "NO RESULT (module load error?)"; exit 2; }
echo "$DOM" | grep -q 'RESULT: [0-9]* passed, 0 failed'

#!/usr/bin/env bash
# Record reference traces from the JavaScript simulation for the Python port (tests/trace/).
# Writes python/tests/golden/core_flight.json; the Python tests (scripts/pytest.sh) replay the
# same inputs and require identical numbers. Re-run after any change to a ported JS module.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-8768}
OUT=${1:-python/tests/golden/core_flight.json}
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV' EXIT
sleep 0.7
DOM=$($CHROME --headless=new --no-sandbox --virtual-time-budget=60000 --dump-dom "http://127.0.0.1:$PORT/tests/trace/index.html" 2>/dev/null)
echo "$DOM" | grep -o '<pre id="trace">[^<]*' | sed 's/<pre id="trace">//' | python3 -c "
import html, json, sys
raw = html.unescape(sys.stdin.read())
if not raw.strip():
    sys.exit('NO TRACE (module load error?)')
d = json.loads(raw)
if 'error' in d:
    sys.exit('trace page failed: ' + d['error'])
with open(sys.argv[1], 'w') as f:
    json.dump(d, f, separators=(',', ':'))
    f.write('\n')
print(f\"wrote {sys.argv[1]} (simVersion {d['simVersion']})\")
" "$OUT"
